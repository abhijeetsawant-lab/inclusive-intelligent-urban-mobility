# IMPLEMENTATION PLAN — Inclusive & Intelligent Urban Mobility

**Target City:** Chhatrapati Sambhajinagar, Maharashtra, India  
**MVP Scope:** Single verified city bus corridor (5–6 consecutive verified stops), dynamic database-driven routing, accessibility-aware recommendations, interactive Leaflet map, and real Gemini AI assistant (English, Hindi, Marathi).

---

## Phase 1: Project Foundation
**Tasks:**
- Inspect environment (Python 3.14, Node 24, npm 11, Git).
- Initialize Git repository, `.gitignore`, `.env.example`, and folder layout.
- Scaffold FastAPI backend with SQLite/SQLAlchemy configuration and `/api/health`.
- Scaffold React + Vite + TypeScript + Tailwind CSS frontend with React Router and Leaflet.
- Create Windows `run.ps1` and `stop.ps1` startup scripts and `README.md`.

**Completion Criteria:**
- Backend starts cleanly on `http://127.0.0.1:8000` and serves `/api/health` and Swagger docs.
- Frontend starts cleanly on `http://localhost:5173` and communicates with backend.
- No startup errors; zero hardcoded operational journey data.

---

## Phase 2: Transportation Data Inspection & Database
**Tasks:**
- Create `backend/data/raw/`, `backend/data/processed/`, `backend/data/validation_reports/`.
- Implement `scripts/inspect_geojson.py` to inspect `bus_stops.geojson` and `bus_shelters.geojson` (feature extraction, duplicate detection, malformed coordinate detection, shelter inspection, JSON validation report).
- Implement `scripts/validate_dataset.py` to validate processed CSVs (`stops.csv`, `routes.csv`, `route_stops.csv`, `route_segments.csv`, `schedules.csv`, `fare_rules.csv`, `accessibility.csv`, `sources_metadata.json`).
- Implement `scripts/import_transport_data.py` with idempotent validation, provenance preservation, and verified-record protection.
- Build relational SQLAlchemy schema (`DataSources`, `Stops`, `Routes`, `RouteStops`, `RouteSegments`, `Schedules`, `FareRules`, `AccessibilityFeatures`, `VehicleAccessibility`).
- **User Dependency:** Receive `bus_stops.geojson`, `bus_shelters.geojson`, and verified corridor/sequence/direction/timetable/fare/accessibility data.

**Completion Criteria:**
- Raw GeoJSON files inspected and validation reports generated.
- 5–6 consecutive stops from one verified operating corridor selected and approved.
- Clean processed CSVs imported cleanly into SQLite with full provenance.
- Zero fabricated operational records.

---

## Phase 3: Graph-Based Route Calculation Engine
**Tasks:**
- Implement directed graph routing engine (`backend/app/algorithms/routing.py`) using ordered verified route edges and Dijkstra shortest-path traversal.
- Compute origin, destination, intermediate stops, ordered sequence, direction, distance, duration (strict priority: verified stop-to-stop → verified timetable-derived → explicitly labelled estimate → unavailable), verified fares (or `"Fare information not verified."`), and schedule estimates with last-service warnings.
- Handle all error cases (invalid stops, identical stops, invalid direction, missing routes/segments/fares/schedules/timings).

**Completion Criteria:**
- Verified against multiple stop pairs (1→5, 2→6, 1→6, 3→5) and all error conditions via automated pytest suite.

---

## Phase 4: Accessibility Intelligence Engine
**Tasks:**
- Implement commuter profiles (`regular`, `student`, `elderly`, `limited_walking`, `wheelchair`) and custom preferences (max walking distance, transfer preference, step-free, wheelchair, sheltered boarding).
- Keep stop accessibility and vehicle accessibility strictly separated; preserve `VERIFIED_AVAILABLE`, `VERIFIED_UNAVAILABLE`, `UNKNOWN`.
- Implement configurable weighted recommendation scoring with transparent human-readable reasons and mandatory unverified-accessibility warnings.

**Completion Criteria:**
- Different commuter profiles measurably affect scoring/ranking and warnings.
- Unknown accessibility never converts to verified accessibility.

---

## Phase 5: Gemini AI Integration
**Tasks:**
- Implement `backend/app/services/gemini_service.py` using official `google-genai` SDK.
- Structured output intent extraction (`response_mime_type="application/json"`, `response_schema=ParsedTravelIntent`).
- Function calling wired to real backend services: `search_journeys`, `get_stop_information`, `get_route_schedule`, `calculate_journey_fare`, `check_accessibility`.
- Multi-turn session history handling, multilingual responses (English, Hindi, Marathi), and graceful fallback on API/key/network failure.
- Implement `scripts/test_gemini.py` for real live API verification once `GEMINI_API_KEY` is provided in `.env`.

**Completion Criteria:**
- Real Gemini API call passes via `scripts/test_gemini.py` and `/api/ai/health`.
- English, Hindi, and Marathi queries execute real backend functions and return grounded answers.
- Failure modes preserve manual journey planning without fabricated responses.

---

## Phase 6: Interactive Map Integration
**Tasks:**
- Build Leaflet / React-Leaflet map component using OpenStreetMap tiles with proper attribution.
- Render actual database stop coordinates, sequence badges, origin/destination highlighting, stop info popups, and clearly labelled schematic corridor connections (never misrepresenting straight-line segments as road geometry).

**Completion Criteria:**
- Displayed markers match exact database coordinates and journey state.

---

## Phase 7: Full Frontend Integration
**Tasks:**
- Implement all 6 screens:
  1. Journey Planner (`/`)
  2. AI Journey Assistant (`/assistant`)
  3. Journey Results (integrated into planner + dedicated detail view)
  4. Interactive Map (`/map` + synchronized map panel)
  5. Accessibility Information (`/accessibility`)
  6. Data Reliability & Sources (`/data-sources`)
- Implement English, Hindi, and Marathi UI language switching, WCAG-aware contrast, keyboard navigation, responsive layout, empty/loading/error states.

**Completion Criteria:**
- Every button triggers real backend APIs; empty dataset and offline backend/AI states are handled cleanly.

---

## Phase 8: Automated & End-to-End Verification
**Tasks:**
- Execute full backend `pytest` + `httpx` integration test suite (using isolated synthetic fixtures separate from operational DB).
- Execute frontend Vitest + Testing Library tests and TypeScript production build (`npm run build`).
- Verify `run.ps1` / `stop.ps1` startup on Windows.
- Execute all 18 E2E test cases once real GeoJSON/corridor data and `GEMINI_API_KEY` are supplied.
- Produce `docs/testing_report.md` with actual observed test outputs.
