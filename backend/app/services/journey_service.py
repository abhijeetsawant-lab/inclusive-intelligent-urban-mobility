"""Application service coordinating GIS stops, shelters, pilot corridors, routing, and accessibility."""

from __future__ import annotations

import math
from typing import Dict, List, Optional

from sqlalchemy.orm import Session, joinedload

from app.algorithms.routing import CorridorRoutingEngine, RouteCalculationError
from app.core.config import PROJECT_ROOT, get_settings
from app.core.constants import AccessibilityStatus, CommuterProfile, VerificationStatus
from app.models.transport import (
    AccessibilityFeature,
    BusShelter,
    DataSource,
    DemoPilotStop,
    ImportRun,
    PilotCorridor,
    PilotCorridorStop,
    Route,
    RouteStop,
    Schedule,
    ShelterStopMatch,
    Stop,
    VehicleAccessibility,
)
from app.schemas.transport import (
    AccessibilityOverviewOut,
    AccessibilityPreferences,
    BusShelterOut,
    DataSourceOut,
    DataStatusOut,
    FareInfoOut,
    GISDemonstrationContextOut,
    ImportRunOut,
    JourneyCompareItemOut,
    JourneyCompareRequest,
    JourneyCompareResponse,
    JourneyOptionOut,
    JourneySearchRequest,
    JourneySearchResponse,
    PilotCorridorOut,
    PilotCorridorStopOut,
    RouteDetailOut,
    RouteSegmentOut,
    RouteStopOut,
    RouteSummaryOut,
    ScheduleEstimateOut,
    ScheduleOut,
    StopAccessibilityOut,
    StopOut,
)
from app.services.accessibility_service import (
    AccessibilityEngine,
    build_complete_stop_features,
    build_complete_vehicle_features,
)
from app.services.demo_pilot_service import DemoPilotService
from app.utils.stop_resolver import stop_to_schema


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlam / 2.0) ** 2
    return round(2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a)), 2)


