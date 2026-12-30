"""Comprehensive tests for the multi-route DEMO simulated bus network,
Dijkstra routing, configurable fare slabs, dynamic IST timetable,
honest accessibility handling, API endpoints, and Gemini 11-tool wiring.
"""

from __future__ import annotations

import json
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.constants import VerificationStatus
from app.database.session import get_db
from app.main import app
from app.models.transport import Stop
from app.schemas.transport import AccessibilityPreferences, JourneySearchRequest
from app.services.demo_pilot_service import (
    DEMO_NETWORK_CONFIG_PATH,
    DemoPilotService,
    sync_demo_network_from_config,
)
from app.services.gemini_service import GeminiMobilityService
from app.services.journey_service import JourneyService


IST = timezone(timedelta(hours=5, minutes=30))
RAW_STOPS_PATH = Path(__file__).resolve().parents[1] / "data" / "raw" / "bus_stops.geojson"


def _seed_25_network_stops_and_unconnected(db: Session) -> dict[str, Stop]:
    """Load the exact 25 GIS stops referenced in demo_network_config.json plus 1 unconnected GIS stop."""
    cfg = json.loads(DEMO_NETWORK_CONFIG_PATH.read_text(encoding="utf-8"))
    needed_ids: set[str] = set()
    for r in cfg["routes"]:
        needed_ids.update(r["stop_external_ids"])

    geojson = json.loads(RAW_STOPS_PATH.read_text(encoding="utf-8"))
    by_ext: dict[str, Stop] = {}
    unconnected_added = False

    for feat in geojson["features"]:
        geom = feat.get("geometry") or {}
        if geom.get("type") != "Point" or not geom.get("coordinates"):
            continue
        props = feat.get("properties") or {}
        ext_id = str(props.get("BusStopID", "")).strip()
        if not ext_id or ext_id in by_ext:
            continue

        if ext_id in needed_ids:
            lon, lat = geom["coordinates"][:2]
            stop = Stop(
                external_stop_id=ext_id,
                name=str(props.get("Bus_Stop_N") or ext_id).strip(),
                latitude=float(lat),
                longitude=float(lon),
                verification_status=VerificationStatus.VERIFIED.value,
                confidence="HIGH",
            )
            db.add(stop)
            by_ext[ext_id] = stop
        elif not unconnected_added and ext_id not in needed_ids:
            lon, lat = geom["coordinates"][:2]
            stop = Stop(
                external_stop_id=ext_id,
                name=str(props.get("Bus_Stop_N") or "UNCONNECTED_STOP").strip(),
                latitude=float(lat),
                longitude=float(lon),
                verification_status=VerificationStatus.VERIFIED.value,
                confidence="HIGH",
            )
            db.add(stop)
            by_ext["__UNCONNECTED__"] = stop
            unconnected_added = True

    db.commit()
    for s in by_ext.values():
        db.refresh(s)
    return by_ext


def test_seed_demo_network_is_idempotent_and_reports_network_stats(empty_db_session: Session):
    _seed_25_network_stops_and_unconnected(empty_db_session)
    summary1 = sync_demo_network_from_config(empty_db_session)
    summary2 = sync_demo_network_from_config(empty_db_session)

    assert summary1["routes_synced"] == 10
    assert summary1["stops_connected"] == 25
    assert summary1["supported_od_pairs"] == 600
    assert summary2["routes_synced"] == 10
    assert summary2["stops_connected"] == 25
    assert summary2["fare_slabs_synced"] == 5


