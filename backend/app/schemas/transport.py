"""Pydantic request and response schemas for the Inclusive Urban Mobility API."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

from app.core.constants import CommuterProfile


class DataSourceOut(BaseModel):
    id: int
    name: str
    source_type: str
    reference: Optional[str] = None
    collected_at: Optional[str] = None
    verified_at: Optional[str] = None
    verification_status: str
    confidence: str
    notes: Optional[str] = None


class AccessibilityFeatureOut(BaseModel):
    feature_name: str
    feature_status: str
    verification_source: Optional[str] = None
    verified_at: Optional[str] = None
    notes: Optional[str] = None


class ShelterMatchSummaryOut(BaseModel):
    shelter_id: int
    external_shelter_id: str
    shelter_name: str
    distance_meters: float
    matching_threshold_meters: float
    matching_method: str
    shelter_present: Optional[str] = None
    foundation_present: Optional[str] = None
    verification_status: str


class StopOut(BaseModel):
    id: int
    external_stop_id: str
    name: str
    alternate_names: List[str] = Field(default_factory=list)
    latitude: float
    longitude: float
    location_description: Optional[str] = None
    verification_status: str
    confidence: str
    date_collected: Optional[str] = None
    date_verified: Optional[str] = None
    source_name: Optional[str] = None
    notes: Optional[str] = None
    sequence_numbers: Dict[str, int] = Field(default_factory=dict)
    is_pilot_candidate: bool = False
    pilot_sequence: Optional[int] = None
    matched_shelters: List[ShelterMatchSummaryOut] = Field(default_factory=list)


class BusShelterOut(BaseModel):
    id: int
    external_shelter_id: str
    fid: Optional[int] = None
    sr_no: Optional[int] = None
    name: str
    latitude: float
    longitude: float
    foundation_present: Optional[str] = None
    shelter_present: Optional[str] = None
    mupi_1: Optional[str] = None
    mupi_2: Optional[str] = None
    mupi_3: Optional[str] = None
    mupi_4: Optional[str] = None
    verification_status: str
    source_name: Optional[str] = None
    matched_stop_id: Optional[int] = None
    matched_stop_external_id: Optional[str] = None
    matched_stop_name: Optional[str] = None
    distance_meters: Optional[float] = None
    matching_threshold_meters: Optional[float] = None
    matching_method: Optional[str] = None


class PilotCorridorStopOut(BaseModel):
    candidate_sequence: int
    verification_status: str
    evidence_note: Optional[str] = None
    stop: StopOut


class PilotCorridorOut(BaseModel):
    id: int
    code: str
    name: str
    candidate_route_ref: Optional[str] = None
    mode: str
    route_membership_status: str
    notes: Optional[str] = None
    stops: List[PilotCorridorStopOut]


class ImportRunOut(BaseModel):
    id: int
    dataset_name: str
    ran_at: str
    total_features: int
    imported_count: int
    updated_count: int
    rejected_count: int
    matched_count: int
    report_path: Optional[str] = None
    status: str
    notes: Optional[str] = None


class StopAccessibilityOut(BaseModel):
    stop: StopOut
    stop_accessibility: List[AccessibilityFeatureOut]
    vehicle_accessibility_note: str = (
        "Vehicle accessibility is tracked per route separately from stop facilities."
    )
    routes_vehicle_accessibility: Dict[str, List[AccessibilityFeatureOut]] = Field(
        default_factory=dict
    )


class AccessibilityOverviewOut(BaseModel):
    city: str
    profiles: List[Dict[str, Any]]
    total_stops: int
    stops_with_matched_shelter: int
    total_shelters_imported: int
    verified_wheelchair_stops: int
    verified_step_free_stops: int
    verified_vehicle_accessibility_routes: int
    limitations: List[str]


class RouteStopOut(BaseModel):
    sequence_number: int
    direction: str
    stop: StopOut


class RouteSegmentOut(BaseModel):
    from_stop_id: int
    from_stop_name: str
    to_stop_id: int
    to_stop_name: str
    duration_minutes: Optional[float] = None
    distance_km: Optional[float] = None
    duration_source: str
    verification_status: str
    notes: Optional[str] = None


class ScheduleOut(BaseModel):
    id: int
    route_id: int
    direction: str
    first_departure: Optional[str] = None
    last_departure: Optional[str] = None
    frequency_minutes: Optional[int] = None
    service_days: Optional[str] = None
    verification_status: str
    verified_at: Optional[str] = None
    source_name: Optional[str] = None
    notes: Optional[str] = None


class RouteSummaryOut(BaseModel):
    id: int
    route_number: str
    route_name: str
    direction: str
    verification_status: str
    confidence: str
    stop_count: int
    source_name: Optional[str] = None
    date_verified: Optional[str] = None


class RouteDetailOut(RouteSummaryOut):
    stops: List[RouteStopOut]
    segments: List[RouteSegmentOut]
    schedules: List[ScheduleOut]
    vehicle_accessibility: List[AccessibilityFeatureOut]


class AccessibilityPreferences(BaseModel):
    commuter_profile: CommuterProfile = CommuterProfile.REGULAR
    max_walking_meters: Optional[int] = Field(default=None, ge=0, le=5000)
    avoid_transfers: bool = False
    require_step_free: bool = False
    require_wheelchair_access: bool = False
    prefer_sheltered_boarding: bool = False


class JourneySearchRequest(BaseModel):
    origin_stop_id: int
    destination_stop_id: int
    departure_time: Optional[str] = Field(
        default=None,
        description="Optional departure time in HH:MM (24-hour) format.",
        pattern=r"^([01]\d|2[0-3]):[0-5]\d$",
    )
    preferences: AccessibilityPreferences = Field(default_factory=AccessibilityPreferences)


class JourneyCompareRequest(BaseModel):
    origin_stop_id: int
    destination_stop_id: int
    departure_time: Optional[str] = Field(
        default=None,
        pattern=r"^([01]\d|2[0-3]):[0-5]\d$",
    )
    profiles: List[AccessibilityPreferences] = Field(min_length=1, max_length=5)


class FareInfoOut(BaseModel):
    verified: bool
    amount: Optional[float] = None
    currency: str = "INR"
    fare_type: Optional[str] = None
    applicability: Optional[str] = None
    display_text: str
    source_name: Optional[str] = None
    notes: Optional[str] = None


class ScheduleEstimateOut(BaseModel):
    schedule_available: bool
    is_live_tracking: bool = False
    estimation_basis: str
    requested_departure: Optional[str] = None
    estimated_next_departure: Optional[str] = None
    estimated_arrival: Optional[str] = None
    estimated_wait_minutes: Optional[int] = None
    first_departure: Optional[str] = None
    last_departure: Optional[str] = None
    frequency_minutes: Optional[int] = None
    service_days: Optional[str] = None
    last_service_warning: Optional[str] = None
    disclaimer: str


class AccessibilityAssessmentOut(BaseModel):
    commuter_profile: str
    compatibility_status: Literal[
        "VERIFIED_COMPATIBLE", "UNCONFIRMED", "PARTIAL_CONCERN", "INCOMPATIBLE"
    ]
    wheelchair_confirmed: bool
    step_free_confirmed: bool
    origin_stop_features: List[AccessibilityFeatureOut]
    destination_stop_features: List[AccessibilityFeatureOut]
    vehicle_features: List[AccessibilityFeatureOut]
    warnings: List[str] = Field(default_factory=list)
    notes: List[str] = Field(default_factory=list)


class RecommendationScoreOut(BaseModel):
    total_score: float
    weights_used: Dict[str, float]
    factor_scores: Dict[str, Optional[float]]
    reasons: List[str]


class StopTimelineItemOut(BaseModel):
    sequence: int
    stop: StopOut
    estimated_time_24h: Optional[str] = None
    estimated_time_12h: Optional[str] = None
    distance_from_prev_km: float = 0.0
    duration_from_prev_minutes: float = 0.0
    cumulative_distance_km: float = 0.0
    cumulative_duration_minutes: float = 0.0
    is_transfer_point: bool = False
    route_code: Optional[str] = None


class JourneyLegOut(BaseModel):
    leg_number: int
    route_code: str
    route_name: str
    direction: str
    boarding_stop: StopOut
    alighting_stop: StopOut
    stops_timeline: List[StopTimelineItemOut]
    leg_distance_km: float
    leg_duration_minutes: float
    leg_fare_inr: float
    fare_slab_label: str
    next_departure_12h: Optional[str] = None
    following_departure_12h: Optional[str] = None
    arrival_time_12h: Optional[str] = None
    waiting_minutes: Optional[int] = None
    frequency_minutes: Optional[int] = None
    first_bus_12h: Optional[str] = None
    last_bus_12h: Optional[str] = None
    operating_days: Optional[str] = None
    service_status: str = "ACTIVE"


class TransferDetailOut(BaseModel):
    transfer_stop: StopOut
    from_route: str
    to_route: str
    arrival_time_12h: Optional[str] = None
    next_departure_12h: Optional[str] = None
    transfer_wait_minutes: int


class TimeBreakdownOut(BaseModel):
    initial_wait_minutes: int = 0
    in_vehicle_minutes: float = 0.0
    transfer_wait_minutes: int = 0
    total_journey_minutes: float = 0.0


class FareBreakdownItemOut(BaseModel):
    leg_number: int
    route_code: str
    distance_km: float
    slab_label: str
    fare_inr: float


class FareBreakdownOut(BaseModel):
    currency: str = "INR"
    transfer_policy: str = "PER_LEG_SUM"
    policy_description: str = ""
    legs: List[FareBreakdownItemOut] = Field(default_factory=list)
    total_fare_inr: float = 0.0
    source_label: str = "DEMO_SIMULATED"


class JourneyOptionOut(BaseModel):
    journey_id: str
    route_id: int
    route_number: str
    route_name: str
    direction: str
    route_verification_status: str
    is_demo_simulated: bool = False
    demo_badge: Optional[str] = None
    next_demo_bus_display: Optional[str] = None
    following_demo_bus_display: Optional[str] = None
    optimization_tags: List[str] = Field(default_factory=list)
    availability_status: str = "AVAILABLE"
    origin_stop: StopOut
    destination_stop: StopOut
    ordered_stops: List[StopOut]
    intermediate_stops: List[StopOut]
    stop_count: int
    transfers: int = 0
    route_numbers_used: List[str] = Field(default_factory=list)
    legs: List[JourneyLegOut] = Field(default_factory=list)
    transfer_details: List[TransferDetailOut] = Field(default_factory=list)
    time_breakdown: Optional[TimeBreakdownOut] = None
    fare_breakdown: Optional[FareBreakdownOut] = None
    total_distance_km: Optional[float] = None
    distance_status: str
    total_duration_minutes: Optional[float] = None
    duration_source: str
    duration_status: str
    duration_display: str
    walking_distance_meters: Optional[int] = None
    walking_distance_status: str = "UNAVAILABLE"
    fare: FareInfoOut
    schedule: ScheduleEstimateOut
    accessibility: AccessibilityAssessmentOut
    recommendation: RecommendationScoreOut
    geometry_note: str = (
        "Schematic stop-to-stop corridor connection based on verified stop coordinates; "
        "not official road-snapped route geometry."
    )


class GISDemonstrationContextOut(BaseModel):
    mode: str = "GIS_PILOT_DEMONSTRATION"
    both_in_pilot_corridor: bool = False
    pilot_corridor_name: Optional[str] = None
    route_membership_status: str = "UNVERIFIED"
    straight_line_distance_km: float
    distance_disclaimer: str = (
        "Straight-line geographic distance between GIS stop coordinates only — "
        "NOT an operating bus route or road distance."
    )
    origin_accessibility: List[AccessibilityFeatureOut]
    destination_accessibility: List[AccessibilityFeatureOut]
    accessibility_warnings: List[str] = Field(default_factory=list)
    fare_status: str = "UNVERIFIED"
    fare_message: str = "Fare information not verified."
    schedule_status: str = "UNAVAILABLE"
    schedule_message: str = "No verified operating bus schedule is linked to this stop pair yet."


class JourneySearchResponse(BaseModel):
    status: Literal["OK", "NO_ROUTE_FOUND", "NO_DATA"]
    message: str
    origin_stop: Optional[StopOut] = None
    destination_stop: Optional[StopOut] = None
    journeys: List[JourneyOptionOut] = Field(default_factory=list)
    data_warnings: List[str] = Field(default_factory=list)
    gis_context: Optional[GISDemonstrationContextOut] = None


class JourneyCompareItemOut(BaseModel):
    commuter_profile: str
    preferences: AccessibilityPreferences
    top_journey: Optional[JourneyOptionOut] = None
    journey_count: int
    summary_reason: str


class JourneyCompareResponse(BaseModel):
    origin_stop: StopOut
    destination_stop: StopOut
    comparisons: List[JourneyCompareItemOut]


class ParsedTravelIntent(BaseModel):
    """Structured output schema extracted by Gemini from natural-language queries."""

    origin_text: Optional[str] = Field(
        default=None, description="Origin stop or landmark mentioned by the user, if any."
    )
    destination_text: Optional[str] = Field(
        default=None, description="Destination stop or landmark mentioned by the user, if any."
    )
    departure_time: Optional[str] = Field(
        default=None,
        description="Requested departure time normalized to 24-hour HH:MM format, if mentioned.",
    )
    language: Literal["en", "hi", "mr"] = Field(
        default="en",
        description="Detected user language: 'en' (English), 'hi' (Hindi/Hinglish), or 'mr' (Marathi).",
    )
    commuter_profile: Literal[
        "regular", "student", "elderly", "limited_walking", "wheelchair"
    ] = Field(
        default="regular",
        description="Inferred commuter profile from the user's request.",
    )
    max_walking_meters: Optional[int] = Field(
        default=None,
        description="Explicit maximum walking distance in meters if requested by the user.",
    )
    prefer_minimum_walking: bool = Field(
        default=False, description="True if user asks for minimum or less walking."
    )
    require_step_free: bool = Field(
        default=False, description="True if user requests step-free access."
    )
    require_wheelchair_access: bool = Field(
        default=False, description="True if user requests wheelchair accessibility."
    )
    prefer_sheltered_boarding: bool = Field(
        default=False, description="True if user prefers sheltered stops."
    )
    avoid_transfers: bool = Field(
        default=False, description="True if user prefers direct / no-transfer journeys."
    )
    intent_type: Literal[
        "plan_journey",
        "stop_info",
        "schedule_info",
        "fare_info",
        "accessibility_info",
        "follow_up_refinement",
        "general_help",
    ] = Field(
        default="plan_journey",
        description="High-level user intent category.",
    )


class IntentParseRequest(BaseModel):
    query: str = Field(min_length=1, max_length=1000)
    language_hint: Optional[Literal["en", "hi", "mr"]] = None


class ResolvedStopMatch(BaseModel):
    query_text: str
    status: Literal["MATCHED", "AMBIGUOUS", "NOT_FOUND"]
    matched_stop: Optional[StopOut] = None
    candidates: List[StopOut] = Field(default_factory=list)


class IntentParseResponse(BaseModel):
    ai_used: bool
    model: Optional[str] = None
    intent: Optional[ParsedTravelIntent] = None
    origin_resolution: Optional[ResolvedStopMatch] = None
    destination_resolution: Optional[ResolvedStopMatch] = None
    error: Optional[str] = None


class ChatMessageIn(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class AIChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=1500)
    session_id: Optional[str] = None
    language: Optional[Literal["en", "hi", "mr"]] = None
    history: List[ChatMessageIn] = Field(default_factory=list)


class AIChatResponse(BaseModel):
    status: Literal["OK", "CLARIFICATION_NEEDED", "AI_UNAVAILABLE"]
    session_id: str
    language: str
    reply: str
    model: Optional[str] = None
    parsed_intent: Optional[ParsedTravelIntent] = None
    function_calls_executed: List[str] = Field(default_factory=list)
    journeys: List[JourneyOptionOut] = Field(default_factory=list)
    gis_context: Optional[GISDemonstrationContextOut] = None
    clarification_stops: List[StopOut] = Field(default_factory=list)
    fallback_notice: Optional[str] = None
    error_detail: Optional[str] = None


class DataStatusOut(BaseModel):
    city: str
    state: str
    database_initialized: bool
    operational_mode: str = "GIS_PILOT_DEMONSTRATION"
    verified_stops_count: int
    total_stops_count: int
    total_shelters_count: int = 0
    matched_shelters_count: int = 0
    stops_with_shelter_match_count: int = 0
    verified_routes_count: int
    total_routes_count: int
    pilot_corridors: List[PilotCorridorOut] = Field(default_factory=list)
    corridors: List[RouteSummaryOut]
    sources: List[DataSourceOut]
    import_runs: List[ImportRunOut] = Field(default_factory=list)
    last_verified_date: Optional[str] = None
    last_import_at: Optional[str] = None
    data_quality_warnings: List[str] = Field(default_factory=list)
    missing_information: List[str] = Field(default_factory=list)
    raw_files_present: Dict[str, bool] = Field(default_factory=dict)
