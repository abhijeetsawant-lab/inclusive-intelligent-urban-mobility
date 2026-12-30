# Corridor & Route Verification Report

**Report Date:** 2026-12-30  
**Target City:** Chhatrapati Sambhajinagar (Aurangabad), Maharashtra, India  
**Operational Database Status:** **UNMODIFIED (0 operational routes/stops imported)** — awaiting human confirmation of exact operating stop sequence and current operational validity.

---

## 1. Source Verification (Official vs. Secondary)

All retrieved sources were audited on **2026-12-30**. Official ASCDCL sources are strictly separated from secondary news reporting.

| # | Source Name | Classification | URL / Reference | Publication Date | Retrieval Date | Verified Information Extracted | Limitations / Gaps |
|---|---|---|---|---|---|---|---|
| 1 | **Aurangabad Smart City Portal (ASCDCL)** — Smart Bus Routes & Timetables | **Official** | `https://aurangabadsmartcity.in` (Smart Bus / Public Transport timetable & fare sections) | Undated on summary page (active portal archive; periodic updates noted) | 2026-12-30 | Confirms **Route No. 17 (CIDCO → University)**: First Bus `09:15`, Last Bus `18:15`, Frequency `30 min`; **Route No. 18 (University → CIDCO)**: First Bus `10:00`, Last Bus `19:00`, Frequency `30 min`. Also lists **Route No. 1 (Railway Station ↔ Shahgunj)** (`08:20–20:00` / `08:50–19:30`, `30 min`), **Route No. 2 (Railway Station → Harsul)**, and stage-based fare slabs (0–2 km ₹5; 2.1–8 km ₹10; 8.1–12 km ₹15; child ₹5/₹10). | Does **not** expose the full intermediate stop-by-stop list for Route 17/18 in public web index; does not specify service days or confirm whether the archived ₹5–₹15 fare slab is still current post-fuel revisions. |
| 2 | **Mazi Smart Bus / Chalo App** (ASCDCL / MSRTC digital transit apps) | **Official Partner Platform** | Google Play (`MAZI SMART BUS`) & `https://chalo.com` | Ongoing live platform | 2026-12-30 | Official consumer channel for live tracking, active route numbers, and stop-by-stop sequences. | Not programmatically crawlable from backend sandbox; requires manual visual check/screenshot by project owner to confirm current 2026 stop list and active status. |
| 3 | **Lokmat Times** — Railway Station to University via Gulmandi report | **Secondary News Report (NOT official confirmation)** | `https://www.lokmattimes.com` (reported resumption of Railway Station → University bus via Gulmandi after a 25-year gap) | Reported by user as May 2026 (exact article date not returned in search snippet; verify original article header) | 2026-12-30 | Reports resumption of city bus service connecting **Railway Station, Kranti Chowk, Nutan Colony, Paithan Gate, Gulmandi, (Sambhaji Peth per owner notes), Khadkeshwar, Mill Corner, and Dr. BAMU University**. | Secondary journalism only; provides **no route number**, **no timetable/frequency**, **no fare**, **no reverse-direction confirmation**, and omits intermediate stops. |
| 4 | **Times of India / Maharashtra Times** — Smart City Bus network & fare revision coverage | **Secondary News Report** | `https://timesofindia.indiatimes.com` & `https://maharashtratimes.com` | Historical (various dates) | 2026-12-30 | Confirms 27-route Smart City Bus network across Railway Station, CBS, Kranti Chowk, CIDCO, Chikalthana, Waluj, Harsul, University; notes fares were revised upward from initial ₹5 minimum due to fuel costs. | Confirms the archived ASCDCL fare chart must be verified against current 2026 ticket/conductor fares before marking `VERIFIED`. |
| 5 | **Local GIS Datasets** (`bus_stops.geojson`, `bus_shelters.geojson`) | **Raw Spatial Data** | `backend/data/raw/` | Undated in file metadata | 2026-12-30 | 993 valid stop coordinates (`BusStopID` + `Bus_Stop_N`) and 97 valid shelters (`Foundation`, `Shelter`, `Mupi_1..4`, plus directional shelter names). | Contains **zero** route numbers, stop sequences, timetables, fares, or accessibility attributes beyond physical shelter presence. |

