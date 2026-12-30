"""Tests for GIS import pipeline, shelter matching, pilot corridors, multi-leg Dijkstra transfers, and new APIs."""

from __future__ import annotations

import json
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.orm import Session

from app.core.constants import DurationSource, VerificationStatus
from app.database.session import get_db
from app.main import create_app
from app.models.transport import (
    BusShelter,
    PilotCorridor,
    Route,
    RouteSegment,
    RouteStop,
    ShelterStopMatch,
    Stop,
)
from app.schemas.transport import AccessibilityPreferences, JourneySearchRequest
from app.services.journey_service import JourneyService
from import_gis_data import import_gis_datasets


def test_gis_import_idempotency_rejection_and_shelter_matching(tmp_path: Path, empty_db_session: Session):
    stops_gj = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": 1,
                "properties": {"FID": 790, "Bus_Stop_N": "MILL CORNER", "BusStopID": 3624, "Lat": 19.883673, "Long": 75.316536},
                "geometry": {"type": "Point", "coordinates": [75.316536, 19.883673]},
            },
            {
                "type": "Feature",
                "id": 2,
                "properties": {"FID": 158, "Bus_Stop_N": "UNIVERSITY GATE", "BusStopID": 2991, "Lat": 19.892412, "Long": 75.314529},
                "geometry": {"type": "Point", "coordinates": [75.314529, 19.892412]},
            },
            {
                "type": "Feature",
                "id": 3,
                "properties": {"FID": 826, "Bus_Stop_N": "JAKAT NAKA", "BusStopID": 3660, "Lat": 19.864954, "Long": 75421656},
                "geometry": None,
            },
        ],
    }
    shelters_gj = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": 1,
                "properties": {"FID": 78, "Sr_No_": 78, "Stop_Name": "Mill Corner towards Barapulla", "Foundation": "y", "Shelter": "y", "Lat": 19.883698, "Long": 75.316349},
                "geometry": {"type": "Point", "coordinates": [75.316349, 19.883698]},
            },
            {
                "type": "Feature",
                "id": 2,
                "properties": {"FID": 56, "Sr_No_": 0, "Stop_Name": " ", "Foundation": " ", "Shelter": " ", "Lat": 0, "Long": 0},
                "geometry": None,
            },
        ],
    }
    s_file = tmp_path / "bus_stops.geojson"
    sh_file = tmp_path / "bus_shelters.geojson"
    rep_file = tmp_path / "report.json"
    s_file.write_text(json.dumps(stops_gj), encoding="utf-8")
    sh_file.write_text(json.dumps(shelters_gj), encoding="utf-8")

    # Run 1
    r1 = import_gis_datasets(empty_db_session, s_file, sh_file, match_threshold_m=100.0, report_path=rep_file)
    assert r1["bus_stops"]["inserted"] == 2
    assert r1["bus_stops"]["rejected_count"] == 1
    assert r1["bus_shelters"]["inserted"] == 1
    assert r1["bus_shelters"]["rejected_count"] == 1
    assert r1["shelter_matching"]["matched_shelters_count"] == 1
    assert r1["pilot_corridor"]["verified_routes_created"] == 0
    assert empty_db_session.query(Stop).count() == 2
    assert empty_db_session.query(BusShelter).count() == 1
    assert empty_db_session.query(ShelterStopMatch).count() == 1
    assert empty_db_session.query(PilotCorridor).count() == 1
    assert empty_db_session.query(Route).count() == 0

    # Run 2 (idempotent: 0 new inserts, no duplicates)
    r2 = import_gis_datasets(empty_db_session, s_file, sh_file, match_threshold_m=100.0, report_path=rep_file)
    assert r2["bus_stops"]["inserted"] == 0
    assert r2["bus_shelters"]["inserted"] == 0
    assert empty_db_session.query(Stop).count() == 2
    assert empty_db_session.query(BusShelter).count() == 1

    # Search between the 2 GIS stops with 0 routes -> honest GIS Pilot Demonstration response (NO fake route!)
    svc = JourneyService(empty_db_session)
    mill = empty_db_session.query(Stop).filter_by(external_stop_id="3624").first()
    univ = empty_db_session.query(Stop).filter_by(external_stop_id="2991").first()
    res = svc.search_journeys(
        JourneySearchRequest(
            origin_stop_id=mill.id,
            destination_stop_id=univ.id,
            preferences=AccessibilityPreferences(commuter_profile="wheelchair", require_wheelchair_access=True),
        )
    )
    assert res.status == "NO_ROUTE_FOUND"
    assert res.journeys == []
    assert res.gis_context is not None
    assert res.gis_context.both_in_pilot_corridor is True
    assert res.gis_context.route_membership_status == "UNVERIFIED"
    assert any("Wheelchair accessibility information has not been verified" in w for w in res.gis_context.accessibility_warnings)


