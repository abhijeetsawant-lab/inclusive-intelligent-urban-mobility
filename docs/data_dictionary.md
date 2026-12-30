# Data Dictionary — Inclusive Urban Mobility AI

**Database Engine:** SQLite (`backend/data/mobility.db`) managed via SQLAlchemy 2.x ORM (`backend/app/models/transport.py`).

## Verification & Trust States
- `VERIFIED`: Independently verified record (e.g., valid GIS WGS84 stop coordinates).
- `SOURCE_REPORTED`: Directly reported by an imported source dataset (e.g., GIS shelter record or spatial match).
- `ESTIMATED`: Computed approximation (explicitly disclaimed).
- `UNVERIFIED`: Identified candidate or pending verification (e.g., candidate pilot corridor route membership, unconfirmed fare).
- `VERIFIED_UNAVAILABLE`: Confirmed absent.
- `UNKNOWN`: Missing or unrecorded attribute (never inferred as available or unavailable).

## Core Tables

| Table | Purpose | Key Columns |
|---|---|---|
| `data_sources` | Provenance registry for every GIS/transport dataset | `id`, `name`, `source_type`, `reference`, `collected_at`, `verified_at`, `verification_status`, `confidence`, `notes` |
| `stops` | Imported GIS bus stop locations (`993` valid rows) | `id`, `external_stop_id` (`BusStopID`, unique), `name` (`Bus_Stop_N`), `alternate_names`, `latitude`, `longitude`, `verification_status`, `source_id` |
| `bus_shelters` | Physical GIS bus shelter structures (`97` valid rows) | `id`, `external_shelter_id` (`SH_FID_*`), `fid`, `sr_no`, `name`, `latitude`, `longitude`, `foundation_present`, `shelter_present`, `mupi_1..4`, `verification_status`, `source_id` |
| `shelter_stop_matches` | Geographic distance matches (`91` matched shelters ≤ 100 m) | `id`, `shelter_id` (unique FK), `stop_id` (FK), `distance_meters`, `matching_threshold_meters`, `matching_method` (`HAVERSINE_NEAREST_STOP`), `verification_status`, `source_id` |
| `pilot_corridors` | Configurable candidate pilot corridors (separated from verified routes) | `id`, `code`, `name`, `candidate_route_ref`, `mode` (`GIS_PILOT_DEMONSTRATION`), `route_membership_status` (`UNVERIFIED`), `notes` |
| `pilot_corridor_stops` | Candidate stop ordering within a pilot corridor (`6` stops linked) | `id`, `corridor_id`, `stop_id`, `candidate_sequence`, `evidence_note`, `verification_status` |
| `import_runs` | Repeatable GIS import audit log | `id`, `dataset_name`, `ran_at`, `total_features`, `imported_count`, `updated_count`, `rejected_count`, `matched_count`, `report_path`, `status` |
| `routes` | Verified operating bus routes (currently `0` rows awaiting verification) | `id`, `route_number`, `route_name`, `direction`, `verification_status`, `source_id` |
| `route_stops` | Ordered contiguous stop membership per verified route | `id`, `route_id`, `stop_id`, `sequence_number`, `direction` |
| `route_segments` | Directed segment travel times & distances | `id`, `route_id`, `from_stop_id`, `to_stop_id`, `duration_minutes`, `distance_km`, `duration_source`, `verification_status` |
| `schedules` | Verified operating hours & frequencies (never live tracking) | `id`, `route_id`, `direction`, `first_departure`, `last_departure`, `frequency_minutes`, `service_days`, `verification_status` |
| `fare_rules` | Verified route-specific fare rules | `id`, `route_id`, `fare_type`, `fare_amount`, `currency`, `applicability`, `min_stops`, `max_stops`, `verification_status` |
| `accessibility_features` | Stop-level accessibility (`shelter`, `seating`, `step_free_access`, `wheelchair_boarding_area`, `lighting`, `tactile_paving`) | `id`, `stop_id`, `feature_name`, `feature_status`, `verification_source`, `verified_at` |
| `vehicle_accessibility` | Vehicle-level accessibility tracked strictly separately from stops | `id`, `route_id`, `feature_name`, `feature_status`, `verification_source`, `verified_at` |
