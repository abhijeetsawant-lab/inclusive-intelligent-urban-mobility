# PROJECT STATUS — Inclusive & Intelligent Urban Mobility

**Last Updated:** 2026-12-30  
**Operational Mode:** `DEMO MODE — SIMULATED MULTI-ROUTE BUS NETWORK` (`10` directed routes across `25` real GIS stops, `600` O-D pairs) + Full Verified GIS Dataset (`993` bus stops, `97` shelters, `91` matches) • Live Gemini AI (`gemini-3.5-flash-lite`) + Two-Way Voice (STT + TTS) • Zero Fabricated Verified Official Routes

---

## 1. Environment & Database Status
- **Workspace:** `c:\Users\Abhijeet\Downloads\INCLUSIVE-URBAN-MOBILITY`
- **Python:** 3.14.0 (`backend\.venv`) | **Node.js / npm:** v24.14.1 / 11.11.0
- **Operational SQLite DB (`backend/data/mobility.db`):**
  - **993** verified GIS bus stops imported from `bus_stops.geojson` (`1` malformed `FID=826` rejected)
  - **97** GIS bus shelters imported from `bus_shelters.geojson` (`2` blank placeholders `FID=56, 91` rejected)
  - **91** shelters matched via Haversine (`<= 100 m`, `77` within `50 m`) across **84** distinct stops
  - **10** simulated demo routes (`DEMO-17/18`, `DEMO-21/22`, `DEMO-31/32`, `DEMO-41/42`, `DEMO-51/52`) across **25** connected real GIS stops (**600** supported O-D combinations), seeded idempotently via `scripts/seed_demo_network.py` from `backend/data/demo_network_config.json`
  - **5** configurable distance fare slabs (`demo_fare_slabs`: `<=3 km ₹10`, `3–5 km ₹15`, `5–8 km ₹20`, `8–12 km ₹25`, `>12 km ₹30`; `PER_LEG_SUM` transfer policy)
  - **0** fabricated verified official bus routes, schedules, or fare rules

---

## 2. Implemented & Verified Features
- [x] **Multi-Route Simulated Bus Network (`DEMO_SIMULATED`):** 10 connected directed corridors built strictly on real GIS stop coordinates (`demo_pilot_services`, `demo_pilot_stops`, `demo_pilot_segments`, `demo_fare_slabs`), explicitly labelled `"Simulated transportation network for MVP demonstration. Not an official operational bus network."`.
- [x] **Any-to-Any Multi-Objective Dijkstra Planner:** Dynamically computes direct, reverse, multi-stop, and transfer journeys across all 600 O-D pairs, surfacing fastest, shortest-distance, lowest-fare, and direct options with stop-by-stop GIS Haversine distances, calculated clock timelines, transfer callouts, time breakdowns, fare slab breakdowns, and route comparison tables.
- [x] **Dynamic `Asia/Kolkata` Timetable Engine:** Computes next scheduled demo bus, waiting minutes, following bus, first/last bus, service status (before first bus, active, between departures, ended for today, reverse routes, and Mon–Sat vs. Mon–Sun non-operating day rollover), and chained leg-to-leg transfer departures.
- [x] **Live Gemini AI (`google-genai` / `gemini-3.5-flash-lite`) with 11 Backend Tools:** `search_bus_stops`, `find_journey`, `compare_journeys`, `get_route_details`, `get_stop_distances`, `calculate_fare`, `get_next_bus`, `get_bus_frequency`, `get_first_last_bus`, `get_transfer_details`, and `get_accessibility_information` — all executing real SQLite backend logic with contextual session memory, multilingual responses (English, Hindi, Marathi), and graceful `AI_UNAVAILABLE` fallback.
- [x] **Two-Way Browser Voice (Web Speech API):**
  - **Voice Input (STT):** Pulsing recording indicator, Stop Recording control, recognized-text preview banner, manual edit + manual Send (never auto-submitted) in `en-IN`, `hi-IN`, and `mr-IN`.
  - **Voice Output / Read Aloud (TTS):** Per-response `Listen`, `Pause`, `Resume`, and `Stop` controls (`window.speechSynthesis`), automatic `en-IN`/`hi-IN`/`mr-IN` detection, Markdown/JSON stripping, active utterance switching cancellation, and graceful regional-voice fallback notices.
- [x] **UI/UX Enhancements:** Timeline-style stop visualization with dynamically calculated clock times, transfer callout banners, multi-route quick presets, Recent Journeys (`localStorage`), Route Comparison summary table, multi-leg color-coded schematic Leaflet polylines with transfer hub markers, and friendly error banners (no raw technical errors).
- [x] **Accessibility Honesty:** 5 commuter profiles (`regular`, `student`, `elderly`, `limited_walking`, `wheelchair`); physical shelters never imply wheelchair accessibility, and unverified wheelchair requirements always report `UNCONFIRMED` with explicit warnings.

---

## 3. Verified Test Summary (2026-12-30)
- **Idempotent Demo Network Seed (`scripts/seed_demo_network.py`):** Verified 2 consecutive runs (`10` routes, `25` stops, `600` O-D pairs, `5` fare slabs, `0` duplicates).
- **Backend `pytest` + `HTTPX`:** `29 passed, 0 failed` (`5.45s`).
- **Frontend `Vitest`:** `5 passed, 0 failed` (`6.33s`) — including timeline/transfer rendering, TTS `Listen`/`Pause`/`Resume`/`Stop`, Markdown stripping, and EN/HI/MR locale detection.
- **Frontend TypeScript + Vite Build (`npm run build`):** `PASSED` (`1641 modules`, `0` TS errors, `5.43s`).
- **Live Multilingual Gemini E2E (`scripts/test_multiroute_gemini_live.py`):** `PASSED` across English (direct lookup, fare follow-up, next bus, Mill Corner → CIDCO direct-vs-transfer, cheapest comparison), Marathi (contextual follow-up), Hindi (CIDCO → University Gate transfer query), and verified offline/rate-limit `AI_UNAVAILABLE` graceful fallback.
- **Live Browser UI Verification (`http://127.0.0.1:5173/`):** Verified Home Dashboard, Multi-Option Comparison Table, Transfer Timeline Callout, Leaflet Polylines, and live Gemini AI Assistant with `Listen` & `Voice (EN)` controls (`0` console/UI errors).

---

## 4. Remaining Real-World Data Limitations
1. All 10 operating routes, frequencies, segment durations, and distance fare slabs are `DEMO_SIMULATED` and await official ASCDCL / Mazi Smart Bus operational route, timetable, and tariff confirmation.
2. Map route lines are explicitly labelled schematic stop-to-stop connections across verified GIS coordinates (not turn-by-turn road geometry).
3. Stop-level (seating, step-free, wheelchair pads) and vehicle-level (low-floor, ramps) accessibility remain `UNKNOWN` pending field audit; GIS shelter presence never implies wheelchair accessibility.
4. Browser TTS regional Marathi/Hindi voice availability depends on voices installed in the user's OS/browser (graceful system-voice fallback is displayed when absent).
5. Gemini Free Tier enforces a 15 requests/minute burst cap; rapid back-to-back tool-heavy chat turns can briefly trigger graceful `AI_UNAVAILABLE` fallback until the rate-limit window resets.
