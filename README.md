# Inclusive Urban Mobility AI

**Smarter Journeys. More Inclusive Cities.**

An AI-powered, accessibility-aware public transportation journey-planning platform for **Chhatrapati Sambhajinagar, Maharashtra, India** — powered by real city GIS datasets (`993` bus stops & `97` bus shelters), Dijkstra shortest-path routing, transparent data trust states, interactive Leaflet mapping, and live multilingual Google Gemini function calling (`gemini-3.5-flash-lite`).

---

## Core Engineering Guarantees

- **Real GIS Data, Zero Fabricated Transit Records:** `993` valid GIS bus stops and `97` valid GIS shelters are imported idempotently into SQLite (`backend/data/mobility.db`) with `91` Haversine shelter-to-stop matches (`<= 100 m`). Unverified bus routes, timetables, fares, and wheelchair claims are **never invented**.
- **Explicit Data Trust Engine:** Every record carries clear states (`VERIFIED`, `SOURCE_REPORTED`, `ESTIMATED`, `UNVERIFIED`, `VERIFIED_UNAVAILABLE`, `UNKNOWN`). The UI clearly distinguishes **GIS Pilot Demonstration Mode** from **Verified Operational Bus Service**.
- **Separate Stop vs. Vehicle Accessibility:** Bus shelters never imply wheelchair accessibility, ramps, seating, or tactile paving. Missing wheelchair evidence explicitly displays: *"Wheelchair accessibility information has not been verified."*
- **Live Multilingual Gemini AI (`google-genai`):** Uses `gemini-3.5-flash-lite` on the backend with real function calling (`search_journeys`, `get_stop_information`, `get_route_schedule`, `calculate_journey_fare`, `check_accessibility`) in **English**, **Hindi**, and **Marathi**, with automatic graceful fallback to the manual planner.
- **Strict Secret Protection:** `GEMINI_API_KEY` is read strictly server-side from `.env` and never exposed to React, logs, or Git.

---

## Prerequisites (Windows)

- Python 3.11+ (verified on Python 3.14.0)
- Node.js 20+ and npm (verified on Node v24.14.1, npm 11.11.0)

---

## Quick Start (Windows)

### 1. Configure `.env`
Copy `.env.example` to `.env` and set your Gemini API key:
```powershell
Copy-Item .env.example .env
```
```env
GEMINI_API_KEY=your_real_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash-lite
```

### 2. Import GIS Data (Repeatable & Idempotent)
```powershell
backend\.venv\Scripts\python.exe scripts\import_gis_data.py
```

### 3. Launch Both Backend & Frontend (Single Command)
```powershell
.\run.ps1
```
- **Frontend UI:** `http://127.0.0.1:5173`
- **Backend API:** `http://127.0.0.1:8000/api/health`
- **Swagger Docs:** `http://127.0.0.1:8000/docs`

Stop both servers cleanly:
```powershell
.\stop.ps1
```

---

## Running Verification & Automated Tests

```powershell
# Backend unit & API integration tests (18 tests)
backend\.venv\Scripts\python.exe -m pytest -v

# Frontend tests (4 tests) & TypeScript production build
npm --prefix frontend test
npm --prefix frontend run build

# Live Gemini connectivity & multilingual E2E function-calling tests
backend\.venv\Scripts\python.exe scripts\test_gemini_connection.py
backend\.venv\Scripts\python.exe scripts\test_gemini_e2e.py
```

---

## Documentation
- [Hackathon Demo Guide](docs/demo_guide.md)
- [Project Status](PROJECT_STATUS.md)
- [Testing Report](docs/testing_report.md)
- [System Architecture](docs/architecture.md)
- [Data Dictionary](docs/data_dictionary.md)
- [API Documentation](docs/api_documentation.md)
- [Actual GIS Dataset Inspection](docs/actual_dataset_inspection.md)
- [Corridor Verification Report](docs/corridor_verification.md)
