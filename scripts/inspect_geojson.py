"""Inspect raw GeoJSON transportation datasets for Chhatrapati Sambhajinagar.

Reads `bus_stops.geojson` and `bus_shelters.geojson` without modifying them,
validates geometry/coordinates/properties, detects duplicates, inspects shelter
attributes, and writes a machine-readable JSON validation report.
"""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "backend" / "data" / "raw"
REPORT_DIR = PROJECT_ROOT / "backend" / "data" / "validation_reports"

# Approximate bounding box for Chhatrapati Sambhajinagar municipal region (for advisory warnings only)
CITY_BBOX = {
    "min_lat": 19.70,
    "max_lat": 20.05,
    "min_lon": 75.15,
    "max_lon": 75.55,
}

NAME_PROPERTY_KEYS = [
    "Bus_Stop_N",
    "Stop_Name",
    "name",
    "Name",
    "NAME",
    "stop_name",
    "STOP_NAME",
    "bus_stop_name",
    "title",
    "label",
    "name:en",
    "name:mr",
    "name:hi",
]

ID_PROPERTY_KEYS = [
    "BusStopID",
    "Sr_No_",
    "id",
    "ID",
    "@id",
    "osm_id",
    "stop_id",
    "STOP_ID",
    "OBJECTID",
    "fid",
    "FID",
    "code",
]


def haversine_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6371000.0
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = (
        math.sin(dphi / 2.0) ** 2
        + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    )
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def extract_point_coordinates(geometry: Any) -> Tuple[Optional[float], Optional[float], Optional[str]]:
    """Return (latitude, longitude, error_message) from a GeoJSON geometry object."""
    if not isinstance(geometry, dict):
        return None, None, "Missing or non-object geometry"

    geom_type = geometry.get("type")
    coords = geometry.get("coordinates")

    if coords is None:
        return None, None, f"Missing coordinates for geometry type {geom_type}"

    lon: Optional[float] = None
    lat: Optional[float] = None

    try:
        if geom_type == "Point":
            if not isinstance(coords, (list, tuple)) or len(coords) < 2:
                return None, None, "Point coordinates must have at least [lon, lat]"
            lon, lat = float(coords[0]), float(coords[1])
        elif geom_type == "MultiPoint":
            if not coords or not isinstance(coords[0], (list, tuple)) or len(coords[0]) < 2:
                return None, None, "Invalid MultiPoint coordinates"
            lon, lat = float(coords[0][0]), float(coords[0][1])
        elif geom_type == "Polygon":
            ring = coords[0] if coords and isinstance(coords[0], list) else []
            if not ring:
                return None, None, "Empty Polygon ring"
            lon = sum(float(p[0]) for p in ring) / len(ring)
            lat = sum(float(p[1]) for p in ring) / len(ring)
        elif geom_type == "MultiPolygon":
            ring = coords[0][0] if coords and coords[0] and coords[0][0] else []
            if not ring:
                return None, None, "Empty MultiPolygon ring"
            lon = sum(float(p[0]) for p in ring) / len(ring)
            lat = sum(float(p[1]) for p in ring) / len(ring)
        else:
            return None, None, f"Unsupported geometry type: {geom_type}"
    except (TypeError, ValueError, IndexError) as exc:
        return None, None, f"Non-numeric or malformed coordinates: {exc}"

    if math.isnan(lat) or math.isnan(lon) or math.isinf(lat) or math.isinf(lon):
        return None, None, "Coordinate is NaN or infinite"

    if not (-90.0 <= lat <= 90.0) or not (-180.0 <= lon <= 180.0):
        return None, None, f"Coordinates out of WGS84 range: lat={lat}, lon={lon}"

    if lat == 0.0 and lon == 0.0:
        return None, None, "Null Island (0, 0) coordinate detected"

    return round(lat, 7), round(lon, 7), None


def extract_first_property(props: Dict[str, Any], keys: List[str]) -> Optional[str]:
    for key in keys:
        val = props.get(key)
        if val is not None and str(val).strip():
            return str(val).strip()
    return None


