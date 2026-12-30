"""Validate cleaned processed CSV/JSON transportation datasets prior to database import."""

from __future__ import annotations

import argparse
import csv
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Set, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[1]
PROCESSED_DIR = PROJECT_ROOT / "backend" / "data" / "processed"
REPORT_DIR = PROJECT_ROOT / "backend" / "data" / "validation_reports"

VALID_VERIFICATION_STATUSES = {"VERIFIED", "ESTIMATED", "UNVERIFIED", "UNKNOWN"}
VALID_ACCESSIBILITY_STATUSES = {"VERIFIED_AVAILABLE", "VERIFIED_UNAVAILABLE", "UNKNOWN"}
VALID_DURATION_SOURCES = {
    "VERIFIED_STOP_TIMING",
    "VERIFIED_TIMETABLE_DERIVED",
    "ESTIMATED",
    "UNKNOWN",
}
HHMM_RE = re.compile(r"^([01]\d|2[0-3]):[0-5]\d$")

REQUIRED_FILES = [
    "stops.csv",
    "routes.csv",
    "route_stops.csv",
    "route_segments.csv",
    "schedules.csv",
    "fare_rules.csv",
    "accessibility.csv",
    "sources_metadata.json",
]


def _read_csv(path: Path) -> Tuple[List[str], List[Dict[str, str]]]:
    with path.open("r", encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        headers = reader.fieldnames or []
        rows = [{k: (v.strip() if isinstance(v, str) else "") for k, v in row.items()} for row in reader]
    return headers, rows


def validate_processed_dataset(processed_dir: Path) -> Dict[str, Any]:
    errors: List[str] = []
    warnings: List[str] = []
    file_stats: Dict[str, Any] = {}

    for fname in REQUIRED_FILES:
        fpath = processed_dir / fname
        if not fpath.exists():
            errors.append(f"Missing required processed file: {fname}")
            file_stats[fname] = {"exists": False}
        else:
            file_stats[fname] = {"exists": True}

    if errors:
        return {
            "generated_at_utc": datetime.now(timezone.utc).isoformat(),
            "processed_dir": str(processed_dir),
            "valid": False,
            "errors": errors,
            "warnings": warnings,
            "file_stats": file_stats,
        }

    # 1. sources_metadata.json
    source_names: Set[str] = set()
    try:
        sources_payload = json.loads((processed_dir / "sources_metadata.json").read_text(encoding="utf-8"))
        sources_list = sources_payload.get("sources", []) if isinstance(sources_payload, dict) else sources_payload
        if not isinstance(sources_list, list):
            errors.append("sources_metadata.json must contain a list or {'sources': [...]}.")
        else:
            file_stats["sources_metadata.json"]["count"] = len(sources_list)
            for idx, src in enumerate(sources_list):
                name = str(src.get("source_name") or src.get("name") or "").strip()
                if not name:
                    errors.append(f"sources_metadata.json entry {idx} missing source_name/name.")
                else:
                    source_names.add(name)
                vstatus = str(src.get("verification_status", "UNKNOWN")).upper()
                if vstatus not in VALID_VERIFICATION_STATUSES:
                    errors.append(f"sources_metadata.json entry '{name}' invalid verification_status '{vstatus}'.")
    except Exception as exc:
        errors.append(f"Failed to parse sources_metadata.json: {exc}")

    # 2. stops.csv
    stop_ids: Set[str] = set()
    _, stop_rows = _read_csv(processed_dir / "stops.csv")
    file_stats["stops.csv"]["rows"] = len(stop_rows)
    for i, row in enumerate(stop_rows, start=2):
        ext_id = row.get("external_stop_id", "")
        name = row.get("name", "")
        if not ext_id:
            errors.append(f"stops.csv line {i}: missing external_stop_id.")
            continue
        if ext_id in stop_ids:
            errors.append(f"stops.csv line {i}: duplicate external_stop_id '{ext_id}'.")
        stop_ids.add(ext_id)
        if not name:
            errors.append(f"stops.csv line {i}: missing stop name for '{ext_id}'.")
        try:
            lat = float(row.get("latitude", ""))
            lon = float(row.get("longitude", ""))
            if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
                errors.append(f"stops.csv line {i}: coordinates out of range ({lat}, {lon}).")
        except ValueError:
            errors.append(f"stops.csv line {i}: invalid numeric coordinates for '{ext_id}'.")
        vstatus = (row.get("verification_status") or "UNKNOWN").upper()
        if vstatus not in VALID_VERIFICATION_STATUSES:
            errors.append(f"stops.csv line {i}: invalid verification_status '{vstatus}'.")

    # 3. routes.csv
    route_keys: Set[Tuple[str, str]] = set()
    _, route_rows = _read_csv(processed_dir / "routes.csv")
    file_stats["routes.csv"]["rows"] = len(route_rows)
    for i, row in enumerate(route_rows, start=2):
        rnum = row.get("route_number", "")
        rdir = row.get("direction", "")
        rname = row.get("route_name", "")
        if not rnum or not rdir or not rname:
            errors.append(f"routes.csv line {i}: route_number, route_name, and direction are required.")
            continue
        key = (rnum, rdir)
        if key in route_keys:
            errors.append(f"routes.csv line {i}: duplicate route (route_number={rnum}, direction={rdir}).")
        route_keys.add(key)
        vstatus = (row.get("verification_status") or "UNKNOWN").upper()
        if vstatus not in VALID_VERIFICATION_STATUSES:
            errors.append(f"routes.csv line {i}: invalid verification_status '{vstatus}'.")

    # 4. route_stops.csv
    _, rs_rows = _read_csv(processed_dir / "route_stops.csv")
    file_stats["route_stops.csv"]["rows"] = len(rs_rows)
    seq_by_route: Dict[Tuple[str, str], List[int]] = {}
    for i, row in enumerate(rs_rows, start=2):
        rkey = (row.get("route_number", ""), row.get("direction", ""))
        sid = row.get("external_stop_id", "")
        if rkey not in route_keys:
            errors.append(f"route_stops.csv line {i}: unknown route {rkey}.")
        if sid not in stop_ids:
            errors.append(f"route_stops.csv line {i}: unknown stop '{sid}'.")
        try:
            seq = int(row.get("sequence_number", ""))
            if seq < 1:
                errors.append(f"route_stops.csv line {i}: sequence_number must be >= 1.")
            seq_by_route.setdefault(rkey, []).append(seq)
        except ValueError:
            errors.append(f"route_stops.csv line {i}: non-integer sequence_number.")

    for rkey, seqs in seq_by_route.items():
        if len(seqs) != len(set(seqs)):
            errors.append(f"route_stops.csv: duplicate sequence_number in route {rkey}.")
        expected = list(range(1, len(seqs) + 1))
        if sorted(seqs) != expected:
            errors.append(
                f"route_stops.csv: non-contiguous sequence_number in route {rkey}: got {sorted(seqs)}."
            )

    # 5. route_segments.csv
    _, seg_rows = _read_csv(processed_dir / "route_segments.csv")
    file_stats["route_segments.csv"]["rows"] = len(seg_rows)
    for i, row in enumerate(seg_rows, start=2):
        rkey = (row.get("route_number", ""), row.get("direction", ""))
        fstop = row.get("from_stop_id", "")
        tstop = row.get("to_stop_id", "")
        if rkey not in route_keys:
            errors.append(f"route_segments.csv line {i}: unknown route {rkey}.")
        if fstop not in stop_ids or tstop not in stop_ids:
            errors.append(f"route_segments.csv line {i}: unknown stop reference ({fstop} -> {tstop}).")
        if fstop and fstop == tstop:
            errors.append(f"route_segments.csv line {i}: from_stop_id equals to_stop_id ({fstop}).")
        for num_field in ("duration_minutes", "distance_km"):
            val = row.get(num_field, "")
            if val != "":
                try:
                    num = float(val)
                    if num < 0:
                        errors.append(f"route_segments.csv line {i}: negative {num_field}.")
                except ValueError:
                    errors.append(f"route_segments.csv line {i}: invalid {num_field} '{val}'.")
        dsrc = (row.get("duration_source") or "UNKNOWN").upper()
        if dsrc not in VALID_DURATION_SOURCES:
            errors.append(f"route_segments.csv line {i}: invalid duration_source '{dsrc}'.")
        vstatus = (row.get("verification_status") or "UNKNOWN").upper()
        if vstatus not in VALID_VERIFICATION_STATUSES:
            errors.append(f"route_segments.csv line {i}: invalid verification_status '{vstatus}'.")

    # 6. schedules.csv
    _, sched_rows = _read_csv(processed_dir / "schedules.csv")
    file_stats["schedules.csv"]["rows"] = len(sched_rows)
    for i, row in enumerate(sched_rows, start=2):
        rkey = (row.get("route_number", ""), row.get("direction", ""))
        if rkey not in route_keys:
            errors.append(f"schedules.csv line {i}: unknown route {rkey}.")
        for tfield in ("first_departure", "last_departure"):
            val = row.get(tfield, "")
            if val and not HHMM_RE.match(val):
                errors.append(f"schedules.csv line {i}: invalid {tfield} '{val}' (expected HH:MM).")
        freq = row.get("frequency_minutes", "")
        if freq:
            try:
                if int(freq) <= 0:
                    errors.append(f"schedules.csv line {i}: frequency_minutes must be > 0.")
            except ValueError:
                errors.append(f"schedules.csv line {i}: non-integer frequency_minutes '{freq}'.")

    # 7. fare_rules.csv
    _, fare_rows = _read_csv(processed_dir / "fare_rules.csv")
    file_stats["fare_rules.csv"]["rows"] = len(fare_rows)
    for i, row in enumerate(fare_rows, start=2):
        rkey = (row.get("route_number", ""), row.get("direction", ""))
        if rkey not in route_keys:
            errors.append(f"fare_rules.csv line {i}: unknown route {rkey}.")
        try:
            amt = float(row.get("fare_amount", ""))
            if amt < 0:
                errors.append(f"fare_rules.csv line {i}: negative fare_amount.")
        except ValueError:
            errors.append(f"fare_rules.csv line {i}: invalid fare_amount.")
        vstatus = (row.get("verification_status") or "UNKNOWN").upper()
        if vstatus not in VALID_VERIFICATION_STATUSES:
            errors.append(f"fare_rules.csv line {i}: invalid verification_status '{vstatus}'.")

    # 8. accessibility.csv
    _, acc_rows = _read_csv(processed_dir / "accessibility.csv")
    file_stats["accessibility.csv"]["rows"] = len(acc_rows)
    for i, row in enumerate(acc_rows, start=2):
        entity_type = (row.get("entity_type") or "stop").lower()
        if entity_type not in {"stop", "vehicle"}:
            errors.append(f"accessibility.csv line {i}: entity_type must be 'stop' or 'vehicle'.")
        elif entity_type == "stop":
            if row.get("external_stop_id", "") not in stop_ids:
                errors.append(f"accessibility.csv line {i}: unknown stop '{row.get('external_stop_id', '')}'.")
        else:
            rkey = (row.get("route_number", ""), row.get("direction", ""))
            if rkey not in route_keys:
                errors.append(f"accessibility.csv line {i}: unknown vehicle route {rkey}.")
        fstatus = (row.get("feature_status") or "UNKNOWN").upper()
        if fstatus not in VALID_ACCESSIBILITY_STATUSES:
            errors.append(f"accessibility.csv line {i}: invalid feature_status '{fstatus}'.")

    if len(stop_rows) == 0:
        warnings.append("stops.csv contains 0 rows (waiting for verified corridor data).")
    if len(route_rows) == 0:
        warnings.append("routes.csv contains 0 rows (waiting for verified route data).")

    return {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "processed_dir": str(processed_dir),
        "valid": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "file_stats": file_stats,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Validate processed transportation dataset.")
    parser.add_argument("--processed-dir", type=Path, default=PROCESSED_DIR)
    parser.add_argument(
        "--output",
        type=Path,
        default=REPORT_DIR / "dataset_validation_report.json",
    )
    args = parser.parse_args()

    report = validate_processed_dataset(args.processed_dir)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    print(f"Dataset valid: {report['valid']}")
    print(f"Errors: {len(report['errors'])}, Warnings: {len(report['warnings'])}")
    for err in report["errors"]:
        print(f"  [ERROR] {err}")
    for warn in report["warnings"]:
        print(f"  [WARN]  {warn}")
    print(f"Validation report written to: {args.output}")
    return 0 if report["valid"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
