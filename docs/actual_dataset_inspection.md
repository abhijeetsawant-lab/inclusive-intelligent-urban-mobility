# Actual Transportation Dataset Inspection Report

**Inspection Date:** 2026-12-30  
**Target City:** Chhatrapati Sambhajinagar, Maharashtra, India  
**Raw Files Preserved Unmodified Under:** `backend/data/raw/`  
**Machine-Readable Report:** `backend/data/validation_reports/geojson_inspection_report.json`  
**Operational Database Status:** **0 records imported** (awaiting route, direction, stop sequence, schedule, fare, and accessibility verification).

---

## 1. File Validation & GeoJSON Structure

Both raw GIS files exist, parse cleanly as UTF-8 JSON, and conform to GeoJSON `FeatureCollection` using WGS 84 (`EPSG:4326`).

| File | Size | Valid GeoJSON | CRS | Geometry Type | Total Features | Valid Coordinates | Malformed / Null Geometry |
|---|---:|---|---|---|---:|---:|---:|
| `backend/data/raw/bus_stops.geojson` | 199,978 B | Yes (`FeatureCollection`) | `EPSG:4326` | `Point` | **994** | **993** | **1** |
| `backend/data/raw/bus_shelters.geojson` | 27,816 B | Yes (`FeatureCollection`) | `EPSG:4326` | `Point` | **99** | **97** | **2** |

---

## 2. Bus Stops Extraction (`bus_stops.geojson`)

### Schema & Property Fields (5 fields)
1. `FID` — Sequential feature ID (`1` to `994`).
2. `Bus_Stop_N` — Bus stop name (present on all 994 features; 0 unnamed).
3. `BusStopID` — Unique numeric stop identifier (`2834` to `3827`; **0 duplicate IDs**).
4. `Lat` — Attribute latitude (consistent with `geometry.coordinates[1]` on all 993 valid features; 0 mismatches `> 0.0005°`).
5. `Long` — Attribute longitude (consistent with `geometry.coordinates[0]` on all 993 valid features).

### Sample Extracted Records (First 5 Features)
| FID | BusStopID | Bus_Stop_N | Latitude | Longitude |
|---:|---:|---|---:|---:|
| 1 | 2834 | `Terminal` | 19.872187 | 75.322037 |
| 2 | 2835 | `Depostop` | 19.867784 | 75.320389 |
| 3 | 2836 | `A S CLUB` | 19.846458 | 75.264992 |
| 4 | 2837 | `A S CLUB` | 19.847208 | 75.265938 |
| 5 | 2838 | `AABHUSHAN PARK` | 19.840551 | 75.355453 |

### Data Quality Issues Detected in `bus_stops.geojson`

#### A. Invalid / Malformed Record (1 feature)
| Index | FID | BusStopID | Bus_Stop_N | Lat | Long | Geometry | Issue |
|---:|---:|---:|---|---:|---:|---|---|
| 825 | 826 | 3660 | `JAKAT NAKA` | `19.864954` | `75421656` | `null` | Missing decimal point in `Long` and `null` geometry. **Not auto-corrected without verification.** |

#### B. Exact Duplicate Coordinates (14 coordinate groups / 28 features)
| Latitude | Longitude | Duplicate Features (`FID` / `BusStopID` / `Bus_Stop_N`) |
|---:|---:|---|
| 19.746067 | 75.292046 | `FID 467 (3300) RAMABAI NAGAR` & `FID 805 (3639) RAMA NAGAR BIDKIN` |
| 19.746174 | 75.292213 | `FID 468 (3301) RAMABAI NAGAR` & `FID 806 (3640) RAMA NAGAR BIDKIN` |
| 19.846458 | 75.264992 | `FID 3 (2836) A S CLUB` & `FID 661 (3494) A S CLUB` |
| 19.859222 | 75.218201 | `FID 861 (3695) MYLAN` & `FID 862 (3696) LIASONS` |
| 19.863361 | 75.315964 | `FID 635 (3468) VITS HOTEL` & `FID 636 (3469) VITS HOTEL` |
| 19.876198 | 75.307075 | `FID 857 (3691) OFFICERS MESS` & `FID 868 (3702) OFFICERS MESS` |
| 19.887804 | 75.351967 | `FID 878 (3712) RAHMANMIA COLONY` & `FID 904 (3738) RAHMANMIA COLONY` |
| 19.887878 | 75.343597 | `FID 872 (3706) KIRADPURA CHOWK` & `FID 906 (3740) KIRADPURA CHOWK` |
| 19.887936 | 75.352280 | `FID 873 (3707) RAHMANMIA COLONY` & `FID 907 (3741) RAHMANMIA COLONY` |
| 19.888016 | 75.343590 | `FID 879 (3713) KIRADPURA CHOWK` & `FID 905 (3739) KIRADPURA CHOWK` |
| 19.892065 | 75.380051 | `FID 871 (3705) JAI BHAVANI NAGAR NAREGAON` & `FID 910 (3744) JAI BHAVANI NAGAR NAREGAON` |
| 19.892262 | 75.380493 | `FID 867 (3701) JAI BHAVANI NAGAR NAREGAON` & `FID 909 (3743) JAI BHAVANI NAGAR NAREGAON` |
| 19.955854 | 75.286194 | `FID 887 (3721) JATWADA T POINT` & `FID 888 (3722) JATWADA` |
| 20.010893 | 75.196373 | `FID 66 (2899) BHADRA MARUTI BUS STAND` & `FID 706 (3540) BHADRA MAROTI  ST STAND` |

