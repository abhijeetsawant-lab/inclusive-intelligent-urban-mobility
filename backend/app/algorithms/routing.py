"""Graph-based public transportation route calculation engine.

Strictly computes journeys from verified database records:
- Directed graph over ordered route stop sequences with Dijkstra shortest-path traversal.
- Supports direct connections AND multi-route transfer journeys where verified routes
  actually share an interchange stop in the database.
- Never invents routes, timings, fares, or reverse directions.
- Strictly follows timing priority:
  1. VERIFIED_STOP_TIMING
  2. VERIFIED_TIMETABLE_DERIVED
  3. ESTIMATED (explicitly labelled)
  4. UNAVAILABLE (never fabricated)
"""

from __future__ import annotations

import heapq
import math
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from sqlalchemy.orm import Session, joinedload

from app.core.constants import CommuterProfile, DurationSource, VerificationStatus
from app.models.transport import (
    FareRule,
    Route,
    RouteSegment,
    RouteStop,
    Schedule,
    ShelterStopMatch,
    Stop,
)


@dataclass
class GraphEdge:
    route_id: int
    from_stop_id: int
    to_stop_id: int
    segment: Optional[RouteSegment]
    weight: float


@dataclass
class CalculatedPath:
    route: Route
    ordered_stops: List[Stop]
    segments: List[Optional[RouteSegment]]
    transfers: int = 0
    routes_used: List[Route] = field(default_factory=list)


@dataclass
class DurationResult:
    total_minutes: Optional[float]
    duration_source: str
    duration_status: str
    display_text: str


@dataclass
class DistanceResult:
    total_km: Optional[float]
    distance_status: str


@dataclass
class FareResult:
    verified: bool
    amount: Optional[float]
    currency: str
    fare_type: Optional[str]
    applicability: Optional[str]
    display_text: str
    source_name: Optional[str] = None
    notes: Optional[str] = None


@dataclass
class ScheduleResult:
    schedule_available: bool
    is_live_tracking: bool
    estimation_basis: str
    requested_departure: Optional[str]
    estimated_next_departure: Optional[str]
    estimated_arrival: Optional[str]
    estimated_wait_minutes: Optional[int]
    first_departure: Optional[str]
    last_departure: Optional[str]
    frequency_minutes: Optional[int]
    service_days: Optional[str]
    last_service_warning: Optional[str]
    disclaimer: str


class RouteCalculationError(Exception):
    def __init__(self, code: str, message: str, status_code: int = 400):
        super().__init__(message)
        self.code = code
        self.message = message
        self.status_code = status_code


