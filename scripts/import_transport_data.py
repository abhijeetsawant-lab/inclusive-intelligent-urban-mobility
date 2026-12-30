"""Repeatable, validation-gated import script for verified transportation data.

- Validates records before insertion.
- Preserves original provenance and source metadata.
- Prevents duplicate stops or broken route sequences.
- Protects VERIFIED records from being overwritten by UNVERIFIED/UNKNOWN records
  unless --allow-downgrade is explicitly passed.
"""

from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))

from sqlalchemy.orm import Session  # noqa: E402

from app.database.session import create_db_engine, init_db  # noqa: E402
from app.models.transport import (  # noqa: E402
    AccessibilityFeature,
    DataSource,
    FareRule,
    Route,
    RouteSegment,
    RouteStop,
    Schedule,
    Stop,
    VehicleAccessibility,
)
from validate_dataset import validate_processed_dataset  # noqa: E402


PROCESSED_DIR = PROJECT_ROOT / "backend" / "data" / "processed"
VERIFICATION_RANK = {"UNKNOWN": 0, "UNVERIFIED": 1, "ESTIMATED": 2, "VERIFIED": 3}
ACCESSIBILITY_RANK = {"UNKNOWN": 0, "VERIFIED_UNAVAILABLE": 2, "VERIFIED_AVAILABLE": 2}


def _should_update_verification(
    existing_status: str, new_status: str, allow_downgrade: bool
) -> bool:
    if allow_downgrade:
        return True
    return VERIFICATION_RANK.get(new_status, 0) >= VERIFICATION_RANK.get(existing_status, 0)


def _should_update_accessibility(
    existing_status: str, new_status: str, allow_downgrade: bool
) -> bool:
    if allow_downgrade:
        return True
    return ACCESSIBILITY_RANK.get(new_status, 0) >= ACCESSIBILITY_RANK.get(existing_status, 0)


