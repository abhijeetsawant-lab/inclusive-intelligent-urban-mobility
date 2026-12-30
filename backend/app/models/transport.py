"""Relational SQLAlchemy models for verified GIS and public transportation data."""

from __future__ import annotations

import json
from typing import List, Optional

from sqlalchemy import (
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.constants import AccessibilityStatus, DurationSource, VerificationStatus
from app.database.session import Base


class DataSource(Base):
    __tablename__ = "data_sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), unique=True, nullable=False, index=True)
    source_type: Mapped[str] = mapped_column(String(100), nullable=False)
    reference: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    collected_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    verified_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=VerificationStatus.UNKNOWN.value
    )
    confidence: Mapped[str] = mapped_column(String(32), nullable=False, default="UNKNOWN")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    stops: Mapped[List["Stop"]] = relationship(back_populates="source")
    routes: Mapped[List["Route"]] = relationship(back_populates="source")
    schedules: Mapped[List["Schedule"]] = relationship(back_populates="source")
    fare_rules: Mapped[List["FareRule"]] = relationship(back_populates="source")
    shelters: Mapped[List["BusShelter"]] = relationship(back_populates="source")


class Stop(Base):
    __tablename__ = "stops"
    __table_args__ = (
        CheckConstraint("latitude >= -90.0 AND latitude <= 90.0", name="ck_stops_lat_range"),
        CheckConstraint("longitude >= -180.0 AND longitude <= 180.0", name="ck_stops_lon_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_stop_id: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False, index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    alternate_names: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    location_description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=VerificationStatus.UNKNOWN.value
    )
    confidence: Mapped[str] = mapped_column(String(32), nullable=False, default="UNKNOWN")
    date_collected: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    date_verified: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )

    source: Mapped[Optional[DataSource]] = relationship(back_populates="stops")
    route_stops: Mapped[List["RouteStop"]] = relationship(
        back_populates="stop", cascade="all, delete-orphan"
    )
    accessibility_features: Mapped[List["AccessibilityFeature"]] = relationship(
        back_populates="stop", cascade="all, delete-orphan"
    )
    shelter_matches: Mapped[List["ShelterStopMatch"]] = relationship(
        back_populates="stop", cascade="all, delete-orphan"
    )
    pilot_memberships: Mapped[List["PilotCorridorStop"]] = relationship(
        back_populates="stop", cascade="all, delete-orphan"
    )

    def get_alternate_names_list(self) -> List[str]:
        if not self.alternate_names:
            return []
        raw = self.alternate_names.strip()
        if raw.startswith("["):
            try:
                parsed = json.loads(raw)
                if isinstance(parsed, list):
                    return [str(x).strip() for x in parsed if str(x).strip()]
            except json.JSONDecodeError:
                pass
        return [part.strip() for part in raw.split("|") if part.strip()]


