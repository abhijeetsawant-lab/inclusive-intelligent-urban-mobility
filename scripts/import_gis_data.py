"""Idempotent GIS import pipeline for Chhatrapati Sambhajinagar bus stops & shelters.

- Reads original unmodified files in backend/data/raw/:
    * bus_stops.geojson
    * bus_shelters.geojson
- Rejects malformed/null geometries and reports every rejected record.
- Prevents duplicate database records across repeated runs.
- Matches shelters to nearest bus stops using Haversine distance within a configurable threshold.
- Registers the 6 candidate pilot stops (MILL CORNER -> UNIVERSITY GATE) strictly in
  GIS_PILOT_DEMONSTRATION mode (route membership UNVERIFIED — zero fake routes created).
- Never infers wheelchair, ramp, seating, step-free, or tactile accessibility from shelters.
- Writes a machine-readable import report to backend/data/validation_reports/gis_import_report.json.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

PROJECT_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(PROJECT_ROOT / "backend"))

from sqlalchemy.orm import Session  # noqa: E402

from app.core.constants import (  # noqa: E402
    CANDIDATE_PILOT_CORRIDOR,
    AccessibilityStatus,
    VerificationStatus,
)
from app.database.session import create_db_engine, init_db  # noqa: E402
from app.models.transport import (  # noqa: E402
    AccessibilityFeature,
    BusShelter,
    DataSource,
    ImportRun,
    PilotCorridor,
    PilotCorridorStop,
    ShelterStopMatch,
    Stop,
)


RAW_DIR = PROJECT_ROOT / "backend" / "data" / "raw"
REPORT_DIR = PROJECT_ROOT / "backend" / "data" / "validation_reports"

# Factual multilingual search aliases for key candidate hubs (helps EN/HI/MR queries resolve real stops)
MULTILINGUAL_ALIASES: Dict[str, str] = {
    "3624": "Mill Corner|मिल कॉर्नर",
    "3582": "Barapulla Gate|बारापुल्ला गेट",
    "3580": "Laxmi Colony|लक्ष्मी कॉलनी",
    "3617": "Milind College|मिलिंद कॉलेज",
    "3265": "Dr Ambedkar Law College|Dr. Ambedkar Law College|लॉ कॉलेज",
    "2991": "University Gate|University|BAMU|विद्यापीठ|विद्यापीठ गेट|यूनिवर्सिटी",
    "3293": "Railway Station|Station|रेल्वे स्टेशन|स्टेशन",
    "2915": "Central Bus Stand|CBS|मध्यवर्ती बस स्थानक",
    "2938": "CIDCO Bus Stand|सिडको बस स्थानक",
    "2939": "CIDCO Chowk|सिडको चौक",
    "3513": "Kranti Chowk|क्रांती चौक",
}


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlam / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def _validate_point_geometry(geometry: Any) -> Tuple[Optional[float], Optional[float], Optional[str]]:
    if not isinstance(geometry, dict):
        return None, None, "Null or non-object geometry"
    if geometry.get("type") != "Point":
        return None, None, f"Unsupported geometry type: {geometry.get('type')}"
    coords = geometry.get("coordinates")
    if not isinstance(coords, (list, tuple)) or len(coords) < 2:
        return None, None, "Malformed Point coordinates"
    try:
        lon, lat = float(coords[0]), float(coords[1])
    except (TypeError, ValueError) as exc:
        return None, None, f"Non-numeric coordinates: {exc}"
    if math.isnan(lat) or math.isnan(lon) or math.isinf(lat) or math.isinf(lon):
        return None, None, "NaN or infinite coordinate"
    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
        return None, None, f"Coordinates out of WGS84 bounds: ({lat}, {lon})"
    if lat == 0.0 and lon == 0.0:
        return None, None, "Null Island (0, 0) placeholder coordinate"
    return round(lat, 7), round(lon, 7), None


def _upsert_source(
    session: Session,
    name: str,
    source_type: str,
    reference: str,
    verification_status: str,
    confidence: str,
    notes: str,
    timestamp: str,
) -> DataSource:
    existing = session.query(DataSource).filter_by(name=name).first()
    if existing:
        existing.reference = reference
        existing.notes = notes
        existing.verification_status = verification_status
        existing.confidence = confidence
        return existing
    src = DataSource(
        name=name,
        source_type=source_type,
        reference=reference,
        collected_at=timestamp[:10],
        verified_at=timestamp[:10] if verification_status == VerificationStatus.VERIFIED.value else None,
        verification_status=verification_status,
        confidence=confidence,
        notes=notes,
    )
    session.add(src)
    session.flush()
    return src


def import_gis_datasets(
    session: Session,
    stops_path: Path = RAW_DIR / "bus_stops.geojson",
    shelters_path: Path = RAW_DIR / "bus_shelters.geojson",
    match_threshold_m: float = 100.0,
    report_path: Optional[Path] = REPORT_DIR / "gis_import_report.json",
) -> Dict[str, Any]:
    now_iso = datetime.now(timezone.utc).isoformat()

    if not stops_path.exists():
        raise FileNotFoundError(f"Missing raw bus stops file: {stops_path}")
    if not shelters_path.exists():
        raise FileNotFoundError(f"Missing raw bus shelters file: {shelters_path}")

    stops_payload = json.loads(stops_path.read_text(encoding="utf-8"))
    shelters_payload = json.loads(shelters_path.read_text(encoding="utf-8"))

    stops_source = _upsert_source(
        session=session,
        name="Chhatrapati Sambhajinagar GIS Bus Stops (bus_stops.geojson)",
        source_type="GIS_DATASET",
        reference="backend/data/raw/bus_stops.geojson (EPSG:4326)",
        verification_status=VerificationStatus.VERIFIED.value,
        confidence="HIGH",
        notes=(
            "Original unmodified GIS FeatureCollection of city bus stop coordinates. "
            "Contains coordinates and BusStopIDs only; does not establish operating routes, "
            "timetables, fares, or accessibility."
        ),
        timestamp=now_iso,
    )
    shelters_source = _upsert_source(
        session=session,
        name="Chhatrapati Sambhajinagar GIS Bus Shelters (bus_shelters.geojson)",
        source_type="GIS_DATASET",
        reference="backend/data/raw/bus_shelters.geojson (EPSG:4326)",
        verification_status=VerificationStatus.SOURCE_REPORTED.value,
        confidence="MEDIUM",
        notes=(
            "Original unmodified GIS FeatureCollection of physical bus shelters (Foundation, "
            "Shelter, MUPI panels). Does NOT verify wheelchair access, ramps, seating, or tactile paving."
        ),
        timestamp=now_iso,
    )

    # 1. Import Bus Stops
    stop_features = stops_payload.get("features", [])
    stops_inserted = 0
    stops_updated = 0
    stops_rejected: List[Dict[str, Any]] = []
    seen_stop_ext_ids = set()

    for idx, feat in enumerate(stop_features):
        props = feat.get("properties") or {}
        lat, lon, err = _validate_point_geometry(feat.get("geometry"))
        ext_id_raw = props.get("BusStopID")
        fid = props.get("FID")
        name = str(props.get("Bus_Stop_N") or "").strip()

        if err is not None or lat is None or lon is None:
            stops_rejected.append(
                {
                    "feature_index": idx,
                    "fid": fid,
                    "bus_stop_id": ext_id_raw,
                    "name": name,
                    "reason": err,
                }
            )
            continue

        if ext_id_raw is None or str(ext_id_raw).strip() == "":
            stops_rejected.append(
                {
                    "feature_index": idx,
                    "fid": fid,
                    "name": name,
                    "reason": "Missing BusStopID",
                }
            )
            continue

        ext_id = str(ext_id_raw).strip()
        if ext_id in seen_stop_ext_ids:
            stops_rejected.append(
                {
                    "feature_index": idx,
                    "fid": fid,
                    "bus_stop_id": ext_id,
                    "name": name,
                    "reason": f"Duplicate BusStopID '{ext_id}' within raw file",
                }
            )
            continue
        seen_stop_ext_ids.add(ext_id)

        if not name:
            stops_rejected.append(
                {
                    "feature_index": idx,
                    "fid": fid,
                    "bus_stop_id": ext_id,
                    "reason": "Blank Bus_Stop_N",
                }
            )
            continue

        alt_names = MULTILINGUAL_ALIASES.get(ext_id)
        note_str = f"Original GIS FID={fid}, BusStopID={ext_id}."
        if name.lower().startswith("test-"):
            note_str += " Flagged as probable GIS test placeholder in raw dataset."

        existing = session.query(Stop).filter_by(external_stop_id=ext_id).first()
        if existing:
            changed = (
                existing.name != name
                or existing.latitude != lat
                or existing.longitude != lon
                or (alt_names and existing.alternate_names != alt_names)
            )
            existing.name = name
            existing.latitude = lat
            existing.longitude = lon
            if alt_names:
                existing.alternate_names = alt_names
            existing.source_id = stops_source.id
            existing.notes = note_str
            if changed:
                stops_updated += 1
        else:
            session.add(
                Stop(
                    external_stop_id=ext_id,
                    name=name,
                    alternate_names=alt_names,
                    latitude=lat,
                    longitude=lon,
                    location_description=f"GIS Bus Stop (BusStopID {ext_id}, FID {fid})",
                    verification_status=VerificationStatus.VERIFIED.value,
                    confidence="HIGH",
                    date_collected=now_iso[:10],
                    date_verified=now_iso[:10],
                    notes=note_str,
                    source_id=stops_source.id,
                )
            )
            stops_inserted += 1

    session.flush()

    # 2. Import Bus Shelters
    shelter_features = shelters_payload.get("features", [])
    shelters_inserted = 0
    shelters_updated = 0
    shelters_rejected: List[Dict[str, Any]] = []
    seen_shelter_ids = set()

    for idx, feat in enumerate(shelter_features):
        props = feat.get("properties") or {}
        lat, lon, err = _validate_point_geometry(feat.get("geometry"))
        fid = props.get("FID")
        sr_no = props.get("Sr_No_")
        name = str(props.get("Stop_Name") or "").strip()

        if err is not None or lat is None or lon is None:
            shelters_rejected.append(
                {
                    "feature_index": idx,
                    "fid": fid,
                    "sr_no": sr_no,
                    "name": name,
                    "reason": err,
                }
            )
            continue

        if not name:
            shelters_rejected.append(
                {
                    "feature_index": idx,
                    "fid": fid,
                    "sr_no": sr_no,
                    "reason": "Blank Stop_Name",
                }
            )
            continue

        ext_sh_id = f"SH_FID_{fid}" if fid is not None else f"SH_IDX_{idx}"
        if ext_sh_id in seen_shelter_ids:
            shelters_rejected.append(
                {
                    "feature_index": idx,
                    "fid": fid,
                    "name": name,
                    "reason": f"Duplicate shelter ID '{ext_sh_id}'",
                }
            )
            continue
        seen_shelter_ids.add(ext_sh_id)

        def _clean(val: Any) -> Optional[str]:
            s = str(val).strip() if val is not None else ""
            return s if s else None

        existing_sh = session.query(BusShelter).filter_by(external_shelter_id=ext_sh_id).first()
        if existing_sh:
            changed = (
                existing_sh.name != name
                or existing_sh.latitude != lat
                or existing_sh.longitude != lon
            )
            existing_sh.fid = int(fid) if fid is not None else None
            existing_sh.sr_no = int(sr_no) if sr_no is not None else None
            existing_sh.name = name
            existing_sh.latitude = lat
            existing_sh.longitude = lon
            existing_sh.foundation_present = _clean(props.get("Foundation"))
            existing_sh.shelter_present = _clean(props.get("Shelter"))
            existing_sh.mupi_1 = _clean(props.get("Mupi_1"))
            existing_sh.mupi_2 = _clean(props.get("Mupi_2"))
            existing_sh.mupi_3 = _clean(props.get("Mupi_3"))
            existing_sh.mupi_4 = _clean(props.get("Mupi_4"))
            existing_sh.source_id = shelters_source.id
            if changed:
                shelters_updated += 1
        else:
            session.add(
                BusShelter(
                    external_shelter_id=ext_sh_id,
                    fid=int(fid) if fid is not None else None,
                    sr_no=int(sr_no) if sr_no is not None else None,
                    name=name,
                    latitude=lat,
                    longitude=lon,
                    foundation_present=_clean(props.get("Foundation")),
                    shelter_present=_clean(props.get("Shelter")),
                    mupi_1=_clean(props.get("Mupi_1")),
                    mupi_2=_clean(props.get("Mupi_2")),
                    mupi_3=_clean(props.get("Mupi_3")),
                    mupi_4=_clean(props.get("Mupi_4")),
                    verification_status=VerificationStatus.SOURCE_REPORTED.value,
                    source_id=shelters_source.id,
                    notes=(
                        f"GIS Shelter FID={fid}, Sr_No_={sr_no}. "
                        "Shelter record does NOT verify wheelchair, ramp, or seating availability."
                    ),
                )
            )
            shelters_inserted += 1

    session.flush()

    # 3. Geographic Shelter -> Nearest Bus Stop Matching (Haversine distance in metres)
    all_stops = session.query(Stop).all()
    all_shelters = session.query(BusShelter).all()
    matched_count = 0
    matched_within_50m = 0
    unmatched_shelters: List[Dict[str, Any]] = []
    matched_stop_ids = set()

    for sh in all_shelters:
        nearest_stop: Optional[Stop] = None
        nearest_dist = float("inf")
        for st in all_stops:
            d = haversine_m(sh.latitude, sh.longitude, st.latitude, st.longitude)
            if d < nearest_dist:
                nearest_dist = d
                nearest_stop = st

        if nearest_stop is not None and nearest_dist <= match_threshold_m:
            matched_count += 1
            if nearest_dist <= 50.0:
                matched_within_50m += 1
            matched_stop_ids.add(nearest_stop.id)
            rounded_d = round(nearest_dist, 1)

            existing_match = session.query(ShelterStopMatch).filter_by(shelter_id=sh.id).first()
            note_txt = (
                f"Matched shelter '{sh.name}' to stop '{nearest_stop.name}' "
                f"(BusStopID={nearest_stop.external_stop_id}) at {rounded_d} m "
                f"(threshold <= {match_threshold_m} m). Does NOT imply wheelchair access."
            )
            if existing_match:
                existing_match.stop_id = nearest_stop.id
                existing_match.distance_meters = rounded_d
                existing_match.matching_threshold_meters = match_threshold_m
                existing_match.matching_method = "HAVERSINE_NEAREST_STOP"
                existing_match.verification_status = VerificationStatus.SOURCE_REPORTED.value
                existing_match.source_id = shelters_source.id
                existing_match.notes = note_txt
            else:
                session.add(
                    ShelterStopMatch(
                        shelter_id=sh.id,
                        stop_id=nearest_stop.id,
                        distance_meters=rounded_d,
                        matching_threshold_meters=match_threshold_m,
                        matching_method="HAVERSINE_NEAREST_STOP",
                        verification_status=VerificationStatus.SOURCE_REPORTED.value,
                        source_id=shelters_source.id,
                        notes=note_txt,
                    )
                )

            # Record stop-level shelter availability ONLY (never wheelchair/seating/ramps!)
            if (sh.shelter_present or "").lower() == "y":
                existing_acc = (
                    session.query(AccessibilityFeature)
                    .filter_by(stop_id=nearest_stop.id, feature_name="shelter")
                    .first()
                )
                acc_note = (
                    f"Matched GIS shelter '{sh.name}' ({sh.external_shelter_id}) at {rounded_d} m "
                    f"via {shelters_source.name}. Does NOT indicate seating or wheelchair access."
                )
                if not existing_acc:
                    session.add(
                        AccessibilityFeature(
                            stop_id=nearest_stop.id,
                            feature_name="shelter",
                            feature_status=AccessibilityStatus.VERIFIED_AVAILABLE.value,
                            verification_source=f"GIS Shelter Match ({sh.external_shelter_id}, {rounded_d}m)",
                            source_id=shelters_source.id,
                            verified_at=now_iso[:10],
                            notes=acc_note,
                        )
                    )
        else:
            unmatched_shelters.append(
                {
                    "external_shelter_id": sh.external_shelter_id,
                    "name": sh.name,
                    "nearest_stop_distance_m": round(nearest_dist, 1)
                    if nearest_stop is not None
                    else None,
                    "nearest_stop_name": nearest_stop.name if nearest_stop else None,
                }
            )

    session.flush()

    # 4. Register Configurable Candidate Pilot Corridor (STRICTLY GIS_PILOT_DEMONSTRATION / UNVERIFIED)
    pilot_cfg = CANDIDATE_PILOT_CORRIDOR
    pilot_corridor = session.query(PilotCorridor).filter_by(code=pilot_cfg["code"]).first()
    if not pilot_corridor:
        pilot_corridor = PilotCorridor(
            code=pilot_cfg["code"],
            name=pilot_cfg["name"],
            candidate_route_ref=pilot_cfg["candidate_route_ref"],
            mode=pilot_cfg["mode"],
            route_membership_status=pilot_cfg["route_membership_status"],
            notes=(
                "Six consecutive GIS locations identified between Mill Corner and University Gate. "
                "Route 17 operating membership has NOT yet been independently confirmed; displayed "
                "explicitly in GIS Pilot Demonstration mode without fabricating operational routes."
            ),
        )
        session.add(pilot_corridor)
        session.flush()

    pilot_linked = 0
    for item in pilot_cfg["stops"]:
        st = session.query(Stop).filter_by(external_stop_id=item["external_stop_id"]).first()
        if not st:
            continue
        existing_ps = (
            session.query(PilotCorridorStop)
            .filter_by(corridor_id=pilot_corridor.id, stop_id=st.id)
            .first()
        )
        if not existing_ps:
            session.add(
                PilotCorridorStop(
                    corridor_id=pilot_corridor.id,
                    stop_id=st.id,
                    candidate_sequence=item["candidate_sequence"],
                    evidence_note=item["evidence_note"],
                    verification_status=VerificationStatus.UNVERIFIED.value,
                )
            )
            pilot_linked += 1
        else:
            existing_ps.candidate_sequence = item["candidate_sequence"]
            existing_ps.evidence_note = item["evidence_note"]
            pilot_linked += 1

    # 5. Record ImportRun audit logs
    report_ref = str(report_path) if report_path else None
    session.add(
        ImportRun(
            dataset_name="bus_stops.geojson",
            ran_at=now_iso,
            total_features=len(stop_features),
            imported_count=stops_inserted,
            updated_count=stops_updated,
            rejected_count=len(stops_rejected),
            matched_count=0,
            report_path=report_ref,
            status="SUCCESS",
            notes=f"Total valid stops in DB after run: {session.query(Stop).count()}",
        )
    )
    session.add(
        ImportRun(
            dataset_name="bus_shelters.geojson",
            ran_at=now_iso,
            total_features=len(shelter_features),
            imported_count=shelters_inserted,
            updated_count=shelters_updated,
            rejected_count=len(shelters_rejected),
            matched_count=matched_count,
            report_path=report_ref,
            status="SUCCESS",
            notes=(
                f"Total valid shelters in DB: {session.query(BusShelter).count()}; "
                f"matched <= {match_threshold_m}m: {matched_count} (<= 50m: {matched_within_50m})"
            ),
        )
    )

    session.commit()

    report: Dict[str, Any] = {
        "generated_at_utc": now_iso,
        "city": "Chhatrapati Sambhajinagar",
        "operational_mode": "GIS_PILOT_DEMONSTRATION",
        "bus_stops": {
            "source_file": str(stops_path),
            "total_features": len(stop_features),
            "inserted": stops_inserted,
            "updated": stops_updated,
            "rejected_count": len(stops_rejected),
            "rejected_records": stops_rejected,
            "total_in_database": session.query(Stop).count(),
        },
        "bus_shelters": {
            "source_file": str(shelters_path),
            "total_features": len(shelter_features),
            "inserted": shelters_inserted,
            "updated": shelters_updated,
            "rejected_count": len(shelters_rejected),
            "rejected_records": shelters_rejected,
            "total_in_database": session.query(BusShelter).count(),
        },
        "shelter_matching": {
            "matching_method": "HAVERSINE_NEAREST_STOP",
            "matching_threshold_meters": match_threshold_m,
            "matched_shelters_count": matched_count,
            "matched_within_50m_count": matched_within_50m,
            "distinct_stops_with_shelter_count": len(matched_stop_ids),
            "unmatched_shelters_count": len(unmatched_shelters),
            "unmatched_shelters": unmatched_shelters,
            "accessibility_policy": (
                "Matched shelters record ONLY stop-level 'shelter=VERIFIED_AVAILABLE'. "
                "Wheelchair access, ramps, seating, step-free access, tactile paving, "
                "and vehicle accessibility remain strictly UNKNOWN."
            ),
        },
        "pilot_corridor": {
            "code": pilot_corridor.code,
            "name": pilot_corridor.name,
            "mode": pilot_corridor.mode,
            "route_membership_status": pilot_corridor.route_membership_status,
            "candidate_stops_linked": pilot_linked,
            "verified_routes_created": 0,
        },
    }

    if report_path is not None:
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")

    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Idempotently import raw GIS bus stops & shelters.")
    parser.add_argument("--stops", type=Path, default=RAW_DIR / "bus_stops.geojson")
    parser.add_argument("--shelters", type=Path, default=RAW_DIR / "bus_shelters.geojson")
    parser.add_argument("--threshold-m", type=float, default=100.0)
    parser.add_argument("--db-url", type=str, default=None)
    parser.add_argument("--report", type=Path, default=REPORT_DIR / "gis_import_report.json")
    args = parser.parse_args()

    engine = create_db_engine(args.db_url)
    init_db(engine)

    with Session(engine) as session:
        summary = import_gis_datasets(
            session=session,
            stops_path=args.stops,
            shelters_path=args.shelters,
            match_threshold_m=args.threshold_m,
            report_path=args.report,
        )

    print(json.dumps(summary, indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
