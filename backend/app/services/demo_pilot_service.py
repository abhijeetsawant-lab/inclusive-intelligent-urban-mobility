"""Configurable Multi-Route DEMO MODE — Simulated Transportation Network Service.

Architecture:
- Loads `backend/data/demo_network_config.json` idempotently into SQLite tables:
  `demo_pilot_services`, `demo_pilot_stops`, `demo_pilot_segments`, `demo_fare_slabs`.
- Uses ONLY real GIS bus-stop records (993 stops) & exact WGS84 coordinates (zero fake coordinates).
- Computes any-to-any journeys dynamically using multi-objective Dijkstra (direct, fastest,
  shortest-distance, lowest-fare, reverse direction, and transfer journeys).
- Computes dynamic Asia/Kolkata (IST) timetables (next bus, minutes until departure, following bus,
  before/during/after service, and operating-day rollover).
- Strictly labels every simulated output `DEMO_SIMULATED` and never claims real-world verification.
"""

from __future__ import annotations

import heapq
import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from sqlalchemy.orm import Session, joinedload

from app.core.config import PROJECT_ROOT
from app.core.constants import AccessibilityStatus, CommuterProfile
from app.models.transport import (
    DemoFareSlab,
    DemoPilotSegment,
    DemoPilotServiceRecord,
    DemoPilotStop,
    ShelterStopMatch,
    Stop,
)
from app.schemas.transport import (
    AccessibilityAssessmentOut,
    AccessibilityFeatureOut,
    AccessibilityPreferences,
    FareBreakdownItemOut,
    FareBreakdownOut,
    FareInfoOut,
    JourneyLegOut,
    JourneyOptionOut,
    ScheduleEstimateOut,
    StopTimelineItemOut,
    TimeBreakdownOut,
    TransferDetailOut,
)
from app.services.accessibility_service import (
    AccessibilityEngine,
    build_complete_stop_features,
)
from app.utils.stop_resolver import stop_to_schema


DEMO_NETWORK_CONFIG_PATH = PROJECT_ROOT / "backend" / "data" / "demo_network_config.json"
DEMO_CONFIG_PATH = DEMO_NETWORK_CONFIG_PATH  # backward-compatible alias

WEEKDAY_ABBR = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]

# Helpful multilingual aliases for all 25 connected demo network stops (factual names only)
NETWORK_STOP_ALIASES: Dict[str, str] = {
    "3624": "Mill Corner|मिल कॉर्नर",
    "3582": "Barapulla Gate|बारापुल्ला गेट",
    "3580": "Laxmi Colony|लक्ष्मी कॉलनी",
    "3617": "Milind College|मिलिंद कॉलेज",
    "3265": "Dr Ambedkar Law College|Dr. Ambedkar Law College|Law College|लॉ कॉलेज",
    "2991": "University Gate|University|BAMU|विद्यापीठ|विद्यापीठ गेट|यूनिवर्सिटी",
    "3293": "Railway Station|Station|रेल्वे स्टेशन|स्टेशन",
    "3506": "Ayodhya Nagari|अयोध्या नगरी",
    "2884": "Baba Petrol Pump|बाबा पेट्रोल पंप",
    "3426": "ST Divisional Office|एस.टी. विभाग कार्यालय",
    "2915": "Central Bus Stand|CBS|मध्यवर्ती बस स्थानक",
    "2985": "District Court|जिल्हा न्यायालय",
    "3513": "Kranti Chowk|क्रांती चौक",
    "3218": "Mondha Naka|मोंढा नाका",
    "2850": "Akashwani|आकाशवाणी",
    "3505": "Seven Hill|Seven Hills|सेव्हन हिल्स",
    "3068": "High Court|उच्च न्यायालय",
    "2939": "CIDCO Chowk|सिडको चौक",
    "2938": "CIDCO|CIDCO Bus Stand|सिडको|सिडको बस स्थानक",
    "2877": "Aurangpura|औरंगपुरा",
    "2873": "API Corner|एपीआय कॉर्नर",
    "3231": "Mukundwadi PVR|Mukundwadi|मुकुंदवाडी",
    "2983": "Dhoot Hospital|धूत हॉस्पिटल",
    "2844": "Airport|Airport Chikalthana|विमानतळ",
    "2929": "Chikalthana|चिकलठाणा",
}


def _get_ist_tz(tz_name: str = "Asia/Kolkata"):
    try:
        return ZoneInfo(tz_name)
    except ZoneInfoNotFoundError:
        return timezone(timedelta(hours=5, minutes=30), name="IST")


