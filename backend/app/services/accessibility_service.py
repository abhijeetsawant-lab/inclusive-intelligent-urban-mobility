"""Accessibility intelligence and configurable recommendation scoring engine.

Rules enforced:
- Stop-level accessibility and vehicle-level accessibility are strictly separate.
- Missing/unrecorded features default strictly to UNKNOWN (never VERIFIED_UNAVAILABLE
  and never VERIFIED_AVAILABLE).
- A shelter never implies wheelchair accessibility.
- Required wheelchair or step-free access with UNKNOWN data produces an explicit
  unconfirmed warning; journeys are NEVER claimed wheelchair accessible without verification.
"""

from __future__ import annotations

from typing import Dict, List, Optional

from app.core.constants import (
    STOP_ACCESSIBILITY_FEATURES,
    VEHICLE_ACCESSIBILITY_FEATURES,
    AccessibilityStatus,
    CommuterProfile,
)
from app.models.transport import AccessibilityFeature, Route, Stop, VehicleAccessibility
from app.schemas.transport import (
    AccessibilityAssessmentOut,
    AccessibilityFeatureOut,
    AccessibilityPreferences,
    FareInfoOut,
    RecommendationScoreOut,
    ScheduleEstimateOut,
)


PROFILE_WEIGHTS: Dict[CommuterProfile, Dict[str, float]] = {
    CommuterProfile.REGULAR: {
        "duration": 0.35,
        "walking": 0.15,
        "transfers": 0.15,
        "waiting": 0.15,
        "fare": 0.10,
        "accessibility": 0.10,
    },
    CommuterProfile.STUDENT: {
        "duration": 0.25,
        "walking": 0.10,
        "transfers": 0.15,
        "waiting": 0.15,
        "fare": 0.25,
        "accessibility": 0.10,
    },
    CommuterProfile.ELDERLY: {
        "duration": 0.10,
        "walking": 0.25,
        "transfers": 0.20,
        "waiting": 0.10,
        "fare": 0.05,
        "accessibility": 0.30,
    },
    CommuterProfile.LIMITED_WALKING: {
        "duration": 0.10,
        "walking": 0.35,
        "transfers": 0.20,
        "waiting": 0.10,
        "fare": 0.05,
        "accessibility": 0.20,
    },
    CommuterProfile.WHEELCHAIR: {
        "duration": 0.05,
        "walking": 0.15,
        "transfers": 0.20,
        "waiting": 0.05,
        "fare": 0.05,
        "accessibility": 0.50,
    },
}

DEFAULT_MAX_WALKING_METERS: Dict[CommuterProfile, int] = {
    CommuterProfile.REGULAR: 800,
    CommuterProfile.STUDENT: 1000,
    CommuterProfile.ELDERLY: 350,
    CommuterProfile.LIMITED_WALKING: 250,
    CommuterProfile.WHEELCHAIR: 300,
}


def build_complete_stop_features(stop: Stop) -> List[AccessibilityFeatureOut]:
    """Return every standard stop accessibility feature, marking missing entries UNKNOWN."""
    by_name: Dict[str, AccessibilityFeature] = {
        f.feature_name: f for f in (stop.accessibility_features or [])
    }
    ordered_names = list(STOP_ACCESSIBILITY_FEATURES) + [
        k for k in by_name.keys() if k not in STOP_ACCESSIBILITY_FEATURES
    ]
    out: List[AccessibilityFeatureOut] = []
    for fname in ordered_names:
        rec = by_name.get(fname)
        if rec:
            out.append(
                AccessibilityFeatureOut(
                    feature_name=rec.feature_name,
                    feature_status=rec.feature_status,
                    verification_source=rec.verification_source,
                    verified_at=rec.verified_at,
                    notes=rec.notes,
                )
            )
        else:
            out.append(
                AccessibilityFeatureOut(
                    feature_name=fname,
                    feature_status=AccessibilityStatus.UNKNOWN.value,
                    verification_source=None,
                    verified_at=None,
                    notes="Not yet verified in the dataset.",
                )
            )
    return out


def build_complete_vehicle_features(route: Route) -> List[AccessibilityFeatureOut]:
    """Return every standard vehicle accessibility feature strictly separate from stop data."""
    by_name: Dict[str, VehicleAccessibility] = {
        f.feature_name: f for f in (route.vehicle_accessibility or [])
    }
    ordered_names = list(VEHICLE_ACCESSIBILITY_FEATURES) + [
        k for k in by_name.keys() if k not in VEHICLE_ACCESSIBILITY_FEATURES
    ]
    out: List[AccessibilityFeatureOut] = []
    for fname in ordered_names:
        rec = by_name.get(fname)
        if rec:
            out.append(
                AccessibilityFeatureOut(
                    feature_name=rec.feature_name,
                    feature_status=rec.feature_status,
                    verification_source=rec.verification_source,
                    verified_at=rec.verified_at,
                    notes=rec.notes,
                )
            )
        else:
            out.append(
                AccessibilityFeatureOut(
                    feature_name=fname,
                    feature_status=AccessibilityStatus.UNKNOWN.value,
                    verification_source=None,
                    verified_at=None,
                    notes="Vehicle accessibility not yet verified for this route.",
                )
            )
    return out