def test_timetable_before_during_between_after_reverse_and_non_operating_day(
    empty_db_session: Session,
):
    _seed_25_network_stops_and_unconnected(empty_db_session)
    sync_demo_network_from_config(empty_db_session)
    demo = DemoPilotService(empty_db_session)

    # 1. Before first bus (DEMO-17 first is 07:00)
    t_before = demo.calculate_next_bus(
        route_code="DEMO-17", reference_time=datetime(2026, 12, 30, 6, 15, tzinfo=IST)
    )
    assert t_before["service_status"] == "BEFORE_FIRST_BUS"
    assert t_before["next_departure_24h"] == "07:00"
    assert t_before["minutes_remaining"] == 45
    assert t_before["following_departure_24h"] == "07:20"

    # 2. During service / between departures (08:05 -> 08:20, following 08:40)
    t1 = demo.calculate_next_bus(
        route_code="DEMO-17", reference_time=datetime(2026, 12, 30, 8, 5, tzinfo=IST)
    )
    assert t1["source_label"] == "DEMO_SIMULATED"
    assert t1["service_status"] == "ACTIVE"
    assert t1["next_departure_24h"] == "08:20"
    assert t1["following_departure_24h"] == "08:40"
    assert t1["minutes_remaining"] == 15

    # 3. Different time of day (14:21 -> 14:40)
    t2 = demo.calculate_next_bus(
        route_code="DEMO-17", reference_time=datetime(2026, 12, 30, 14, 21, tzinfo=IST)
    )
    assert t2["next_departure_24h"] == "14:40"
    assert t2["minutes_remaining"] == 19
    assert t2["next_departure_24h"] != t1["next_departure_24h"]

    # 4. After last bus (21:15 > 21:00 -> tomorrow 07:00)
    t_after = demo.calculate_next_bus(
        route_code="DEMO-17", reference_time=datetime(2026, 12, 30, 21, 15, tzinfo=IST)
    )
    assert t_after["service_status"] == "ENDED_FOR_TODAY"
    assert t_after["is_tomorrow"] is True
    assert t_after["next_departure_24h"] == "07:00"

    # 5. Reverse route (DEMO-18 starts 07:10, every 20 min -> at 08:05 next is 08:10)
    t_rev = demo.calculate_next_bus(
        route_code="DEMO-18", reference_time=datetime(2026, 12, 30, 8, 5, tzinfo=IST)
    )
    assert t_rev["route_id"] == "DEMO-18"
    assert t_rev["direction"] == "REVERSE"
    assert t_rev["next_departure_24h"] == "08:10"
    assert t_rev["minutes_remaining"] == 5

    # 6. Non-operating day: DEMO-41 is Monday-Saturday; 2026-12-27 is a Sunday
    t_sun = demo.calculate_next_bus(
        route_code="DEMO-41", reference_time=datetime(2026, 12, 27, 10, 0, tzinfo=IST)
    )
    assert t_sun["service_status"] == "NON_OPERATING_DAY"
    assert t_sun["is_tomorrow"] is True
    assert t_sun["next_departure_24h"] == "07:30"


@pytest.mark.parametrize(
    "distance_km,expected_fare,expected_label_fragment",
    [
        (0.5, 10.0, "Up to 3 km"),
        (3.0, 10.0, "Up to 3 km"),
        (4.26, 15.0, "3–5 km"),
        (6.24, 20.0, "5–8 km"),
        (9.5, 25.0, "8–12 km"),
        (13.8, 30.0, "Above 12 km"),
    ],
)
def test_configurable_fare_slabs_cover_every_tier(
    empty_db_session: Session,
    distance_km: float,
    expected_fare: float,
    expected_label_fragment: str,
):
    _seed_25_network_stops_and_unconnected(empty_db_session)
    sync_demo_network_from_config(empty_db_session)
    demo = DemoPilotService(empty_db_session)

    fare_inr, slab_label = demo.calculate_slab_fare(distance_km)
    assert fare_inr == expected_fare
    assert expected_label_fragment in slab_label