def _haversine_km(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlam / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _format_12h(hhmm: str) -> str:
    dt = datetime.strptime(hhmm, "%H:%M")
    return dt.strftime("%I:%M %p")


def _parse_operating_days(raw: str) -> List[int]:
    """Parse 'Mon,Tue,...' or 'Monday–Sunday' into weekday ints (0=Mon .. 6=Sun)."""
    s = (raw or "Mon,Tue,Wed,Thu,Fri,Sat,Sun").strip()
    if "monday–sunday" in s.lower() or "mon-sun" in s.lower():
        return [0, 1, 2, 3, 4, 5, 6]
    if "monday–saturday" in s.lower() or "mon-sat" in s.lower():
        return [0, 1, 2, 3, 4, 5]
    days: List[int] = []
    for idx, abbr in enumerate(WEEKDAY_ABBR):
        if abbr.lower() in s.lower():
            days.append(idx)
    return days or [0, 1, 2, 3, 4, 5, 6]


def sync_demo_pilot_from_config(
    db: Session, config_path: Path = DEMO_NETWORK_CONFIG_PATH
) -> Optional[DemoPilotServiceRecord]:
    """Idempotently seed all configured DEMO routes, stops, Haversine segments, and fare slabs."""
    summary = sync_demo_network_from_config(db, config_path)
    if not summary or summary.get("routes_synced", 0) == 0:
        return None
    return (
        db.query(DemoPilotServiceRecord).filter_by(route_code="DEMO-17").first()
        or db.query(DemoPilotServiceRecord).first()
    )


def sync_demo_network_from_config(
    db: Session, config_path: Path = DEMO_NETWORK_CONFIG_PATH
) -> Dict[str, Any]:
    """Idempotent seeder for the full multi-route simulated demo bus network."""
    if not config_path.exists():
        return {"routes_synced": 0, "stops_connected": 0, "fare_slabs_synced": 0}

    cfg = json.loads(config_path.read_text(encoding="utf-8"))
    source_label = cfg.get("source_label", "DEMO_SIMULATED")
    badge_text = cfg.get("badge_text", "DEMO MODE — SIMULATED BUS SCHEDULE")
    disclaimer = cfg.get(
        "network_disclaimer",
        "Simulated transportation network for MVP demonstration. Not an official operational bus network.",
    )
    tz_name = cfg.get("timezone", "Asia/Kolkata")

    # 1. Sync configurable fare slabs
    fare_policy = cfg.get("fare_policy", {})
    slabs_cfg = fare_policy.get("slabs", [])
    slab_count = 0
    for sl in slabs_cfg:
        min_km = float(sl["min_km"])
        max_km = float(sl["max_km"]) if sl.get("max_km") is not None else None
        existing_slab = (
            db.query(DemoFareSlab)
            .filter(DemoFareSlab.min_km == min_km, DemoFareSlab.max_km == max_km)
            .first()
        )
        if existing_slab:
            existing_slab.fare_inr = float(sl["fare_inr"])
            existing_slab.label = str(sl["label"])
            existing_slab.currency = fare_policy.get("currency", "INR")
            existing_slab.source_label = source_label
        else:
            db.add(
                DemoFareSlab(
                    min_km=min_km,
                    max_km=max_km,
                    fare_inr=float(sl["fare_inr"]),
                    label=str(sl["label"]),
                    currency=fare_policy.get("currency", "INR"),
                    source_label=source_label,
                )
            )
        slab_count += 1

    # 2. Sync routes, ordered stops, and GIS Haversine segments
    routes_cfg = cfg.get("routes", [])
    routes_synced = 0
    connected_stop_ids = set()

    for rcfg in routes_cfg:
        stop_ext_ids = [str(x) for x in rcfg.get("stop_external_ids", [])]
        matched_stops: List[Stop] = []
        for ext_id in stop_ext_ids:
            st = db.query(Stop).filter_by(external_stop_id=ext_id).first()
            if st:
                # Enrich factual multilingual aliases so EN/HI/MR queries resolve cleanly
                if ext_id in NETWORK_STOP_ALIASES and not st.alternate_names:
                    st.alternate_names = NETWORK_STOP_ALIASES[ext_id]
                matched_stops.append(st)

        if len(matched_stops) < 2:
            continue

        seg_durs = rcfg.get("segment_durations_minutes") or [4] * (len(matched_stops) - 1)
        if len(seg_durs) != len(matched_stops) - 1:
            seg_durs = [4] * (len(matched_stops) - 1)

        total_dur = int(sum(seg_durs))
        route_code = str(rcfg["route_id"])
        rec = db.query(DemoPilotServiceRecord).filter_by(route_code=route_code).first()
        if rec is None:
            rec = DemoPilotServiceRecord(
                route_code=route_code,
                route_name=rcfg["route_name"],
                direction=rcfg.get("direction", "FORWARD"),
                source_label=source_label,
                badge_text=badge_text,
                disclaimer=disclaimer,
                estimated_duration_minutes=total_dur,
                demonstration_fare_inr=float(fare_policy.get("minimum_fare_inr", 10)),
                currency=fare_policy.get("currency", "INR"),
                frequency_minutes=int(rcfg.get("frequency_minutes", 20)),
                first_departure=rcfg.get("first_departure", "07:00"),
                last_departure=rcfg.get("last_departure", "21:00"),
                operating_days=rcfg.get("operating_days", "Mon,Tue,Wed,Thu,Fri,Sat,Sun"),
                timezone_name=tz_name,
                config_path=str(config_path),
            )
            db.add(rec)
            db.flush()
        else:
            rec.route_name = rcfg["route_name"]
            rec.direction = rcfg.get("direction", "FORWARD")
            rec.source_label = source_label
            rec.badge_text = badge_text
            rec.disclaimer = disclaimer
            rec.estimated_duration_minutes = total_dur
            rec.frequency_minutes = int(rcfg.get("frequency_minutes", 20))
            rec.first_departure = rcfg.get("first_departure", "07:00")
            rec.last_departure = rcfg.get("last_departure", "21:00")
            rec.operating_days = rcfg.get("operating_days", "Mon,Tue,Wed,Thu,Fri,Sat,Sun")
            rec.timezone_name = tz_name
            rec.config_path = str(config_path)

        # Idempotent stops sync
        existing_stop_ids = [
            ds.stop_id for ds in sorted(rec.demo_stops, key=lambda x: x.sequence_number)
        ]
        desired_stop_ids = [s.id for s in matched_stops]
        if existing_stop_ids != desired_stop_ids:
            db.query(DemoPilotStop).filter_by(service_id=rec.id).delete()
            db.flush()
            for seq, st in enumerate(matched_stops, start=1):
                db.add(DemoPilotStop(service_id=rec.id, stop_id=st.id, sequence_number=seq))

        # Idempotent segment sync (exact GIS Haversine distances)
        db.query(DemoPilotSegment).filter_by(service_id=rec.id).delete()
        db.flush()
        for idx in range(len(matched_stops) - 1):
            u = matched_stops[idx]
            v = matched_stops[idx + 1]
            dist_km = round(_haversine_km(u.latitude, u.longitude, v.latitude, v.longitude), 3)
            db.add(
                DemoPilotSegment(
                    service_id=rec.id,
                    from_stop_id=u.id,
                    to_stop_id=v.id,
                    sequence_number=idx + 1,
                    distance_km=dist_km,
                    duration_minutes=float(seg_durs[idx]),
                    measurement_method="GIS_HAVERSINE_WGS84",
                )
            )

        for st in matched_stops:
            connected_stop_ids.add(st.id)
        routes_synced += 1

    db.commit()
    n_stops = len(connected_stop_ids)
    return {
        "routes_synced": routes_synced,
        "stops_connected": n_stops,
        "supported_od_pairs": n_stops * max(n_stops - 1, 0),
        "fare_slabs_synced": slab_count,
        "source_label": source_label,
        "network_disclaimer": disclaimer,
    }


class DemoPilotService:
    """Multi-route simulated transit network engine (Dijkstra + Fare Slabs + IST Timetables)."""

    TRANSFER_BUFFER_MINUTES = 2

    def __init__(self, db: Session):
        self.db = db
        self.accessibility_engine = AccessibilityEngine()

    def list_demo_services(self) -> List[DemoPilotServiceRecord]:
        return (
            self.db.query(DemoPilotServiceRecord)
            .options(
                joinedload(DemoPilotServiceRecord.demo_stops)
                .joinedload(DemoPilotStop.stop)
                .joinedload(Stop.source),
                joinedload(DemoPilotServiceRecord.demo_stops)
                .joinedload(DemoPilotStop.stop)
                .joinedload(Stop.accessibility_features),
                joinedload(DemoPilotServiceRecord.demo_stops)
                .joinedload(DemoPilotStop.stop)
                .joinedload(Stop.pilot_memberships),
                joinedload(DemoPilotServiceRecord.demo_stops)
                .joinedload(DemoPilotStop.stop)
                .joinedload(Stop.shelter_matches)
                .joinedload(ShelterStopMatch.shelter),
                joinedload(DemoPilotServiceRecord.demo_segments),
            )
            .order_by(DemoPilotServiceRecord.route_code.asc())
            .all()
        )

    def get_active_service(self, route_code: str = "DEMO-17") -> Optional[DemoPilotServiceRecord]:
        services = self.list_demo_services()
        for s in services:
            if s.route_code.upper() == route_code.upper():
                return s
        return services[0] if services else None

    def get_fare_slabs(self) -> List[DemoFareSlab]:
        return (
            self.db.query(DemoFareSlab)
            .order_by(DemoFareSlab.min_km.asc())
            .all()
        )

    def calculate_slab_fare(self, distance_km: float) -> Tuple[float, str]:
        """Price a single leg distance using configurable SQLite DemoFareSlab records."""
        slabs = self.get_fare_slabs()
        if not slabs:
            # Fallback if slabs table not seeded
            if distance_km <= 3.0:
                return 10.0, "Up to 3 km (Minimum fare)"
            if distance_km <= 5.0:
                return 15.0, "3–5 km"
            if distance_km <= 8.0:
                return 20.0, "5–8 km"
            if distance_km <= 12.0:
                return 25.0, "8–12 km"
            return 30.0, "Above 12 km"

        for sl in slabs:
            if sl.max_km is None:
                if distance_km >= sl.min_km:
                    return float(sl.fare_inr), sl.label
            else:
                if sl.min_km <= distance_km <= sl.max_km:
                    return float(sl.fare_inr), sl.label
        # Fallback to highest slab
        top = slabs[-1]
        return float(top.fare_inr), top.label

    @staticmethod
    def generate_departures(
        first_departure: str, last_departure: str, frequency_minutes: int
    ) -> List[str]:
        start_dt = datetime.strptime(first_departure, "%H:%M")
        end_dt = datetime.strptime(last_departure, "%H:%M")
        times: List[str] = []
        curr = start_dt
        while curr <= end_dt:
            times.append(curr.strftime("%H:%M"))
            curr += timedelta(minutes=frequency_minutes)
        return times

    def calculate_route_schedule_at(
        self,
        rec: DemoPilotServiceRecord,
        reference_dt: Optional[datetime] = None,
        reference_hhmm: Optional[str] = None,
        stop_offset_minutes: int = 0,
    ) -> Dict[str, Any]:
        """Dynamic Asia/Kolkata timetable calculation for any route & boarding stop offset."""
        tz = _get_ist_tz(rec.timezone_name)
        now_ist = reference_dt.astimezone(tz) if reference_dt else datetime.now(tz)
        if reference_hhmm:
            hh, mm = map(int, reference_hhmm.split(":"))
            now_ist = now_ist.replace(hour=hh, minute=mm, second=0, microsecond=0)

        operating_weekdays = _parse_operating_days(rec.operating_days)
        current_weekday = now_ist.weekday()
        operates_today = current_weekday in operating_weekdays

        # Base terminal departures shifted by boarding stop offset
        base_deps = self.generate_departures(
            rec.first_departure, rec.last_departure, rec.frequency_minutes
        )
        shifted_deps: List[Tuple[int, str]] = []
        for dep in base_deps:
            dh, dm = map(int, dep.split(":"))
            total_m = dh * 60 + dm + stop_offset_minutes
            hh_s = (total_m // 60) % 24
            mm_s = total_m % 60
            shifted_deps.append((total_m, f"{hh_s:02d}:{mm_s:02d}"))

        now_mins = now_ist.hour * 60 + now_ist.minute
        first_m, first_hhmm = shifted_deps[0]
        last_m, last_hhmm = shifted_deps[-1]

        next_hhmm: Optional[str] = None
        following_hhmm: Optional[str] = None
        minutes_remaining = 0
        service_status = "ACTIVE"
        is_tomorrow = False
        next_day_label = ""
        last_warning: Optional[str] = None

        if not operates_today:
            # Find next operating weekday
            days_ahead = 1
            while ((current_weekday + days_ahead) % 7) not in operating_weekdays and days_ahead <= 7:
                days_ahead += 1
            next_day_name = WEEKDAY_ABBR[(current_weekday + days_ahead) % 7]
            next_hhmm = first_hhmm
            following_hhmm = shifted_deps[1][1] if len(shifted_deps) > 1 else None
            minutes_remaining = (days_ahead * 24 * 60 - now_mins) + first_m
            service_status = "NON_OPERATING_DAY"
            is_tomorrow = True
            next_day_label = f" ({next_day_name})"
            last_warning = (
                f"Route {rec.route_code} operates {rec.operating_days} only (not operating on "
                f"{WEEKDAY_ABBR[current_weekday]}). Next demonstration bus: {_format_12h(first_hhmm)} on {next_day_name}."
            )
        else:
            for idx, (dm, hhmm) in enumerate(shifted_deps):
                if dm >= now_mins:
                    next_hhmm = hhmm
                    minutes_remaining = dm - now_mins
                    if idx + 1 < len(shifted_deps):
                        following_hhmm = shifted_deps[idx + 1][1]
                    break

            if next_hhmm is None:
                days_ahead = 1
                while ((current_weekday + days_ahead) % 7) not in operating_weekdays and days_ahead <= 7:
                    days_ahead += 1
                next_day_name = WEEKDAY_ABBR[(current_weekday + days_ahead) % 7]
                next_hhmm = first_hhmm
                following_hhmm = shifted_deps[1][1] if len(shifted_deps) > 1 else None
                minutes_remaining = (days_ahead * 24 * 60 - now_mins) + first_m
                service_status = "ENDED_FOR_TODAY"
                is_tomorrow = True
                next_day_label = " tomorrow" if days_ahead == 1 else f" ({next_day_name})"
                last_warning = (
                    f"Demo service ended for today (last bus at {_format_12h(last_hhmm)}). "
                    f"Next demonstration bus departs at {_format_12h(first_hhmm)}{next_day_label}."
                )
            elif now_mins < first_m:
                service_status = "BEFORE_FIRST_BUS"
                last_warning = (
                    f"Before first demonstration departure ({_format_12h(first_hhmm)})."
                )
            elif (last_m - (now_mins + minutes_remaining)) <= rec.frequency_minutes:
                last_warning = (
                    f"Last-service notice: final demonstration bus for {rec.route_code} departs at "
                    f"{_format_12h(last_hhmm)}."
                )

        next_12h = _format_12h(next_hhmm)
        following_12h = _format_12h(following_hhmm) if following_hhmm else None
        display_next = (
            f"{next_12h}{next_day_label}"
            if is_tomorrow
            else f"{next_12h} (in {minutes_remaining} min)"
        )

        # Compute full-corridor estimated arrival for single-route queries
        nh, nm = map(int, next_hhmm.split(":"))
        arr_dt = datetime(2026, 1, 1, nh, nm) + timedelta(minutes=rec.estimated_duration_minutes)

        return {
            "route_id": rec.route_code,
            "route_name": rec.route_name,
            "direction": rec.direction,
            "source_label": rec.source_label,
            "badge_text": rec.badge_text,
            "is_simulated": True,
            "is_live_tracking": False,
            "timezone": rec.timezone_name,
            "current_time_ist": now_ist.strftime("%H:%M"),
            "current_time_12h": now_ist.strftime("%I:%M %p IST"),
            "current_weekday": WEEKDAY_ABBR[current_weekday],
            "next_departure_24h": next_hhmm,
            "next_departure_12h": next_12h,
            "next_departure_display": display_next,
            "following_departure_24h": following_hhmm,
            "following_departure_12h": following_12h,
            "estimated_arrival_24h": arr_dt.strftime("%H:%M"),
            "estimated_arrival_12h": arr_dt.strftime("%I:%M %p"),
            "minutes_remaining": minutes_remaining,
            "service_status": service_status,
            "is_tomorrow": is_tomorrow,
            "frequency_minutes": rec.frequency_minutes,
            "first_departure": rec.first_departure,
            "first_departure_12h": _format_12h(rec.first_departure),
            "last_departure": rec.last_departure,
            "last_departure_12h": _format_12h(rec.last_departure),
            "operating_days": rec.operating_days,
            "total_daily_departures": len(base_deps),
            "last_service_warning": last_warning,
            "disclaimer": rec.disclaimer,
        }

    def calculate_next_bus(
        self,
        route_code: str = "DEMO-17",
        reference_time: Optional[datetime] = None,
        reference_hhmm: Optional[str] = None,
    ) -> Dict[str, Any]:
        rec = self.get_active_service(route_code=route_code)
        if not rec:
            return {"status": "UNAVAILABLE", "source_label": "DEMO_SIMULATED"}
        return self.calculate_route_schedule_at(
            rec, reference_dt=reference_time, reference_hhmm=reference_hhmm
        )

    # --- Multi-Option Dijkstra Graph Planner Over All Simulated Demo Routes ---

    def _run_dijkstra_mode(
        self,
        services: List[DemoPilotServiceRecord],
        origin_stop_id: int,
        destination_stop_id: int,
        mode: str,
        operating_weekday: int,
    ) -> Optional[List[Tuple[DemoPilotServiceRecord, List[Stop], List[DemoPilotSegment]]]]:
        """Run state-space Dijkstra over (stop_id, route_code) for mode in ('fastest','shortest','lowest_fare')."""
        service_by_code = {s.route_code: s for s in services}
        stop_by_id: Dict[int, Stop] = {}
        routes_at_stop: Dict[int, List[str]] = {}
        # adj[(stop_id, route_code)] = [((next_stop_id, next_route_code), weight, segment_or_none)]
        adj: Dict[Tuple[int, str], List[Tuple[Tuple[int, str], float, Optional[DemoPilotSegment]]]] = {}

        for svc in services:
            operates_today = operating_weekday in _parse_operating_days(svc.operating_days)
            day_penalty = 0.0 if operates_today else 120.0
            ordered_stops = [ds.stop for ds in sorted(svc.demo_stops, key=lambda x: x.sequence_number)]
            for st in ordered_stops:
                stop_by_id[st.id] = st
                routes_at_stop.setdefault(st.id, [])
                if svc.route_code not in routes_at_stop[st.id]:
                    routes_at_stop[st.id].append(svc.route_code)

            for seg in sorted(svc.demo_segments, key=lambda x: x.sequence_number):
                if mode == "shortest":
                    w = float(seg.distance_km) + (day_penalty * 0.01)
                elif mode == "lowest_fare":
                    w = float(seg.distance_km) * 1.0 + (day_penalty * 0.05)
                else:  # fastest
                    w = float(seg.duration_minutes) + (day_penalty * 0.1)
                adj.setdefault((seg.from_stop_id, svc.route_code), []).append(
                    ((seg.to_stop_id, svc.route_code), max(w, 0.01), seg)
                )

        if origin_stop_id not in routes_at_stop or destination_stop_id not in routes_at_stop:
            return None

        # Add transfer edges at every shared stop
        transfer_weight = {"fastest": 12.0, "shortest": 0.15, "lowest_fare": 15.0}[mode]
        for sid, rcodes in routes_at_stop.items():
            if len(rcodes) > 1:
                for r1 in rcodes:
                    for r2 in rcodes:
                        if r1 != r2:
                            adj.setdefault((sid, r1), []).append(((sid, r2), transfer_weight, None))

        pq: List[Tuple[float, Tuple[int, str]]] = []
        dist: Dict[Tuple[int, str], float] = {}
        prev: Dict[Tuple[int, str], Tuple[int, str]] = {}
        prev_seg: Dict[Tuple[int, str], Optional[DemoPilotSegment]] = {}

        for rcode in routes_at_stop[origin_stop_id]:
            svc = service_by_code[rcode]
            init_cost = (svc.frequency_minutes / 2.0) if mode == "fastest" else 0.0
            if operating_weekday not in _parse_operating_days(svc.operating_days):
                init_cost += 60.0
            state = (origin_stop_id, rcode)
            dist[state] = init_cost
            heapq.heappush(pq, (init_cost, state))

        goal_state: Optional[Tuple[int, str]] = None
        while pq:
            cost, st = heapq.heappop(pq)
            if st[0] == destination_stop_id:
                goal_state = st
                break
            if cost > dist.get(st, math.inf):
                continue
            for nxt, w, seg in adj.get(st, []):
                nc = cost + w
                if nc < dist.get(nxt, math.inf):
                    dist[nxt] = nc
                    prev[nxt] = st
                    prev_seg[nxt] = seg
                    heapq.heappush(pq, (nc, nxt))

        if goal_state is None:
            return None

        # Reconstruct legs
        states: List[Tuple[int, str]] = [goal_state]
        segs_used: List[Optional[DemoPilotSegment]] = []
        curr = goal_state
        while curr in prev:
            segs_used.append(prev_seg[curr])
            curr = prev[curr]
            states.append(curr)
        states.reverse()
        segs_used.reverse()

        legs_raw: List[Tuple[DemoPilotServiceRecord, List[Stop], List[DemoPilotSegment]]] = []
        curr_rcode = states[0][1]
        curr_stops = [stop_by_id[states[0][0]]]
        curr_segs: List[DemoPilotSegment] = []

        for idx, seg in enumerate(segs_used):
            nxt_sid, nxt_rcode = states[idx + 1]
            if seg is None:
                # Transfer occurred
                if curr_segs:
                    legs_raw.append((service_by_code[curr_rcode], curr_stops, curr_segs))
                curr_rcode = nxt_rcode
                curr_stops = [stop_by_id[nxt_sid]]
                curr_segs = []
            else:
                curr_segs.append(seg)
                curr_stops.append(stop_by_id[nxt_sid])

        if curr_segs:
            legs_raw.append((service_by_code[curr_rcode], curr_stops, curr_segs))

        return legs_raw if legs_raw else None

    def _find_direct_legs(
        self,
        services: List[DemoPilotServiceRecord],
        origin_stop_id: int,
        destination_stop_id: int,
    ) -> List[List[Tuple[DemoPilotServiceRecord, List[Stop], List[DemoPilotSegment]]]]:
        out = []
        for svc in services:
            ordered_stops = [ds.stop for ds in sorted(svc.demo_stops, key=lambda x: x.sequence_number)]
            ids = [s.id for s in ordered_stops]
            if origin_stop_id in ids and destination_stop_id in ids:
                i = ids.index(origin_stop_id)
                j = ids.index(destination_stop_id)
                if i < j:
                    ordered_segs = sorted(svc.demo_segments, key=lambda x: x.sequence_number)
                    out.append([(svc, ordered_stops[i : j + 1], ordered_segs[i:j])])
        return out

    def _materialize_option(
        self,
        legs_raw: List[Tuple[DemoPilotServiceRecord, List[Stop], List[DemoPilotSegment]]],
        preferences: AccessibilityPreferences,
        reference_dt: Optional[datetime],
        reference_hhmm: Optional[str],
        option_index: int,
        tags: List[str],
    ) -> JourneyOptionOut:
        """Convert raw Dijkstra legs into a complete JourneyOptionOut with stop-by-stop clock times & breakdowns."""
        tz = _get_ist_tz("Asia/Kolkata")
        now_ist = reference_dt.astimezone(tz) if reference_dt else datetime.now(tz)
        if reference_hhmm:
            hh, mm = map(int, reference_hhmm.split(":"))
            now_ist = now_ist.replace(hour=hh, minute=mm, second=0, microsecond=0)

        legs_out: List[JourneyLegOut] = []
        transfers_out: List[TransferDetailOut] = []
        fare_items: List[FareBreakdownItemOut] = []
        all_ordered_stops: List[Stop] = []

        cursor_dt = now_ist
        initial_wait = 0
        total_in_vehicle = 0.0
        total_transfer_wait = 0
        total_dist_km = 0.0
        total_fare_inr = 0.0

        first_sched_info: Optional[Dict[str, Any]] = None

        for leg_idx, (svc, stops, segs) in enumerate(legs_raw, start=1):
            # Offset of boarding stop from route terminal
            full_stops = [ds.stop.id for ds in sorted(svc.demo_stops, key=lambda x: x.sequence_number)]
            full_segs = sorted(svc.demo_segments, key=lambda x: x.sequence_number)
            board_pos = full_stops.index(stops[0].id) if stops[0].id in full_stops else 0
            offset_mins = int(round(sum(s.duration_minutes for s in full_segs[:board_pos])))

            sched = self.calculate_route_schedule_at(
                svc, reference_dt=cursor_dt, stop_offset_minutes=offset_mins
            )
            if leg_idx == 1:
                first_sched_info = sched
                initial_wait = int(sched["minutes_remaining"])
            else:
                wait_m = int(sched["minutes_remaining"])
                total_transfer_wait += wait_m
                transfers_out.append(
                    TransferDetailOut(
                        transfer_stop=stop_to_schema(stops[0]),
                        from_route=legs_raw[leg_idx - 2][0].route_code,
                        to_route=svc.route_code,
                        arrival_time_12h=cursor_dt.strftime("%I:%M %p"),
                        next_departure_12h=sched["next_departure_12h"],
                        transfer_wait_minutes=wait_m,
                    )
                )

            # Build stop-by-stop clock timeline for this leg
            dep_hh, dep_mm = map(int, sched["next_departure_24h"].split(":"))
            leg_clock = cursor_dt.replace(hour=dep_hh, minute=dep_mm, second=0, microsecond=0)
            if sched["is_tomorrow"]:
                leg_clock = leg_clock + timedelta(days=1)

            timeline: List[StopTimelineItemOut] = []
            cum_d = 0.0
            cum_t = 0.0
            for s_idx, st in enumerate(stops):
                if not all_ordered_stops or all_ordered_stops[-1].id != st.id:
                    all_ordered_stops.append(st)
                seg_d = round(float(segs[s_idx - 1].distance_km), 2) if s_idx > 0 else 0.0
                seg_t = float(segs[s_idx - 1].duration_minutes) if s_idx > 0 else 0.0
                cum_d = round(cum_d + seg_d, 2)
                cum_t = round(cum_t + seg_t, 1)
                st_clock = leg_clock + timedelta(minutes=cum_t)
                is_xfer = (leg_idx > 1 and s_idx == 0) or (
                    leg_idx < len(legs_raw) and s_idx == len(stops) - 1
                )
                timeline.append(
                    StopTimelineItemOut(
                        sequence=s_idx + 1,
                        stop=stop_to_schema(st),
                        estimated_time_24h=st_clock.strftime("%H:%M"),
                        estimated_time_12h=st_clock.strftime("%I:%M %p"),
                        distance_from_prev_km=seg_d,
                        duration_from_prev_minutes=seg_t,
                        cumulative_distance_km=cum_d,
                        cumulative_duration_minutes=cum_t,
                        is_transfer_point=is_xfer,
                        route_code=svc.route_code,
                    )
                )

            leg_dist = round(sum(float(s.distance_km) for s in segs), 2)
            leg_dur = round(sum(float(s.duration_minutes) for s in segs), 1)
            leg_fare, slab_label = self.calculate_slab_fare(leg_dist)

            total_dist_km = round(total_dist_km + leg_dist, 2)
            total_in_vehicle = round(total_in_vehicle + leg_dur, 1)
            total_fare_inr = round(total_fare_inr + leg_fare, 2)

            arr_clock = leg_clock + timedelta(minutes=leg_dur)
            # Advance cursor for next leg transfer (+2 min platform buffer)
            cursor_dt = arr_clock + timedelta(minutes=self.TRANSFER_BUFFER_MINUTES)

            fare_items.append(
                FareBreakdownItemOut(
                    leg_number=leg_idx,
                    route_code=svc.route_code,
                    distance_km=leg_dist,
                    slab_label=slab_label,
                    fare_inr=leg_fare,
                )
            )
            legs_out.append(
                JourneyLegOut(
                    leg_number=leg_idx,
                    route_code=svc.route_code,
                    route_name=svc.route_name,
                    direction=svc.direction,
                    boarding_stop=stop_to_schema(stops[0]),
                    alighting_stop=stop_to_schema(stops[-1]),
                    stops_timeline=timeline,
                    leg_distance_km=leg_dist,
                    leg_duration_minutes=leg_dur,
                    leg_fare_inr=leg_fare,
                    fare_slab_label=slab_label,
                    next_departure_12h=sched["next_departure_12h"],
                    following_departure_12h=sched["following_departure_12h"],
                    arrival_time_12h=arr_clock.strftime("%I:%M %p"),
                    waiting_minutes=int(sched["minutes_remaining"]),
                    frequency_minutes=svc.frequency_minutes,
                    first_bus_12h=sched["first_departure_12h"],
                    last_bus_12h=sched["last_departure_12h"],
                    operating_days=svc.operating_days,
                    service_status=sched["service_status"],
                )
            )

        primary_svc = legs_raw[0][0]
        route_codes = [leg.route_code for leg in legs_out]
        transfers = max(len(legs_out) - 1, 0)
        total_journey_min = round(initial_wait + total_in_vehicle + total_transfer_wait, 1)

        origin = all_ordered_stops[0]
        destination = all_ordered_stops[-1]
        origin_feats = build_complete_stop_features(origin)
        dest_feats = build_complete_stop_features(destination)
        vehicle_feats = [
            AccessibilityFeatureOut(
                feature_name=fname,
                feature_status=AccessibilityStatus.UNKNOWN.value,
                verification_source=None,
                notes="Vehicle accessibility is NOT verified in DEMO MODE (UNKNOWN).",
            )
            for fname in [
                "wheelchair_ramp",
                "low_floor_entry",
                "priority_seating",
                "audio_announcements",
                "visual_display",
            ]
        ]

        warnings: List[str] = []
        notes: List[str] = [
            "Simulated transportation network for MVP demonstration. Not an official operational bus network.",
            "Stop-to-stop distances calculated via Haversine formula from verified GIS coordinates (WGS84 / EPSG:4326).",
        ]
        profile = preferences.commuter_profile
        need_wc = preferences.require_wheelchair_access or profile == CommuterProfile.WHEELCHAIR
        need_sf = preferences.require_step_free or need_wc or profile == CommuterProfile.ELDERLY

        compat = "VERIFIED_COMPATIBLE"
        if need_wc:
            compat = "UNCONFIRMED"
            warnings.append(
                "Wheelchair accessibility information has not been verified for stops or simulated demo vehicles (UNKNOWN)."
            )
        elif need_sf:
            compat = "UNCONFIRMED"
            warnings.append(
                "Step-free stop boarding and low-floor vehicle access have not been verified (UNKNOWN)."
            )

        if origin.shelter_matches:
            sh = origin.shelter_matches[0]
            notes.append(
                f"Boarding stop '{origin.name}' has a matched GIS physical shelter ('{sh.shelter.name}', {sh.distance_meters} m)."
            )
        elif preferences.prefer_sheltered_boarding or profile == CommuterProfile.ELDERLY:
            warnings.append(
                f"Shelter availability at boarding stop '{origin.name}' is UNKNOWN (no GIS shelter within 100 m)."
            )

        assessment = AccessibilityAssessmentOut(
            commuter_profile=profile.value,
            compatibility_status=compat,  # type: ignore[arg-type]
            wheelchair_confirmed=False,
            step_free_confirmed=False,
            origin_stop_features=origin_feats,
            destination_stop_features=dest_feats,
            vehicle_features=vehicle_feats,
            warnings=warnings,
            notes=notes,
        )

        fare_int = int(total_fare_inr) if total_fare_inr == int(total_fare_inr) else total_fare_inr
        fare_breakdown = FareBreakdownOut(
            currency="INR",
            transfer_policy="PER_LEG_SUM",
            policy_description=(
                "Each bus leg is priced using configurable distance fare slabs (₹10 min up to 3 km; "
                "3–5 km ₹15; 5–8 km ₹20; 8–12 km ₹25; >12 km ₹30). Transfer fare is the sum of legs."
            ),
            legs=fare_items,
            total_fare_inr=total_fare_inr,
            source_label="DEMO_SIMULATED",
        )
        fare_schema = FareInfoOut(
            verified=False,
            amount=total_fare_inr,
            currency="INR",
            fare_type="DEMO_DISTANCE_SLAB",
            applicability="DEMO_ALL",
            display_text=f"Demonstration fare: ₹{fare_int}",
            source_name="DEMO_SIMULATED",
            notes=fare_breakdown.policy_description,
        )

        first_sched = first_sched_info or self.calculate_route_schedule_at(primary_svc, reference_dt=now_ist)
        final_arr_24h = legs_out[-1].stops_timeline[-1].estimated_time_24h
        sched_schema = ScheduleEstimateOut(
            schedule_available=True,
            is_live_tracking=False,
            estimation_basis="DEMO_SIMULATED_FREQUENCY",
            requested_departure=first_sched["current_time_ist"],
            estimated_next_departure=first_sched["next_departure_24h"],
            estimated_arrival=final_arr_24h,
            estimated_wait_minutes=initial_wait,
            first_departure=primary_svc.first_departure,
            last_departure=primary_svc.last_departure,
            frequency_minutes=primary_svc.frequency_minutes,
            service_days=primary_svc.operating_days,
            last_service_warning=first_sched["last_service_warning"],
            disclaimer=(
                f"DEMO MODE — SIMULATED BUS SCHEDULE: Next bus {first_sched['next_departure_display']}"
                + (
                    f" • Following bus: {first_sched['following_departure_12h']}"
                    if first_sched.get("following_departure_12h")
                    else ""
                )
                + f" • Every {primary_svc.frequency_minutes} min ({first_sched['first_departure_12h']}–{first_sched['last_departure_12h']}). "
                "Not live GPS tracking or verified official timetable."
            ),
        )

        rec_score = self.accessibility_engine.score_journey(
            preferences=preferences,
            duration_minutes=total_in_vehicle,
            transfers=transfers,
            walking_distance_meters=None,
            fare=fare_schema,
            schedule=sched_schema,
            assessment=assessment,
        )
        rec_score.reasons.insert(
            0,
            f"Simulated {'direct' if transfers == 0 else f'{transfers}-transfer'} route ({' → '.join(route_codes)}): "
            f"{total_dist_km} km, {int(round(total_in_vehicle))} min ride, ₹{fare_int} demo fare.",
        )

        ordered_schemas = [stop_to_schema(s) for s in all_ordered_stops]
        return JourneyOptionOut(
            journey_id=f"demo_{'_'.join(route_codes)}_{origin.id}_{destination.id}_{option_index}",
            route_id=primary_svc.id,
            route_number=" → ".join(route_codes),
            route_name=(
                primary_svc.route_name
                if transfers == 0
                else f"{' → '.join(route_codes)} ({origin.name} → {destination.name})"
            ),
            direction=primary_svc.direction if transfers == 0 else "MULTI_LEG",
            route_verification_status="DEMO_SIMULATED",
            is_demo_simulated=True,
            demo_badge="DEMO MODE — SIMULATED BUS SCHEDULE",
            next_demo_bus_display=first_sched["next_departure_display"],
            following_demo_bus_display=first_sched.get("following_departure_12h"),
            optimization_tags=tags,
            availability_status=(
                "AVAILABLE"
                if all(leg.service_status == "ACTIVE" for leg in legs_out)
                else legs_out[0].service_status
            ),
            origin_stop=ordered_schemas[0],
            destination_stop=ordered_schemas[-1],
            ordered_stops=ordered_schemas,
            intermediate_stops=ordered_schemas[1:-1],
            stop_count=len(ordered_schemas),
            transfers=transfers,
            route_numbers_used=route_codes,
            legs=legs_out,
            transfer_details=transfers_out,
            time_breakdown=TimeBreakdownOut(
                initial_wait_minutes=initial_wait,
                in_vehicle_minutes=total_in_vehicle,
                transfer_wait_minutes=total_transfer_wait,
                total_journey_minutes=total_journey_min,
            ),
            fare_breakdown=fare_breakdown,
            total_distance_km=total_dist_km,
            distance_status="GIS_HAVERSINE_CALCULATED",
            total_duration_minutes=total_in_vehicle,
            duration_source="DEMO_SIMULATED",
            duration_status="DEMO_SIMULATED",
            duration_display=f"Estimated demo journey duration: {int(round(total_in_vehicle))} minutes",
            walking_distance_meters=None,
            walking_distance_status="UNAVAILABLE",
            fare=fare_schema,
            schedule=sched_schema,
            accessibility=assessment,
            recommendation=rec_score,
            geometry_note=(
                "DEMO MODE — Schematic stop-to-stop connection across verified GIS stop coordinates "
                "(Simulated transportation network for MVP demonstration; not official road geometry)."
            ),
        )

    def find_demo_journeys(
        self,
        origin_stop_id: int,
        destination_stop_id: int,
        departure_time: Optional[str] = None,
        preferences: Optional[AccessibilityPreferences] = None,
        reference_dt: Optional[datetime] = None,
    ) -> List[JourneyOptionOut]:
        """Dynamically find all relevant distinct journey options (direct, fastest, shortest, lowest-fare)."""
        services = self.list_demo_services()
        if not services:
            return []

        prefs = preferences or AccessibilityPreferences()
        tz = _get_ist_tz("Asia/Kolkata")
        now_ist = reference_dt.astimezone(tz) if reference_dt else datetime.now(tz)
        weekday = now_ist.weekday()

        candidates: Dict[Tuple[Tuple[str, ...], Tuple[int, ...]], Tuple[List[Any], List[str]]] = {}

        def _sig(legs_raw):
            rc = tuple(svc.route_code for svc, _st, _sg in legs_raw)
            st_ids = tuple(s.id for _svc, sts, _sg in legs_raw for s in sts)
            return (rc, st_ids)

        def _register(legs_raw, tag: str):
            if not legs_raw:
                return
            key = _sig(legs_raw)
            if key not in candidates:
                candidates[key] = (legs_raw, [tag])
            elif tag not in candidates[key][1]:
                candidates[key][1].append(tag)

        # 1. All direct routes
        for direct_legs in self._find_direct_legs(services, origin_stop_id, destination_stop_id):
            _register(direct_legs, "Direct")

        # 2. Multi-objective Dijkstra
        _register(
            self._run_dijkstra_mode(services, origin_stop_id, destination_stop_id, "fastest", weekday),
            "Fastest",
        )
        _register(
            self._run_dijkstra_mode(services, origin_stop_id, destination_stop_id, "shortest", weekday),
            "Shortest Distance",
        )
        _register(
            self._run_dijkstra_mode(services, origin_stop_id, destination_stop_id, "lowest_fare", weekday),
            "Lowest Fare",
        )

        # 3. Also compute a daily-operating alternative (excluding Mon-Sat only routes) if a direct route is Mon-Sat only
        daily_services = [s for s in services if len(_parse_operating_days(s.operating_days)) == 7]
        if len(daily_services) < len(services):
            alt_daily = self._run_dijkstra_mode(
                daily_services, origin_stop_id, destination_stop_id, "fastest", weekday
            )
            _register(alt_daily, "Daily Service (Mon–Sun)")

        options: List[JourneyOptionOut] = []
        for idx, (legs_raw, tags) in enumerate(candidates.values(), start=1):
            opt = self._materialize_option(
                legs_raw=legs_raw,
                preferences=prefs,
                reference_dt=reference_dt,
                reference_hhmm=departure_time,
                option_index=idx,
                tags=tags,
            )
            options.append(opt)

        # Compute global best tags accurately across actual materialized options
        if options:
            min_fare = min(o.fare.amount or 9999 for o in options)
            min_dist = min(o.total_distance_km or 9999 for o in options)
            min_time = min(
                (o.time_breakdown.total_journey_minutes if o.time_breakdown else (o.total_duration_minutes or 9999))
                for o in options
            )
            for o in options:
                if o.transfers == 0 and "Direct" not in o.optimization_tags:
                    o.optimization_tags.insert(0, "Direct")
                if (o.fare.amount or 9999) == min_fare and "Lowest Fare" not in o.optimization_tags:
                    o.optimization_tags.append("Lowest Fare")
                if (o.total_distance_km or 9999) == min_dist and "Shortest Distance" not in o.optimization_tags:
                    o.optimization_tags.append("Shortest Distance")
                t_val = (
                    o.time_breakdown.total_journey_minutes
                    if o.time_breakdown
                    else (o.total_duration_minutes or 9999)
                )
                if t_val == min_time and "Fastest" not in o.optimization_tags:
                    o.optimization_tags.append("Fastest")

        # Sort by recommendation score descending (preferring direct / active options cleanly)
        options.sort(
            key=lambda o: (
                0 if o.availability_status == "AVAILABLE" else 1,
                o.transfers if prefs.avoid_transfers else 0,
                -o.recommendation.total_score,
            )
        )
        return options[:4]

    def build_demo_journey_option(
        self,
        origin_stop_id: Optional[int] = None,
        destination_stop_id: Optional[int] = None,
        departure_time: Optional[str] = None,
        preferences: Optional[AccessibilityPreferences] = None,
    ) -> Optional[JourneyOptionOut]:
        """Backward-compatible helper returning the top demo journey option."""
        if origin_stop_id is None or destination_stop_id is None:
            rec = self.get_active_service("DEMO-17")
            if not rec:
                return None
            ordered = [ds.stop for ds in sorted(rec.demo_stops, key=lambda x: x.sequence_number)]
            origin_stop_id = origin_stop_id or ordered[0].id
            destination_stop_id = destination_stop_id or ordered[-1].id
        opts = self.find_demo_journeys(
            origin_stop_id=origin_stop_id,
            destination_stop_id=destination_stop_id,
            departure_time=departure_time,
            preferences=preferences,
        )
        return opts[0] if opts else None

    # --- Network Summary & Structured Tool Methods for Gemini & REST APIs ---

    def get_network_summary(self) -> Dict[str, Any]:
        services = self.list_demo_services()
        slabs = self.get_fare_slabs()
        stop_map: Dict[int, Stop] = {}
        routes_out = []
        for s in services:
            ordered = [ds.stop for ds in sorted(s.demo_stops, key=lambda x: x.sequence_number)]
            for st in ordered:
                stop_map[st.id] = st
            dist_km = round(sum(seg.distance_km for seg in s.demo_segments), 2)
            sched = self.calculate_route_schedule_at(s)
            routes_out.append(
                {
                    "route_id": s.route_code,
                    "route_name": s.route_name,
                    "direction": s.direction,
                    "stop_count": len(ordered),
                    "total_distance_km": dist_km,
                    "estimated_duration_minutes": s.estimated_duration_minutes,
                    "frequency_minutes": s.frequency_minutes,
                    "first_departure": s.first_departure,
                    "first_departure_12h": _format_12h(s.first_departure),
                    "last_departure": s.last_departure,
                    "last_departure_12h": _format_12h(s.last_departure),
                    "operating_days": s.operating_days,
                    "next_bus_display": sched["next_departure_display"],
                    "following_bus_12h": sched["following_departure_12h"],
                    "service_status": sched["service_status"],
                    "stops": [stop_to_schema(st).model_dump() for st in ordered],
                    "source_label": s.source_label,
                }
            )
        n = len(stop_map)
        return {
            "network_name": "Chhatrapati Sambhajinagar Simulated Multi-Route Bus Network (MVP Demo)",
            "source_label": "DEMO_SIMULATED",
            "badge_text": "DEMO MODE — SIMULATED BUS SCHEDULE",
            "disclaimer": "Simulated transportation network for MVP demonstration. Not an official operational bus network.",
            "route_count": len(services),
            "connected_stops_count": n,
            "supported_od_combinations": n * max(n - 1, 0),
            "fare_slabs": [
                {
                    "min_km": sl.min_km,
                    "max_km": sl.max_km,
                    "fare_inr": sl.fare_inr,
                    "label": sl.label,
                }
                for sl in slabs
            ],
            "routes": routes_out,
        }

    def get_route_details_data(self, route_code: Optional[str] = None) -> Dict[str, Any]:
        if route_code:
            svc = self.get_active_service(route_code)
            if not svc:
                return {"status": "NOT_FOUND", "source_label": "DEMO_SIMULATED"}
            ordered = [ds.stop for ds in sorted(svc.demo_stops, key=lambda x: x.sequence_number)]
            segs = sorted(svc.demo_segments, key=lambda x: x.sequence_number)
            sched = self.calculate_route_schedule_at(svc)
            return {
                "status": "OK",
                "source_label": "DEMO_SIMULATED",
                "badge_text": svc.badge_text,
                "route_id": svc.route_code,
                "route_name": svc.route_name,
                "direction": svc.direction,
                "total_distance_km": round(sum(s.distance_km for s in segs), 2),
                "estimated_duration_minutes": svc.estimated_duration_minutes,
                "frequency_minutes": svc.frequency_minutes,
                "first_departure_12h": sched["first_departure_12h"],
                "last_departure_12h": sched["last_departure_12h"],
                "operating_days": svc.operating_days,
                "next_bus": sched["next_departure_display"],
                "following_bus": sched["following_departure_12h"],
                "stops": [
                    {
                        "sequence": i + 1,
                        "name": st.name,
                        "bus_stop_id": st.external_stop_id,
                        "distance_from_prev_km": round(segs[i - 1].distance_km, 2) if i > 0 else 0.0,
                        "duration_from_prev_min": segs[i - 1].duration_minutes if i > 0 else 0.0,
                    }
                    for i, st in enumerate(ordered)
                ],
                "disclaimer": svc.disclaimer,
            }
        return self.get_network_summary()

    def get_pilot_journey_data(
        self,
        origin_stop_id: Optional[int] = None,
        destination_stop_id: Optional[int] = None,
        commuter_profile: str = "regular",
        departure_time: Optional[str] = None,
    ) -> Dict[str, Any]:
        try:
            prof = CommuterProfile(commuter_profile.lower())
        except ValueError:
            prof = CommuterProfile.REGULAR

        if origin_stop_id is None or destination_stop_id is None:
            rec = self.get_active_service("DEMO-17")
            if not rec:
                return {"status": "UNAVAILABLE", "source_label": "DEMO_SIMULATED"}
            ordered = [ds.stop for ds in sorted(rec.demo_stops, key=lambda x: x.sequence_number)]
            origin_stop_id = origin_stop_id or ordered[0].id
            destination_stop_id = destination_stop_id or ordered[-1].id

        options = self.find_demo_journeys(
            origin_stop_id=origin_stop_id,
            destination_stop_id=destination_stop_id,
            departure_time=departure_time,
            preferences=AccessibilityPreferences(commuter_profile=prof),
        )
        if not options:
            return {
                "status": "NO_ROUTE_FOUND",
                "source_label": "DEMO_SIMULATED",
                "message": "No simulated bus connection exists between those two stops in the 10-route demo network.",
            }
        top = options[0]
        return {
            "status": "OK",
            "source_label": "DEMO_SIMULATED",
            "badge_text": top.demo_badge,
            "is_simulated": True,
            "options_count": len(options),
            "route_id": top.route_number,
            "route_name": top.route_name,
            "transfers": top.transfers,
            "optimization_tags": top.optimization_tags,
            "origin": top.origin_stop.name,
            "destination": top.destination_stop.name,
            "intermediate_stops": [s.name for s in top.intermediate_stops],
            "distance_km": top.total_distance_km,
            "distance_measurement_method": "Consecutive stop-to-stop Haversine distance from verified GIS coordinates (WGS84 / EPSG:4326)",
            "estimated_duration_minutes": top.total_duration_minutes,
            "time_breakdown": top.time_breakdown.model_dump() if top.time_breakdown else None,
            "demonstration_fare_inr": top.fare.amount,
            "fare_breakdown": top.fare_breakdown.model_dump() if top.fare_breakdown else None,
            "next_scheduled_demo_bus": top.next_demo_bus_display,
            "following_demo_bus": top.following_demo_bus_display,
            "frequency_minutes": top.schedule.frequency_minutes,
            "first_departure": top.schedule.first_departure,
            "last_departure": top.schedule.last_departure,
            "operating_days": top.schedule.service_days,
            "transfer_details": [t.model_dump() for t in top.transfer_details],
            "all_options_summary": [
                {
                    "route": o.route_number,
                    "transfers": o.transfers,
                    "tags": o.optimization_tags,
                    "distance_km": o.total_distance_km,
                    "in_vehicle_minutes": o.total_duration_minutes,
                    "total_minutes_with_wait": o.time_breakdown.total_journey_minutes if o.time_breakdown else o.total_duration_minutes,
                    "fare_inr": o.fare.amount,
                    "next_bus": o.next_demo_bus_display,
                    "operating_days": o.schedule.service_days,
                }
                for o in options
            ],
            "accessibility_warnings": top.accessibility.warnings,
            "disclaimer": "Simulated transportation network for MVP demonstration. Not an official operational bus network.",
            "_journey_options": options,
        }

    def get_journey_distance_data(
        self, origin_stop_id: Optional[int] = None, destination_stop_id: Optional[int] = None
    ) -> Dict[str, Any]:
        opt = self.build_demo_journey_option(origin_stop_id, destination_stop_id)
        if not opt:
            return {"status": "NO_ROUTE_FOUND", "source_label": "DEMO_SIMULATED"}
        segments = []
        for leg in opt.legs:
            for i in range(1, len(leg.stops_timeline)):
                prev_st = leg.stops_timeline[i - 1].stop.name
                curr_item = leg.stops_timeline[i]
                segments.append(
                    {
                        "route": leg.route_code,
                        "from": prev_st,
                        "to": curr_item.stop.name,
                        "distance_km": curr_item.distance_from_prev_km,
                        "duration_minutes": curr_item.duration_from_prev_minutes,
                    }
                )
        return {
            "status": "OK",
            "source_label": "DEMO_SIMULATED",
            "route_id": opt.route_number,
            "origin": opt.origin_stop.name,
            "destination": opt.destination_stop.name,
            "total_distance_km": opt.total_distance_km,
            "estimated_duration_minutes": opt.total_duration_minutes,
            "measurement_method": "Consecutive stop-to-stop Haversine distance calculated from verified GIS coordinates (WGS84 / EPSG:4326)",
            "segments": segments,
        }

    def get_demo_fare_data(
        self, origin_stop_id: Optional[int] = None, destination_stop_id: Optional[int] = None
    ) -> Dict[str, Any]:
        opt = self.build_demo_journey_option(origin_stop_id, destination_stop_id)
        if not opt:
            return {
                "status": "OK",
                "source_label": "DEMO_SIMULATED",
                "fare_slabs": [
                    {"min_km": sl.min_km, "max_km": sl.max_km, "fare_inr": sl.fare_inr, "label": sl.label}
                    for sl in self.get_fare_slabs()
                ],
                "disclaimer": "Simulated demonstration fare slabs only.",
            }
        return {
            "status": "OK",
            "source_label": "DEMO_SIMULATED",
            "badge_text": opt.demo_badge,
            "route_id": opt.route_number,
            "origin": opt.origin_stop.name,
            "destination": opt.destination_stop.name,
            "distance_km": opt.total_distance_km,
            "transfers": opt.transfers,
            "demonstration_fare_inr": opt.fare.amount,
            "display_text": opt.fare.display_text,
            "fare_breakdown": opt.fare_breakdown.model_dump() if opt.fare_breakdown else None,
            "is_verified_official_fare": False,
            "disclaimer": "Simulated demonstration fare only — NOT an official verified public transport tariff.",
        }

    def get_bus_frequency_data(self, route_code: str = "DEMO-17") -> Dict[str, Any]:
        rec = self.get_active_service(route_code)
        if not rec:
            return {"status": "UNAVAILABLE", "source_label": "DEMO_SIMULATED"}
        return {
            "status": "OK",
            "source_label": rec.source_label,
            "badge_text": rec.badge_text,
            "route_id": rec.route_code,
            "route_name": rec.route_name,
            "frequency_minutes": rec.frequency_minutes,
            "display_text": f"Demonstration frequency: Every {rec.frequency_minutes} minutes",
            "operating_days": rec.operating_days,
            "disclaimer": rec.disclaimer,
        }

    def get_first_last_bus_data(self, route_code: str = "DEMO-17") -> Dict[str, Any]:
        rec = self.get_active_service(route_code)
        if not rec:
            return {"status": "UNAVAILABLE", "source_label": "DEMO_SIMULATED"}
        return {
            "status": "OK",
            "source_label": rec.source_label,
            "badge_text": rec.badge_text,
            "route_id": rec.route_code,
            "route_name": rec.route_name,
            "first_departure_24h": rec.first_departure,
            "first_departure_12h": _format_12h(rec.first_departure),
            "last_departure_24h": rec.last_departure,
            "last_departure_12h": _format_12h(rec.last_departure),
            "operating_days": rec.operating_days,
            "timezone": rec.timezone_name,
            "disclaimer": rec.disclaimer,
        }

    def get_accessibility_info_data(
        self, origin_stop_id: Optional[int] = None, destination_stop_id: Optional[int] = None
    ) -> Dict[str, Any]:
        opt = self.build_demo_journey_option(origin_stop_id, destination_stop_id)
        stops_to_check = []
        if opt:
            stops_to_check = [opt.origin_stop, opt.destination_stop]
        else:
            rec = self.get_active_service("DEMO-17")
            if rec:
                stops_to_check = [
                    stop_to_schema(ds.stop)
                    for ds in sorted(rec.demo_stops, key=lambda x: x.sequence_number)
                ]
        return {
            "status": "OK",
            "source_label": "DEMO_SIMULATED",
            "wheelchair_verified": False,
            "vehicle_wheelchair_ramp": "UNKNOWN",
            "vehicle_low_floor_entry": "UNKNOWN",
            "warning": "Wheelchair accessibility information has not been verified for stops or simulated demo vehicles.",
            "stops_checked": [
                {
                    "stop_name": s.name,
                    "bus_stop_id": s.external_stop_id,
                    "matched_shelter": (
                        f"{s.matched_shelters[0].shelter_name} ({s.matched_shelters[0].distance_meters} m)"
                        if s.matched_shelters
                        else None
                    ),
                    "wheelchair_boarding_area": "UNKNOWN",
                    "step_free_access": "UNKNOWN",
                }
                for s in stops_to_check
            ],
            "note": "Physical shelter presence is matched from GIS data; it NEVER implies wheelchair accessibility.",
        }
