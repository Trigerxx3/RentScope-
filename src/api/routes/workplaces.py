"""GET /workplaces endpoint returning preset hubs, datasets, metro stations, and bounds."""

from datetime import date

from fastapi import APIRouter, Depends, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.cache import api_response_cache
from src.api.schemas import (
    BoundingBoxOut,
    DatasetMetaOut,
    LocalityIndexItemOut,
    MetroStationPointOut,
    WorkplaceOut,
    WorkplacesResponse,
)
from src.db.session import get_db

router = APIRouter(tags=["Metadata & Workplaces"])


@router.get("/workplaces", response_model=WorkplacesResponse)
def list_workplaces(
    response: Response, db: Session = Depends(get_db)
) -> WorkplacesResponse:
    """Return all preset workplaces, available dataset cohorts, and operational metro points."""
    response.headers["Cache-Control"] = "public, max-age=300"
    cached = api_response_cache.get("workplaces:v1")
    if isinstance(cached, WorkplacesResponse):
        return cached
    wp_rows = (
        db.execute(
            text(
                """
                SELECT id, slug, name, short_name, corridor_description, lat, lng
                FROM workplaces
                ORDER BY id
                """
            )
        )
        .mappings()
        .all()
    )

    ds_rows = (
        db.execute(
            text(
                """
                SELECT slug, title, source_url, license, snapshot_date,
                       is_default, cleaned_row_count
                FROM datasets
                ORDER BY is_default DESC, slug ASC
                """
            )
        )
        .mappings()
        .all()
    )

    metro_rows = (
        db.execute(
            text(
                "SELECT id, name, line, lat, lng FROM metro_stations ORDER BY name ASC"
            )
        )
        .mappings()
        .all()
    )

    locality_rows = (
        db.execute(
            text(
                """
                SELECT DISTINCT l.slug, l.name, l.zone, l.lat, l.lng
                FROM localities l
                JOIN locality_rent_stats s ON s.locality_id = l.id
                WHERE l.lat IS NOT NULL
                  AND l.lng IS NOT NULL
                  AND s.furnishing_filter = 'any'
                  AND s.listing_count >= 3
                ORDER BY l.name ASC
                """
            )
        )
        .mappings()
        .all()
    )

    today = date.today()
    result = WorkplacesResponse(
        workplaces=[
            WorkplaceOut(
                id=int(r["id"]),
                slug=str(r["slug"]),
                name=str(r["name"]),
                short_name=str(r["short_name"]),
                corridor_description=r["corridor_description"],
                lat=float(r["lat"]),
                lng=float(r["lng"]),
            )
            for r in wp_rows
        ],
        localities=[
            LocalityIndexItemOut(
                slug=str(l["slug"]),
                name=str(l["name"]),
                zone=l["zone"],
                lat=float(l["lat"]),
                lng=float(l["lng"]),
            )
            for l in locality_rows
        ],
        custom_workplace_bounds=BoundingBoxOut(
            min_lat=12.70,
            max_lat=13.25,
            min_lng=77.35,
            max_lng=77.88,
        ),
        datasets=[
            DatasetMetaOut(
                slug=str(d["slug"]),
                title=str(d["title"]),
                source_url=str(d["source_url"]),
                license=str(d["license"]),
                snapshot_date=d["snapshot_date"],
                data_age_days=max((today - d["snapshot_date"]).days, 0),
                is_default=bool(d["is_default"]),
                cleaned_row_count=int(d["cleaned_row_count"]),
            )
            for d in ds_rows
        ],
        metro_stations=[
            MetroStationPointOut(
                id=int(m["id"]),
                name=str(m["name"]),
                line=m["line"],
                lat=float(m["lat"]),
                lng=float(m["lng"]),
            )
            for m in metro_rows
        ],
    )
    api_response_cache.set("workplaces:v1", result)
    return result