#### C. Repeated Stop Names & Directional Side Ambiguity
- **395 stop names** appear more than once (case-insensitive), typically representing opposite sides of a road or multiple arms of a major junction:
  - `CIDCO CHOWK` (6 points), `MILL CORNER` (6), `KAMGHAR CHOWK` (6), `DEOLAI CHOWK` (5), `SUTGIRNI CHOWK` (5), `MAHANUBHAV ASHRAM` (5), `BABA PETROL PUMP` (4 + 1 typo `BABA PETROL PUMB TURN`), `KRANTI CHOWK` (4), `SEVEN HILLS` / `SEVEN HILL` (4).
- **Important:** `bus_stops.geojson` has **no direction or route column**, so selecting the exact `BusStopID` for a corridor requires confirming which side of the road serves the verified operating direction.

#### D. Outer-City Extension Stops (Advisory Only)
- **9 valid stops** fall north of `lat 20.05` (Phulambri / Khultabad Fata / Wida Fata / Government Hospital / Darga corridor, `lat 20.0517–20.0882`), consistent with regional MSRTC/Smart City inter-urban routes rather than coordinate errors.

---

## 3. Bus Shelters Extraction (`bus_shelters.geojson`)

### Schema & Property Fields (11 fields)
`FID`, `Sr_No_`, `Stop_Name`, `Foundation`, `Shelter`, `Mupi_1`, `Mupi_2`, `Mupi_3`, `Mupi_4`, `Lat`, `Long`.

### Infrastructure Attribute Distribution (Across 99 Features)
| Attribute | Populated Values | Missing / Blank (`" "`) | Notes |
|---|---|---:|---|
| `Stop_Name` | 97 unique shelter names (0 duplicate names) | 2 | Blank on `FID 56` and `FID 91` |
| `Foundation` | `'y'`: **97** | 2 | Present on all 97 valid records |
| `Shelter` | `'y'`: **97** | 2 | Physical bus shelter structure recorded |
| `Mupi_1` | `'y'`: **11** | 88 | City information / display MUPI panel 1 |
| `Mupi_2` | `'y'`: **6** | 93 | Display panel 2 |
| `Mupi_3` | `'y'`: **6** | 93 | Display panel 3 |
| `Mupi_4` | `'y'`: **4**, `'removed'`: **1** (`FID 11 District Court`) | 94 | Display panel 4 |

### Invalid / Blank Records (2 features)
| Index | FID | Sr_No_ | Stop_Name | Lat | Long | Geometry | Issue |
|---:|---:|---:|---|---:|---:|---|---|
| 55 | 56 | 0 | `" "` | 0 | 0 | `null` | Empty placeholder row with `Sr_No_=0`, `Lat=0`, `Long=0`, `geometry=null` |
| 90 | 91 | 0 | `" "` | 0 | 0 | `null` | Empty placeholder row with `Sr_No_=0`, `Lat=0`, `Long=0`, `geometry=null` |

### Sample Extracted Shelters & Spatial Stop Matches (≤ 50 m)
Overall, **104 bus stop points** lie within 50 m of a mapped shelter (some shelters sit near junction stop clusters). Representative shelters along major corridors:

| FID | Sr_No_ | Shelter `Stop_Name` | Coordinates (`Lat, Long`) | Shelter / MUPIs | Nearest `bus_stops.geojson` Stop (Distance) |
|---:|---:|---|---|---|---|
| 1 | 1 | `Rly Station` | 19.860539, 75.310853 | `Shelter=y`, `Mupi_1=y` | `RAILWAY STATION` (`BusStopID=3293`, 31 m) |
| 2 | 2 | `Rly Station 1` | 19.860574, 75.310605 | `Shelter=y` | `RAILWAY STATION` (`BusStopID=3293`, 6 m) |
| 4 | 4 | `Baba Petrol Pump 1` | 19.873803, 75.316149 | `Shelter=y`, `Mupi_1=y` | `BABA PETROL PUMP` (`BusStopID=2884`, 15 m) |
| 11 | 11 | `District Court` | 19.872624, 75.320851 | `Shelter=y`, `Mupi_1..3=y`, `Mupi_4=removed` | `DISTRICT COURT` (`BusStopID=2985`, 11 m) |
| 12 | 12 | `Akashwani` | 19.876189, 75.344206 | `Shelter=y`, `Mupi_1..4=y` | `AKASHWANI` (`BusStopID=2850`, 56 m) |
| 16 | 16 | `Seven Hill - Opp Dulha Dulhan` | 19.874663, 75.352498 | `Shelter=y` | `SEVEN HILL` (`BusStopID=3505`, 9 m) |
| 17 | 17 | `High Court - Towards 7 Hills` | 19.874769, 75.359460 | `Shelter=y`, `Mupi_1..4=y` | `HIGH COURT` (`BusStopID=3068`, 8 m) |
| 20 | 20 | `Cidco Chowk -1 - MCN - Towards Prozon` | 19.874097, 75.367383 | `Shelter=y` | `CIDCO CHOWK` (`BusStopID=2941`, 9 m) |
| 21 | 21 | `Cidco Chowk -2- (Manjeet Cottons) - Towards 7 Hills` | 19.874006, 75.365849 | `Shelter=y` | `CIDCO CHOWK` (`BusStopID=2939`, 19 m) |
| 38 | 38 | `S.T. Divisional Office` | 19.876511, 75.317177 | `Shelter=y` | `ST DIVISIONAL OFFICE` (`BusStopID=3426`, 9 m) |
| 41 | 41 | `Krantichowk beside Kabrastan` | 19.873897, 75.328484 | `Shelter=y` | `KRANTI CHOWK` (`BusStopID=3514`, 11 m) |
| 42 | 42 | `Krantichowk beside flag` | 19.872755, 75.328571 | `Shelter=y` | `KRANTI CHOWK` (`BusStopID=3513`, 5 m) |
| 78 | 78 | `Mill Corner towards Barapulla` | 19.883698, 75.316349 | `Shelter=y` | `MILL CORNER` (`BusStopID=3624`, 20 m) |

### Strict Accessibility Non-Inference Policy
`bus_shelters.geojson` records **only** `Foundation`, `Shelter`, and `Mupi_1`–`Mupi_4`. It contains **zero fields** for seating/benches, wheelchair boarding pads, ramps, step-free kerbs, tactile paving, lighting, or vehicle low-floor/ramp capability.
- A matched shelter supports only `shelter` status (subject to confirmation of current physical condition).
- All unverified stop accessibility attributes and **all** vehicle accessibility attributes MUST remain strictly `UNKNOWN`.

---

## 4. Candidate Corridor Identification (Requires Route Verification)

> **CRITICAL DISCLAIMER:** Geographic alignment along an arterial road and matching shelter labels do **not** verify that an active Smart City Bus route serves these stops consecutively in a given direction. Public ASCDCL / Smart City Bus summaries confirm that the 27-route network links Railway Station, Baba Petrol Pump, Central Bus Stand (CBS), Kranti Chowk, Mondha Naka, Seven Hills, CIDCO Bus Stand, Chikalthana/Airport, and University areas, but **exact route numbers, active stop sequences, and operating directions must be confirmed from official route sources (e.g., Mazi Smart Bus / ASCDCL timetable / route board) before database import.**

### Candidate Corridor 1 (RECOMMENDED FOR MVP): Jalna Road East–West Core Spine
**Proposed 6-Stop Sequence (West → East, subject to official route confirmation):**

| Seq | Candidate Stop Name | Available `BusStopID`s (`Lat, Long`) | Matched Shelter(s) in `bus_shelters.geojson` |
|---:|---|---|---|
| 1 | `BABA PETROL PUMP` *(or `RAILWAY STATION` `3293`)* | `2884` (19.873669, 75.316116), `2882`, `2883`, `3530` | `Baba Petrol Pump 1` (15 m), `Baba Petrol Pump 2` (19 m), `Madhu Wine` (37 m) |
| 2 | `KRANTI CHOWK` | `3513` (19.872713, 75.328560), `3514`, `3159`, `3160` | `Krantichowk beside flag` (5 m), `beside Kabrastan` (11 m) |
| 3 | `MONDHA NAKA` | `3218` (19.875521, 75.338867), `3219` (19.875729, 75.339798) | *None in `bus_shelters.geojson`* (`shelter = UNKNOWN`) |
| 4 | `AKASHWANI` *(or `GODAVARI PATBANDHARE` `3030`)* | `2850` (19.876200, 75.344742), `2851` (19.876522, 75.345200) | `Akashwani` (56 m, `Mupi_1..4=y`) |
| 5 | `SEVEN HILLS` | `3505` (19.874737, 75.352463), `3375` (19.875198, 75.352013), `3376`, `3638` | `Seven Hill - Opp Dulha Dulhan` (9 m), `Seven Hill Square way to KC` (4 m) |
| 6 | `CIDCO CHOWK` *(or `CIDCO BUS STAND` `2938`)* | `2941` (19.874029, 75.367332), `2939` (19.873880, 75.365974), `2938` (19.875721, 75.367142) | `Cidco Chowk -1 - MCN - Towards Prozon` (9 m), `Cidco Chowk -2 - Towards 7 Hills` (19 m) |

