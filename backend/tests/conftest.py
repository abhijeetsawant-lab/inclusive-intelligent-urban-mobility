"""Isolated synthetic test fixtures for pytest.

IMPORTANT:
These synthetic fixtures exist strictly in an in-memory SQLite database during
automated unit/integration tests and NEVER enter the operational database.
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import Generator

import pytest
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool

BACKEND_DIR = Path(__file__).resolve().parents[1]
PROJECT_ROOT = BACKEND_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))
if str(PROJECT_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from app.core.constants import AccessibilityStatus, DurationSource, VerificationStatus  # noqa: E402
from app.database.session import Base  # noqa: E402
from app.models.transport import (  # noqa: E402
    AccessibilityFeature,
    DataSource,
    FareRule,
    Route,
    RouteSegment,
    RouteStop,
    Schedule,
    Stop,
    VehicleAccessibility,
)


def _enable_fk(dbapi_connection, _connection_record):
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()


@pytest.fixture()
def empty_db_session() -> Generator[Session, None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        future=True,
    )
    event.listen(engine, "connect", _enable_fk)
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine, future=True)
    db = TestingSession()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


@pytest.fixture()
def seeded_corridor_db(empty_db_session: Session) -> Session:
    """Populate an ISOLATED in-memory SQLite DB with a 6-stop synthetic test corridor."""
    db = empty_db_session

    src = DataSource(
        name="TEST_FIXTURE_SOURCE",
        source_type="SYNTHETIC_UNIT_TEST",
        reference="isolated://test-fixture",
        collected_at="2026-12-30",
        verified_at="2026-12-30",
        verification_status=VerificationStatus.VERIFIED.value,
        confidence="HIGH",
        notes="Isolated unit test fixture only.",
    )
    db.add(src)
    db.flush()

    stop_specs = [
        ("TEST_S1", "Test Stop 1 (Station)", "स्टेशन|Station", 19.8601, 75.3112),
        ("TEST_S2", "Test Stop 2 (Kranti Chowk)", "क्रांती चौक", 19.8762, 75.3235),
        ("TEST_S3", "Test Stop 3 (Mill Corner)", "मिल कॉर्नर", 19.8825, 75.3260),
        ("TEST_S4", "Test Stop 4 (Central Bus Stand)", "CBS|बस स्थानक", 19.8890, 75.3204),
        ("TEST_S5", "Test Stop 5 (Bhadkal Gate)", "भडकल गेट", 19.8950, 75.3175),
        ("TEST_S6", "Test Stop 6 (University Gate)", "विद्यापीठ|University", 19.9032, 75.3105),
    ]
    stops = []
    for ext_id, name, alts, lat, lon in stop_specs:
        st = Stop(
            external_stop_id=ext_id,
            name=name,
            alternate_names=alts,
            latitude=lat,
            longitude=lon,
            location_description=f"Synthetic test stop {ext_id}",
            verification_status=VerificationStatus.VERIFIED.value,
            confidence="HIGH",
            date_collected="2026-12-30",
            date_verified="2026-12-30",
            source_id=src.id,
        )
        db.add(st)
        stops.append(st)
    db.flush()

    route = Route(
        route_number="T-101",
        route_name="Test Corridor Station to University",
        direction="FORWARD",
        verification_status=VerificationStatus.VERIFIED.value,
        confidence="HIGH",
        date_collected="2026-12-30",
        date_verified="2026-12-30",
        source_id=src.id,
    )
    db.add(route)
    db.flush()

    for idx, st in enumerate(stops, start=1):
        db.add(RouteStop(route_id=route.id, stop_id=st.id, sequence_number=idx, direction="FORWARD"))

    # Segments with verified timings and distances
    durations = [6.0, 4.0, 5.0, 5.0, 7.0]
    distances = [1.8, 1.1, 1.3, 1.2, 1.9]
    for idx in range(len(stops) - 1):
        db.add(
            RouteSegment(
                route_id=route.id,
                from_stop_id=stops[idx].id,
                to_stop_id=stops[idx + 1].id,
                duration_minutes=durations[idx],
                distance_km=distances[idx],
                duration_source=DurationSource.VERIFIED_STOP_TIMING.value,
                verification_status=VerificationStatus.VERIFIED.value,
            )
        )

    db.add(
        Schedule(
            route_id=route.id,
            direction="FORWARD",
            first_departure="06:30",
            last_departure="21:30",
            frequency_minutes=20,
            service_days="Mon-Sun",
            verification_status=VerificationStatus.VERIFIED.value,
            source_id=src.id,
            verified_at="2026-12-30",
        )
    )

    db.add(
        FareRule(
            route_id=route.id,
            fare_type="PER_STAGE",
            fare_amount=5.0,
            currency="INR",
            applicability="REGULAR",
            min_stops=1,
            max_stops=5,
            verification_status=VerificationStatus.VERIFIED.value,
            source_id=src.id,
        )
    )
    db.add(
        FareRule(
            route_id=route.id,
            fare_type="FLAT",
            fare_amount=10.0,
            currency="INR",
            applicability="STUDENT",
            min_stops=1,
            max_stops=5,
            verification_status=VerificationStatus.VERIFIED.value,
            source_id=src.id,
        )
    )

    # Stop 1 has verified shelter and seating, UNKNOWN wheelchair boarding
    db.add(
        AccessibilityFeature(
            stop_id=stops[0].id,
            feature_name="shelter",
            feature_status=AccessibilityStatus.VERIFIED_AVAILABLE.value,
            verification_source="TEST_SURVEY",
            verified_at="2026-12-30",
        )
    )
    db.add(
        AccessibilityFeature(
            stop_id=stops[0].id,
            feature_name="seating",
            feature_status=AccessibilityStatus.VERIFIED_AVAILABLE.value,
            verification_source="TEST_SURVEY",
            verified_at="2026-12-30",
        )
    )
    # Vehicle wheelchair_ramp intentionally left UNKNOWN to test truthful warning behavior
    db.add(
        VehicleAccessibility(
            route_id=route.id,
            feature_name="wheelchair_ramp",
            feature_status=AccessibilityStatus.UNKNOWN.value,
            verification_source=None,
        )
    )

    db.commit()
    return db