class JourneyService:
    def __init__(self, db: Session):
        self.db = db
        self.routing = CorridorRoutingEngine(db)
        self.accessibility = AccessibilityEngine()

    def list_stops(
        self,
        pilot_only: bool = False,
        demo_only: bool = False,
        limit: int = 1000,
        offset: int = 0,
    ) -> List[StopOut]:
        demo_stop_ids = {
            row[0] for row in self.db.query(DemoPilotStop.stop_id).distinct().all()
        }
        query = self.db.query(Stop).options(
            joinedload(Stop.source),
            joinedload(Stop.route_stops).joinedload(RouteStop.route),
            joinedload(Stop.pilot_memberships),
            joinedload(Stop.shelter_matches).joinedload(ShelterStopMatch.shelter),
        )
        if pilot_only:
            query = query.join(PilotCorridorStop, PilotCorridorStop.stop_id == Stop.id)
        elif demo_only and demo_stop_ids:
            query = query.filter(Stop.id.in_(demo_stop_ids))

        stops = query.all()

        def _sort_key(s: Stop):
            route_seqs = [rs.sequence_number for rs in (s.route_stops or [])]
            pilot_seqs = [pm.candidate_sequence for pm in (s.pilot_memberships or [])]
            has_route = 0 if route_seqs else 1
            has_pilot = 0 if pilot_seqs else 1
            in_demo = 0 if s.id in demo_stop_ids else 1
            seq_val = min(route_seqs) if route_seqs else (min(pilot_seqs) if pilot_seqs else 9999)
            return (has_route, has_pilot, in_demo, seq_val, s.name.lower(), s.id)

        stops.sort(key=_sort_key)
        sliced = stops[offset : offset + limit]
        return [stop_to_schema(s) for s in sliced]

    def search_stops(self, q: str, limit: int = 20) -> List[StopOut]:
        """Fast autocomplete search across all imported GIS stops, prioritizing connected demo stops."""
        term = (q or "").strip().lower()
        demo_stop_ids = {
            row[0] for row in self.db.query(DemoPilotStop.stop_id).distinct().all()
        }
        if not term:
            return self.list_stops(pilot_only=False, demo_only=bool(demo_stop_ids), limit=limit)

        stops = (
            self.db.query(Stop)
            .options(
                joinedload(Stop.source),
                joinedload(Stop.route_stops).joinedload(RouteStop.route),
                joinedload(Stop.pilot_memberships),
                joinedload(Stop.shelter_matches).joinedload(ShelterStopMatch.shelter),
            )
            .all()
        )

        scored: list[tuple[int, int, int, str, Stop]] = []
        for s in stops:
            name_l = s.name.lower()
            ext_l = s.external_stop_id.lower()
            alts_l = " ".join(s.get_alternate_names_list()).lower()
            if name_l == term or ext_l == term or any(a.lower() == term for a in s.get_alternate_names_list()):
                rank = 0
            elif name_l.startswith(term) or ext_l.startswith(term):
                rank = 1
            elif term in name_l or term in alts_l:
                rank = 2
            else:
                continue
            demo_rank = 0 if s.id in demo_stop_ids else 1
            pilot_rank = 0 if s.pilot_memberships else (1 if s.shelter_matches else 2)
            scored.append((demo_rank, rank, pilot_rank, name_l, s))

        scored.sort(key=lambda item: (item[0], item[1], item[2], item[3], item[4].id))
        return [stop_to_schema(item[4]) for item in scored[:limit]]

    def list_shelters(self) -> List[BusShelterOut]:
        shelters = (
            self.db.query(BusShelter)
            .options(
                joinedload(BusShelter.source),
                joinedload(BusShelter.stop_match).joinedload(ShelterStopMatch.stop),
            )
            .order_by(BusShelter.id.asc())
            .all()
        )
        out: List[BusShelterOut] = []
        for sh in shelters:
            m = sh.stop_match
            st = m.stop if m else None
            out.append(
                BusShelterOut(
                    id=sh.id,
                    external_shelter_id=sh.external_shelter_id,
                    fid=sh.fid,
                    sr_no=sh.sr_no,
                    name=sh.name,
                    latitude=sh.latitude,
                    longitude=sh.longitude,
                    foundation_present=sh.foundation_present,
                    shelter_present=sh.shelter_present,
                    mupi_1=sh.mupi_1,
                    mupi_2=sh.mupi_2,
                    mupi_3=sh.mupi_3,
                    mupi_4=sh.mupi_4,
                    verification_status=sh.verification_status,
                    source_name=sh.source.name if sh.source else None,
                    matched_stop_id=st.id if st else None,
                    matched_stop_external_id=st.external_stop_id if st else None,
                    matched_stop_name=st.name if st else None,
                    distance_meters=m.distance_meters if m else None,
                    matching_threshold_meters=m.matching_threshold_meters if m else None,
                    matching_method=m.matching_method if m else None,
                )
            )
        return out

    def list_pilot_corridors(self) -> List[PilotCorridorOut]:
        corridors = (
            self.db.query(PilotCorridor)
            .options(
                joinedload(PilotCorridor.pilot_stops)
                .joinedload(PilotCorridorStop.stop)
                .joinedload(Stop.source),
                joinedload(PilotCorridor.pilot_stops)
                .joinedload(PilotCorridorStop.stop)
                .joinedload(Stop.pilot_memberships),
                joinedload(PilotCorridor.pilot_stops)
                .joinedload(PilotCorridorStop.stop)
                .joinedload(Stop.shelter_matches)
                .joinedload(ShelterStopMatch.shelter),
            )
            .order_by(PilotCorridor.id.asc())
            .all()
        )
        return [
            PilotCorridorOut(
                id=pc.id,
                code=pc.code,
                name=pc.name,
                candidate_route_ref=pc.candidate_route_ref,
                mode=pc.mode,
                route_membership_status=pc.route_membership_status,
                notes=pc.notes,
                stops=[
                    PilotCorridorStopOut(
                        candidate_sequence=ps.candidate_sequence,
                        verification_status=ps.verification_status,
                        evidence_note=ps.evidence_note,
                        stop=stop_to_schema(ps.stop),
                    )
                    for ps in sorted(pc.pilot_stops, key=lambda x: x.candidate_sequence)
                ],
            )
            for pc in corridors
        ]

    def get_accessibility_overview(self) -> AccessibilityOverviewOut:
        settings = get_settings()
        total_stops = self.db.query(Stop).count()
        total_shelters = self.db.query(BusShelter).count()
        matched_stop_count = (
            self.db.query(ShelterStopMatch.stop_id).distinct().count()
        )
        verified_wc_stops = (
            self.db.query(AccessibilityFeature)
            .filter_by(
                feature_name="wheelchair_boarding_area",
                feature_status=AccessibilityStatus.VERIFIED_AVAILABLE.value,
            )
            .count()
        )
        verified_sf_stops = (
            self.db.query(AccessibilityFeature)
            .filter_by(
                feature_name="step_free_access",
                feature_status=AccessibilityStatus.VERIFIED_AVAILABLE.value,
            )
            .count()
        )
        verified_veh_routes = (
            self.db.query(VehicleAccessibility.route_id)
            .filter(
                VehicleAccessibility.feature_status
                == AccessibilityStatus.VERIFIED_AVAILABLE.value
            )
            .distinct()
            .count()
        )

        profiles = [
            {
                "id": "regular",
                "name": "Regular Commuter",
                "focus": "Balances travel duration, transfers, waiting time, and fare.",
                "default_max_walking_m": 800,
            },
            {
                "id": "student",
                "name": "Student",
                "focus": "Prioritizes verified affordable/concession fares and direct campus connectivity.",
                "default_max_walking_m": 1000,
            },
            {
                "id": "elderly",
                "name": "Elderly Commuter",
                "focus": "Prioritizes step-free boarding, sheltered waiting points, seating, and minimal walking/transfers.",
                "default_max_walking_m": 350,
            },
            {
                "id": "limited_walking",
                "name": "Limited Walking",
                "focus": "Strongly prioritizes shortest walking distance and direct zero-transfer corridors.",
                "default_max_walking_m": 250,
            },
            {
                "id": "wheelchair",
                "name": "Wheelchair User",
                "focus": "Requires verified step-free stop access AND verified vehicle ramp/low-floor boarding; flags UNKNOWN explicitly.",
                "default_max_walking_m": 300,
            },
        ]

        limitations = [
            "GIS shelter data confirms physical shelter presence ONLY — it does NOT verify wheelchair boarding areas, ramps, benches/seating, tactile paving, or lighting.",
            "Wheelchair accessibility information has not been verified for city bus stops or operating vehicles in the current dataset.",
            "Missing or unrecorded accessibility attributes are explicitly labelled UNKNOWN and are never treated as accessible.",
            "Stop-level infrastructure and vehicle-level accessibility are stored and evaluated separately.",
        ]

        return AccessibilityOverviewOut(
            city=settings.city_name,
            profiles=profiles,
            total_stops=total_stops,
            stops_with_matched_shelter=matched_stop_count,
            total_shelters_imported=total_shelters,
            verified_wheelchair_stops=verified_wc_stops,
            verified_step_free_stops=verified_sf_stops,
            verified_vehicle_accessibility_routes=verified_veh_routes,
            limitations=limitations,
        )

    def list_routes(self) -> List[RouteSummaryOut]:
        routes = (
            self.db.query(Route)
            .options(joinedload(Route.source), joinedload(Route.route_stops))
            .order_by(Route.id.asc())
            .all()
        )
        return [
            RouteSummaryOut(
                id=r.id,
                route_number=r.route_number,
                route_name=r.route_name,
                direction=r.direction,
                verification_status=r.verification_status,
                confidence=r.confidence,
                stop_count=len(r.route_stops),
                source_name=r.source.name if r.source else None,
                date_verified=r.date_verified,
            )
            for r in routes
        ]

    def get_route_detail(self, route_id: int) -> Optional[RouteDetailOut]:
        route = (
            self.db.query(Route)
            .options(
                joinedload(Route.source),
                joinedload(Route.route_stops).joinedload(RouteStop.stop).joinedload(Stop.source),
                joinedload(Route.route_stops)
                .joinedload(RouteStop.stop)
                .joinedload(Stop.pilot_memberships),
                joinedload(Route.route_stops)
                .joinedload(RouteStop.stop)
                .joinedload(Stop.shelter_matches)
                .joinedload(ShelterStopMatch.shelter),
                joinedload(Route.segments),
                joinedload(Route.schedules).joinedload(Schedule.source),
                joinedload(Route.vehicle_accessibility),
            )
            .filter(Route.id == route_id)
            .first()
        )
        if not route:
            return None

        ordered_rs = sorted(route.route_stops, key=lambda rs: rs.sequence_number)
        stop_name_map = {rs.stop_id: rs.stop.name for rs in ordered_rs}

        return RouteDetailOut(
            id=route.id,
            route_number=route.route_number,
            route_name=route.route_name,
            direction=route.direction,
            verification_status=route.verification_status,
            confidence=route.confidence,
            stop_count=len(ordered_rs),
            source_name=route.source.name if route.source else None,
            date_verified=route.date_verified,
            stops=[
                RouteStopOut(
                    sequence_number=rs.sequence_number,
                    direction=rs.direction,
                    stop=stop_to_schema(rs.stop, [rs]),
                )
                for rs in ordered_rs
            ],
            segments=[
                RouteSegmentOut(
                    from_stop_id=seg.from_stop_id,
                    from_stop_name=stop_name_map.get(seg.from_stop_id, str(seg.from_stop_id)),
                    to_stop_id=seg.to_stop_id,
                    to_stop_name=stop_name_map.get(seg.to_stop_id, str(seg.to_stop_id)),
                    duration_minutes=seg.duration_minutes,
                    distance_km=seg.distance_km,
                    duration_source=seg.duration_source,
                    verification_status=seg.verification_status,
                    notes=seg.notes,
                )
                for seg in route.segments
            ],
            schedules=[
                ScheduleOut(
                    id=s.id,
                    route_id=s.route_id,
                    direction=s.direction,
                    first_departure=s.first_departure,
                    last_departure=s.last_departure,
                    frequency_minutes=s.frequency_minutes,
                    service_days=s.service_days,
                    verification_status=s.verification_status,
                    verified_at=s.verified_at,
                    source_name=s.source.name if s.source else None,
                    notes=s.notes,
                )
                for s in route.schedules
            ],
            vehicle_accessibility=build_complete_vehicle_features(route),
        )

    def get_stop_accessibility(self, stop_id: int) -> Optional[StopAccessibilityOut]:
        stop = (
            self.db.query(Stop)
            .options(
                joinedload(Stop.source),
                joinedload(Stop.accessibility_features),
                joinedload(Stop.pilot_memberships),
                joinedload(Stop.shelter_matches).joinedload(ShelterStopMatch.shelter),
                joinedload(Stop.route_stops)
                .joinedload(RouteStop.route)
                .joinedload(Route.vehicle_accessibility),
            )
            .filter(Stop.id == stop_id)
            .first()
        )
        if not stop:
            return None

        routes_veh: Dict[str, list] = {}
        for rs in stop.route_stops:
            if rs.route:
                key = f"Route {rs.route.route_number} ({rs.route.direction})"
                routes_veh[key] = build_complete_vehicle_features(rs.route)

        return StopAccessibilityOut(
            stop=stop_to_schema(stop),
            stop_accessibility=build_complete_stop_features(stop),
            routes_vehicle_accessibility=routes_veh,
        )

    def get_route_schedules(self, route_id: int) -> Optional[List[ScheduleOut]]:
        route = (
            self.db.query(Route)
            .options(joinedload(Route.schedules).joinedload(Schedule.source))
            .filter(Route.id == route_id)
            .first()
        )
        if not route:
            return None
        return [
            ScheduleOut(
                id=s.id,
                route_id=s.route_id,
                direction=s.direction,
                first_departure=s.first_departure,
                last_departure=s.last_departure,
                frequency_minutes=s.frequency_minutes,
                service_days=s.service_days,
                verification_status=s.verification_status,
                verified_at=s.verified_at,
                source_name=s.source.name if s.source else None,
                notes=s.notes,
            )
            for s in route.schedules
        ]

    def _build_gis_demo_context(
        self,
        origin: Stop,
        destination: Stop,
        preferences: AccessibilityPreferences,
    ) -> GISDemonstrationContextOut:
        origin_feats = build_complete_stop_features(origin)
        dest_feats = build_complete_stop_features(destination)
        straight_km = _haversine_km(
            origin.latitude, origin.longitude, destination.latitude, destination.longitude
        )

        # Check whether both stops belong to a registered candidate pilot corridor
        orig_cids = {pm.corridor_id for pm in (origin.pilot_memberships or [])}
        dest_cids = {pm.corridor_id for pm in (destination.pilot_memberships or [])}
        shared_cids = orig_cids & dest_cids
        pilot_name: Optional[str] = None
        if shared_cids:
            pc = self.db.query(PilotCorridor).filter(PilotCorridor.id == next(iter(shared_cids))).first()
            if pc:
                pilot_name = pc.name

        acc_warnings: List[str] = []
        if (
            preferences.require_wheelchair_access
            or preferences.commuter_profile == CommuterProfile.WHEELCHAIR
        ):
            acc_warnings.append("Wheelchair accessibility information has not been verified.")
        if preferences.require_step_free or preferences.commuter_profile == CommuterProfile.ELDERLY:
            acc_warnings.append(
                "Step-free stop boarding and low-floor vehicle access have not been verified (UNKNOWN)."
            )
        if preferences.prefer_sheltered_boarding:
            if not origin.shelter_matches:
                acc_warnings.append(
                    f"No bus shelter record is matched to '{origin.name}' in bus_shelters.geojson (UNKNOWN)."
                )
        if preferences.commuter_profile == CommuterProfile.STUDENT:
            acc_warnings.append(
                "Student concession fares are currently UNVERIFIED because no confirmed route fare table is loaded."
            )

        return GISDemonstrationContextOut(
            mode="GIS_PILOT_DEMONSTRATION",
            both_in_pilot_corridor=bool(shared_cids),
            pilot_corridor_name=pilot_name,
            route_membership_status=VerificationStatus.UNVERIFIED.value,
            straight_line_distance_km=straight_km,
            origin_accessibility=origin_feats,
            destination_accessibility=dest_feats,
            accessibility_warnings=acc_warnings,
        )

    def search_journeys(self, request: JourneySearchRequest) -> JourneySearchResponse:
        origin, destination, paths, warnings = self.routing.find_direct_and_graph_paths(
            request.origin_stop_id, request.destination_stop_id
        )

        origin_schema = stop_to_schema(origin)
        dest_schema = stop_to_schema(destination)

        if not paths:
            # Check if the multi-route DEMO_SIMULATED network connects origin -> destination
            demo_svc = DemoPilotService(self.db)
            demo_options = demo_svc.find_demo_journeys(
                origin_stop_id=origin.id,
                destination_stop_id=destination.id,
                departure_time=request.departure_time,
                preferences=request.preferences,
            )
            if demo_options:
                return JourneySearchResponse(
                    status="OK",
                    message=(
                        f"DEMO MODE — SIMULATED BUS SCHEDULE: Found {len(demo_options)} simulated "
                        f"journey option(s) from {origin.name} to {destination.name}."
                    ),
                    origin_stop=origin_schema,
                    destination_stop=dest_schema,
                    journeys=demo_options,
                    data_warnings=[
                        "Simulated transportation network for MVP demonstration. "
                        "Not an official operational bus network. Timetables, frequencies, and fares are DEMO_SIMULATED."
                    ],
                )

            gis_ctx = self._build_gis_demo_context(origin, destination, request.preferences)
            msg = (
                warnings[0]
                if warnings
                else (
                    f"No verified bus route connection is currently confirmed between "
                    f"'{origin.name}' and '{destination.name}'."
                )
            )
            return JourneySearchResponse(
                status="NO_ROUTE_FOUND",
                message=msg,
                origin_stop=origin_schema,
                destination_stop=dest_schema,
                journeys=[],
                data_warnings=warnings,
                gis_context=gis_ctx,
            )

        journey_options: List[JourneyOptionOut] = []
        for idx, path in enumerate(paths, start=1):
            dur = self.routing.calculate_duration(path.segments)
            dist = self.routing.calculate_distance(path.segments)
            hop_count = len(path.ordered_stops) - 1
            fare_res = self.routing.calculate_fare(
                route=path.route,
                hop_count=hop_count,
                distance_km=dist.total_km,
                profile=request.preferences.commuter_profile,
            )
            sched_res = self.routing.calculate_schedule_estimate(
                route=path.route,
                requested_departure=request.departure_time,
                duration_minutes=dur.total_minutes,
            )
            fare_schema = FareInfoOut(
                verified=fare_res.verified,
                amount=fare_res.amount,
                currency=fare_res.currency,
                fare_type=fare_res.fare_type,
                applicability=fare_res.applicability,
                display_text=fare_res.display_text,
                source_name=fare_res.source_name,
                notes=fare_res.notes,
            )
            sched_schema = ScheduleEstimateOut(
                schedule_available=sched_res.schedule_available,
                is_live_tracking=sched_res.is_live_tracking,
                estimation_basis=sched_res.estimation_basis,
                requested_departure=sched_res.requested_departure,
                estimated_next_departure=sched_res.estimated_next_departure,
                estimated_arrival=sched_res.estimated_arrival,
                estimated_wait_minutes=sched_res.estimated_wait_minutes,
                first_departure=sched_res.first_departure,
                last_departure=sched_res.last_departure,
                frequency_minutes=sched_res.frequency_minutes,
                service_days=sched_res.service_days,
                last_service_warning=sched_res.last_service_warning,
                disclaimer=sched_res.disclaimer,
            )

            assessment = self.accessibility.assess_journey(
                origin_stop=origin,
                destination_stop=destination,
                route=path.route,
                preferences=request.preferences,
            )
            rec_score = self.accessibility.score_journey(
                preferences=request.preferences,
                duration_minutes=dur.total_minutes,
                transfers=path.transfers,
                walking_distance_meters=None,
                fare=fare_schema,
                schedule=sched_schema,
                assessment=assessment,
            )

            ordered_schemas = [stop_to_schema(s) for s in path.ordered_stops]
            intermediate_schemas = ordered_schemas[1:-1]
            route_nums = [r.route_number for r in (path.routes_used or [path.route])]

            journey_options.append(
                JourneyOptionOut(
                    journey_id=f"r{'_'.join(route_nums)}_{origin.id}_{destination.id}_{idx}",
                    route_id=path.route.id,
                    route_number=" → ".join(route_nums),
                    route_name=(
                        path.route.route_name
                        if len(route_nums) == 1
                        else f"Transfer Journey ({' → '.join(route_nums)})"
                    ),
                    direction=path.route.direction,
                    route_verification_status=path.route.verification_status,
                    origin_stop=origin_schema,
                    destination_stop=dest_schema,
                    ordered_stops=ordered_schemas,
                    intermediate_stops=intermediate_schemas,
                    stop_count=len(ordered_schemas),
                    transfers=path.transfers,
                    route_numbers_used=route_nums,
                    total_distance_km=dist.total_km,
                    distance_status=dist.distance_status,
                    total_duration_minutes=dur.total_minutes,
                    duration_source=dur.duration_source,
                    duration_status=dur.duration_status,
                    duration_display=dur.display_text,
                    walking_distance_meters=None,
                    walking_distance_status="UNAVAILABLE",
                    fare=fare_schema,
                    schedule=sched_schema,
                    accessibility=assessment,
                    recommendation=rec_score,
                )
            )

        journey_options.sort(key=lambda j: j.recommendation.total_score, reverse=True)

        return JourneySearchResponse(
            status="OK",
            message=f"Found {len(journey_options)} verified corridor journey option(s).",
            origin_stop=origin_schema,
            destination_stop=dest_schema,
            journeys=journey_options,
            data_warnings=warnings,
        )

    def compare_journeys(self, request: JourneyCompareRequest) -> JourneyCompareResponse:
        comparisons: List[JourneyCompareItemOut] = []
        origin_schema: Optional[StopOut] = None
        dest_schema: Optional[StopOut] = None

        for pref in request.profiles:
            res = self.search_journeys(
                JourneySearchRequest(
                    origin_stop_id=request.origin_stop_id,
                    destination_stop_id=request.destination_stop_id,
                    departure_time=request.departure_time,
                    preferences=pref,
                )
            )
            origin_schema = res.origin_stop
            dest_schema = res.destination_stop
            top = res.journeys[0] if res.journeys else None
            summary = (
                f"Score {top.recommendation.total_score}/100 ({top.accessibility.compatibility_status}). "
                + (" ".join(top.accessibility.warnings[:1]) or " ".join(top.recommendation.reasons[:2]))
                if top
                else res.message
            )
            comparisons.append(
                JourneyCompareItemOut(
                    commuter_profile=pref.commuter_profile.value,
                    preferences=pref,
                    top_journey=top,
                    journey_count=len(res.journeys),
                    summary_reason=summary,
                )
            )

        if origin_schema is None or dest_schema is None:
            raise RouteCalculationError("INVALID_STOPS", "Could not resolve stops.", 400)

        return JourneyCompareResponse(
            origin_stop=origin_schema,
            destination_stop=dest_schema,
            comparisons=comparisons,
        )

    def get_data_status(self) -> DataStatusOut:
        settings = get_settings()
        total_stops = self.db.query(Stop).count()
        verified_stops = (
            self.db.query(Stop)
            .filter(Stop.verification_status == VerificationStatus.VERIFIED.value)
            .count()
        )
        total_shelters = self.db.query(BusShelter).count()
        matched_shelters = self.db.query(ShelterStopMatch).count()
        stops_with_shelter = self.db.query(ShelterStopMatch.stop_id).distinct().count()

        routes = self.list_routes()
        pilot_corridors = self.list_pilot_corridors()
        sources = self.db.query(DataSource).order_by(DataSource.id.asc()).all()
        import_runs = (
            self.db.query(ImportRun).order_by(ImportRun.id.desc()).limit(10).all()
        )
        schedules_count = self.db.query(Schedule).count()

        verified_routes = sum(
            1 for r in routes if r.verification_status == VerificationStatus.VERIFIED.value
        )

        verified_dates = [
            d
            for d in ([src.verified_at for src in sources if src.verified_at] + [r.date_verified for r in routes if r.date_verified])
            if d
        ]
        last_verified = max(verified_dates) if verified_dates else None
        last_import_at = import_runs[0].ran_at if import_runs else None

        raw_dir = PROJECT_ROOT / "backend" / "data" / "raw"
        raw_files = {
            "bus_stops.geojson": (raw_dir / "bus_stops.geojson").exists(),
            "bus_shelters.geojson": (raw_dir / "bus_shelters.geojson").exists(),
        }

        operational_mode = (
            "VERIFIED_OPERATIONAL" if verified_routes > 0 else "GIS_PILOT_DEMONSTRATION"
        )

        warnings: List[str] = []
        missing: List[str] = []

        if not raw_files["bus_stops.geojson"]:
            missing.append("Raw GIS dataset: backend/data/raw/bus_stops.geojson")
        if not raw_files["bus_shelters.geojson"]:
            missing.append("Raw GIS dataset: backend/data/raw/bus_shelters.geojson")
        if total_stops == 0:
            warnings.append("No GIS bus stops have been imported into SQLite yet.")
            missing.append("Imported GIS bus stops (run scripts/import_gis_data.py)")
        if len(routes) == 0:
            warnings.append(
                "Operating in GIS Pilot Demonstration Mode: 993 GIS stops and 97 shelters are loaded, "
                "but 0 verified operational bus routes are confirmed yet."
            )
            missing.append(
                "Official stop-by-stop route membership confirmation (e.g. Mazi Smart Bus / ASCDCL Route 17 sequence)"
            )
        if schedules_count == 0:
            missing.append("Verified 2026 operating timetable / frequency and service days")

        missing.extend(
            [
                "Current verified 2026 fare rules (regular & student concession)",
                "Verified stop-to-stop travel durations",
                "Verified wheelchair, ramp, step-free, seating, and vehicle accessibility audits",
            ]
        )

        return DataStatusOut(
            city=settings.city_name,
            state=settings.state_name,
            database_initialized=True,
            operational_mode=operational_mode,
            verified_stops_count=verified_stops,
            total_stops_count=total_stops,
            total_shelters_count=total_shelters,
            matched_shelters_count=matched_shelters,
            stops_with_shelter_match_count=stops_with_shelter,
            verified_routes_count=verified_routes,
            total_routes_count=len(routes),
            pilot_corridors=pilot_corridors,
            corridors=routes,
            sources=[
                DataSourceOut(
                    id=src.id,
                    name=src.name,
                    source_type=src.source_type,
                    reference=src.reference,
                    collected_at=src.collected_at,
                    verified_at=src.verified_at,
                    verification_status=src.verification_status,
                    confidence=src.confidence,
                    notes=src.notes,
                )
                for src in sources
            ],
            import_runs=[
                ImportRunOut(
                    id=run.id,
                    dataset_name=run.dataset_name,
                    ran_at=run.ran_at,
                    total_features=run.total_features,
                    imported_count=run.imported_count,
                    updated_count=run.updated_count,
                    rejected_count=run.rejected_count,
                    matched_count=run.matched_count,
                    report_path=run.report_path,
                    status=run.status,
                    notes=run.notes,
                )
                for run in import_runs
            ],
            last_verified_date=last_verified,
            last_import_at=last_import_at,
            data_quality_warnings=warnings,
            missing_information=missing,
            raw_files_present=raw_files,
        )
