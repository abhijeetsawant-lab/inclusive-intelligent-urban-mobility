"""Verification, data-trust, and accessibility status constants."""

from enum import Enum


class VerificationStatus(str, Enum):
    VERIFIED = "VERIFIED"
    SOURCE_REPORTED = "SOURCE_REPORTED"
    ESTIMATED = "ESTIMATED"
    UNVERIFIED = "UNVERIFIED"
    VERIFIED_UNAVAILABLE = "VERIFIED_UNAVAILABLE"
    DEMO_SIMULATED = "DEMO_SIMULATED"
    UNKNOWN = "UNKNOWN"


class AccessibilityStatus(str, Enum):
    VERIFIED_AVAILABLE = "VERIFIED_AVAILABLE"
    VERIFIED_UNAVAILABLE = "VERIFIED_UNAVAILABLE"
    UNKNOWN = "UNKNOWN"


class DurationSource(str, Enum):
    VERIFIED_STOP_TIMING = "VERIFIED_STOP_TIMING"
    VERIFIED_TIMETABLE_DERIVED = "VERIFIED_TIMETABLE_DERIVED"
    ESTIMATED = "ESTIMATED"
    UNKNOWN = "UNKNOWN"


class CommuterProfile(str, Enum):
    REGULAR = "regular"
    STUDENT = "student"
    ELDERLY = "elderly"
    LIMITED_WALKING = "limited_walking"
    WHEELCHAIR = "wheelchair"


STOP_ACCESSIBILITY_FEATURES = [
    "shelter",
    "seating",
    "step_free_access",
    "wheelchair_boarding_area",
    "lighting",
    "tactile_paving",
]

VEHICLE_ACCESSIBILITY_FEATURES = [
    "wheelchair_ramp",
    "low_floor_entry",
    "priority_seating",
    "audio_announcements",
    "visual_display",
]

# Six candidate pilot stops identified in raw GIS (Route 17 membership NOT yet confirmed)
CANDIDATE_PILOT_CORRIDOR = {
    "code": "PILOT_MILL_CORNER_UNIVERSITY",
    "name": "Mill Corner → University Gate (Candidate GIS Pilot)",
    "candidate_route_ref": "Official ASCDCL Route 17 (CIDCO → University) — intermediate stop membership UNVERIFIED",
    "mode": "GIS_PILOT_DEMONSTRATION",
    "route_membership_status": VerificationStatus.UNVERIFIED.value,
    "stops": [
        {
            "candidate_sequence": 1,
            "external_stop_id": "3624",
            "expected_name": "MILL CORNER",
            "evidence_note": "GIS stop BusStopID=3624 (19.8 m from directional shelter 'Mill Corner towards Barapulla').",
        },
        {
            "candidate_sequence": 2,
            "external_stop_id": "3582",
            "expected_name": "BARAPULLA GATE",
            "evidence_note": "GIS stop BusStopID=3582 immediately west of Mill Corner along University approach.",
        },
        {
            "candidate_sequence": 3,
            "external_stop_id": "3580",
            "expected_name": "LAXMI COLONY",
            "evidence_note": "GIS stop BusStopID=3580 (35.4 m from shelter 'Milind College').",
        },
        {
            "candidate_sequence": 4,
            "external_stop_id": "3617",
            "expected_name": "MILIND COLLEGE",
            "evidence_note": "GIS stop BusStopID=3617 heading north toward University Gate.",
        },
        {
            "candidate_sequence": 5,
            "external_stop_id": "3265",
            "expected_name": "DR.AMBEDKAR LAW COLLEGE",
            "evidence_note": "GIS stop BusStopID=3265 along northwest approach to University Gate.",
        },
        {
            "candidate_sequence": 6,
            "external_stop_id": "2991",
            "expected_name": "UNIVERSITY GATE",
            "evidence_note": "GIS stop BusStopID=2991 at Dr. BAMU University Gate terminus.",
        },
    ],
}