> **Strict Rule Applied:** Route 17 (`CIDCO → University`, ASCDCL official) is **NOT** assumed to be the Railway Station → University (Gulmandi) service reported in Lokmat Times. They have different origin hubs (`CIDCO` vs. `Railway Station`) and are treated as separate candidates.

---

## 2. GIS Matching Results (Using `BusStopID`, Road-Side Geometry & Shelters)

### A. Corridor A — Reported Railway Station → University (via Gulmandi) Stops vs. `bus_stops.geojson`

| Reported Stop (Secondary News) | GIS Match Status | Exact GIS Matches (`BusStopID`, `FID`, `Lat`, `Long`) | Disambiguation & Gap Analysis |
|---|---|---|---|
| **Railway Station** | **MATCHED (1)** | `3293` (`FID 460`, `19.860611, 75.310562`) — shelters `Rly Station 1` (6 m), `2` (20 m) | Unique GIS stop. |
| *(Intermediate gap)* | *Multiple GIS stops exist between Station & Kranti Chowk* | Via Osmanpura: `MTDC` → `VITS HOTEL` → `DEOGIRI COLLEGE` → `GOVT POLYTECHNIC` → `SSC BOARD` → `GOPAL TEA`; OR via Baba Petrol Pump: `RTO OFFICE` → `AYODHYA NAGARI` → `HOTEL PANCHAVATI` → `BABA PETROL PUMP` → `LIC OFFICE` → `DISTRICT COURT` → `KOTLA COLONY` | News report does **not** specify which road connects Station to Kranti Chowk; cannot skip intermediate stops. |
| **Kranti Chowk** | **AMBIGUOUS (4)** | `3159` (`19.872927, 75.327866`), `3160` (`19.873604, 75.328934`), `3513` (`19.872713, 75.328560` — shelter `beside flag` 5 m), `3514` (`19.873919, 75.328377` — shelter `beside Kabrastan` 11 m) | Four junction arms; northbound turn toward Nutan Colony requires confirming exact stopping arm. |
| **Nutan Colony** | **AMBIGUOUS (2)** | `3248` (`19.876663, 75.328613`, east side), `3249` (`19.876801, 75.328445`, west side) | India Left-Hand Traffic (LHT): northbound = **west side** (`3249`); southbound = east side (`3248`). |
| *(Intermediate gap)* | *Intermediate GIS stop exists* | `SILLEKHANA` (`3412`, `3413`, `3520`, `lat ~19.8782–19.8784, lon ~75.3285`) | Sits directly between Nutan Colony (`19.8767`) and Paithan Gate (`19.8805`). |
| **Paithan Gate** | **AMBIGUOUS (2)** | `3627` (`19.880495, 75.329086`, west side), `3628` (`19.880516, 75.329193`, east side) | Northbound LHT = west side (`3627`). |
| **Gulmandi** | **NOT FOUND (0)** | *No feature in `bus_stops.geojson` or `bus_shelters.geojson`* | **Critical GIS gap** — missing stop coordinates. |
| **Sambhaji Peth** | **NOT FOUND (0)** | *No feature in old city* (`SAMBHAJI RAJE CHOWK` `3350`/`3351` is at `19.8446, 75.3345` near Darga — **4 km south**, false match; nearby old-city stops are `AURANGPURA` `2877`/`3637` and `NIRALA BAZAAR` `3629`/`3630`). | **Critical GIS gap** — must not falsely match `SAMBHAJI RAJE CHOWK`. |
| **Khadkeshwar** | **NOT FOUND (0)** | *No feature in `bus_stops.geojson` or `bus_shelters.geojson`* (nearby: `ANJALI TALKIES` `2871`/`3461`, `VETERNARY HOSPITAL` `3460`/`3493`). | **Critical GIS gap** — missing stop coordinates. |
| **Mill Corner** | **AMBIGUOUS (6)** | `3210`, `3211`, `3623`, `3624` (19.8 m from shelter **`Mill Corner towards Barapulla`**), `3649`, `3650` (77–93 m from `Mill Corner CP office`) | Six junction arms; `3624` faces west toward Barapulla/Milind College; `3649` faces north toward CP Office/Ghati. |
| *(Intermediate gap)* | *3–4 intermediate GIS stops exist between Mill Corner & University* | **Alignment 1 (via Barapulla/Milind):** `BARAPULLA GATE` (`3582`) → `LAXMI COLONY` (`3580`) → `MILIND COLLEGE` (`3617`) → `DR.AMBEDKAR LAW COLLEGE` (`3265`) → `UNIVERSITY GATE` (`2991`).<br>**Alignment 2 (via Ghati/Panchakki):** `POLICE COMMISSIONER OFFICE` (`3503`) → `GHATI HOSPITAL` (`3606`) → `PANCHAKKI` (`3675`) → `UNIVERSITY GATE` (`2991`). | Both alignments exist cleanly in GIS (`100%` mapped), but **which alignment active buses use** requires confirmation. *(Note: stray GIS test record `FID 930 / BusStopID 3764 'Test-1'` at `19.8859, 75.3165` was excluded.)* |
| **University (Dr. BAMU)** | **AMBIGUOUS (2)** | `2991` (`19.892412, 75.314529`, northwest side), `3632` (`19.892277, 75.314697`, southeast side) | Both map directly to `UNIVERSITY GATE`. |