def _read_csv_rows(path: Path) -> List[Dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        return [
            {k: (v.strip() if isinstance(v, str) else "") for k, v in row.items()}
            for row in csv.DictReader(f)
        ]


def _parse_optional_float(val: str) -> Optional[float]:
    return float(val) if val != "" else None


def _parse_optional_int(val: str) -> Optional[int]:
    return int(val) if val != "" else None


def import_processed_data(
    session: Session,
    processed_dir: Path,
    allow_downgrade: bool = False,
) -> Dict[str, Any]:
    validation = validate_processed_dataset(processed_dir)
    if not validation["valid"]:
        return {
            "success": False,
            "validation_errors": validation["errors"],
            "inserted": {},
            "updated": {},
            "skipped_protected": [],
            "rejected": validation["errors"],
        }

    inserted: Dict[str, int] = {
        "sources": 0,
        "stops": 0,
        "routes": 0,
        "route_stops": 0,
        "route_segments": 0,
        "schedules": 0,
        "fare_rules": 0,
        "stop_accessibility": 0,
        "vehicle_accessibility": 0,
    }
    updated: Dict[str, int] = {k: 0 for k in inserted}
    skipped_protected: List[str] = []

    # 1. Data sources
    sources_raw = json.loads((processed_dir / "sources_metadata.json").read_text(encoding="utf-8"))
    sources_list = sources_raw.get("sources", []) if isinstance(sources_raw, dict) else sources_raw
    source_map: Dict[str, DataSource] = {}
    for src in sources_list:
        name = str(src.get("source_name") or src.get("name")).strip()
        vstatus = str(src.get("verification_status") or "UNKNOWN").upper()
        existing = session.query(DataSource).filter_by(name=name).first()
        if existing:
            if not _should_update_verification(existing.verification_status, vstatus, allow_downgrade):
                skipped_protected.append(f"DataSource '{name}' kept as {existing.verification_status}")
                source_map[name] = existing
                continue
            existing.source_type = str(src.get("source_type") or existing.source_type)
            existing.reference = src.get("source_reference") or src.get("reference")
            existing.collected_at = src.get("date_collected") or src.get("collected_at")
            existing.verified_at = src.get("date_verified") or src.get("verified_at")
            existing.verification_status = vstatus
            existing.confidence = str(src.get("confidence") or existing.confidence)
            existing.notes = src.get("notes")
            updated["sources"] += 1
            source_map[name] = existing
        else:
            obj = DataSource(
                name=name,
                source_type=str(src.get("source_type") or "UNSPECIFIED"),
                reference=src.get("source_reference") or src.get("reference"),
                collected_at=src.get("date_collected") or src.get("collected_at"),
                verified_at=src.get("date_verified") or src.get("verified_at"),
                verification_status=vstatus,
                confidence=str(src.get("confidence") or "UNKNOWN"),
                notes=src.get("notes"),
            )
            session.add(obj)
            session.flush()
            inserted["sources"] += 1
            source_map[name] = obj

    # 2. Stops
    stop_map: Dict[str, Stop] = {}
    for row in _read_csv_rows(processed_dir / "stops.csv"):
        ext_id = row["external_stop_id"]
        vstatus = (row.get("verification_status") or "UNKNOWN").upper()
        src_obj = source_map.get(row.get("source_name", ""))
        existing = session.query(Stop).filter_by(external_stop_id=ext_id).first()
        if existing:
            if not _should_update_verification(existing.verification_status, vstatus, allow_downgrade):
                skipped_protected.append(f"Stop '{ext_id}' kept as {existing.verification_status}")
                stop_map[ext_id] = existing
                continue
            existing.name = row["name"]
            existing.alternate_names = row.get("alternate_names") or None
            existing.latitude = float(row["latitude"])
            existing.longitude = float(row["longitude"])
            existing.location_description = row.get("location_description") or None
            existing.verification_status = vstatus
            existing.confidence = (row.get("confidence") or "UNKNOWN").upper()
            existing.date_collected = row.get("date_collected") or None
            existing.date_verified = row.get("date_verified") or None
            existing.notes = row.get("notes") or None
            existing.source_id = src_obj.id if src_obj else existing.source_id
            updated["stops"] += 1
            stop_map[ext_id] = existing
        else:
            obj = Stop(
                external_stop_id=ext_id,
                name=row["name"],
                alternate_names=row.get("alternate_names") or None,
                latitude=float(row["latitude"]),
                longitude=float(row["longitude"]),
                location_description=row.get("location_description") or None,
                verification_status=vstatus,
                confidence=(row.get("confidence") or "UNKNOWN").upper(),
                date_collected=row.get("date_collected") or None,
                date_verified=row.get("date_verified") or None,
                notes=row.get("notes") or None,
                source_id=src_obj.id if src_obj else None,
            )
            session.add(obj)
            session.flush()
            inserted["stops"] += 1
            stop_map[ext_id] = obj

    # 3. Routes
    route_map: Dict[Tuple[str, str], Route] = {}
    for row in _read_csv_rows(processed_dir / "routes.csv"):
        rkey = (row["route_number"], row["direction"])
        vstatus = (row.get("verification_status") or "UNKNOWN").upper()
        src_obj = source_map.get(row.get("source_name", ""))
        existing = (
            session.query(Route)
            .filter_by(route_number=rkey[0], direction=rkey[1])
            .first()
        )
        if existing:
            if not _should_update_verification(existing.verification_status, vstatus, allow_downgrade):
                skipped_protected.append(f"Route {rkey} kept as {existing.verification_status}")
                route_map[rkey] = existing
                continue
            existing.route_name = row["route_name"]
            existing.verification_status = vstatus
            existing.confidence = (row.get("confidence") or "UNKNOWN").upper()
            existing.date_collected = row.get("date_collected") or None
            existing.date_verified = row.get("date_verified") or None
            existing.notes = row.get("notes") or None
            existing.source_id = src_obj.id if src_obj else existing.source_id
            updated["routes"] += 1
            route_map[rkey] = existing
        else:
            obj = Route(
                route_number=rkey[0],
                route_name=row["route_name"],
                direction=rkey[1],
                verification_status=vstatus,
                confidence=(row.get("confidence") or "UNKNOWN").upper(),
                date_collected=row.get("date_collected") or None,
                date_verified=row.get("date_verified") or None,
                notes=row.get("notes") or None,
                source_id=src_obj.id if src_obj else None,
            )
            session.add(obj)
            session.flush()
            inserted["routes"] += 1
            route_map[rkey] = obj

    # 4. RouteStops
    for row in _read_csv_rows(processed_dir / "route_stops.csv"):
        route_obj = route_map[(row["route_number"], row["direction"])]
        stop_obj = stop_map[row["external_stop_id"]]
        seq = int(row["sequence_number"])
        existing = (
            session.query(RouteStop)
            .filter_by(route_id=route_obj.id, stop_id=stop_obj.id, direction=row["direction"])
            .first()
        )
        if existing:
            if existing.sequence_number != seq:
                existing.sequence_number = seq
                updated["route_stops"] += 1
        else:
            session.add(
                RouteStop(
                    route_id=route_obj.id,
                    stop_id=stop_obj.id,
                    sequence_number=seq,
                    direction=row["direction"],
                )
            )
            inserted["route_stops"] += 1

    # 5. RouteSegments
    for row in _read_csv_rows(processed_dir / "route_segments.csv"):
        route_obj = route_map[(row["route_number"], row["direction"])]
        from_stop = stop_map[row["from_stop_id"]]
        to_stop = stop_map[row["to_stop_id"]]
        vstatus = (row.get("verification_status") or "UNKNOWN").upper()
        dsrc = (row.get("duration_source") or "UNKNOWN").upper()
        existing = (
            session.query(RouteSegment)
            .filter_by(route_id=route_obj.id, from_stop_id=from_stop.id, to_stop_id=to_stop.id)
            .first()
        )
        if existing:
            if not _should_update_verification(existing.verification_status, vstatus, allow_downgrade):
                skipped_protected.append(
                    f"RouteSegment {from_stop.external_stop_id}->{to_stop.external_stop_id} protected"
                )
                continue
            existing.duration_minutes = _parse_optional_float(row.get("duration_minutes", ""))
            existing.distance_km = _parse_optional_float(row.get("distance_km", ""))
            existing.duration_source = dsrc
            existing.verification_status = vstatus
            existing.notes = row.get("notes") or None
            updated["route_segments"] += 1
        else:
            session.add(
                RouteSegment(
                    route_id=route_obj.id,
                    from_stop_id=from_stop.id,
                    to_stop_id=to_stop.id,
                    duration_minutes=_parse_optional_float(row.get("duration_minutes", "")),
                    distance_km=_parse_optional_float(row.get("distance_km", "")),
                    duration_source=dsrc,
                    verification_status=vstatus,
                    notes=row.get("notes") or None,
                )
            )
            inserted["route_segments"] += 1

    # 6. Schedules
    for row in _read_csv_rows(processed_dir / "schedules.csv"):
        route_obj = route_map[(row["route_number"], row["direction"])]
        vstatus = (row.get("verification_status") or "UNKNOWN").upper()
        src_obj = source_map.get(row.get("source_name", ""))
        existing = (
            session.query(Schedule)
            .filter_by(
                route_id=route_obj.id,
                direction=row["direction"],
                service_days=row.get("service_days") or None,
            )
            .first()
        )
        if existing:
            if not _should_update_verification(existing.verification_status, vstatus, allow_downgrade):
                skipped_protected.append(f"Schedule route={route_obj.route_number} protected")
                continue
            existing.first_departure = row.get("first_departure") or None
            existing.last_departure = row.get("last_departure") or None
            existing.frequency_minutes = _parse_optional_int(row.get("frequency_minutes", ""))
            existing.verification_status = vstatus
            existing.source_id = src_obj.id if src_obj else existing.source_id
            existing.verified_at = row.get("date_verified") or row.get("verified_at") or None
            existing.notes = row.get("notes") or None
            updated["schedules"] += 1
        else:
            session.add(
                Schedule(
                    route_id=route_obj.id,
                    direction=row["direction"],
                    first_departure=row.get("first_departure") or None,
                    last_departure=row.get("last_departure") or None,
                    frequency_minutes=_parse_optional_int(row.get("frequency_minutes", "")),
                    service_days=row.get("service_days") or None,
                    verification_status=vstatus,
                    source_id=src_obj.id if src_obj else None,
                    verified_at=row.get("date_verified") or row.get("verified_at") or None,
                    notes=row.get("notes") or None,
                )
            )
            inserted["schedules"] += 1

    # 7. FareRules
    for row in _read_csv_rows(processed_dir / "fare_rules.csv"):
        route_obj = route_map[(row["route_number"], row["direction"])]
        vstatus = (row.get("verification_status") or "UNKNOWN").upper()
        src_obj = source_map.get(row.get("source_name", ""))
        fare_type = row["fare_type"]
        applicability = row.get("applicability") or "ALL"
        min_stops = _parse_optional_int(row.get("min_stops", ""))
        max_stops = _parse_optional_int(row.get("max_stops", ""))
        existing = (
            session.query(FareRule)
            .filter_by(
                route_id=route_obj.id,
                fare_type=fare_type,
                applicability=applicability,
                min_stops=min_stops,
                max_stops=max_stops,
            )
            .first()
        )
        if existing:
            if not _should_update_verification(existing.verification_status, vstatus, allow_downgrade):
                skipped_protected.append(f"FareRule {fare_type}/{applicability} protected")
                continue
            existing.fare_amount = float(row["fare_amount"])
            existing.currency = row.get("currency") or "INR"
            existing.verification_status = vstatus
            existing.source_id = src_obj.id if src_obj else existing.source_id
            existing.notes = row.get("notes") or None
            updated["fare_rules"] += 1
        else:
            session.add(
                FareRule(
                    route_id=route_obj.id,
                    fare_type=fare_type,
                    fare_amount=float(row["fare_amount"]),
                    currency=row.get("currency") or "INR",
                    applicability=applicability,
                    min_stops=min_stops,
                    max_stops=max_stops,
                    verification_status=vstatus,
                    source_id=src_obj.id if src_obj else None,
                    notes=row.get("notes") or None,
                )
            )
            inserted["fare_rules"] += 1

    # 8. Accessibility (stop-level and vehicle-level kept strictly separate)
    for row in _read_csv_rows(processed_dir / "accessibility.csv"):
        entity_type = (row.get("entity_type") or "stop").lower()
        feature_name = row["feature_name"]
        fstatus = (row.get("feature_status") or "UNKNOWN").upper()
        src_obj = source_map.get(row.get("source_name", ""))
        ver_source = row.get("verification_source") or (src_obj.name if src_obj else None)
        ver_at = row.get("verified_at") or row.get("date_verified") or None

        if entity_type == "stop":
            stop_obj = stop_map[row["external_stop_id"]]
            existing = (
                session.query(AccessibilityFeature)
                .filter_by(stop_id=stop_obj.id, feature_name=feature_name)
                .first()
            )
            if existing:
                if not _should_update_accessibility(existing.feature_status, fstatus, allow_downgrade):
                    skipped_protected.append(
                        f"StopAccessibility {stop_obj.external_stop_id}.{feature_name} protected"
                    )
                    continue
                existing.feature_status = fstatus
                existing.verification_source = ver_source
                existing.source_id = src_obj.id if src_obj else existing.source_id
                existing.verified_at = ver_at
                existing.notes = row.get("notes") or None
                updated["stop_accessibility"] += 1
            else:
                session.add(
                    AccessibilityFeature(
                        stop_id=stop_obj.id,
                        feature_name=feature_name,
                        feature_status=fstatus,
                        verification_source=ver_source,
                        source_id=src_obj.id if src_obj else None,
                        verified_at=ver_at,
                        notes=row.get("notes") or None,
                    )
                )
                inserted["stop_accessibility"] += 1
        else:
            route_obj = route_map[(row["route_number"], row["direction"])]
            existing_v = (
                session.query(VehicleAccessibility)
                .filter_by(route_id=route_obj.id, feature_name=feature_name)
                .first()
            )
            if existing_v:
                if not _should_update_accessibility(existing_v.feature_status, fstatus, allow_downgrade):
                    skipped_protected.append(
                        f"VehicleAccessibility {route_obj.route_number}.{feature_name} protected"
                    )
                    continue
                existing_v.feature_status = fstatus
                existing_v.verification_source = ver_source
                existing_v.source_id = src_obj.id if src_obj else existing_v.source_id
                existing_v.verified_at = ver_at
                existing_v.notes = row.get("notes") or None
                updated["vehicle_accessibility"] += 1
            else:
                session.add(
                    VehicleAccessibility(
                        route_id=route_obj.id,
                        feature_name=feature_name,
                        feature_status=fstatus,
                        verification_source=ver_source,
                        source_id=src_obj.id if src_obj else None,
                        verified_at=ver_at,
                        notes=row.get("notes") or None,
                    )
                )
                inserted["vehicle_accessibility"] += 1

    session.commit()
    return {
        "success": True,
        "inserted": inserted,
        "updated": updated,
        "skipped_protected": skipped_protected,
        "warnings": validation["warnings"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Import validated transport data into SQLite.")
    parser.add_argument("--processed-dir", type=Path, default=PROCESSED_DIR)
    parser.add_argument("--db-url", type=str, default=None)
    parser.add_argument(
        "--allow-downgrade",
        action="store_true",
        help="Explicitly allow replacing VERIFIED records with lower verification status.",
    )
    args = parser.parse_args()

    engine = create_db_engine(args.db_url)
    init_db(engine)

    with Session(engine) as session:
        summary = import_processed_data(
            session, args.processed_dir, allow_downgrade=args.allow_downgrade
        )

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0 if summary["success"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
