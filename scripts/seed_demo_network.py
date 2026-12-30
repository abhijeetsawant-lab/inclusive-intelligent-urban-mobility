"""Idempotently seed the multi-route simulated demo bus network into SQLite."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from app.database.session import SessionLocal, init_db  # noqa: E402
from app.services.demo_pilot_service import DemoPilotService, sync_demo_network_from_config  # noqa: E402


def main() -> int:
    init_db()
    with SessionLocal() as db:
        result = sync_demo_network_from_config(db)
        svc = DemoPilotService(db)
        summary = svc.get_network_summary()
        output = {
            "seed_result": result,
            "route_count": summary["route_count"],
            "connected_stops_count": summary["connected_stops_count"],
            "supported_od_combinations": summary["supported_od_combinations"],
            "fare_slabs": summary["fare_slabs"],
            "routes": [
                {
                    "route_id": r["route_id"],
                    "route_name": r["route_name"],
                    "stops": r["stop_count"],
                    "distance_km": r["total_distance_km"],
                    "duration_min": r["estimated_duration_minutes"],
                    "frequency_min": r["frequency_minutes"],
                    "operating_days": r["operating_days"],
                    "next_bus": r["next_bus_display"],
                }
                for r in summary["routes"]
            ],
        }
    print(json.dumps(output, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
