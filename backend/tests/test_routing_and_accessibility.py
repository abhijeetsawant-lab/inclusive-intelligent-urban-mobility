"""Unit tests for graph routing, timing/fare/schedule honesty, and accessibility intelligence."""

from __future__ import annotations

import pytest
from sqlalchemy.orm import Session

from app.algorithms.routing import RouteCalculationError
from app.core.constants import CommuterProfile
from app.models.transport import FareRule, RouteSegment, Schedule, Stop
from app.schemas.transport import AccessibilityPreferences, JourneySearchRequest
from app.services.journey_service import JourneyService


def _stop_ids(db: Session) -> list[int]:
    return [s.id for s in db.query(Stop).order_by(Stop.id.asc()).all()]


@pytest.mark.parametrize(
    "start_idx,end_idx,expected_inter_count,expected_duration,expected_fare",
    [
        (0, 4, 3, 20.0, 20.0),  # Stop 1 -> Stop 5 (4 hops: 6+4+5+5=20 min, 4*5=20 INR)
        (1, 5, 3, 21.0, 20.0),  # Stop 2 -> Stop 6 (4 hops: 4+5+5+7=21 min)
        (0, 5, 4, 27.0, 25.0),  # Stop 1 -> Stop 6 (5 hops: 6+4+5+5+7=27 min)
        (2, 4, 1, 10.0, 10.0),  # Stop 3 -> Stop 5 (2 hops: 5+5=10 min)
    ],
)
def test_multiple_origin_destination_pairs(
    seeded_corridor_db: Session,
    start_idx: int,
    end_idx: int,
    expected_inter_count: int,
    expected_duration: float,
    expected_fare: float,
):
    ids = _stop_ids(seeded_corridor_db)
    svc = JourneyService(seeded_corridor_db)
    res = svc.search_journeys(
        JourneySearchRequest(
            origin_stop_id=ids[start_idx],
            destination_stop_id=ids[end_idx],
            departure_time="08:05",
        )
    )
    assert res.status == "OK"
    assert len(res.journeys) == 1
    j = res.journeys[0]
    assert len(j.intermediate_stops) == expected_inter_count
    assert j.total_duration_minutes == expected_duration
    assert j.duration_status == "VERIFIED"
    assert j.fare.verified is True
    assert j.fare.amount == expected_fare
    assert j.schedule.schedule_available is True
    assert j.schedule.is_live_tracking is False
    assert j.schedule.estimated_next_departure == "08:10"


def test_reverse_direction_rejected_when_unverified(seeded_corridor_db: Session):
    ids = _stop_ids(seeded_corridor_db)
    svc = JourneyService(seeded_corridor_db)
    res = svc.search_journeys(
        JourneySearchRequest(origin_stop_id=ids[5], destination_stop_id=ids[0])
    )
    assert res.status == "NO_ROUTE_FOUND"
    assert len(res.journeys) == 0
    assert any("opposite direction" in w.lower() for w in res.data_warnings)


def test_error_handling_same_and_invalid_stops(seeded_corridor_db: Session):
    ids = _stop_ids(seeded_corridor_db)
    svc = JourneyService(seeded_corridor_db)

    with pytest.raises(RouteCalculationError) as exc_same:
        svc.search_journeys(
            JourneySearchRequest(origin_stop_id=ids[0], destination_stop_id=ids[0])
        )
    assert exc_same.value.code == "IDENTICAL_STOPS"

    with pytest.raises(RouteCalculationError) as exc_invalid:
        svc.search_journeys(
            JourneySearchRequest(origin_stop_id=ids[0], destination_stop_id=99999)
        )
    assert exc_invalid.value.code == "INVALID_DESTINATION"


def test_missing_fare_schedule_and_timing_handled_honestly(seeded_corridor_db: Session):
    ids = _stop_ids(seeded_corridor_db)
    seeded_corridor_db.query(FareRule).delete()
    seeded_corridor_db.query(Schedule).delete()
    for seg in seeded_corridor_db.query(RouteSegment).all():
        seg.duration_minutes = None
    seeded_corridor_db.commit()

    svc = JourneyService(seeded_corridor_db)
    res = svc.search_journeys(
        JourneySearchRequest(origin_stop_id=ids[0], destination_stop_id=ids[4])
    )
    assert res.status == "OK"
    j = res.journeys[0]
    assert j.fare.verified is False
    assert j.fare.display_text == "Fare information not verified."
    assert j.schedule.schedule_available is False
    assert j.total_duration_minutes is None
    assert j.duration_status == "UNAVAILABLE"


def test_last_service_warning(seeded_corridor_db: Session):
    ids = _stop_ids(seeded_corridor_db)
    svc = JourneyService(seeded_corridor_db)
    res = svc.search_journeys(
        JourneySearchRequest(
            origin_stop_id=ids[0], destination_stop_id=ids[3], departure_time="21:15"
        )
    )
    assert res.journeys[0].schedule.last_service_warning is not None
    assert "last" in res.journeys[0].schedule.last_service_warning.lower()


def test_accessibility_profiles_affect_scoring_and_wheelchair_never_falsely_confirmed(
    seeded_corridor_db: Session,
):
    ids = _stop_ids(seeded_corridor_db)
    svc = JourneyService(seeded_corridor_db)

    regular = svc.search_journeys(
        JourneySearchRequest(
            origin_stop_id=ids[0],
            destination_stop_id=ids[5],
            preferences=AccessibilityPreferences(commuter_profile=CommuterProfile.REGULAR),
        )
    ).journeys[0]

    student = svc.search_journeys(
        JourneySearchRequest(
            origin_stop_id=ids[0],
            destination_stop_id=ids[5],
            preferences=AccessibilityPreferences(commuter_profile=CommuterProfile.STUDENT),
        )
    ).journeys[0]

    elderly = svc.search_journeys(
        JourneySearchRequest(
            origin_stop_id=ids[0],
            destination_stop_id=ids[5],
            preferences=AccessibilityPreferences(commuter_profile=CommuterProfile.ELDERLY),
        )
    ).journeys[0]

    wheelchair = svc.search_journeys(
        JourneySearchRequest(
            origin_stop_id=ids[0],
            destination_stop_id=ids[5],
            preferences=AccessibilityPreferences(
                commuter_profile=CommuterProfile.WHEELCHAIR,
                require_wheelchair_access=True,
            ),
        )
    ).journeys[0]

    # Student gets concession fare (10 INR vs 25 INR)
    assert student.fare.amount == 10.0
    assert regular.fare.amount == 25.0

    # Wheelchair must NOT be confirmed because stop & vehicle wheelchair attributes are UNKNOWN
    assert wheelchair.accessibility.wheelchair_confirmed is False
    assert wheelchair.accessibility.compatibility_status == "UNCONFIRMED"
    assert any("cannot be confirmed" in w.lower() for w in wheelchair.accessibility.warnings)
    assert wheelchair.recommendation.total_score < regular.recommendation.total_score

    # Elderly profile notes verified shelter & seating on Stop 1 and flags unknown step-free
    assert elderly.accessibility.commuter_profile == "elderly"
    assert any("shelter" in n.lower() for n in elderly.accessibility.notes)