### B. Corridor B & C — Jalna Road & CIDCO → University Key GIS Segments (Left-Hand Traffic Verified)

Using India's Left-Hand Traffic (LHT) rule on East–West Jalna Road (**Westbound = South side / lower latitude**; **Eastbound = North side / higher latitude**), **every directional shelter in `bus_shelters.geojson` corroborates the exact road side**:
- `Cidco Chowk -2- (Manjeet Cottons) - Towards 7 Hills` (`FID 21`, lat `19.874006`) vs. `Cidco Chowk -1 - MCN - Towards Prozon` (`FID 20`, lat `19.874097`)
- `Opp Ambassador Hotel - Towards High Court` (`FID 57`, lat `19.874769`) vs. `Agrasen Chowk - Ambassador hotel` (`FID 18`, lat `19.874972`)
- `High Court - Towards 7 Hills` (`FID 17`, lat `19.874769`) vs. `Opp. High court` (`FID 97`, lat `19.874964`)

Every stop along Jalna Road from `CIDCO CHOWK` to `SEVEN HILL` (and onward to `MONDHA NAKA` / `KRANTI CHOWK` / `BABA PETROL PUMP`) is 100% mapped in `bus_stops.geojson` with zero missing stops.

---

## 3. Candidate Corridor Comparison