class CorridorRoutingEngine:
    """Directed-graph routing engine operating strictly on relational DB records."""

    TRANSFER_PENALTY_WEIGHT = 10.0

    def __init__(self, db: Session):
        self.db = db

    def find_direct_and_graph_paths(
        self, origin_stop_id: int, destination_stop_id: int
    ) -> Tuple[Stop, Stop, List[CalculatedPath], List[str]]:
        """Validate inputs and compute valid directed journeys (direct + transfer) from DB."""
        total_stops = self.db.query(Stop).count()
        if total_stops == 0:
            raise RouteCalculationError(
                code="NO_TRANSPORT_DATA",
                message=(
                    "No verified transportation stops are loaded in the database yet. "
                    "Import GIS or corridor data before searching journeys."
                ),
                status_code=503,
            )

        origin = (
            self.db.query(Stop)
            .options(
                joinedload(Stop.source),
                joinedload(Stop.accessibility_features),
                joinedload(Stop.pilot_memberships),
                joinedload(Stop.shelter_matches).joinedload(ShelterStopMatch.shelter),
            )
            .filter(Stop.id == origin_stop_id)
            .first()
        )
        if not origin:
            raise RouteCalculationError(
                code="INVALID_ORIGIN",
                message=f"Origin stop ID {origin_stop_id} does not exist in the verified dataset.",
                status_code=404,
            )

        destination = (
            self.db.query(Stop)
            .options(
                joinedload(Stop.source),
                joinedload(Stop.accessibility_features),
                joinedload(Stop.pilot_memberships),
                joinedload(Stop.shelter_matches).joinedload(ShelterStopMatch.shelter),
            )
            .filter(Stop.id == destination_stop_id)
            .first()
        )
        if not destination:
            raise RouteCalculationError(
                code="INVALID_DESTINATION",
                message=(
                    f"Destination stop ID {destination_stop_id} does not exist in the verified dataset."
                ),
                status_code=404,
            )

        if origin.id == destination.id:
            raise RouteCalculationError(
                code="IDENTICAL_STOPS",
                message="Origin and destination stops must be different.",
                status_code=400,
            )

        routes = (
            self.db.query(Route)
            .options(
                joinedload(Route.source),
                joinedload(Route.route_stops).joinedload(RouteStop.stop).joinedload(Stop.source),
                joinedload(Route.route_stops)
                .joinedload(RouteStop.stop)
                .joinedload(Stop.accessibility_features),
                joinedload(Route.route_stops)
                .joinedload(RouteStop.stop)
                .joinedload(Stop.pilot_memberships),
                joinedload(Route.route_stops)
                .joinedload(RouteStop.stop)
                .joinedload(Stop.shelter_matches)
                .joinedload(ShelterStopMatch.shelter),
                joinedload(Route.segments),
                joinedload(Route.schedules).joinedload(Schedule.source),
                joinedload(Route.fare_rules).joinedload(FareRule.source),
                joinedload(Route.vehicle_accessibility),
            )
            .all()
        )

        # In GIS Pilot Demonstration mode (stops loaded, 0 verified routes yet),
        # honestly return 0 journeys with clear explanation rather than failing or fabricating!
        if not routes:
            return (
                origin,
                destination,
                [],
                [
                    "No verified operating bus routes are currently confirmed in the database. "
                    "Both stops were resolved from the GIS dataset, but an operational bus journey "
                    "cannot be confirmed until official route membership and stop sequences are verified."
                ],
            )

        paths: List[CalculatedPath] = []
        warnings: List[str] = []
        reverse_corridor_detected = False

        route_by_id: Dict[int, Route] = {r.id: r for r in routes}
        all_stops_map: Dict[int, Stop] = {origin.id: origin, destination.id: destination}
        # Multi-route transfer graph: node = (stop_id, route_id)
        multi_adj: Dict[Tuple[int, int], List[Tuple[Tuple[int, int], float, Optional[GraphEdge]]]] = {}
        routes_at_stop: Dict[int, List[int]] = {}

        for route in routes:
            ordered_rs = sorted(route.route_stops, key=lambda rs: rs.sequence_number)
            if len(ordered_rs) < 2:
                continue

            seg_lookup: Dict[Tuple[int, int], RouteSegment] = {
                (seg.from_stop_id, seg.to_stop_id): seg for seg in route.segments
            }
            stop_by_id: Dict[int, Stop] = {rs.stop_id: rs.stop for rs in ordered_rs}
            all_stops_map.update(stop_by_id)
            seq_by_stop: Dict[int, int] = {rs.stop_id: rs.sequence_number for rs in ordered_rs}

            for rs in ordered_rs:
                routes_at_stop.setdefault(rs.stop_id, []).append(route.id)

            if origin.id in seq_by_stop and destination.id in seq_by_stop:
                if seq_by_stop[origin.id] > seq_by_stop[destination.id]:
                    reverse_corridor_detected = True

            adjacency: Dict[int, List[GraphEdge]] = {}
            for idx in range(len(ordered_rs) - 1):
                u = ordered_rs[idx].stop_id
                v = ordered_rs[idx + 1].stop_id
                seg = seg_lookup.get((u, v))
                weight = (
                    float(seg.duration_minutes)
                    if (seg and seg.duration_minutes is not None)
                    else 1.0
                )
                edge = GraphEdge(
                    route_id=route.id,
                    from_stop_id=u,
                    to_stop_id=v,
                    segment=seg,
                    weight=max(weight, 0.01),
                )
                adjacency.setdefault(u, []).append(edge)
                multi_adj.setdefault((u, route.id), []).append(
                    ((v, route.id), edge.weight, edge)
                )

            # 1. Direct single-route Dijkstra
            node_path, edge_path = self._dijkstra(adjacency, origin.id, destination.id)
            if node_path:
                ordered_stops = [stop_by_id[sid] for sid in node_path]
                segments = [edge.segment for edge in edge_path]
                paths.append(
                    CalculatedPath(
                        route=route,
                        ordered_stops=ordered_stops,
                        segments=segments,
                        transfers=0,
                        routes_used=[route],
                    )
                )

        # 2. If multiple routes exist and share actual stops, run multi-route transfer Dijkstra
        if len(routes) >= 2:
            for stop_id, r_ids in routes_at_stop.items():
                if len(r_ids) > 1:
                    for r1 in r_ids:
                        for r2 in r_ids:
                            if r1 != r2:
                                multi_adj.setdefault((stop_id, r1), []).append(
                                    ((stop_id, r2), self.TRANSFER_PENALTY_WEIGHT, None)
                                )

            transfer_path = self._dijkstra_with_transfers(
                multi_adj=multi_adj,
                origin_stop_id=origin.id,
                destination_stop_id=destination.id,
                routes_at_origin=routes_at_stop.get(origin.id, []),
                route_by_id=route_by_id,
                stop_by_id=all_stops_map,
            )
            if transfer_path is not None and transfer_path.transfers > 0:
                paths.append(transfer_path)

        if not paths and reverse_corridor_detected:
            warnings.append(
                "These stops lie on a verified corridor in the opposite direction, "
                "but reverse-direction operation has not been independently verified in the database."
            )

        return origin, destination, paths, warnings

    @staticmethod
    def _dijkstra(
        adjacency: Dict[int, List[GraphEdge]], start: int, goal: int
    ) -> Tuple[List[int], List[GraphEdge]]:
        if start not in adjacency:
            return [], []
        pq: List[Tuple[float, int]] = [(0.0, start)]
        dist: Dict[int, float] = {start: 0.0}
        prev_node: Dict[int, int] = {}
        prev_edge: Dict[int, GraphEdge] = {}

        while pq:
            cost, node = heapq.heappop(pq)
            if node == goal:
                break
            if cost > dist.get(node, math.inf):
                continue
            for edge in adjacency.get(node, []):
                new_cost = cost + edge.weight
                if new_cost < dist.get(edge.to_stop_id, math.inf):
                    dist[edge.to_stop_id] = new_cost
                    prev_node[edge.to_stop_id] = node
                    prev_edge[edge.to_stop_id] = edge
                    heapq.heappush(pq, (new_cost, edge.to_stop_id))

        if goal not in prev_node:
            return [], []

        nodes: List[int] = [goal]
        edges: List[GraphEdge] = []
        curr = goal
        while curr != start:
            edges.append(prev_edge[curr])
            curr = prev_node[curr]
            nodes.append(curr)
        nodes.reverse()
        edges.reverse()
        return nodes, edges

    @staticmethod
    def _dijkstra_with_transfers(
        multi_adj: Dict[Tuple[int, int], List[Tuple[Tuple[int, int], float, Optional[GraphEdge]]]],
        origin_stop_id: int,
        destination_stop_id: int,
        routes_at_origin: List[int],
        route_by_id: Dict[int, Route],
        stop_by_id: Dict[int, Stop],
    ) -> Optional[CalculatedPath]:
        if not routes_at_origin:
            return None

        pq: List[Tuple[float, Tuple[int, int]]] = []
        dist: Dict[Tuple[int, int], float] = {}
        prev_state: Dict[Tuple[int, int], Tuple[int, int]] = {}
        prev_edge: Dict[Tuple[int, int], Optional[GraphEdge]] = {}

        for rid in routes_at_origin:
            st = (origin_stop_id, rid)
            dist[st] = 0.0
            heapq.heappush(pq, (0.0, st))

        goal_state: Optional[Tuple[int, int]] = None
        while pq:
            cost, state = heapq.heappop(pq)
            if state[0] == destination_stop_id:
                goal_state = state
                break
            if cost > dist.get(state, math.inf):
                continue
            for nxt, w, edge in multi_adj.get(state, []):
                nc = cost + w
                if nc < dist.get(nxt, math.inf):
                    dist[nxt] = nc
                    prev_state[nxt] = state
                    prev_edge[nxt] = edge
                    heapq.heappush(pq, (nc, nxt))

        if goal_state is None:
            return None

        states: List[Tuple[int, int]] = [goal_state]
        edges: List[Optional[GraphEdge]] = []
        curr = goal_state
        while curr in prev_state:
            edges.append(prev_edge[curr])
            curr = prev_state[curr]
            states.append(curr)
        states.reverse()
        edges.reverse()

        ordered_stops: List[Stop] = []
        segments: List[Optional[RouteSegment]] = []
        routes_used: List[Route] = []
        transfers = 0

        for stop_id, route_id in states:
            if not ordered_stops or ordered_stops[-1].id != stop_id:
                ordered_stops.append(stop_by_id[stop_id])
            r_obj = route_by_id[route_id]
            if not routes_used or routes_used[-1].id != r_obj.id:
                routes_used.append(r_obj)

        for edge in edges:
            if edge is None:
                transfers += 1
            else:
                segments.append(edge.segment)

        if not routes_used:
            return None

        return CalculatedPath(
            route=routes_used[0],
            ordered_stops=ordered_stops,
            segments=segments,
            transfers=transfers,
            routes_used=routes_used,
        )

    @staticmethod
    def calculate_duration(segments: List[Optional[RouteSegment]]) -> DurationResult:
        """Follow strict priority: verified stop timing -> timetable-derived -> estimated -> unavailable."""
        if not segments or any(seg is None or seg.duration_minutes is None for seg in segments):
            return DurationResult(
                total_minutes=None,
                duration_source=DurationSource.UNKNOWN.value,
                duration_status="UNAVAILABLE",
                display_text="Travel duration unavailable (segment timings not verified).",
            )

        total = round(sum(float(seg.duration_minutes) for seg in segments if seg is not None), 1)
        sources = {seg.duration_source for seg in segments if seg is not None}

        if sources == {DurationSource.VERIFIED_STOP_TIMING.value}:
            return DurationResult(
                total_minutes=total,
                duration_source=DurationSource.VERIFIED_STOP_TIMING.value,
                duration_status=VerificationStatus.VERIFIED.value,
                display_text=f"{int(round(total))} min (verified stop-to-stop timing)",
            )
        if sources.issubset(
            {
                DurationSource.VERIFIED_STOP_TIMING.value,
                DurationSource.VERIFIED_TIMETABLE_DERIVED.value,
            }
        ):
            return DurationResult(
                total_minutes=total,
                duration_source=DurationSource.VERIFIED_TIMETABLE_DERIVED.value,
                duration_status=VerificationStatus.VERIFIED.value,
                display_text=f"{int(round(total))} min (verified timetable-derived)",
            )
        if DurationSource.ESTIMATED.value in sources:
            return DurationResult(
                total_minutes=total,
                duration_source=DurationSource.ESTIMATED.value,
                duration_status=VerificationStatus.ESTIMATED.value,
                display_text=f"~{int(round(total))} min (estimated — not official timing)",
            )

        return DurationResult(
            total_minutes=total,
            duration_source=DurationSource.UNKNOWN.value,
            duration_status=VerificationStatus.UNVERIFIED.value,
            display_text=f"~{int(round(total))} min (unverified timing)",
        )

    @staticmethod
    def calculate_distance(segments: List[Optional[RouteSegment]]) -> DistanceResult:
        if not segments or any(seg is None or seg.distance_km is None for seg in segments):
            return DistanceResult(total_km=None, distance_status="UNAVAILABLE")

        total_km = round(sum(float(seg.distance_km) for seg in segments if seg is not None), 2)
        statuses = {seg.verification_status for seg in segments if seg is not None}
        if statuses == {VerificationStatus.VERIFIED.value}:
            status = VerificationStatus.VERIFIED.value
        elif VerificationStatus.ESTIMATED.value in statuses:
            status = VerificationStatus.ESTIMATED.value
        else:
            status = VerificationStatus.UNVERIFIED.value
        return DistanceResult(total_km=total_km, distance_status=status)

    @staticmethod
    def calculate_fare(
        route: Route,
        hop_count: int,
        distance_km: Optional[float],
        profile: CommuterProfile,
    ) -> FareResult:
        """Use verified route fare rules ONLY. Never infer fares from unrelated routes."""
        verified_rules = [
            rule
            for rule in route.fare_rules
            if rule.verification_status == VerificationStatus.VERIFIED.value
        ]
        if not verified_rules:
            return FareResult(
                verified=False,
                amount=None,
                currency="INR",
                fare_type=None,
                applicability=None,
                display_text="Fare information not verified.",
                notes="No verified fare rules exist for this route.",
            )

        profile_upper = profile.value.upper()

        def _matches_hops(r: FareRule) -> bool:
            if r.min_stops is not None and hop_count < r.min_stops:
                return False
            if r.max_stops is not None and hop_count > r.max_stops:
                return False
            return True

        candidates = [
            r
            for r in verified_rules
            if _matches_hops(r) and (r.applicability or "ALL").upper() == profile_upper
        ]
        if not candidates:
            candidates = [
                r
                for r in verified_rules
                if _matches_hops(r)
                and (r.applicability or "ALL").upper() in {"ALL", "REGULAR", "GENERAL"}
            ]

        if not candidates:
            return FareResult(
                verified=False,
                amount=None,
                currency="INR",
                fare_type=None,
                applicability=None,
                display_text="Fare information not verified.",
                notes="No verified fare rule matched this stop count and commuter category.",
            )

        rule = candidates[0]
        ftype = rule.fare_type.upper()
        amount: Optional[float] = None

        if ftype in {"FLAT", "SEGMENT_EXACT", "STAGE_BAND", "STUDENT_CONCESSION", "SENIOR_CONCESSION"}:
            amount = round(float(rule.fare_amount), 2)
        elif ftype in {"PER_STAGE", "PER_STOP"}:
            amount = round(float(rule.fare_amount) * hop_count, 2)
        elif ftype == "PER_KM":
            if distance_km is None:
                return FareResult(
                    verified=False,
                    amount=None,
                    currency=rule.currency or "INR",
                    fare_type=rule.fare_type,
                    applicability=rule.applicability,
                    display_text="Fare information not verified.",
                    notes="Distance-based fare rule exists, but segment distance is unavailable.",
                )
            amount = round(float(rule.fare_amount) * distance_km, 2)
        else:
            amount = round(float(rule.fare_amount), 2)

        currency_sym = "₹" if (rule.currency or "INR").upper() == "INR" else f"{rule.currency} "
        amt_str = f"{int(amount)}" if amount == int(amount) else f"{amount:.2f}"
        return FareResult(
            verified=True,
            amount=amount,
            currency=rule.currency or "INR",
            fare_type=rule.fare_type,
            applicability=rule.applicability,
            display_text=f"{currency_sym}{amt_str} (verified {rule.fare_type.lower().replace('_', ' ')})",
            source_name=rule.source.name if rule.source else None,
            notes=rule.notes,
        )

    @staticmethod
    def calculate_schedule_estimate(
        route: Route,
        requested_departure: Optional[str],
        duration_minutes: Optional[float],
    ) -> ScheduleResult:
        """Estimate next departure from verified schedule frequency (never claims live tracking)."""
        schedules = [s for s in route.schedules if s.direction == route.direction] or route.schedules
        if not schedules:
            return ScheduleResult(
                schedule_available=False,
                is_live_tracking=False,
                estimation_basis="UNAVAILABLE",
                requested_departure=requested_departure,
                estimated_next_departure=None,
                estimated_arrival=None,
                estimated_wait_minutes=None,
                first_departure=None,
                last_departure=None,
                frequency_minutes=None,
                service_days=None,
                last_service_warning=None,
                disclaimer="Service timetable is not available in the database.",
            )

        sched = schedules[0]
        if not sched.first_departure or not sched.last_departure:
            return ScheduleResult(
                schedule_available=False,
                is_live_tracking=False,
                estimation_basis="PARTIAL_METADATA_ONLY",
                requested_departure=requested_departure,
                estimated_next_departure=None,
                estimated_arrival=None,
                estimated_wait_minutes=None,
                first_departure=sched.first_departure,
                last_departure=sched.last_departure,
                frequency_minutes=sched.frequency_minutes,
                service_days=sched.service_days,
                last_service_warning=None,
                disclaimer="Incomplete timetable metadata; exact departure estimation unavailable.",
            )

        req_str = requested_departure or datetime.now().strftime("%H:%M")
        first_dt = datetime.strptime(sched.first_departure, "%H:%M").replace(
            year=2026, month=1, day=1
        )
        last_dt = datetime.strptime(sched.last_departure, "%H:%M").replace(
            year=2026, month=1, day=1
        )
        req_dt = datetime.strptime(req_str, "%H:%M").replace(year=2026, month=1, day=1)

        last_warning: Optional[str] = None
        next_dep_dt: Optional[datetime] = None
        wait_mins: Optional[int] = None

        if req_dt > last_dt:
            last_warning = (
                f"Requested time ({req_str}) is after the last scheduled departure "
                f"({sched.last_departure}). Next service begins at {sched.first_departure} tomorrow."
            )
        elif req_dt < first_dt:
            next_dep_dt = first_dt
            wait_mins = int((first_dt - req_dt).total_seconds() // 60)
            last_warning = (
                f"Requested time ({req_str}) is before the first scheduled bus ({sched.first_departure})."
            )
        else:
            if sched.frequency_minutes and sched.frequency_minutes > 0:
                elapsed = int((req_dt - first_dt).total_seconds() // 60)
                rem = elapsed % sched.frequency_minutes
                wait_mins = 0 if rem == 0 else (sched.frequency_minutes - rem)
                candidate = req_dt + timedelta(minutes=wait_mins)
                if candidate <= last_dt:
                    next_dep_dt = candidate
                else:
                    last_warning = (
                        f"No more departures remain after {req_str}; last service departs at "
                        f"{sched.last_departure}."
                    )
            else:
                next_dep_dt = req_dt
                wait_mins = None

            if next_dep_dt is not None:
                mins_to_last = int((last_dt - next_dep_dt).total_seconds() // 60)
                if 0 <= mins_to_last <= 30:
                    last_warning = (
                        f"Last-service warning: the final scheduled bus departs at "
                        f"{sched.last_departure} ({mins_to_last} min after this departure)."
                    )

        est_next_str = next_dep_dt.strftime("%H:%M") if next_dep_dt else None
        est_arr_str: Optional[str] = None
        if next_dep_dt is not None and duration_minutes is not None:
            est_arr_dt = next_dep_dt + timedelta(minutes=duration_minutes)
            est_arr_str = est_arr_dt.strftime("%H:%M")

        basis = (
            "APPROXIMATE_FREQUENCY_BASED"
            if sched.frequency_minutes
            else "TIMETABLE_WINDOW_ONLY"
        )
        disclaimer = (
            f"Approximate departure derived from scheduled service frequency "
            f"(every {sched.frequency_minutes} min, {sched.service_days or 'service days unspecified'}). "
            f"This is NOT real-time GPS tracking."
            if sched.frequency_minutes
            else "Based on published service operating hours; not real-time bus tracking."
        )

        return ScheduleResult(
            schedule_available=True,
            is_live_tracking=False,
            estimation_basis=basis,
            requested_departure=req_str,
            estimated_next_departure=est_next_str,
            estimated_arrival=est_arr_str,
            estimated_wait_minutes=wait_mins,
            first_departure=sched.first_departure,
            last_departure=sched.last_departure,
            frequency_minutes=sched.frequency_minutes,
            service_days=sched.service_days,
            last_service_warning=last_warning,
            disclaimer=disclaimer,
        )
