export type LanguageCode = "en" | "hi" | "mr";

export type CommuterProfile =
  | "regular"
  | "student"
  | "elderly"
  | "limited_walking"
  | "wheelchair";

export interface AccessibilityFeature {
  feature_name: string;
  feature_status: "VERIFIED_AVAILABLE" | "VERIFIED_UNAVAILABLE" | "UNKNOWN" | string;
  verification_source?: string | null;
  verified_at?: string | null;
  notes?: string | null;
}

export interface ShelterMatchSummary {
  shelter_id: number;
  external_shelter_id: string;
  shelter_name: string;
  distance_meters: number;
  matching_threshold_meters: number;
  matching_method: string;
  shelter_present?: string | null;
  foundation_present?: string | null;
  verification_status: string;
}

export interface Stop {
  id: number;
  external_stop_id: string;
  name: string;
  alternate_names: string[];
  latitude: number;
  longitude: number;
  location_description?: string | null;
  verification_status: string;
  confidence: string;
  date_collected?: string | null;
  date_verified?: string | null;
  source_name?: string | null;
  notes?: string | null;
  sequence_numbers: Record<string, number>;
  is_pilot_candidate?: boolean;
  pilot_sequence?: number | null;
  matched_shelters?: ShelterMatchSummary[];
}

export interface BusShelter {
  id: number;
  external_shelter_id: string;
  fid?: number | null;
  sr_no?: number | null;
  name: string;
  latitude: number;
  longitude: number;
  foundation_present?: string | null;
  shelter_present?: string | null;
  mupi_1?: string | null;
  mupi_2?: string | null;
  mupi_3?: string | null;
  mupi_4?: string | null;
  verification_status: string;
  source_name?: string | null;
  matched_stop_id?: number | null;
  matched_stop_external_id?: string | null;
  matched_stop_name?: string | null;
  distance_meters?: number | null;
  matching_threshold_meters?: number | null;
  matching_method?: string | null;
}

export interface PilotCorridorStop {
  candidate_sequence: number;
  verification_status: string;
  evidence_note?: string | null;
  stop: Stop;
}

export interface PilotCorridor {
  id: number;
  code: string;
  name: string;
  candidate_route_ref?: string | null;
  mode: string;
  route_membership_status: string;
  notes?: string | null;
  stops: PilotCorridorStop[];
}

export interface ImportRun {
  id: number;
  dataset_name: string;
  ran_at: string;
  total_features: number;
  imported_count: number;
  updated_count: number;
  rejected_count: number;
  matched_count: number;
  report_path?: string | null;
  status: string;
  notes?: string | null;
}

export interface StopAccessibilityDetail {
  stop: Stop;
  stop_accessibility: AccessibilityFeature[];
  vehicle_accessibility_note: string;
  routes_vehicle_accessibility: Record<string, AccessibilityFeature[]>;
}

export interface AccessibilityOverview {
  city: string;
  profiles: {
    id: string;
    name: string;
    focus: string;
    default_max_walking_m: number;
  }[];
  total_stops: number;
  stops_with_matched_shelter: number;
  total_shelters_imported: number;
  verified_wheelchair_stops: number;
  verified_step_free_stops: number;
  verified_vehicle_accessibility_routes: number;
  limitations: string[];
}

export interface RouteSummary {
  id: number;
  route_number: string;
  route_name: string;
  direction: string;
  verification_status: string;
  confidence: string;
  stop_count: number;
  source_name?: string | null;
  date_verified?: string | null;
}

export interface AccessibilityPreferences {
  commuter_profile: CommuterProfile;
  max_walking_meters?: number | null;
  avoid_transfers: boolean;
  require_step_free: boolean;
  require_wheelchair_access: boolean;
  prefer_sheltered_boarding: boolean;
}

export interface FareInfo {
  verified: boolean;
  amount?: number | null;
  currency: string;
  fare_type?: string | null;
  applicability?: string | null;
  display_text: string;
  source_name?: string | null;
  notes?: string | null;
}

