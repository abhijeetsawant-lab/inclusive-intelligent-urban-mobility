# Inclusive & Intelligent Urban Mobility AI

**Smarter Journeys. More Inclusive Cities.**

An AI-powered, accessibility-aware public transportation journey planner for **Chhatrapati Sambhajinagar, Maharashtra, India**. Built on real city GIS datasets (**993** bus stops and **97** bus shelters), multi-objective Dijkstra routing across **10 connected routes** (**25** stops, **600** origin–destination pairs), honest accessibility intelligence, interactive Leaflet mapping, two-way browser voice (**English, Hindi, and Marathi**), and live **Google Gemini** (`gemini-3.5-flash-lite`) function calling across **11 backend tools**.

---

## Key Features

### 1. Multi-Route Any-to-Any Journey Planner
- **Dynamic Graph Routing:** Computes direct, reverse, sub-corridor, and multi-leg transfer journeys across **10 routes** (`Route 17`, `18`, `21`, `22`, `31`, `32`, `41`, `42`, `51`, `52`) and **25 connected GIS stops** (**600** O–D pairs) using multi-objective Dijkstra (`fastest`, `shortest`, `lowest_fare`).
- **Route Comparison:** Automatically compares multiple valid options side-by-side (**Fastest Journey**, **Lowest Fare**, **Shortest Distance**, **Fewest Transfers**).
- **Vertical Route Timeline:** Displays stop-by-stop calculated clock times, stop sequence numbers, GIS Haversine distances (`km`), inter-stop durations (`min`), and clear transfer callouts (transfer stop, connecting route, and wait time).
- **Distance-Slab Estimated Fares:** Configurable fare slabs (`<=3 km: ₹10`, `3–5 km: ₹15`, `5–8 km: ₹20`, `8–12 km: ₹25`, `>12 km: ₹30`) with transparent leg-by-leg breakdowns for transfers.
- **Dynamic IST Bus Timings:** Calculates next scheduled departure, waiting minutes, following bus, operating hours, last-service notices, and operating-day rollovers (Mon–Sun vs. Mon–Sat) in `Asia/Kolkata` time.

### 2. Live Multilingual Gemini AI & Two-Way Voice
- **Official `google-genai` SDK (`gemini-3.5-flash-lite`):** Server-side integration with **11 real backend functions** (`search_bus_stops`, `find_journey`, `compare_journeys`, `get_route_details`, `get_stop_distances`, `calculate_fare`, `get_next_bus`, `get_bus_frequency`, `get_first_last_bus`, `get_transfer_details`, `get_accessibility_information`).
- **Zero-Hallucination Design:** Gemini never queries SQLite directly and never invents routes, timings, fares, or wheelchair claims — all transit facts are computed by Python backend services.
- **Contextual Multi-Turn Memory:** Supports natural follow-ups (*"How much will it cost?"*, *"Which bus comes next?"*, *"Which is cheaper?"*, *"Explain in Marathi."*).
- **Multilingual Experience:** Supports **English**, **Hindi (`हिन्दी`)**, and **Marathi (`मराठी`)** across the UI, stop aliases, AI replies, and voice controls.
- **Two-Way Browser Voice (Web Speech API):**
  - **Voice Input (STT):** Speak in `en-IN`, `hi-IN`, or `mr-IN` into an editable preview box (manual Send — never auto-submitted).
  - **Voice Output (TTS):** Per-response **Listen**, **Pause**, **Resume**, and **Stop** controls with automatic `en-IN`/`hi-IN`/`mr-IN` detection and Markdown sanitization.
- **Graceful Fallback:** If Gemini is offline or rate-limited, the manual Journey Planner, Map, Accessibility, and Data Sources screens remain 100% functional.

### 3. Accessibility Intelligence & Data Transparency
- **5 Commuter Profiles:** Regular Commuter, Student, Senior Citizen, Limited Walking, and Wheelchair User — with customizable max walking distance, shelter preference, step-free, and transfer toggles that dynamically re-weight journey suitability scores.
- **Honest Accessibility Reporting:** Stop-level facilities (GIS shelters) and vehicle-level accessibility (ramps, low-floor buses) are tracked in separate database tables. Physical shelters never imply wheelchair accessibility — unverified attributes explicitly remain `UNKNOWN` with clear commuter warnings.
- **Data Sources & Provenance (`/data-sources`):** Clearly distinguishes **verified GIS stop & shelter coordinates** (`993` valid stops, `97` valid shelters, `91` Haversine matches `<= 100 m`, `3` rejected invalid raw features) from **configured mobility network schedules and estimated fare slabs**, which are not independently verified official ASCDCL / Mazi Smart Bus operational schedules or live GPS tracking.

