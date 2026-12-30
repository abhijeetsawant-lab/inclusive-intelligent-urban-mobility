# Testing Report — Inclusive & Intelligent Urban Mobility (Master Upgrade)

**Execution Date:** 2026-12-30  
**Environment:** Windows • Python 3.14.0 (`backend\.venv`) • Node.js v24.14.1 • SQLite (`backend/data/mobility.db`) • Gemini API (`gemini-3.5-flash-lite`)

---

## 1. Automated Backend Suite (`pytest`)
- **Command:** `backend\.venv\Scripts\python.exe -m pytest backend/tests -v`
- **Result:** **29 passed, 0 failed** (`5.45s`)
- **Coverage Verified:**
  - `test_demo_pilot.py`:
    - Idempotent multi-route seeding (`10` routes, `25` stops, `600` O-D pairs, `5` fare slabs)
    - Timetable states: before first bus (`06:15`), active/between departures (`08:05`, `14:21`), after last bus (`21:15` → tomorrow `07:00`), reverse direction (`DEMO-18`), and non-operating weekday (`DEMO-41` Mon–Sat tested on Sunday `2026-12-27` → `NON_OPERATING_DAY`)
    - Every configurable fare slab (`0.5 km ₹10`, `3.0 km ₹10`, `4.26 km ₹15`, `6.24 km ₹20`, `9.5 km ₹25`, `13.8 km ₹30`) + transfer leg sum breakdown
    - Direct (`Mill Corner → University Gate`), reverse (`University Gate → Mill Corner`), sub-corridor (`Barapulla Gate → University Gate`, `University Gate → Laxmi Colony`), multi-option (`Mill Corner → CIDCO Bus Stand`: both direct `DEMO-41` and 1-transfer `DEMO-22 → DEMO-31`), transfer (`CIDCO → University Gate`), and unconnected GIS stop (`NO_ROUTE_FOUND`)
    - Honest wheelchair accessibility (`wheelchair_confirmed=False`, `compatibility_status="UNCONFIRMED"`)
    - All **11 Gemini backend tools** executed directly against SQLite (`search_bus_stops`, `find_journey`, `compare_journeys`, `get_route_details`, `get_stop_distances`, `calculate_fare`, `get_next_bus`, `get_bus_frequency`, `get_first_last_bus`, `get_transfer_details`, `get_accessibility_information`)
    - REST endpoints (`GET /api/demo/network`, `GET /api/demo/routes/DEMO-17`, `GET /api/demo/next-bus`, `GET /api/stops?demo_only=true`)
  - `test_gis_and_transfers.py`: GIS import idempotency, malformed feature rejection, Haversine shelter matching, Dijkstra multi-route transfers, search & accessibility endpoints
  - `test_routing_and_accessibility.py`: Multiple O-D pairs, unverified reverse direction rejection, same/invalid stop handling, missing fare/schedule honesty, last-service warnings, profile scoring
  - `test_api_and_gemini.py`: Empty DB safety, missing API key zero-fabrication fallback, Gemini function-calling wiring
  - `test_data_pipeline.py`: GeoJSON inspector & dataset validator

---

## 2. Automated Frontend Suite (`Vitest`) & Production Build
- **Command:** `npm.cmd --prefix frontend test`
- **Result:** **5 passed, 0 failed** (`6.33s`)
  - Home Dashboard real GIS KPIs (`993` stops, `97` shelters, `10 Routes`), multi-route badges, and EN / हिन्दी / मराठी UI switching
  - Journey Planner multi-leg timeline (`08:45 AM` → `09:38 AM`), transfer callout (`Transfer at MILL CORNER: Switch from DEMO-42 → DEMO-17`), demonstration fare breakdown (`₹30`), and honest wheelchair warning
  - AI Assistant two-way voice controls: STT microphone button + mocked `window.speechSynthesis` TTS (`Listen` strips Markdown & formats `₹10`, `Pause`, `Resume`, `Stop`)
  - Speech sanitizer (`sanitizeTextForSpeech`) and locale detector (`detectSpeechLocale` → `en-IN`, `hi-IN`, `mr-IN`)
  - About page navigation