**Why Candidate Corridor 1 is recommended:**
- Serves the city's primary east–west Smart City Bus arterial (Jalna Road) with the strongest multi-stop Smart Bus shelter coverage (`5 of 6` stops have mapped shelters, while `Mondha Naka` provides a realistic `UNKNOWN` contrast for truthful accessibility UI).
- Clean, linear ~5.5 km corridor ideal for multi-pair searches (`Stop 1 → 5`, `Stop 2 → 6`, `Stop 1 → 6`, `Stop 3 → 5`) and clear Leaflet visualization.
- Shelter names include directional cues (`Towards Prozon`, `Towards 7 Hills`, `way to KC`) that help confirm which side-of-road `BusStopID` matches each operating direction.

### Candidate Corridor 2 (STRONG ALTERNATIVE): Railway Station → CBS → University Gate
**Proposed 6-Stop Sequence (South → North, subject to official direct-route confirmation):**

| Seq | Candidate Stop Name | Available `BusStopID`s (`Lat, Long`) | Matched Shelter(s) in `bus_shelters.geojson` |
|---:|---|---|---|
| 1 | `RAILWAY STATION` | `3293` (19.860611, 75.310562) | `Rly Station`, `Rly Station 1`, `Rly Station 2` (6–31 m) |
| 2 | `BABA PETROL PUMP` | `2884` (19.873669, 75.316116), `3530` | `Baba Petrol Pump 1`, `2`, `Madhu Wine` (15–37 m) |
| 3 | `ST DIVISIONAL OFFICE` | `3426` (19.876431, 75.317200), `3425` | `S.T. Divisional Office` (9 m) |
| 4 | `CENTRAL BUS STAND` | `2915` (19.880905, 75.317566), `2916` | *None in `bus_shelters.geojson`* |
| 5 | `MILL CORNER` | `3624` (19.883673, 75.316536), `3210`, `3211`, `3623`, `3649`, `3650` | `Mill Corner towards Barapulla` (20 m) |
| 6 | `UNIVERSITY GATE` | `2991` (19.892412, 75.314529), `3632` | *None in `bus_shelters.geojson`* |

**Why Candidate Corridor 2 is notable:**
- Directly connects Railway Station, Central Bus Stand (CBS), and Dr. BAMU University Gate (highly relevant for student commuters and Marathi/Hindi queries).
- **Verification needed:** Must confirm that a single operating Smart City Bus route serves all 6 stops consecutively (without requiring a transfer at CBS or Mill Corner) and whether intermediate stops exist between them.

### Candidate Corridor 3 (EASTERN JALNA ROAD): Seven Hills → High Court → Agrasen Chowk → CIDCO Chowk → API Corner → Mukundwadi PVR
- High directional shelter coverage (`High Court - Towards 7 Hills`, `Agrasen Chowk - Ambassador hotel`, `Cidco Chowk -1`, `API Corner - Towards Airport`, `PVR/Mukundwadi`, plus `Dhoot Hospital` further east).

---

## 5. Dataset Limitations & Missing Information Required for Verified Import

Neither `bus_stops.geojson` nor `bus_shelters.geojson` contains:
1. **Official route number & route name** (e.g., exact ASCDCL Smart City Bus route code/name).
2. **Verified stop sequence & direction** — including whether intermediate stops exist between chosen stops, which exact `BusStopID` side-of-road applies, and whether the **reverse direction** is independently verified.
3. **Stop-to-stop travel times & segment distances** (verified timings, timetable-derived timings, or permission to mark unavailable/estimated).
4. **Operating schedule / timetable** (first departure, last departure, frequency in minutes, service days — or confirmation that timetable is unavailable).
5. **Verified fare rules** (flat, stage-based, distance-based, student/senior concessions — or confirmation to display `"Fare information not verified."`).
6. **Stop-level & vehicle-level accessibility verification** (seating, step-free kerb access, wheelchair boarding area, and bus low-floor/wheelchair ramp status — all unverified fields will stay `UNKNOWN`).
7. **Provenance metadata** (source name/portal where the two GeoJSON files were downloaded and date collected, e.g., Smart Cities Open Data Portal / ASCDCL GIS).