### 4. Interactive GIS & Corridor Map
- Built with **Leaflet** and **OpenStreetMap** using exact WGS84 coordinates from SQLite.
- Features origin/destination/transfer markers, color-coded multi-leg schematic polylines, a **Fit to Route / Reset View** control, toggleable bus shelter & connected stop layers, and full 993-stop search.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, React Router, Leaflet, React-Leaflet, Lucide React, Browser Web Speech API |
| **Backend** | Python 3.11+, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy 2.0, SQLite (`backend/data/mobility.db`) |
| **AI / LLM** | Google Gemini API (`gemini-3.5-flash-lite`) via official `google-genai` Python SDK (11 function-calling tools + structured outputs) |
| **GIS & Algorithms** | GeoJSON (WGS84), idempotent GIS import pipeline, multi-objective state-space Dijkstra, WGS84 Haversine distance & shelter matching |
| **Testing** | Pytest, HTTPX (backend), Vitest, React Testing Library, JSDOM (frontend) |

---

## System Architecture

```text
User Browser (React + TypeScript + Leaflet + Web Speech STT/TTS)
        │  HTTP / JSON
        ▼
FastAPI Backend (:8000) ── Pydantic v2 Validation & 16 REST Endpoints
   ├── JourneyService & DemoPilotService (Multi-Objective Dijkstra, Haversine, Fare Slabs, IST Timetable)
   ├── AccessibilityEngine (5 Profiles, 6-Factor Weighted Scoring, Honest UNKNOWN Enforcement)
   └── GeminiMobilityService (google-genai SDK, 11 Backend Tools, Session Context, Offline Fallback)
        │  SQLAlchemy 2.0 ORM
        ▼
SQLite Database (backend/data/mobility.db — 18 Relational Tables)
   ├── Verified GIS Tables: stops (993), bus_shelters (97), shelter_stop_matches (91)
   ├── Configured Network Tables: demo_pilot_services (10), demo_pilot_stops (66), demo_pilot_segments (56), demo_fare_slabs (5)
   └── Official Verification Tables: routes, route_stops, schedules, fare_rules, vehicle_accessibility (reserved for official feeds)
```

---

## Project Structure

```text
INCLUSIVE-URBAN-MOBILITY/
├── backend/
│   ├── app/
│   │   ├── algorithms/       # Directed-graph routing engine (Dijkstra, duration/fare/schedule helpers)
│   │   ├── api/              # FastAPI REST endpoints & Swagger docs
│   │   ├── core/             # Environment settings & verification constants
│   │   ├── database/         # SQLAlchemy engine & session management
│   │   ├── models/           # 18 relational SQLite ORM tables
│   │   ├── schemas/          # Pydantic v2 request/response & Gemini structured schemas
│   │   ├── services/         # JourneyService, DemoPilotService, AccessibilityEngine, GeminiMobilityService
│   │   └── utils/            # Multilingual stop resolver & GIS helpers
│   ├── data/
│   │   ├── raw/              # Unmodified bus_stops.geojson & bus_shelters.geojson
│   │   ├── demo_network_config.json
│   │   ├── validation_reports/
│   │   └── mobility.db       # SQLite database
│   ├── tests/                # 29 Pytest + HTTPX automated backend tests
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/       # Layout, JourneyCard (Timeline), CorridorMap, StopAutocomplete, StatusBadge
│   │   ├── hooks/            # useLanguage, useSpeechSynthesis (TTS)
│   │   ├── i18n/             # English, Hindi, and Marathi UI translations
│   │   ├── pages/            # Dashboard, Journey Planner, AI Assistant, Map, Accessibility, Data Sources, About
│   │   ├── services/         # Typed FastAPI client (api.ts)
│   │   ├── test/             # 5 Vitest + Testing Library frontend tests
│   │   ├── types/            # TypeScript interfaces matching backend schemas
│   │   └── utils/            # Commuter-friendly route & text formatters
│   └── package.json
├── scripts/                  # GIS import, network seeder, and live Gemini verification scripts
├── docs/                     # Architecture, API docs, data dictionary, inspection, demo guide, testing report
├── .env.example              # Environment variable template (never commit .env)
├── run.ps1                   # One-command Windows launcher
└── stop.ps1                  # Clean process stopper
```