- **Production Build Command:** `npm.cmd --prefix frontend run build` (`tsc -b && vite build`)
- **Build Result:** **PASSED** (`1641 modules`, `0` TypeScript errors, built in `5.43s`, bundle `dist/assets/index-CP_RCxr-.js` `472.72 kB` / gzip `136.62 kB`).

---

## 3. Live Real Gemini API E2E Verification (`gemini-3.5-flash-lite`)
- **Command:** `backend\.venv\Scripts\python.exe scripts/test_multiroute_gemini_live.py` (and `--hindi-only`)
- **Result:** **ALL LIVE MULTILINGUAL CHECKS PASSED** (real Google Gemini API calls, never mocked, zero API key exposure):
  - **English Journey Lookup** (`"How can I reach University Gate from Mill Corner?"`): `OK` • Tools: `compare_journeys`, `get_next_bus`, `calculate_fare`
  - **English Follow-Up Fare** (`"How much will it cost?"`): `OK` • Tools: `calculate_fare`
  - **English Follow-Up Next Bus** (`"Which bus comes next?"`): `OK` • Tools: `get_next_bus`
  - **Marathi Contextual Switch** (`"Explain in Marathi."`): `OK` • Natural Marathi response retaining full Mill Corner → University Gate context with DEMO MODE notice
  - **English Direct vs. Transfer** (`"Can I go directly from Mill Corner to CIDCO without changing buses?"`): `OK` • Tools: `get_transfer_details`, `search_bus_stops` • Confirmed Direct `DEMO-41` (`6.24 km`)
  - **English Cheapest Comparison** (`"Which option is cheaper?"`): `OK` • Tools: `compare_journeys` • Identified `DEMO-41` (`₹20`) as cheapest
  - **Hindi Transfer Query** (`"मुझे CIDCO से University Gate जाने के लिए बस रूट और किराया बताइए।"`): `OK` • Tools: `find_journey`, `calculate_fare`, `search_bus_stops` • Grounded Hindi transfer response
  - **Offline / Rate-Limit Resilience:** Verified clean `AI_UNAVAILABLE` fallback both when network is offline and on Gemini Free Tier 15 RPM burst exhaustion — never fabricates a response or exposes raw tracebacks.

---

## 4. Live Browser UI Verification (`http://127.0.0.1:5173/`)
- Verified against running FastAPI (`http://127.0.0.1:8000`) and Vite (`http://127.0.0.1:5173/`) servers with zero console/runtime errors:
  - **Home Dashboard:** Real KPIs (`993` stops, `97` shelters, `91` matches, `10 Routes`, `25 Stops • 600 O-D Pairs`, `0` fabricated verified routes) and fare slabs (`₹10–₹30`).
  - **Journey Planner (`Mill Corner → CIDCO Bus Stand`):** Rendered 2-option comparison table (`DEMO-41` Direct `₹20` vs. `DEMO-22 → DEMO-31` 1-transfer `₹30`), stop-by-stop clock timeline, fare breakdown, and Leaflet polyline.
  - **Journey Planner (`CIDCO → University Gate`):** Rendered 1-transfer option (`DEMO-42 → DEMO-17`, `7.9 km`, `₹30`) with amber `"Transfer at MILL CORNER: Switch from DEMO-42 → DEMO-17"` callout and 2-transfer alternative (`DEMO-32 → DEMO-21 → DEMO-17`, `₹40`).
  - **AI Assistant (`How can I reach University Gate from Mill Corner?`):** Rendered live `gemini-3.5-flash-lite` response, `Listen` TTS button (`Voice: en-IN`), `Backend tools called: find_journey`, embedded `DEMO-17` JourneyCard, and `Voice (EN)` microphone input button.