class BusShelter(Base):
    """Physical bus shelter GIS features imported from bus_shelters.geojson."""

    __tablename__ = "bus_shelters"
    __table_args__ = (
        CheckConstraint("latitude >= -90.0 AND latitude <= 90.0", name="ck_shelters_lat_range"),
        CheckConstraint("longitude >= -180.0 AND longitude <= 180.0", name="ck_shelters_lon_range"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_shelter_id: Mapped[str] = mapped_column(
        String(128), unique=True, nullable=False, index=True
    )
    fid: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    sr_no: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    foundation_present: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    shelter_present: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    mupi_1: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    mupi_2: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    mupi_3: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    mupi_4: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=VerificationStatus.SOURCE_REPORTED.value
    )
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    source: Mapped[Optional[DataSource]] = relationship(back_populates="shelters")
    stop_match: Mapped[Optional["ShelterStopMatch"]] = relationship(
        back_populates="shelter", uselist=False, cascade="all, delete-orphan"
    )


class ShelterStopMatch(Base):
    """Geographic distance match between a GIS bus shelter and its nearest GIS bus stop."""

    __tablename__ = "shelter_stop_matches"
    __table_args__ = (
        UniqueConstraint("shelter_id", name="uq_shelter_single_nearest_match"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    shelter_id: Mapped[int] = mapped_column(
        ForeignKey("bus_shelters.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_id: Mapped[int] = mapped_column(
        ForeignKey("stops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    distance_meters: Mapped[float] = mapped_column(Float, nullable=False)
    matching_threshold_meters: Mapped[float] = mapped_column(Float, nullable=False, default=100.0)
    matching_method: Mapped[str] = mapped_column(
        String(64), nullable=False, default="HAVERSINE_NEAREST_STOP"
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=VerificationStatus.ESTIMATED.value
    )
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    shelter: Mapped[BusShelter] = relationship(back_populates="stop_match")
    stop: Mapped[Stop] = relationship(back_populates="shelter_matches")
    source: Mapped[Optional[DataSource]] = relationship()


class PilotCorridor(Base):
    """Configurable candidate pilot corridor (strictly separated from verified operational routes)."""

    __tablename__ = "pilot_corridors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    candidate_route_ref: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    mode: Mapped[str] = mapped_column(
        String(64), nullable=False, default="GIS_PILOT_DEMONSTRATION"
    )
    route_membership_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=VerificationStatus.UNVERIFIED.value
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    pilot_stops: Mapped[List["PilotCorridorStop"]] = relationship(
        back_populates="corridor",
        cascade="all, delete-orphan",
        order_by="PilotCorridorStop.candidate_sequence",
    )


class PilotCorridorStop(Base):
    __tablename__ = "pilot_corridor_stops"
    __table_args__ = (
        UniqueConstraint("corridor_id", "candidate_sequence", name="uq_pilot_corridor_seq"),
        UniqueConstraint("corridor_id", "stop_id", name="uq_pilot_corridor_stop"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    corridor_id: Mapped[int] = mapped_column(
        ForeignKey("pilot_corridors.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_id: Mapped[int] = mapped_column(
        ForeignKey("stops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    candidate_sequence: Mapped[int] = mapped_column(Integer, nullable=False)
    evidence_note: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=VerificationStatus.UNVERIFIED.value
    )

    corridor: Mapped[PilotCorridor] = relationship(back_populates="pilot_stops")
    stop: Mapped[Stop] = relationship(back_populates="pilot_memberships")


class ImportRun(Base):
    """Audit log of GIS and transportation data import runs."""

    __tablename__ = "import_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    dataset_name: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    ran_at: Mapped[str] = mapped_column(String(64), nullable=False)
    total_features: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    imported_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    updated_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    rejected_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    matched_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    report_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default="SUCCESS")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class DemoPilotServiceRecord(Base):
    """Separate SQLite table storing the explicitly labelled DEMO_SIMULATED pilot bus service.

    Kept strictly separate from verified operational `routes`, `schedules`, and `fare_rules`
    so simulated demonstration values can NEVER masquerade as verified transit records.
    """

    __tablename__ = "demo_pilot_services"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_code: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    route_name: Mapped[str] = mapped_column(String(255), nullable=False)
    direction: Mapped[str] = mapped_column(String(64), nullable=False, default="FORWARD")
    source_label: Mapped[str] = mapped_column(String(64), nullable=False, default="DEMO_SIMULATED")
    badge_text: Mapped[str] = mapped_column(
        String(128), nullable=False, default="DEMO MODE — SIMULATED BUS SCHEDULE"
    )
    disclaimer: Mapped[str] = mapped_column(Text, nullable=False)
    estimated_duration_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=18)
    demonstration_fare_inr: Mapped[float] = mapped_column(Float, nullable=False, default=15.0)
    currency: Mapped[str] = mapped_column(String(16), nullable=False, default="INR")
    frequency_minutes: Mapped[int] = mapped_column(Integer, nullable=False, default=20)
    first_departure: Mapped[str] = mapped_column(String(16), nullable=False, default="07:00")
    last_departure: Mapped[str] = mapped_column(String(16), nullable=False, default="21:00")
    operating_days: Mapped[str] = mapped_column(String(128), nullable=False, default="Monday–Sunday")
    timezone_name: Mapped[str] = mapped_column(String(64), nullable=False, default="Asia/Kolkata")
    config_path: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    demo_stops: Mapped[List["DemoPilotStop"]] = relationship(
        back_populates="service",
        cascade="all, delete-orphan",
        order_by="DemoPilotStop.sequence_number",
    )
    demo_segments: Mapped[List["DemoPilotSegment"]] = relationship(
        back_populates="service",
        cascade="all, delete-orphan",
        order_by="DemoPilotSegment.sequence_number",
    )


class DemoPilotStop(Base):
    """Ordered stop references inside the separate DEMO_SIMULATED network."""

    __tablename__ = "demo_pilot_stops"
    __table_args__ = (
        UniqueConstraint("service_id", "sequence_number", name="uq_demo_pilot_seq"),
        UniqueConstraint("service_id", "stop_id", name="uq_demo_pilot_stop"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    service_id: Mapped[int] = mapped_column(
        ForeignKey("demo_pilot_services.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_id: Mapped[int] = mapped_column(
        ForeignKey("stops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)

    service: Mapped[DemoPilotServiceRecord] = relationship(back_populates="demo_stops")
    stop: Mapped[Stop] = relationship()


class DemoPilotSegment(Base):
    """Stop-to-stop distance (GIS Haversine) & simulated duration per DEMO route."""

    __tablename__ = "demo_pilot_segments"
    __table_args__ = (
        UniqueConstraint("service_id", "sequence_number", name="uq_demo_seg_seq"),
        UniqueConstraint("service_id", "from_stop_id", "to_stop_id", name="uq_demo_seg_pair"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    service_id: Mapped[int] = mapped_column(
        ForeignKey("demo_pilot_services.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_stop_id: Mapped[int] = mapped_column(
        ForeignKey("stops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    to_stop_id: Mapped[int] = mapped_column(
        ForeignKey("stops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, nullable=False)
    duration_minutes: Mapped[float] = mapped_column(Float, nullable=False)
    measurement_method: Mapped[str] = mapped_column(
        String(128), nullable=False, default="GIS_HAVERSINE_WGS84"
    )

    service: Mapped[DemoPilotServiceRecord] = relationship(back_populates="demo_segments")
    from_stop: Mapped[Stop] = relationship(foreign_keys=[from_stop_id])
    to_stop: Mapped[Stop] = relationship(foreign_keys=[to_stop_id])


class DemoFareSlab(Base):
    """Configurable distance-based fare slabs for the DEMO_SIMULATED network."""

    __tablename__ = "demo_fare_slabs"
    __table_args__ = (UniqueConstraint("min_km", "max_km", name="uq_demo_fare_slab_range"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    min_km: Mapped[float] = mapped_column(Float, nullable=False)
    max_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    fare_inr: Mapped[float] = mapped_column(Float, nullable=False)
    label: Mapped[str] = mapped_column(String(128), nullable=False)
    currency: Mapped[str] = mapped_column(String(16), nullable=False, default="INR")
    source_label: Mapped[str] = mapped_column(String(64), nullable=False, default="DEMO_SIMULATED")


class Route(Base):
    __tablename__ = "routes"
    __table_args__ = (
        UniqueConstraint("route_number", "direction", name="uq_route_number_direction"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_number: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    route_name: Mapped[str] = mapped_column(String(255), nullable=False)
    direction: Mapped[str] = mapped_column(String(64), nullable=False)
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True, index=True
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=VerificationStatus.UNKNOWN.value
    )
    confidence: Mapped[str] = mapped_column(String(32), nullable=False, default="UNKNOWN")
    date_collected: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    date_verified: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    source: Mapped[Optional[DataSource]] = relationship(back_populates="routes")
    route_stops: Mapped[List["RouteStop"]] = relationship(
        back_populates="route",
        cascade="all, delete-orphan",
        order_by="RouteStop.sequence_number",
    )
    segments: Mapped[List["RouteSegment"]] = relationship(
        back_populates="route", cascade="all, delete-orphan"
    )
    schedules: Mapped[List["Schedule"]] = relationship(
        back_populates="route", cascade="all, delete-orphan"
    )
    fare_rules: Mapped[List["FareRule"]] = relationship(
        back_populates="route", cascade="all, delete-orphan"
    )
    vehicle_accessibility: Mapped[List["VehicleAccessibility"]] = relationship(
        back_populates="route", cascade="all, delete-orphan"
    )


class RouteStop(Base):
    __tablename__ = "route_stops"
    __table_args__ = (
        UniqueConstraint(
            "route_id", "sequence_number", "direction", name="uq_route_stop_seq"
        ),
        UniqueConstraint("route_id", "stop_id", "direction", name="uq_route_stop_member"),
        Index("ix_route_stops_route_seq", "route_id", "sequence_number"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    stop_id: Mapped[int] = mapped_column(
        ForeignKey("stops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    sequence_number: Mapped[int] = mapped_column(Integer, nullable=False)
    direction: Mapped[str] = mapped_column(String(64), nullable=False)

    route: Mapped[Route] = relationship(back_populates="route_stops")
    stop: Mapped[Stop] = relationship(back_populates="route_stops")


class RouteSegment(Base):
    __tablename__ = "route_segments"
    __table_args__ = (
        UniqueConstraint(
            "route_id", "from_stop_id", "to_stop_id", name="uq_route_segment_pair"
        ),
        CheckConstraint("from_stop_id != to_stop_id", name="ck_segment_distinct_stops"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    from_stop_id: Mapped[int] = mapped_column(
        ForeignKey("stops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    to_stop_id: Mapped[int] = mapped_column(
        ForeignKey("stops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    duration_minutes: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    distance_km: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    duration_source: Mapped[str] = mapped_column(
        String(64), nullable=False, default=DurationSource.UNKNOWN.value
    )
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=VerificationStatus.UNKNOWN.value
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    route: Mapped[Route] = relationship(back_populates="segments")
    from_stop: Mapped[Stop] = relationship(foreign_keys=[from_stop_id])
    to_stop: Mapped[Stop] = relationship(foreign_keys=[to_stop_id])


class Schedule(Base):
    __tablename__ = "schedules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    direction: Mapped[str] = mapped_column(String(64), nullable=False)
    first_departure: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    last_departure: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    frequency_minutes: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    service_days: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=VerificationStatus.UNKNOWN.value
    )
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    route: Mapped[Route] = relationship(back_populates="schedules")
    source: Mapped[Optional[DataSource]] = relationship(back_populates="schedules")


class FareRule(Base):
    __tablename__ = "fare_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    fare_type: Mapped[str] = mapped_column(String(64), nullable=False)
    fare_amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(16), nullable=False, default="INR")
    applicability: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    min_stops: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    max_stops: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=VerificationStatus.UNKNOWN.value
    )
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True
    )
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    route: Mapped[Route] = relationship(back_populates="fare_rules")
    source: Mapped[Optional[DataSource]] = relationship(back_populates="fare_rules")


class AccessibilityFeature(Base):
    """Stop-level accessibility attributes (strictly separate from vehicle accessibility)."""

    __tablename__ = "accessibility_features"
    __table_args__ = (
        UniqueConstraint("stop_id", "feature_name", name="uq_stop_accessibility_feature"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    stop_id: Mapped[int] = mapped_column(
        ForeignKey("stops.id", ondelete="CASCADE"), nullable=False, index=True
    )
    feature_name: Mapped[str] = mapped_column(String(100), nullable=False)
    feature_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=AccessibilityStatus.UNKNOWN.value
    )
    verification_source: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    stop: Mapped[Stop] = relationship(back_populates="accessibility_features")
    source: Mapped[Optional[DataSource]] = relationship()


class VehicleAccessibility(Base):
    """Vehicle/route-level accessibility attributes (never inferred from stop facilities)."""

    __tablename__ = "vehicle_accessibility"
    __table_args__ = (
        UniqueConstraint(
            "route_id", "feature_name", name="uq_vehicle_accessibility_feature"
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    route_id: Mapped[int] = mapped_column(
        ForeignKey("routes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    feature_name: Mapped[str] = mapped_column(String(100), nullable=False)
    feature_status: Mapped[str] = mapped_column(
        String(32), nullable=False, default=AccessibilityStatus.UNKNOWN.value
    )
    verification_source: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    source_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey("data_sources.id", ondelete="SET NULL"), nullable=True
    )
    verified_at: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    route: Mapped[Route] = relationship(back_populates="vehicle_accessibility")
    source: Mapped[Optional[DataSource]] = relationship()