---

## Prerequisites (Windows)

- **Python 3.11+** (tested on Python 3.14.0)
- **Node.js 20+ & npm** (tested on Node v24.14.1 / npm 11.11.0)
- A **Google Gemini API Key** (optional for manual planning; required for AI Assistant)

---

## Quick Start (Windows)

### 1. Configure Environment Variables
Copy `.env.example` to `.env` in the project root and add your Gemini API key:

```powershell
Copy-Item .env.example .env
```

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

> **Security:** `.env` is git-ignored. `GEMINI_API_KEY` is loaded strictly on the backend and is never exposed to React or browser requests.

### 2. Import GIS Data & Sync Mobility Network (Idempotent)
```powershell
backend\.venv\Scripts\python.exe scripts\import_gis_data.py
backend\.venv\Scripts\python.exe scripts\seed_demo_network.py
```

### 3. Launch Backend & Frontend (Single Command)
```powershell
.\run.ps1
```

Once started, open:
- **Web Application:** http://127.0.0.1:5173/
- **Backend Health API:** http://127.0.0.1:8000/api/health
- **Interactive Swagger API Docs:** http://127.0.0.1:8000/docs

To stop both servers cleanly:
```powershell
.\stop.ps1
```

---

## Key API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/api/health` | Backend, database, stop/shelter counts, and Gemini status |
| `GET` | `/api/stops` | List GIS stops (`?demo_only=true` for 25 connected stops) |
| `GET` | `/api/stops/search?q=` | Autocomplete search across all 993 stops |
| `GET` | `/api/shelters` | List 97 imported GIS bus shelters and stop matches |
| `GET` | `/api/demo/network` | Summary of all 10 routes, 25 stops, 600 O–D pairs, and 5 fare slabs |
| `GET` | `/api/demo/next-bus` | Dynamic `Asia/Kolkata` next bus, wait time, and following departure |
| `POST` | `/api/journeys/search` | Multi-route Dijkstra search + accessibility scoring & timeline |
| `POST` | `/api/journeys/compare` | Compare journey suitability across commuter profiles |
| `GET` | `/api/accessibility` | Citywide accessibility overview & profiles |
| `GET` | `/api/stops/{stop_id}/accessibility` | Stop-level vs. separate vehicle-level accessibility features |
| `POST` | `/api/ai/chat` | Live multilingual Gemini assistant with 11 backend tools |
| `GET` | `/api/ai/health?live=true` | Check Gemini configuration and live connectivity |
| `GET` | `/api/data/status` | Full dataset provenance, GIS import audit log, and missing verification |

---

## Running Automated Tests & Build

```powershell
# Backend test suite (29 pytest + HTTPX tests)
backend\.venv\Scripts\python.exe -m pytest backend/tests -v

# Frontend test suite (5 Vitest + Testing Library tests)
npm --prefix frontend test

# Frontend TypeScript check & production build
npm --prefix frontend run build

# Live Gemini connectivity & multilingual E2E tests (requires GEMINI_API_KEY in .env)
backend\.venv\Scripts\python.exe scripts\test_gemini_connection.py
backend\.venv\Scripts\python.exe scripts\test_multiroute_gemini_live.py
```

---

## Data Transparency & Current Limitations

- **Verified GIS Data:** All 993 bus stop coordinates and 97 shelter locations are imported directly from raw Chhatrapati Sambhajinagar GeoJSON files with 91 Haversine shelter matches (`<= 100 m`).
- **Configured Mobility Network Data:** The 10 connected routes, bus timings, ride durations, and `₹10–₹30` distance fare slabs are configured in `backend/data/demo_network_config.json` (and kept in dedicated SQLite tables) to power full multi-route journey planning; they are **not** independently verified official ASCDCL / Mazi Smart Bus operational schedules or live GPS tracking.
- **Accessibility Audits Pending:** Stop-level wheelchair ramps, seating, step-free curbs, and vehicle low-floor records remain explicitly marked `UNKNOWN` until verified through field audits.

---

## Documentation

- [Project Status](PROJECT_STATUS.md)
- [Testing Report](docs/testing_report.md)
- [System Architecture](docs/architecture.md)
- [API Documentation](docs/api_documentation.md)
- [Data Dictionary](docs/data_dictionary.md)
- [Actual GIS Dataset Inspection](docs/actual_dataset_inspection.md)
- [Corridor Verification Report](docs/corridor_verification.md)
- [Demo Guide](docs/demo_guide.md)