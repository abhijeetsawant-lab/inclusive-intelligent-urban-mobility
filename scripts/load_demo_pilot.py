"""Sync the configurable DEMO-17 simulated pilot dataset into SQLite."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.database.session import SessionLocal, init_db  # noqa: E402
from app.services.demo_pilot_service import DemoPilotService, sync_demo_pilot_from_config  # noqa: E402


def main() -> int:
    init_db()
    with SessionLocal() as db:
        rec = sync_demo_pilot_from_config(db)
        if not rec:
            print("ERROR: Could not sync DEMO-17. Ensure GIS stops are imported first.")
            return 1
        svc = DemoPilotService(db)
        summary = {
            "route_id": rec.route_code,
            "route_name": rec.route_name,
            "source_label": rec.source_label,
            "stops_linked": len(rec.demo_stops),
            "distance": svc.get_journey_distance_data(),
            "next_bus_now_ist": svc.calculate_next_bus(),
            "fare": svc.get_demo_fare_data(),
        }
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
