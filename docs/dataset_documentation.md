# Dataset Documentation

## Raw Data Directory (`backend/data/raw/`)
Original unmodified GIS datasets (preserved read-only):
- `bus_stops.geojson` — **Pending upload from project owner**
- `bus_shelters.geojson` — **Pending upload from project owner**

## Processed Data Directory (`backend/data/processed/`)
Clean normalized files validated by `scripts/validate_dataset.py` and imported by `scripts/import_transport_data.py`:
1. `stops.csv` — Verified stops with WGS84 coordinates and provenance.
2. `routes.csv` — Verified operating route number, name, and direction.
3. `route_stops.csv` — Verified contiguous 1..N stop sequence per route direction.
4. `route_segments.csv` — Consecutive stop segment durations (`duration_source`), distances, and verification status.
5. `schedules.csv` — First/last departure (`HH:MM`), frequency minutes, service days, provenance.
6. `fare_rules.csv` — Route-specific verified fare rules only.
7. `accessibility.csv` — Strictly separated `entity_type=stop` and `entity_type=vehicle` records using `VERIFIED_AVAILABLE`, `VERIFIED_UNAVAILABLE`, `UNKNOWN`.
8. `sources_metadata.json` — Data source registry with collection/verification timestamps and confidence.

## Verification Policy
- Verification statuses: `VERIFIED`, `ESTIMATED`, `UNVERIFIED`, `UNKNOWN`.
- Accessibility statuses: `VERIFIED_AVAILABLE`, `VERIFIED_UNAVAILABLE`, `UNKNOWN`.
- Missing information defaults strictly to `UNKNOWN`.
- Mapped bus shelters never imply wheelchair accessibility.
- Reverse-direction service is never inferred unless independently verified.