def test_dijkstra_multi_route_transfer_calculation(seeded_corridor_db: Session):
    """Verify multi-leg Dijkstra finds a valid 1-transfer journey when two routes share an interchange stop."""
    stops = seeded_corridor_db.query(Stop).order_by(Stop.id.asc()).all()
    branch_stop = Stop(
        external_stop_id="TEST_BRANCH_1",
        name="Test Branch Terminal",
        latitude=19.9100,
        longitude=75.3200,
        verification_status=VerificationStatus.VERIFIED.value,
        confidence="HIGH",
    )
    seeded_corridor_db.add(branch_stop)
    seeded_corridor_db.flush()

    route2 = Route(
        route_number="T-202",
        route_name="Branch Feeder from Stop 4",
        direction="FORWARD",
        verification_status=VerificationStatus.VERIFIED.value,
        confidence="HIGH",
    )
    seeded_corridor_db.add(route2)
    seeded_corridor_db.flush()

    # Interchange at Stop 4 (index 3) -> branch_stop
    seeded_corridor_db.add(RouteStop(route_id=route2.id, stop_id=stops[3].id, sequence_number=1, direction="FORWARD"))
    seeded_corridor_db.add(RouteStop(route_id=route2.id, stop_id=branch_stop.id, sequence_number=2, direction="FORWARD"))
    seeded_corridor_db.add(
        RouteSegment(
            route_id=route2.id,
            from_stop_id=stops[3].id,
            to_stop_id=branch_stop.id,
            duration_minutes=9.0,
            distance_km=2.5,
            duration_source=DurationSource.VERIFIED_STOP_TIMING.value,
            verification_status=VerificationStatus.VERIFIED.value,
        )
    )
    seeded_corridor_db.commit()

    svc = JourneyService(seeded_corridor_db)
    res = svc.search_journeys(
        JourneySearchRequest(origin_stop_id=stops[0].id, destination_stop_id=branch_stop.id)
    )
    assert res.status == "OK"
    assert len(res.journeys) == 1
    j = res.journeys[0]
    assert j.transfers == 1
    assert j.route_numbers_used == ["T-101", "T-202"]
    # 6 + 4 + 5 (Stop 1->4) + 9 (Stop 4->Branch) = 24 min
    assert j.total_duration_minutes == 24.0


@pytest.mark.asyncio
async def test_new_search_accessibility_and_alias_endpoints(seeded_corridor_db: Session):
    app = create_app()
    app.dependency_overrides[get_db] = lambda: seeded_corridor_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as client:
        r1 = await client.get("/api/stops/search?q=University")
        assert r1.status_code == 200
        assert len(r1.json()) == 1

        r2 = await client.get("/api/accessibility")
        assert r2.status_code == 200
        assert r2.json()["total_stops"] == 6

        r3 = await client.get("/health")
        assert r3.status_code == 200
        assert r3.json()["status"] == "ok"

        r4 = await client.get("/data-sources")
        assert r4.status_code == 200
        assert r4.json()["total_stops_count"] == 6