def test_direct_reverse_subcorridor_transfer_and_unconnected_journeys(empty_db_session: Session):
    stops = _seed_25_network_stops_and_unconnected(empty_db_session)
    sync_demo_network_from_config(empty_db_session)
    svc = JourneyService(empty_db_session)

    # 1. Forward direct: Mill Corner (3624) -> University Gate (2991) with wheelchair requirement
    res_fwd = svc.search_journeys(
        JourneySearchRequest(
            origin_stop_id=stops["3624"].id,
            destination_stop_id=stops["2991"].id,
            departure_time="10:05",
            preferences=AccessibilityPreferences(
                commuter_profile="wheelchair", require_wheelchair_access=True
            ),
        )
    )
    assert res_fwd.status == "OK"
    j_fwd = res_fwd.journeys[0]
    assert j_fwd.is_demo_simulated is True
    assert j_fwd.route_number == "DEMO-17"
    assert j_fwd.demo_badge == "DEMO MODE — SIMULATED BUS SCHEDULE"
    assert j_fwd.total_duration_minutes == 18.0
    assert j_fwd.total_distance_km == 1.66
    assert j_fwd.fare.verified is False
    assert j_fwd.fare.amount == 10.0  # 1.66 km -> <= 3 km slab = ₹10
    assert "₹10" in j_fwd.fare.display_text
    assert j_fwd.fare_breakdown is not None
    assert j_fwd.fare_breakdown.total_fare_inr == 10.0
    assert j_fwd.time_breakdown is not None
    assert j_fwd.time_breakdown.in_vehicle_minutes == 18.0
    assert len(j_fwd.legs) == 1
    assert len(j_fwd.legs[0].stops_timeline) == 6
    assert j_fwd.legs[0].stops_timeline[0].estimated_time_24h == "10:20"
    assert j_fwd.legs[0].stops_timeline[-1].estimated_time_24h == "10:38"
    # Honest wheelchair accessibility
    assert j_fwd.accessibility.wheelchair_confirmed is False
    assert j_fwd.accessibility.compatibility_status == "UNCONFIRMED"
    assert any(
        "Wheelchair accessibility information has not been verified" in w
        for w in j_fwd.accessibility.warnings
    )

    # 2. Reverse direct: University Gate (2991) -> Mill Corner (3624)
    res_rev = svc.search_journeys(
        JourneySearchRequest(
            origin_stop_id=stops["2991"].id,
            destination_stop_id=stops["3624"].id,
            departure_time="10:05",
        )
    )
    assert res_rev.status == "OK"
    assert res_rev.journeys[0].route_number == "DEMO-18"
    assert res_rev.journeys[0].direction == "REVERSE"
    assert res_rev.journeys[0].transfers == 0

    # 3. Sub-corridor forward & reverse: Barapulla Gate -> University Gate, University Gate -> Laxmi Colony
    res_sub_fwd = svc.search_journeys(
        JourneySearchRequest(
            origin_stop_id=stops["3582"].id,
            destination_stop_id=stops["2991"].id,
            departure_time="09:00",
        )
    )
    assert res_sub_fwd.status == "OK"
    assert res_sub_fwd.journeys[0].route_number == "DEMO-17"
    assert res_sub_fwd.journeys[0].stop_count == 5

    res_sub_rev = svc.search_journeys(
        JourneySearchRequest(
            origin_stop_id=stops["2991"].id,
            destination_stop_id=stops["3580"].id,
            departure_time="09:00",
        )
    )
    assert res_sub_rev.status == "OK"
    assert res_sub_rev.journeys[0].route_number == "DEMO-18"
    assert res_sub_rev.journeys[0].stop_count == 4

    # 4. Multi-option corridor: Mill Corner (3624) -> CIDCO Bus Stand (2938)
    # Must produce BOTH direct DEMO-41 AND 1-transfer alternative (DEMO-22 -> DEMO-31)
    demo = DemoPilotService(empty_db_session)
    # Use Wednesday 2026-12-30 at 10:00 IST so Mon-Sat DEMO-41 is active
    mc_cidco = demo.find_demo_journeys(
        stops["3624"].id,
        stops["2938"].id,
        reference_dt=datetime(2026, 12, 30, 10, 0, tzinfo=IST),
    )
    assert len(mc_cidco) >= 2
    route_combos = [tuple(j.route_numbers_used) for j in mc_cidco]
    assert ("DEMO-41",) in route_combos
    assert any(j.transfers >= 1 for j in mc_cidco)

    # 5. Transfer journey: CIDCO Bus Stand (2938) -> University Gate (2991)
    cidco_uni = demo.find_demo_journeys(
        stops["2938"].id,
        stops["2991"].id,
        reference_dt=datetime(2026, 12, 30, 10, 0, tzinfo=IST),
    )
    assert len(cidco_uni) >= 1
    tr = cidco_uni[0]
    assert tr.transfers >= 1
    assert len(tr.legs) == tr.transfers + 1
    assert len(tr.transfer_details) == tr.transfers
    assert tr.fare_breakdown is not None
    assert len(tr.fare_breakdown.legs) == len(tr.legs)
    assert tr.fare_breakdown.total_fare_inr == sum(l.fare_inr for l in tr.fare_breakdown.legs)
    assert tr.time_breakdown is not None
    assert tr.time_breakdown.transfer_wait_minutes >= 0

    # 6. Unconnected GIS stop returns NO_ROUTE_FOUND (never fabricates a connection)
    res_unconn = svc.search_journeys(
        JourneySearchRequest(
            origin_stop_id=stops["3624"].id,
            destination_stop_id=stops["__UNCONNECTED__"].id,
        )
    )
    assert res_unconn.status == "NO_ROUTE_FOUND"
    assert res_unconn.journeys == []