def inspect_geojson_file(path: Path, dataset_role: str) -> Dict[str, Any]:
    """Inspect a single GeoJSON file and produce structured diagnostics."""
    result: Dict[str, Any] = {
        "dataset_role": dataset_role,
        "file_path": str(path),
        "exists": path.exists(),
        "valid_geojson": False,
        "total_features": 0,
        "valid_coordinate_features": 0,
        "malformed_coordinates": [],
        "missing_properties_count": 0,
        "outside_city_bbox": [],
        "duplicate_ids": [],
        "duplicate_coordinates": [],
        "property_keys": {},
        "named_features_count": 0,
        "unnamed_features_count": 0,
        "sample_names": [],
        "extracted_records": [],
        "errors": [],
    }

    if not path.exists():
        result["errors"].append(f"File not found: {path}")
        return result

    try:
        raw_text = path.read_text(encoding="utf-8")
        payload = json.loads(raw_text)
    except Exception as exc:
        result["errors"].append(f"Failed to parse JSON: {exc}")
        return result

    if not isinstance(payload, dict) or payload.get("type") != "FeatureCollection":
        result["errors"].append("GeoJSON root must be a FeatureCollection object.")
        return result

    features = payload.get("features")
    if not isinstance(features, list):
        result["errors"].append("FeatureCollection 'features' must be a list.")
        return result

    result["valid_geojson"] = True
    result["total_features"] = len(features)

    prop_key_counts: Counter[str] = Counter()
    seen_ids: Dict[str, List[int]] = defaultdict(list)
    seen_coords: Dict[Tuple[float, float], List[int]] = defaultdict(list)
    named_list: List[str] = []

    for idx, feat in enumerate(features):
        if not isinstance(feat, dict) or feat.get("type") != "Feature":
            result["malformed_coordinates"].append(
                {"feature_index": idx, "error": "Entry is not a valid GeoJSON Feature"}
            )
            continue

        props = feat.get("properties")
        if not isinstance(props, dict) or len(props) == 0:
            result["missing_properties_count"] += 1
            props = {}
        else:
            for k, v in props.items():
                if v is not None and str(v).strip() != "":
                    prop_key_counts[k] += 1

        feat_id = feat.get("id")
        if feat_id is None:
            feat_id = extract_first_property(props, ID_PROPERTY_KEYS)
        if feat_id is not None:
            seen_ids[str(feat_id)].append(idx)

        name = extract_first_property(props, NAME_PROPERTY_KEYS)
        if name:
            result["named_features_count"] += 1
            named_list.append(name)
        else:
            result["unnamed_features_count"] += 1

        lat, lon, coord_err = extract_point_coordinates(feat.get("geometry"))
        if coord_err is not None or lat is None or lon is None:
            result["malformed_coordinates"].append(
                {"feature_index": idx, "id": feat_id, "name": name, "error": coord_err}
            )
            continue

        result["valid_coordinate_features"] += 1
        coord_key = (round(lat, 6), round(lon, 6))
        seen_coords[coord_key].append(idx)

        if not (
            CITY_BBOX["min_lat"] <= lat <= CITY_BBOX["max_lat"]
            and CITY_BBOX["min_lon"] <= lon <= CITY_BBOX["max_lon"]
        ):
            result["outside_city_bbox"].append(
                {"feature_index": idx, "id": feat_id, "name": name, "lat": lat, "lon": lon}
            )

        result["extracted_records"].append(
            {
                "feature_index": idx,
                "external_id": str(feat_id) if feat_id is not None else f"{dataset_role}_{idx}",
                "name": name,
                "latitude": lat,
                "longitude": lon,
                "properties": props,
            }
        )

    result["property_keys"] = dict(prop_key_counts.most_common())
    result["duplicate_ids"] = [
        {"id": k, "feature_indices": v} for k, v in seen_ids.items() if len(v) > 1
    ]
    result["duplicate_coordinates"] = [
        {"latitude": k[0], "longitude": k[1], "feature_indices": v}
        for k, v in seen_coords.items()
        if len(v) > 1
    ]
    result["sample_names"] = sorted(set(named_list))[:50]
    return result


