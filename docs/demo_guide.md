# Hackathon Demonstration Guide — Inclusive Urban Mobility AI

## Pre-Demo Launch (Single Command on Windows)
```powershell
.\run.ps1
```
- **Frontend UI:** `http://127.0.0.1:5173`
- **Backend API:** `http://127.0.0.1:8000/api/health`
- **FastAPI Swagger Docs:** `http://127.0.0.1:8000/docs`

Stop both servers cleanly after the demo:
```powershell
.\stop.ps1
```

---

## Step-by-Step Live Demonstration Script (5 Minutes)

### Step 1: Home Dashboard (`http://127.0.0.1:5173/`)
1. Point out the **GIS PILOT DEMONSTRATION MODE** badge and real live metrics loaded directly from SQLite:
   - **993** verified GIS bus stops (`1` malformed record cleanly rejected)
   - **97** GIS bus shelters (`2` blank placeholders cleanly rejected; **91** matched within 100 m to **84** stops)
   - **6** candidate pilot stops (`Mill Corner → University Gate`, explicitly badged `Route Unverified`)
   - **0** fabricated bus routes
2. Toggle the top-right language switcher (**EN / हिन्दी / मराठी**) to demonstrate native inclusive localization that works even without AI.

### Step 2: Interactive GIS & Corridor Map (`/map`)
1. Show the 6 candidate pilot stops plotted at exact WGS84 coordinates alongside the **97 amber bus shelter markers**.
2. Click **#1 MILL CORNER** to show its popup: exact `BusStopID #3624`, matched shelter **`Mill Corner towards Barapulla (19.8 m)`**, and explicit `Wheelchair access: UNKNOWN`.
3. Use the **Locate Any Stop** autocomplete box to search any of the 993 Chhatrapati Sambhajinagar stops (e.g., `Kranti Chowk`, `Railway Station`, `CIDCO`). Highlight that no fake route lines are drawn.

### Step 3: Manual Journey Planner & Accessibility Honesty (`/planner`)
1. Click the preset chip **`MILL CORNER → UNIVERSITY GATE`** (or type into the live autocomplete boxes).
2. Select the **`Wheelchair User`** profile and click **`Search Verified Journeys`**.
3. Show the real backend response:
   - Both GIS stops resolved with verified coordinates and shelter matches (`Mill Corner` has shelter at `19.8 m`; `University Gate` shelter is `UNKNOWN`).
   - Straight-line GIS distance (`0.99 km`) explicitly disclaimed as *NOT a bus route*.
   - Explicit red alert: **`Wheelchair accessibility information has not been verified.`**
   - Fare explicitly marked **`UNVERIFIED`** (`"Fare information not verified."`).

### Step 4: Live Multilingual Gemini AI Mobility Assistant (`/assistant`)
1. Click **`Verify Live Gemini Connection`** to prove live `gemini-3.5-flash-lite` connectivity.
2. Click prompt 1: **`"Find a convenient journey from Mill Corner to University Gate."`**
   - Show the **real backend function badge (`search_journeys`)** executed by Gemini against SQLite.
   - Show Gemini explaining the exact verified GIS coordinates, shelter status, and honest unverified route status.
3. Follow up in the SAME session with prompt 2: **`"I am a student. Can you suggest an affordable option?"`**
   - Show Gemini remembering `Mill Corner → University Gate` across turns, invoking `calculate_journey_fare` / `search_journeys` with `commuter_profile="student"`, and truthfully reporting that verified student/regular fares are not yet confirmed rather than hallucinating prices.
4. Click the Marathi prompt **`"मला विद्यापीठात जाण्यासाठी सोयीचा प्रवास हवा आहे."`** (or Hindi prompt) to demonstrate genuine multilingual mobility assistance.

### Step 5: Accessibility & Data Provenance (`/accessibility` & `/data-sources`)
1. Open `/accessibility` to show the 5 commuter profiles, real citywide counts, and separation of stop vs. vehicle accessibility.
2. Open `/data-sources` to show the full GIS import audit log (`993` inserted / `1` rejected stops; `97` inserted / `2` rejected shelters), data trust legend, and transparent list of missing operational verifications.
