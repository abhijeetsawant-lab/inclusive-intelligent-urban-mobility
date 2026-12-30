"""Tests for GeoJSON inspection, CSV validation, and idempotent DB import."""

from __future__ import annotations

import json
from pathlib import Path

from sqlalchemy.orm import Session

from app.models.transport import Stop
from import_transport_data import import_processed_data
from inspect_geojson import inspect_all
from validate_dataset import validate_processed_dataset


def test_geojson_inspector_detects_duplicates_malformed_and_shelters(tmp_path: Path):
    stops_geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": "stop_1",
                "properties": {"name": "Station Road"},
                "geometry": {"type": "Point", "coordinates": [75.3112, 19.8601]},
            },
            {
                "type": "Feature",
                "id": "stop_1",  # duplicate ID & duplicate coord
                "properties": {"name": "Station Road Duplicate"},
                "geometry": {"type": "Point", "coordinates": [75.3112, 19.8601]},
            },
            {
                "type": "Feature",
                "id": "stop_bad",
                "properties": {},
                "geometry": {"type": "Point", "coordinates": [999.0, 200.0]},
            },
        ],
    }
    shelters_geojson = {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": "sh_1",
                "properties": {"shelter": "yes", "bench": "yes"},
                "geometry": {"type": "Point", "coordinates": [75.3113, 19.8601]},
            }
        ],
    }

    stops_file = tmp_path / "bus_stops.geojson"
    shelters_file = tmp_path / "bus_shelters.geojson"
    report_file = tmp_path / "report.json"
    stops_file.write_text(json.dumps(stops_geojson), encoding="utf-8")
    shelters_file.write_text(json.dumps(shelters_geojson), encoding="utf-8")

    report = inspect_all(stops_file, shelters_file, report_file)
    assert report_file.exists()
    assert report["bus_stops"]["total_features"] == 3
    assert report["bus_stops"]["valid_coordinate_features"] == 2
    assert len(report["bus_stops"]["malformed_coordinates"]) == 1
    assert len(report["bus_stops"]["duplicate_ids"]) == 1
    assert len(report["bus_stops"]["duplicate_coordinates"]) == 1
    assert report["bus_stops"]["missing_properties_count"] == 1
    assert report["spatial_shelter_matches_count"] == 2


def test_dataset_validator_and_safe_idempotent_import(tmp_path: Path, empty_db_session: Session):
    (tmp_path / "sources_metadata.json").write_text(
        json.dumps(
            {
                "sources": [
                    {
                        "source_name": "TEST_GIS",
                        "source_type": "GIS_DATASET",
                        "source_reference": "test://gis",
                        "date_collected": "2026-12-30",
                        "date_verified": "2026-12-30",
                        "verification_status": "VERIFIED",
                        "confidence": "HIGH",
                    }
                ]
            }
        ),
        encoding="utf-8",
    )
    (tmp_path / "stops.csv").write_text(
        "external_stop_id,name,alternate_names,latitude,longitude,location_description,verification_status,confidence,source_name,date_collected,date_verified,notes\n"
        "S1,Stop One,S One,19.86,75.31,Desc,VERIFIED,HIGH,TEST_GIS,2026-12-30,2026-12-30,\n"
        "S2,Stop Two,S Two,19.87,75.32,Desc,VERIFIED,HIGH,TEST_GIS,2026-12-30,2026-12-30,\n",
        encoding="utf-8",
    )
    (tmp_path / "routes.csv").write_text(
        "route_number,route_name,direction,verification_status,confidence,source_name,date_collected,date_verified,notes\n"
        "R1,Corridor One,FORWARD,VERIFIED,HIGH,TEST_GIS,2026-12-30,2026-12-30,\n",
        encoding="utf-8",
    )
    (tmp_path / "route_stops.csv").write_text(
        "route_number,direction,external_stop_id,sequence_number\n"
        "R1,FORWARD,S1,1\n"
        "R1,FORWARD,S2,2\n",
        encoding="utf-8",
    )
    (tmp_path / "route_segments.csv").write_text(
        "route_number,direction,from_stop_id,to_stop_id,duration_minutes,distance_km,duration_source,verification_status,notes\n"
        "R1,FORWARD,S1,S2,8,2.1,VERIFIED_STOP_TIMING,VERIFIED,\n",
        encoding="utf-8",
    )
    (tmp_path / "schedules.csv").write_text(
        "route_number,direction,first_departure,last_departure,frequency_minutes,service_days,verification_status,source_name,date_verified,notes\n"
        "R1,FORWARD,07:00,21:00,15,Mon-Sun,VERIFIED,TEST_GIS,2026-12-30,\n",
        encoding="utf-8",
    )
    (tmp_path / "fare_rules.csv").write_text(
        "route_number,direction,fare_type,fare_amount,currency,applicability,min_stops,max_stops,verification_status,source_name,notes\n"
        "R1,FORWARD,FLAT,10,INR,ALL,1,5,VERIFIED,TEST_GIS,\n",
        encoding="utf-8",
    )
    (tmp_path / "accessibility.csv").write_text(
        "entity_type,external_stop_id,route_number,direction,feature_name,feature_status,verification_source,source_name,verified_at,notes\n"
        "stop,S1,,,shelter,VERIFIED_AVAILABLE,GIS,TEST_GIS,2026-12-30,\n"
        "vehicle,,R1,FORWARD,wheelchair_ramp,UNKNOWN,,TEST_GIS,,\n",
        encoding="utf-8",
    )

    val = validate_processed_dataset(tmp_path)
    assert val["valid"] is True

    res1 = import_processed_data(empty_db_session, tmp_path)
    assert res1["success"] is True
    assert res1["inserted"]["stops"] == 2
    assert res1["inserted"]["vehicle_accessibility"] == 1

    # Re-import with UNVERIFIED downgrade attempt -> must protect VERIFIED stop!
    (tmp_path / "stops.csv").write_text(
        "external_stop_id,name,alternate_names,latitude,longitude,location_description,verification_status,confidence,source_name,date_collected,date_verified,notes\n"
        "S1,Downgraded Name,S One,19.86,75.31,Desc,UNVERIFIED,LOW,TEST_GIS,2026-12-30,,\n"
        "S2,Stop Two,S Two,19.87,75.32,Desc,VERIFIED,HIGH,TEST_GIS,2026-12-30,2026-12-30,\n",
        encoding="utf-8",
    )
    res2 = import_processed_data(empty_db_session, tmp_path)
    assert res2["success"] is True
    assert any("Stop 'S1'" in msg for msg in res2["skipped_protected"])
    stop1 = empty_db_session.query(Stop).filter_by(external_stop_id="S1").first()
    assert stop1 is not None
    assert stop1.name == "Stop One"
    assert stop1.verification_status == "VERIFIED"
