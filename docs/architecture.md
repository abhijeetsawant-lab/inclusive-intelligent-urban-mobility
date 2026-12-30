# System Architecture — Inclusive Urban Mobility AI

## High-Level Architecture
1. **GIS & Transport Data Pipeline (`scripts/`)**
   - `inspect_geojson.py`: Non-destructive inspection of `backend/data/raw/bus_stops.geojson` (`994` features) and `bus_shelters.geojson` (`99` features) producing `backend/data/validation_reports/geojson_inspection_report.json`.
   - `import_gis_data.py`: Idempotent GIS importer into SQLite (`backend/data/mobility.db`) that imports `993` valid bus stops (rejects `1` malformed), imports `97` valid shelters (rejects `2` invalid placeholders), matches shelters to nearest bus stops via Haversine distance (`<= 100 m`, `91` matches across `84` stops), registers the 6-stop candidate pilot corridor strictly in `GIS_PILOT_DEMONSTRATION` mode (`UNVERIFIED`), logs `ImportRun` audits, and outputs `backend/data/validation_reports/gis_import_report.json`.
   - `validate_dataset.py` & `import_transport_data.py`: Validation-gated importer ready for verified operating routes, schedules, fares, and accessibility audits once confirmed.
2. **Relational Storage (`backend/app/models/transport.py`)**
   - 14 normalized SQLAlchemy tables with foreign keys, check constraints, and unique constraints (`data_sources`, `stops`, `bus_shelters`, `shelter_stop_matches`, `pilot_corridors`, `pilot_corridor_stops`, `import_runs`, `routes`, `route_stops`, `route_segments`, `schedules`, `fare_rules`, `accessibility_features`, `vehicle_accessibility`).
3. **Core Engines (`backend/app/algorithms/` & `backend/app/services/`)**
   - `CorridorRoutingEngine`: Directed-graph Dijkstra shortest-path engine supporting both direct single-route journeys and multi-route transfer journeys where verified interchange stops exist, plus honest `GIS_PILOT_DEMONSTRATION` responses when no verified routes exist yet.
   - `AccessibilityEngine`: Separate stop-level vs. vehicle-level evaluation across 5 commuter profiles (`regular`, `student`, `elderly`, `limited_walking`, `wheelchair`) with configurable scoring weights and mandatory `"Wheelchair accessibility information has not been verified."` alerts when data is `UNKNOWN`.
   - `GeminiMobilityService`: Official `google-genai` SDK (`gemini-3.5-flash-lite`) supporting structured intent parsing and 5 real backend function calls (`search_journeys`, `get_stop_information`, `get_route_schedule`, `calculate_journey_fare`, `check_accessibility`) with session memory and zero-fabrication fallback.
4. **REST API (`backend/app/api/routes.py`)**
   - FastAPI + Pydantic v2 endpoints (`/api/*` plus compatibility aliases `/health`, `/stops`, `/stops/search`, `/routes`, `/journeys/search`, `/assistant/chat`, `/accessibility`, `/data-sources`) with OpenAPI Swagger docs at `/docs`.
5. **Frontend (`frontend/src/`)**
   - 7-screen React 18 + TypeScript + Vite + Tailwind CSS + React Router + Leaflet/OpenStreetMap web application (`Home Dashboard`, `Journey Planner`, `AI Mobility Assistant`, `GIS & Corridor Map`, `Accessibility`, `Data Sources`, `About`) with live autocomplete across all 993 GIS stops and independent EN / हिन्दी / मराठी switching.