| Evaluation Criterion | **A. Railway Station → University (via Gulmandi)** | **B. CIDCO → University (Official Route 17 / Return Route 18)** | **C. Jalna Road Arterial Slice (`CIDCO Chowk → Seven Hill` Westbound)** |
|---|---|---|---|
| **Official Route Evidence** | **Weak (Secondary Only):** Lokmat Times news report; no official ASCDCL route number found. | **Strong (Official ASCDCL):** Explicitly published on `aurangabadsmartcity.in` as **Route 17** (`CIDCO → University`) & **Route 18** (`University → CIDCO`). | **Moderate–Strong:** Primary backbone of multiple ASCDCL routes (including CIDCO/Chikalthana ↔ Kranti Chowk/CBS/Station, and potentially Route 17's initial leg), but exact route number serving all 6 stops consecutively needs confirmation. |
| **Stop Sequence Evidence** | **Incomplete:** News gives 9 headline landmarks, omits intermediate stops (`Sillekhana`, `Barapulla`/`Ghati`, Station-to-Kranti stops). | **Endpoints Official; Mid-stops Pending:** Official site confirms `CIDCO` & `University`, not the intermediate stop list. However, the **final 6 consecutive stops (`Mill Corner → University Gate`)** OR **initial 6 stops (`CIDCO Chowk → Seven Hill`)** have zero skipped GIS stops once alignment is confirmed. | **Strongest GIS Alignment:** 6 strictly consecutive stops (`151–512 m` apart, `1.42 km` total) with **4 explicit directional shelter labels** confirming road side and order. |
| **GIS Coverage** | **FAIL (67%):** 3 of 9 stops (`Gulmandi`, `Sambhaji Peth`, `Khadkeshwar`) are **missing** from `bus_stops.geojson`. | **100% on both terminal slices** (`Mill Corner → University Gate` via Barapulla/Milind = 6/6 stops; `CIDCO → Seven Hills` = 6/6 stops). | **100% (6/6 stops)** + **5/6 mapped shelters** + **1 `UNKNOWN` shelter** (`Lokmat`), ideal for truthful accessibility UI. |
| **Timetable Availability** | **UNKNOWN** (no first bus, last bus, or frequency published). | **PUBLISHED (Official ASCDCL):** Route 17 `09:15–18:15` (30 min); Route 18 `10:00–19:00` (30 min). *(Needs 2026 currency check.)* | **Depends on confirmed route number** (if Route 17 uses Jalna Road, inherits `09:15–18:15` / `30 min`). |
| **Demonstration Value** | High narrative appeal (Railway Station → University), **but unusable without inventing/field-surveying 3 missing stops and unverified timetable**. | **Highest Overall Value:** Official route number, official timetable, verified reverse route (Route 18), and direct University destination for student/Marathi queries! | **Highest GIS & Shelter Quality:** Best visual corridor on Leaflet and strongest stop-shelter diversity (`5 verified shelters` + `1 unknown`). |
| **Key Missing Info** | Official route #, 3 missing GIS coordinates, exact intermediate stops, timetable, fare, accessibility. | Confirmation of Route 17's exact intermediate alignment (whether it runs via **Jalna Road `CIDCO→Seven Hills`** and/or via **Mill Corner→Barapulla→Milind→University**), 2026 active status, service days, current fare, stop timings, accessibility. | Confirmation of the exact active route number (e.g., Route 17 or another Jalna Road route) that stops at all 6 consecutive stops, timetable, current fare, timings, accessibility. |

---

## 4. Corridor Recommendation & Exact Six-Stop Proposals

### Recommendation: **Adopt Official Route 17 (`CIDCO → University`) as the Primary Verified Pilot Corridor**
**Why:**
1. It is the **only candidate** with an **official ASCDCL route number (`Route 17`)**, an **official published timetable (`09:15–18:15`, every `30 min`)**, and an **official independently-numbered return service (`Route 18`, `10:00–19:00`, every `30 min`)** on `aurangabadsmartcity.in`.
2. Unlike Corridor A (Gulmandi news route), it does **not** suffer from missing stops in `bus_stops.geojson`.
3. Depending on which segment of Route 17 you confirm in the **Mazi Smart Bus / Chalo app** (both have 100% GIS coverage and **ZERO skipped intermediate stops**), we have two ready-to-import 6-consecutive-stop slices:

---

### Proposal Option 1 (RECOMMENDED IF ROUTE 17 RUNS VIA JALNA ROAD): `CIDCO Chowk → Seven Hill` (Westbound)
*Strictly consecutive GIS stops on Jalna Road Westbound (South side / LHT verified by directional shelters; 0 intermediate GIS stops skipped; 1.42 km schematic span).*

| Sequence | Stop name | BusStopID | Latitude | Longitude | Route evidence | Verification status |
|---:|---|---:|---:|---:|---|---|
| 1 | `CIDCO CHOWK` | `2939` | `19.873880` | `75.365974` | GIS stop + 19.2 m from directional shelter `Cidco Chowk -2- (Manjeet Cottons) - Towards 7 Hills` (`FID 21`); candidate initial leg of official ASCDCL **Route 17 (`CIDCO → University`)** / Jalna Road routes | `UNVERIFIED` *(GIS coordinates `VERIFIED`; Route 17 stop membership pending app/timetable confirmation)* |
| 2 | `VASANTRAO NAIK COLLEGE` | `3458` | `19.874540` | `75.362747` | GIS stop + 9.8 m from shelter `Agrasen Chowk - Jaihind Store` (`FID 19`), south side of Jalna Road | `UNVERIFIED` *(GIS `VERIFIED`; route stop membership pending confirmation)* |
| 3 | `AGRASEN CHOWK` | `2843` | `19.874744` | `75.361321` | GIS stop + 3.5 m from directional shelter `Opp Ambassador Hotel - Towards High Court` (`FID 57`) | `UNVERIFIED` *(GIS `VERIFIED`; route stop membership pending confirmation)* |
| 4 | `HIGH COURT` | `3068` | `19.874842` | `75.359474` | GIS stop + 8.2 m from directional shelter `High Court - Towards 7 Hills` (`FID 17`, `Mupi_1..4=y`) | `UNVERIFIED` *(GIS `VERIFIED`; route stop membership pending confirmation)* |
| 5 | `LOKMAT` | `3168` | `19.874722` | `75.357361` | GIS stop on south side of Jalna Road (no shelter entry in `bus_shelters.geojson`) | `UNVERIFIED` *(GIS `VERIFIED`; route stop membership pending confirmation)* |
| 6 | `SEVEN HILL` | `3505` | `19.874737` | `75.352463` | GIS stop + 9.0 m from shelter `Seven Hill - Opp Dulha Dulhan` (`FID 16`), south side of Jalna Road | `UNVERIFIED` *(GIS `VERIFIED`; route stop membership pending confirmation)* |

---

### Proposal Option 2 (RECOMMENDED IF ROUTE 17 ENTERS UNIVERSITY VIA MILL CORNER & MILIND COLLEGE): `Mill Corner → University Gate` (Northbound/Westbound)
*Strictly consecutive GIS stops approaching Dr. BAMU University (0 intermediate GIS stops skipped; 1.65 km schematic span; directly ends at University Gate for student/Marathi queries).*

| Sequence | Stop name | BusStopID | Latitude | Longitude | Route evidence | Verification status |
|---:|---|---:|---:|---:|---|---|
| 1 | `MILL CORNER` | `3624` | `19.883673` | `75.316536` | GIS stop + 19.8 m from directional shelter `Mill Corner towards Barapulla` (`FID 78`); shared hub for University-bound routes | `UNVERIFIED` *(GIS `VERIFIED`; Route 17 alignment via Barapulla vs. Ghati pending confirmation)* |
| 2 | `BARAPULLA GATE` | `3582` | `19.883698` | `75.314217` | GIS stop immediately west of Mill Corner along University approach road (`+243 m`) | `UNVERIFIED` *(GIS `VERIFIED`; route membership pending confirmation)* |
| 3 | `LAXMI COLONY` | `3580` | `19.884336` | `75.311523` | GIS stop + 35.4 m from shelter `Milind College` (`FID 87`, `+290 m`) | `UNVERIFIED` *(GIS `VERIFIED`; route membership pending confirmation)* |
| 4 | `MILIND COLLEGE` | `3617` | `19.887318` | `75.309868` | GIS stop on west side heading north toward University (`+374 m`) | `UNVERIFIED` *(GIS `VERIFIED`; route membership pending confirmation)* |
| 5 | `DR.AMBEDKAR LAW COLLEGE` | `3265` | `19.889944` | `75.312111` | GIS stop on northwest approach to University Gate (`+375 m`) | `UNVERIFIED` *(GIS `VERIFIED`; route membership pending confirmation)* |
| 6 | `UNIVERSITY GATE` | `2991` | `19.892412` | `75.314529` | Official terminus landmark (`UNIVERSITY`) of ASCDCL **Route 17** (`+373 m`) | `UNVERIFIED` *(GIS `VERIFIED`; exact terminal stop side pending confirmation)* |

---

## 5. Operational Information Audit (Route 17 / 18 vs. Corridor A)

| Attribute | **Official Route 17 / 18 (`CIDCO ↔ University`, ASCDCL)** | **Corridor A (`Railway Station → University via Gulmandi`, News)** |
|---|---|---|
| **Route number** | `17` (Forward: CIDCO → University); `18` (Reverse: University → CIDCO) *(Source: `aurangabadsmartcity.in`)* | `UNKNOWN` |
| **Direction** | `CIDCO to University` | `Railway Station to University` *(secondary report)* |
| **Reverse direction** | Published as **Route 18** (`University to CIDCO`, `10:00–19:00`, `30 min`) — needs 2026 active confirmation before enabling reverse routing | `UNKNOWN` |
| **First bus** | `09:15` (Route 17) / `10:00` (Route 18) *(ASCDCL portal; needs 2026 confirmation)* | `UNKNOWN` |
| **Last bus** | `18:15` (Route 17) / `19:00` (Route 18) *(ASCDCL portal; needs 2026 confirmation)* | `UNKNOWN` |
| **Frequency** | `30 minutes` *(ASCDCL portal; needs 2026 confirmation)* | `UNKNOWN` |
| **Service days** | `UNKNOWN` *(not specified in retrieved ASCDCL snippet)* | `UNKNOWN` |
| **Fare information** | Archived ASCDCL slab: `0–2 km: ₹5`, `2.1–8 km: ₹10`, `8.1–12 km: ₹15` (Child `₹5`/`₹10`). Secondary news notes subsequent fuel-cost fare revisions → **UNVERIFIED for 2026** until confirmed. | `UNKNOWN` / `UNVERIFIED` |
| **Stop-to-stop timing** | `UNKNOWN` *(not published on ASCDCL portal)* | `UNKNOWN` |
| **Stop accessibility (beyond shelter)** | `UNKNOWN` *(GIS only confirms physical shelter presence on matched stops; seating, step-free, wheelchair pad all `UNKNOWN`)* | `UNKNOWN` |
| **Vehicle accessibility** | `UNKNOWN` *(ASCDCL lists VTS/CCTV/display boards/panic buttons, NOT wheelchair ramp or low-floor entry status)* | `UNKNOWN` |

---

## 6. Questions Requiring Human Confirmation Before Database Import

To move immediately from `UNVERIFIED` to `VERIFIED` and import the 6-stop corridor into `backend/data/processed/` and SQLite:

1. **Corridor & Stop-List Confirmation (from Mazi Smart Bus / Chalo app or ASCDCL route board):**
   - Please confirm whether you want to proceed with **Official Route 17 (`CIDCO → University`)**, and confirm which **exact 6 consecutive stops** appear in order on the active app/route list (Option 1: `CIDCO Chowk → Vasantrao Naik College → Agrasen Chowk → High Court → Lokmat → Seven Hill`, Option 2: `Mill Corner → Barapulla Gate → Laxmi Colony → Milind College → Dr. Ambedkar Law College → University Gate`, or another consecutive 6-stop sequence shown on the app).
2. **2026 Timetable & Reverse-Direction Confirmation:**
   - Are the published ASCDCL timings (`09:15–18:15`, every `30 min` for Route 17; `10:00–19:00` for Route 18) still active today, what are the **service days** (e.g., `Mon–Sun` or `Mon–Sat`), and should we enable **reverse direction (Route 18)**?
3. **Current Fare Confirmation:**
   - Should we import the verified 2026 stage fare (please confirm exact current INR slab, e.g., ₹5 / ₹10 / ₹15 or revised amount), or keep fare explicitly as **unverified** (`"Fare information not verified."`)?
4. **Stop-to-Stop Timing Preference:**
   - Do you have observed/app-listed segment travel times between the 6 stops, or should timings be left **unavailable** (or explicitly labelled `ESTIMATED`)?
5. **GIS Source Citation & Accessibility Check:**
   - What is the original source name & download date of `bus_stops.geojson` and `bus_shelters.geojson` (for `sources_metadata.json`), and do you want the matched `Shelter='y'` entries imported as `VERIFIED_AVAILABLE` while keeping seating, step-free, wheelchair boarding, and vehicle accessibility strictly `UNKNOWN`?