export interface ScheduleEstimate {
  schedule_available: boolean;
  is_live_tracking: boolean;
  estimation_basis: string;
  requested_departure?: string | null;
  estimated_next_departure?: string | null;
  estimated_arrival?: string | null;
  estimated_wait_minutes?: number | null;
  first_departure?: string | null;
  last_departure?: string | null;
  frequency_minutes?: number | null;
  service_days?: string | null;
  last_service_warning?: string | null;
  disclaimer: string;
}

export interface AccessibilityAssessment {
  commuter_profile: string;
  compatibility_status:
    | "VERIFIED_COMPATIBLE"
    | "UNCONFIRMED"
    | "PARTIAL_CONCERN"
    | "INCOMPATIBLE";
  wheelchair_confirmed: boolean;
  step_free_confirmed: boolean;
  origin_stop_features: AccessibilityFeature[];
  destination_stop_features: AccessibilityFeature[];
  vehicle_features: AccessibilityFeature[];
  warnings: string[];
  notes: string[];
}

export interface RecommendationScore {
  total_score: number;
  weights_used: Record<string, number>;
  factor_scores: Record<string, number | null>;
  reasons: string[];
}

export interface StopTimelineItem {
  sequence: number;
  stop: Stop;
  estimated_time_24h?: string | null;
  estimated_time_12h?: string | null;
  distance_from_prev_km: number;
  duration_from_prev_minutes: number;
  cumulative_distance_km: number;
  cumulative_duration_minutes: number;
  is_transfer_point: boolean;
  route_code?: string | null;
}

export interface JourneyLeg {
  leg_number: number;
  route_code: string;
  route_name: string;
  direction: string;
  boarding_stop: Stop;
  alighting_stop: Stop;
  stops_timeline: StopTimelineItem[];
  leg_distance_km: number;
  leg_duration_minutes: number;
  leg_fare_inr: number;
  fare_slab_label: string;
  next_departure_12h?: string | null;
  following_departure_12h?: string | null;
  arrival_time_12h?: string | null;
  waiting_minutes?: number | null;
  frequency_minutes?: number | null;
  first_bus_12h?: string | null;
  last_bus_12h?: string | null;
  operating_days?: string | null;
  service_status: string;
}

export interface TransferDetail {
  transfer_stop: Stop;
  from_route: string;
  to_route: string;
  arrival_time_12h?: string | null;
  next_departure_12h?: string | null;
  transfer_wait_minutes: number;
}

export interface TimeBreakdown {
  initial_wait_minutes: number;
  in_vehicle_minutes: number;
  transfer_wait_minutes: number;
  total_journey_minutes: number;
}

export interface FareBreakdownItem {
  leg_number: number;
  route_code: string;
  distance_km: number;
  slab_label: string;
  fare_inr: number;
}

export interface FareBreakdown {
  currency: string;
  transfer_policy: string;
  policy_description: string;
  legs: FareBreakdownItem[];
  total_fare_inr: number;
  source_label: string;
}

export interface JourneyOption {
  journey_id: string;
  route_id: number;
  route_number: string;
  route_name: string;
  direction: string;
  route_verification_status: string;
  is_demo_simulated?: boolean;
  demo_badge?: string | null;
  next_demo_bus_display?: string | null;
  following_demo_bus_display?: string | null;
  optimization_tags?: string[];
  availability_status?: string;
  origin_stop: Stop;
  destination_stop: Stop;
  ordered_stops: Stop[];
  intermediate_stops: Stop[];
  stop_count: number;
  transfers: number;
  route_numbers_used?: string[];
  legs?: JourneyLeg[];
  transfer_details?: TransferDetail[];
  time_breakdown?: TimeBreakdown | null;
  fare_breakdown?: FareBreakdown | null;
  total_distance_km?: number | null;
  distance_status: string;
  total_duration_minutes?: number | null;
  duration_source: string;
  duration_status: string;
  duration_display: string;
  walking_distance_meters?: number | null;
  walking_distance_status: string;
  fare: FareInfo;
  schedule: ScheduleEstimate;
  accessibility: AccessibilityAssessment;
  recommendation: RecommendationScore;
  geometry_note: string;
}