def cross_reference_shelters(
    stops: List[Dict[str, Any]],
    shelters: List[Dict[str, Any]],
    max_distance_m: float = 50.0,
) -> List[Dict[str, Any]]:
    """Find shelters near stops for inspection only (does NOT infer wheelchair access)."""
    matches: List[Dict[str, Any]] = []
    for stop in stops:
        nearest: Optional[Dict[str, Any]] = None
        nearest_dist = float("inf")
        for shelter in shelters:
            dist = haversine_m(
                stop["latitude"], stop["longitude"], shelter["latitude"], shelter["longitude"]
            )
            if dist <= max_distance_m and dist < nearest_dist:
                nearest_dist = dist
                nearest = shelter
        if nearest is not None:
            matches.append(
                {
                    "stop_external_id": stop["external_id"],
                    "stop_name": stop["name"],
                    "shelter_external_id": nearest["external_id"],
                    "shelter_name": nearest["name"],
                    "distance_meters": round(nearest_dist, 1),
                    "shelter_properties": nearest["properties"],
                    "note": "Spatial proximity only; requires verification and does NOT prove wheelchair accessibility.",
                }
            )
    return matches


def inspect_all(
    stops_path: Path,
    shelters_path: Path,
    output_path: Path,
    proximity_meters: float = 50.0,
) -> Dict[str, Any]:
    stops_report = inspect_geojson_file(stops_path, "bus_stops")
    shelters_report = inspect_geojson_file(shelters_path, "bus_shelters")

    shelter_matches: List[Dict[str, Any]] = []
    if stops_report["valid_geojson"] and shelters_report["valid_geojson"]:
        shelter_matches = cross_reference_shelters(
            stops_report["extracted_records"],
            shelters_report["extracted_records"],
            max_distance_m=proximity_meters,
        )

    # Keep full report readable while summarizing extracted records
    summary_report = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "city": "Chhatrapati Sambhajinagar",
        "disclaimer": (
            "GIS bus stop and shelter coordinates do NOT establish operating bus routes, "
            "stop sequences, timetables, fares, or wheelchair accessibility. "
            "Separate verification is mandatory before operational import."
        ),
        "bus_stops": {k: v for k, v in stops_report.items() if k != "extracted_records"},
        "bus_shelters": {k: v for k, v in shelters_report.items() if k != "extracted_records"},
        "spatial_shelter_matches_count": len(shelter_matches),
        "spatial_shelter_matches_sample": shelter_matches[:50],
        "named_stops_catalog": [
            {
                "external_id": r["external_id"],
                "name": r["name"],
                "latitude": r["latitude"],
                "longitude": r["longitude"],
            }
            for r in stops_report["extracted_records"]
            if r["name"]
        ],
    }

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(summary_report, indent=2, ensure_ascii=False), encoding="utf-8")
    return summary_report


def main() -> int:
    parser = argparse.ArgumentParser(description="Inspect raw GeoJSON bus stops & shelters.")
    parser.add_argument(
        "--stops", type=Path, default=RAW_DIR / "bus_stops.geojson", help="Path to bus_stops.geojson"
    )
    parser.add_argument(
        "--shelters",
        type=Path,
        default=RAW_DIR / "bus_shelters.geojson",
        help="Path to bus_shelters.geojson",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=REPORT_DIR / "geojson_inspection_report.json",
        help="Output JSON report path",
    )
    parser.add_argument("--proximity-meters", type=float, default=50.0)
    args = parser.parse_args()

    report = inspect_all(args.stops, args.shelters, args.output, args.proximity_meters)

    print("=== GeoJSON Inspection Summary ===")
    for key in ("bus_stops", "bus_shelters"):
        section = report[key]
        print(f"\n[{key}] {section['file_path']}")
        if not section["exists"]:
            print("  STATUS: MISSING")
            continue
        print(f"  Valid GeoJSON: {section['valid_geojson']}")
        print(f"  Total features: {section['total_features']}")
        print(f"  Valid coordinates: {section['valid_coordinate_features']}")
        print(f"  Malformed coordinates: {len(section['malformed_coordinates'])}")
        print(f"  Named / Unnamed: {section['named_features_count']} / {section['unnamed_features_count']}")
        print(f"  Duplicate IDs: {len(section['duplicate_ids'])}")
        print(f"  Duplicate coordinates: {len(section['duplicate_coordinates'])}")
        print(f"  Outside city bbox: {len(section['outside_city_bbox'])}")
        print(f"  Property keys: {list(section['property_keys'].keys())[:15]}")
    print(f"\nSpatial stop-shelter matches (<= {args.proximity_meters}m): {report['spatial_shelter_matches_count']}")
    print(f"Validation report written to: {args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
