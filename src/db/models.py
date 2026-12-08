"""SQLAlchemy 2.0 ORM models mirroring `src/db/schema.sql`."""

from datetime import date, datetime
from decimal import Decimal
from typing import Any
from uuid import UUID

from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Double,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    String,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    """Declarative base for all ORM models."""


class Dataset(Base):
    __tablename__ = "datasets"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(50), unique=True, nullable=False)
    title: Mapped[str] = mapped_column(Text, nullable=False)
    source_url: Mapped[str] = mapped_column(Text, nullable=False)
    license: Mapped[str] = mapped_column(String(100), nullable=False)
    snapshot_date: Mapped[date] = mapped_column(Date, nullable=False)
    is_default: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    raw_row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    cleaned_row_count: Mapped[int] = mapped_column(Integer, nullable=False)
    dropped_breakdown: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
    loaded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class MetroStation(Base):
    __tablename__ = "metro_stations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    osm_id: Mapped[int] = mapped_column(BigInteger, unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    line: Mapped[str | None] = mapped_column(String(60), nullable=True)
    lat: Mapped[float] = mapped_column(Double, nullable=False)
    lng: Mapped[float] = mapped_column(Double, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Locality(Base):
    __tablename__ = "localities"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), unique=True, nullable=False)
    zone: Mapped[str | None] = mapped_column(String(40), nullable=True)
    lat: Mapped[float | None] = mapped_column(Double, nullable=True)
    lng: Mapped[float | None] = mapped_column(Double, nullable=True)
    geocode_source: Mapped[str | None] = mapped_column(String(40), nullable=True)
    nearest_metro_id: Mapped[int | None] = mapped_column(
        Integer, ForeignKey("metro_stations.id", ondelete="SET NULL"), nullable=True
    )
    nearest_metro_km: Mapped[Decimal | None] = mapped_column(Numeric(6, 2), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class LocalityAlias(Base):
    __tablename__ = "locality_aliases"

    raw_name_normalized: Mapped[str] = mapped_column(String(200), primary_key=True)
    locality_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("localities.id", ondelete="CASCADE"), nullable=False
    )


class Listing(Base):
    __tablename__ = "listings"

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    dataset_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("datasets.id", ondelete="CASCADE"), nullable=False
    )
    record_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    locality_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("localities.id", ondelete="CASCADE"), nullable=False
    )
    raw_locality: Mapped[str] = mapped_column(Text, nullable=False)
    bhk: Mapped[int] = mapped_column(SmallInteger, nullable=False)
    rent_inr: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    area_sqft: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    rent_per_sqft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    furnishing: Mapped[str] = mapped_column(String(20), nullable=False)
    property_type: Mapped[str | None] = mapped_column(String(60), nullable=True)
    posted_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class LocalityRentStat(Base):
    __tablename__ = "locality_rent_stats"

    dataset_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("datasets.id", ondelete="CASCADE"), primary_key=True
    )
    locality_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("localities.id", ondelete="CASCADE"), primary_key=True
    )
    bhk: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    furnishing_filter: Mapped[str] = mapped_column(String(20), primary_key=True)
    listing_count: Mapped[int] = mapped_column(Integer, nullable=False)
    median_rent: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    p10_rent: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    p25_rent: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    p75_rent: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    p90_rent: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    min_rent: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    max_rent: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    median_area_sqft: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    median_rent_per_sqft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    p25_rent_per_sqft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    p75_rent_per_sqft: Mapped[Decimal] = mapped_column(Numeric(8, 2), nullable=False)
    confidence: Mapped[str] = mapped_column(String(15), nullable=False)


class OsmPoi(Base):
    __tablename__ = "osm_pois"

    osm_type: Mapped[str] = mapped_column(String(15), primary_key=True)
    osm_id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    subcategory: Mapped[str] = mapped_column(String(60), nullable=False)
    name: Mapped[str | None] = mapped_column(Text, nullable=True)
    lat: Mapped[float] = mapped_column(Double, nullable=False)
    lng: Mapped[float] = mapped_column(Double, nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class LocalityAmenity(Base):
    __tablename__ = "locality_amenities"

    locality_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("localities.id", ondelete="CASCADE"), primary_key=True
    )
    groceries_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    healthcare_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    restaurants_cafes_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    parks_fitness_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    banks_transit_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    total_pois: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    raw_amenity_score: Mapped[Decimal] = mapped_column(
        Numeric(8, 4), nullable=False, default=Decimal("0")
    )
    enriched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class Workplace(Base):
    __tablename__ = "workplaces"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    slug: Mapped[str] = mapped_column(String(60), unique=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    short_name: Mapped[str] = mapped_column(String(60), nullable=False)
    corridor_description: Mapped[str | None] = mapped_column(Text, nullable=True)
    lat: Mapped[float] = mapped_column(Double, nullable=False)
    lng: Mapped[float] = mapped_column(Double, nullable=False)


class CommuteMatrix(Base):
    __tablename__ = "commute_matrix"

    locality_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("localities.id", ondelete="CASCADE"), primary_key=True
    )
    workplace_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("workplaces.id", ondelete="CASCADE"), primary_key=True
    )
    distance_km: Mapped[Decimal] = mapped_column(Numeric(6, 2), nullable=False)
    duration_min: Mapped[Decimal] = mapped_column(Numeric(6, 1), nullable=False)
    routing_source: Mapped[str] = mapped_column(String(30), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, server_default=func.now()
    )


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id: Mapped[UUID] = mapped_column(PG_UUID(as_uuid=True), primary_key=True)
    stage: Mapped[str] = mapped_column(String(50), nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    summary: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, default=dict)