export interface GISDemonstrationContext {
  mode: string;
  both_in_pilot_corridor: boolean;
  pilot_corridor_name?: string | null;
  route_membership_status: string;
  straight_line_distance_km: number;
  distance_disclaimer: string;
  origin_accessibility: AccessibilityFeature[];
  destination_accessibility: AccessibilityFeature[];
  accessibility_warnings: string[];
  fare_status: string;
  fare_message: string;
  schedule_status: string;
  schedule_message: string;
}

export interface JourneySearchResponse {
  status: "OK" | "NO_ROUTE_FOUND" | "NO_DATA";
  message: string;
  origin_stop?: Stop | null;
  destination_stop?: Stop | null;
  journeys: JourneyOption[];
  data_warnings: string[];
  gis_context?: GISDemonstrationContext | null;
}

export interface ChatMessage {
  role: "user" | "assistant";
  content: string;
}

export interface AIChatResponse {
  status: "OK" | "CLARIFICATION_NEEDED" | "AI_UNAVAILABLE";
  session_id: string;
  language: string;
  reply: string;
  model?: string | null;
  function_calls_executed: string[];
  journeys: JourneyOption[];
  gis_context?: GISDemonstrationContext | null;
  clarification_stops: Stop[];
  fallback_notice?: string | null;
  error_detail?: string | null;
}

export interface AIHealthResponse {
  configured: boolean;
  live_checked?: boolean;
  connected?: boolean | null;
  model: string;
  message: string;
}

export interface DataSource {
  id: number;
  name: string;
  source_type: string;
  reference?: string | null;
  collected_at?: string | null;
  verified_at?: string | null;
  verification_status: string;
  confidence: string;
  notes?: string | null;
}

export interface DataStatus {
  city: string;
  state: string;
  database_initialized: boolean;
  operational_mode?: string;
  verified_stops_count: number;
  total_stops_count: number;
  total_shelters_count?: number;
  matched_shelters_count?: number;
  stops_with_shelter_match_count?: number;
  verified_routes_count: number;
  total_routes_count: number;
  pilot_corridors?: PilotCorridor[];
  corridors: RouteSummary[];
  sources: DataSource[];
  import_runs?: ImportRun[];
  last_verified_date?: string | null;
  last_import_at?: string | null;
  data_quality_warnings: string[];
  missing_information: string[];
  raw_files_present: Record<string, boolean>;
}

export interface DemoNextBus {
  route_id: string;
  route_name: string;
  direction?: string;
  source_label: string;
  badge_text: string;
  is_simulated: boolean;
  current_time_ist: string;
  current_time_12h: string;
  next_departure_24h: string;
  next_departure_12h: string;
  next_departure_display: string;
  following_departure_24h?: string | null;
  following_departure_12h?: string | null;
  estimated_arrival_12h: string;
  minutes_remaining: number;
  service_status?: string;
  is_tomorrow?: boolean;
  frequency_minutes: number;
  first_departure_12h: string;
  last_departure_12h: string;
  operating_days: string;
  disclaimer: string;
}

export interface DemoFareSlab {
  min_km: number;
  max_km: number | null;
  fare_inr: number;
  label: string;
}

export interface DemoRouteSummary {
  route_id: string;
  route_name: string;
  direction: string;
  stop_count: number;
  total_distance_km: number;
  estimated_duration_minutes: number;
  frequency_minutes: number;
  first_departure: string;
  first_departure_12h: string;
  last_departure: string;
  last_departure_12h: string;
  operating_days: string;
  next_bus_display: string;
  following_bus_12h?: string | null;
  service_status: string;
  stops: Stop[];
  source_label: string;
}

export interface DemoNetworkSummary {
  network_name: string;
  source_label: string;
  badge_text: string;
  disclaimer: string;
  route_count: number;
  connected_stops_count: number;
  supported_od_combinations: number;
  fare_slabs: DemoFareSlab[];
  routes: DemoRouteSummary[];
}

export interface BackendHealth {
  status: string;
  service: string;
  version: string;
  city: string;
  operational_mode?: string;
  database_connected: boolean;
  stops_loaded: number;
  shelters_loaded?: number;
  routes_loaded: number;
  gemini_configured: boolean;
  gemini_model: string;
}