def test_gemini_eleven_backend_tools_execute_real_db_logic(empty_db_session: Session):
    _seed_25_network_stops_and_unconnected(empty_db_session)
    sync_demo_network_from_config(empty_db_session)
    svc = GeminiMobilityService(settings=Settings(gemini_api_key=""))
    session_state: dict = {}

    def _call(name: str, args: dict):
        return svc._execute_backend_tool(
            empty_db_session, name, args, session_state, [], [], []
        )

    # 1. search_bus_stops
    r1 = _call("search_bus_stops", {"query": "CIDCO"})
    assert r1["count"] >= 1
    assert any("CIDCO" in s["name"].upper() for s in r1["stops"])

    # 2. find_journey
    r2 = _call(
        "find_journey",
        {"origin_stop_name": "Mill Corner", "destination_stop_name": "University Gate"},
    )
    assert r2["status"] == "OK"
    assert r2["source_label"] == "DEMO_SIMULATED"
    assert r2["options"][0]["route"] == "DEMO-17"

    # 3. compare_journeys (Mill Corner -> CIDCO has direct + transfer options)
    r3 = _call(
        "compare_journeys",
        {"origin_stop_name": "Mill Corner", "destination_stop_name": "CIDCO"},
    )
    assert r3["status"] == "OK"
    assert r3["options_count"] >= 1

    # 4. get_route_details
    r4 = _call("get_route_details", {"route_code": "DEMO-18"})
    assert r4["status"] == "OK"
    assert r4["route_id"] == "DEMO-18"
    assert len(r4["stops"]) == 6

    # 5. get_stop_distances
    r5 = _call(
        "get_stop_distances",
        {"origin_stop_name": "Mill Corner", "destination_stop_name": "University Gate"},
    )
    assert r5["status"] == "OK"
    assert r5["total_distance_km"] == 1.66
    assert len(r5["segments"]) == 5

    # 6. calculate_fare
    r6 = _call(
        "calculate_fare",
        {"origin_stop_name": "CIDCO", "destination_stop_name": "University Gate"},
    )
    assert r6["status"] == "OK"
    assert r6["source_label"] == "DEMO_SIMULATED"
    assert r6["demonstration_fare_inr"] >= 20

    # 7. get_next_bus
    r7 = _call("get_next_bus", {"route_code": "DEMO-21"})
    assert r7["route_id"] == "DEMO-21"
    assert r7["source_label"] == "DEMO_SIMULATED"

    # 8. get_bus_frequency
    r8 = _call("get_bus_frequency", {"route_code": "DEMO-31"})
    assert r8["frequency_minutes"] == 25

    # 9. get_first_last_bus
    r9 = _call("get_first_last_bus", {"route_code": "DEMO-41"})
    assert r9["first_departure_24h"] == "07:30"
    assert r9["last_departure_24h"] == "20:30"

    # 10. get_transfer_details
    r10 = _call(
        "get_transfer_details",
        {"origin_stop_name": "CIDCO", "destination_stop_name": "University Gate"},
    )
    assert r10["status"] == "OK"
    assert r10["direct_available"] is False
    assert len(r10["transfer_options"]) >= 1
    assert r10["transfer_options"][0]["transfers"] >= 1

    # 11. get_accessibility_information
    r11 = _call(
        "get_accessibility_information",
        {"origin_stop_name": "Mill Corner", "destination_stop_name": "University Gate"},
    )
    assert r11["status"] == "OK"
    assert r11["wheelchair_verified"] is False
    assert r11["vehicle_wheelchair_ramp"] == "UNKNOWN"


def test_demo_network_api_endpoints(empty_db_session: Session):
    _seed_25_network_stops_and_unconnected(empty_db_session)
    sync_demo_network_from_config(empty_db_session)

    def _override_db():
        yield empty_db_session

    app.dependency_overrides[get_db] = _override_db
    try:
        client = TestClient(app)

        net = client.get("/api/demo/network")
        assert net.status_code == 200
        body = net.json()
        assert body["route_count"] == 10
        assert body["connected_stops_count"] == 25
        assert body["supported_od_combinations"] == 600

        route = client.get("/api/demo/routes/DEMO-17")
        assert route.status_code == 200
        assert route.json()["route_id"] == "DEMO-17"

        next_bus = client.get("/api/demo/next-bus?route_code=DEMO-18&reference_time=08:05")
        assert next_bus.status_code == 200
        assert next_bus.json()["next_departure_24h"] == "08:10"

        demo_stops = client.get("/api/stops?demo_only=true")
        assert demo_stops.status_code == 200
        assert len(demo_stops.json()) == 25
    finally:
        app.dependency_overrides.clear()