def _feature_status(features: List[AccessibilityFeatureOut], name: str) -> str:
    for f in features:
        if f.feature_name == name:
            return f.feature_status
    return AccessibilityStatus.UNKNOWN.value


class AccessibilityEngine:
    """Evaluates journey accessibility compatibility and computes transparent profile-based scores."""

    def assess_journey(
        self,
        origin_stop: Stop,
        destination_stop: Stop,
        route: Route,
        preferences: AccessibilityPreferences,
    ) -> AccessibilityAssessmentOut:
        origin_feats = build_complete_stop_features(origin_stop)
        dest_feats = build_complete_stop_features(destination_stop)
        vehicle_feats = build_complete_vehicle_features(route)

        profile = preferences.commuter_profile
        need_wheelchair = (
            preferences.require_wheelchair_access or profile == CommuterProfile.WHEELCHAIR
        )
        need_step_free = (
            preferences.require_step_free
            or need_wheelchair
            or profile == CommuterProfile.ELDERLY
        )
        prefer_shelter = (
            preferences.prefer_sheltered_boarding or profile == CommuterProfile.ELDERLY
        )

        warnings: List[str] = []
        notes: List[str] = []

        # Stop-level checks
        orig_wc = _feature_status(origin_feats, "wheelchair_boarding_area")
        dest_wc = _feature_status(dest_feats, "wheelchair_boarding_area")
        orig_sf = _feature_status(origin_feats, "step_free_access")
        dest_sf = _feature_status(dest_feats, "step_free_access")
        orig_shelter = _feature_status(origin_feats, "shelter")
        orig_seating = _feature_status(origin_feats, "seating")

        # Vehicle-level checks (strictly separate from stop shelter/boarding)
        veh_ramp = _feature_status(vehicle_feats, "wheelchair_ramp")
        veh_low_floor = _feature_status(vehicle_feats, "low_floor_entry")
        veh_priority_seat = _feature_status(vehicle_feats, "priority_seating")

        wheelchair_confirmed = (
            orig_wc == AccessibilityStatus.VERIFIED_AVAILABLE.value
            and dest_wc == AccessibilityStatus.VERIFIED_AVAILABLE.value
            and orig_sf == AccessibilityStatus.VERIFIED_AVAILABLE.value
            and dest_sf == AccessibilityStatus.VERIFIED_AVAILABLE.value
            and (
                veh_ramp == AccessibilityStatus.VERIFIED_AVAILABLE.value
                or veh_low_floor == AccessibilityStatus.VERIFIED_AVAILABLE.value
            )
        )

        step_free_confirmed = (
            orig_sf == AccessibilityStatus.VERIFIED_AVAILABLE.value
            and dest_sf == AccessibilityStatus.VERIFIED_AVAILABLE.value
            and veh_low_floor == AccessibilityStatus.VERIFIED_AVAILABLE.value
        )

        compatibility: str = "VERIFIED_COMPATIBLE"
        incompatible_reasons: List[str] = []
        unconfirmed_reasons: List[str] = []
        partial_concerns: List[str] = []

        if need_wheelchair:
            if AccessibilityStatus.VERIFIED_UNAVAILABLE.value in {orig_wc, dest_wc, orig_sf, dest_sf}:
                incompatible_reasons.append(
                    "One or more stops on this journey are verified as NOT wheelchair/step-free accessible."
                )
            if (
                veh_ramp == AccessibilityStatus.VERIFIED_UNAVAILABLE.value
                and veh_low_floor == AccessibilityStatus.VERIFIED_UNAVAILABLE.value
            ):
                incompatible_reasons.append(
                    "Operating buses on this route are verified as NOT having wheelchair ramps or low-floor entry."
                )
            if not wheelchair_confirmed and not incompatible_reasons:
                missing_parts = []
                if AccessibilityStatus.UNKNOWN.value in {orig_wc, dest_wc, orig_sf, dest_sf}:
                    missing_parts.append("stop boarding/step-free access")
                if AccessibilityStatus.UNKNOWN.value in {veh_ramp, veh_low_floor}:
                    missing_parts.append("vehicle wheelchair ramp / low-floor status")
                unconfirmed_reasons.append(
                    "Wheelchair accessibility information has not been verified and cannot be confirmed because "
                    + " and ".join(missing_parts)
                    + " is currently UNKNOWN in the dataset."
                )
        elif need_step_free:
            if AccessibilityStatus.VERIFIED_UNAVAILABLE.value in {orig_sf, dest_sf, veh_low_floor}:
                incompatible_reasons.append(
                    "Step-free boarding is verified unavailable at a stop or on the route vehicle."
                )
            elif not step_free_confirmed:
                unconfirmed_reasons.append(
                    "Step-free access cannot be fully confirmed because stop or vehicle step-free records are UNKNOWN."
                )

        if prefer_shelter:
            if orig_shelter == AccessibilityStatus.VERIFIED_AVAILABLE.value:
                notes.append(f"Boarding stop '{origin_stop.name}' has a verified shelter.")
            elif orig_shelter == AccessibilityStatus.VERIFIED_UNAVAILABLE.value:
                partial_concerns.append(
                    f"Boarding stop '{origin_stop.name}' is verified to have no shelter."
                )
            else:
                partial_concerns.append(
                    f"Shelter availability at boarding stop '{origin_stop.name}' is UNKNOWN."
                )

        if profile == CommuterProfile.ELDERLY:
            if orig_seating == AccessibilityStatus.VERIFIED_AVAILABLE.value:
                notes.append(f"Boarding stop '{origin_stop.name}' has verified seating.")
            elif orig_seating == AccessibilityStatus.VERIFIED_UNAVAILABLE.value:
                partial_concerns.append(
                    f"Boarding stop '{origin_stop.name}' has no verified seating."
                )
            else:
                notes.append(f"Seating availability at '{origin_stop.name}' is UNKNOWN.")
            if veh_priority_seat == AccessibilityStatus.VERIFIED_AVAILABLE.value:
                notes.append("Route vehicles have verified priority seating.")
            elif veh_priority_seat == AccessibilityStatus.UNKNOWN.value:
                notes.append("Vehicle priority seating status is UNKNOWN.")

        if profile == CommuterProfile.LIMITED_WALKING or preferences.max_walking_meters is not None:
            max_walk = preferences.max_walking_meters or DEFAULT_MAX_WALKING_METERS[profile]
            notes.append(
                f"Configured maximum walking threshold: {max_walk} m (direct boarding at selected stop; "
                "door-to-stop walking distance depends on your exact starting point)."
            )

        if incompatible_reasons:
            compatibility = "INCOMPATIBLE"
            warnings.extend(incompatible_reasons)
        elif unconfirmed_reasons:
            compatibility = "UNCONFIRMED"
            warnings.extend(unconfirmed_reasons)
        elif partial_concerns:
            compatibility = "PARTIAL_CONCERN"
            warnings.extend(partial_concerns)
        else:
            if not need_wheelchair and not need_step_free:
                # Even for regular commuters, remain transparent if vehicle accessibility is unknown
                if AccessibilityStatus.UNKNOWN.value in {veh_ramp, veh_low_floor}:
                    notes.append(
                        "Vehicle accessibility data is currently UNKNOWN for this route."
                    )

        return AccessibilityAssessmentOut(
            commuter_profile=profile.value,
            compatibility_status=compatibility,  # type: ignore[arg-type]
            wheelchair_confirmed=wheelchair_confirmed,
            step_free_confirmed=step_free_confirmed,
            origin_stop_features=origin_feats,
            destination_stop_features=dest_feats,
            vehicle_features=vehicle_feats,
            warnings=warnings,
            notes=notes,
        )

    def score_journey(
        self,
        preferences: AccessibilityPreferences,
        duration_minutes: Optional[float],
        transfers: int,
        walking_distance_meters: Optional[int],
        fare: FareInfoOut,
        schedule: ScheduleEstimateOut,
        assessment: AccessibilityAssessmentOut,
    ) -> RecommendationScoreOut:
        """Compute a transparent 0-100 score using configurable profile weights."""
        profile = preferences.commuter_profile
        weights = dict(PROFILE_WEIGHTS[profile])

        # Adjust weights if explicit user flags are toggled
        if preferences.require_wheelchair_access or preferences.require_step_free:
            weights["accessibility"] = max(weights["accessibility"], 0.45)
        if preferences.avoid_transfers:
            weights["transfers"] = max(weights["transfers"], 0.25)
        if preferences.max_walking_meters is not None and preferences.max_walking_meters <= 300:
            weights["walking"] = max(weights["walking"], 0.30)

        # Normalize weights to sum to 1.0
        total_w = sum(weights.values())
        weights = {k: round(v / total_w, 3) for k, v in weights.items()}

        # Individual factor scores (0-100; None when data is unavailable)
        factor_scores: Dict[str, Optional[float]] = {}
        reasons: List[str] = []

        # 1. Duration
        if duration_minutes is not None:
            dur_score = max(0.0, min(100.0, 100.0 - (duration_minutes * 1.2)))
            factor_scores["duration"] = round(dur_score, 1)
            reasons.append(f"Estimated in-vehicle duration: {int(round(duration_minutes))} min.")
        else:
            factor_scores["duration"] = None
            reasons.append("Duration not scored because verified segment timings are unavailable.")

        # 2. Walking
        max_walk = preferences.max_walking_meters or DEFAULT_MAX_WALKING_METERS[profile]
        if walking_distance_meters is not None:
            walk_ratio = walking_distance_meters / max(max_walk, 1)
            walk_score = max(0.0, min(100.0, 100.0 - (walk_ratio * 60.0)))
            factor_scores["walking"] = round(walk_score, 1)
            if walking_distance_meters <= max_walk:
                reasons.append(
                    f"Walking distance ({walking_distance_meters} m) is within your {max_walk} m preference."
                )
            else:
                reasons.append(
                    f"Walking distance ({walking_distance_meters} m) exceeds your {max_walk} m preference."
                )
        else:
            # Direct stop-to-stop boarding (0 inter-stop transfer walk)
            factor_scores["walking"] = 85.0 if transfers == 0 else 50.0
            if transfers == 0:
                reasons.append("Direct corridor bus with zero transfer walking required.")

        # 3. Transfers
        transfer_score = max(0.0, 100.0 - (transfers * 40.0))
        if preferences.avoid_transfers and transfers > 0:
            transfer_score = max(0.0, transfer_score - 25.0)
        factor_scores["transfers"] = round(transfer_score, 1)
        if transfers == 0:
            reasons.append("No bus transfers required.")
        else:
            reasons.append(f"Requires {transfers} transfer(s).")

        # 4. Waiting time
        if schedule.schedule_available and schedule.estimated_wait_minutes is not None:
            wait_score = max(0.0, min(100.0, 100.0 - (schedule.estimated_wait_minutes * 2.5)))
            factor_scores["waiting"] = round(wait_score, 1)
            reasons.append(
                f"Approximate wait time: {schedule.estimated_wait_minutes} min (from schedule frequency)."
            )
        else:
            factor_scores["waiting"] = None

        # 5. Fare
        if fare.verified and fare.amount is not None:
            fare_score = max(0.0, min(100.0, 100.0 - (fare.amount * 1.5)))
            factor_scores["fare"] = round(fare_score, 1)
            reasons.append(f"Verified fare: {fare.display_text}.")
        else:
            factor_scores["fare"] = None
            reasons.append("Fare not scored because fare information is not verified.")

        # 6. Accessibility compatibility
        compat_score_map = {
            "VERIFIED_COMPATIBLE": 100.0,
            "PARTIAL_CONCERN": 65.0,
            "UNCONFIRMED": 40.0,
            "INCOMPATIBLE": 5.0,
        }
        acc_score = compat_score_map.get(assessment.compatibility_status, 50.0)
        # Boost slightly if sheltered boarding is preferred and verified
        if preferences.prefer_sheltered_boarding:
            orig_shelter = _feature_status(assessment.origin_stop_features, "shelter")
            if orig_shelter == AccessibilityStatus.VERIFIED_AVAILABLE.value:
                acc_score = min(100.0, acc_score + 5.0)
        factor_scores["accessibility"] = round(acc_score, 1)

        if assessment.compatibility_status == "VERIFIED_COMPATIBLE":
            reasons.append(f"Matches '{profile.value}' accessibility preferences.")
        elif assessment.compatibility_status == "UNCONFIRMED":
            reasons.append(
                "Accessibility score reduced because required accessibility attributes are unconfirmed/unknown."
            )
        elif assessment.compatibility_status == "INCOMPATIBLE":
            reasons.append(
                "Strongly penalized due to verified accessibility incompatibility."
            )
        elif assessment.compatibility_status == "PARTIAL_CONCERN":
            reasons.append("Minor accessibility preference concerns noted (see warnings).")

        # Weighted average over available factors only (never invent missing factor values)
        weighted_sum = 0.0
        used_weight = 0.0
        for key, weight in weights.items():
            fval = factor_scores.get(key)
            if fval is not None:
                weighted_sum += fval * weight
                used_weight += weight

        total_score = round(weighted_sum / used_weight, 1) if used_weight > 0 else 0.0

        return RecommendationScoreOut(
            total_score=total_score,
            weights_used=weights,
            factor_scores=factor_scores,
            reasons=reasons,
        )
