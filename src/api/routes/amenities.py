"""Amenities Explorer API endpoints serving cached OpenStreetMap POIs and 1km/2km locality metrics."""

from collections import defaultdict
from typing import Any

import numpy as np
from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.cache import api_response_cache
from src.api.errors import ApiError
from src.api.schemas import (
    AmenitiesLocalitiesResponse,
    AmenityLayerMetricOut,
    LocalityExplorerSummaryOut,
    NearestMetroOut,
)
from src.db.session import get_db

router = APIRouter(tags=["Amenities Explorer"])

SPARSE_OSM_2KM_THRESHOLD = 15

# Order and SQL predicate mapping for all 6 OpenStreetMap Explorer layers
EXPLORER_LAYER_CATALOG: list[dict[str, str]] = [
    {"key": "hospitals", "label": "Hospitals & Clinics", "color": "#0284c7"},
    {"key": "supermarkets", "label": "Supermarkets & Groceries", "color": "#0d9488"},
    {"key": "restaurants_cafes", "label": "Restaurants & Cafes", "color": "#d97706"},
    {"key": "gyms", "label": "Gyms & Fitness", "color": "#7c3aed"},
    {"key": "parks", "label": "Parks & Gardens", "color": "#059669"},
    {"key": "schools", "label": "Schools", "color": "#2563eb"},
]

_LAYER_LABEL_MAP: dict[str, str] = {
    item["key"]: item["label"] for item in EXPLORER_LAYER_CATALOG
}

_LAYER_SQL_MAP: dict[str, str] = {
    "hospitals": "category = 'healthcare'",
    "supermarkets": "category = 'groceries'",
    "restaurants_cafes": "category = 'restaurants_cafes'",
    "gyms": "subcategory IN ('fitness_centre', 'sports_centre')",
    "parks": "subcategory IN ('park', 'garden')",
    "schools": "category = 'schools'",
}


def compute_sparse_osm_note(total_pois_2km: int) -> tuple[bool, str | None]:
    """Return honest OSM coverage warning when mapped POIs within 2 km look thin."""
    if total_pois_2km == 0:
        return (
            True,
            "OpenStreetMap has no mapped amenities within 2 km here yet; local shops and clinics may be undercounted.",
        )
    if total_pois_2km < SPARSE_OSM_2KM_THRESHOLD:
        return (
            True,
            f"OSM coverage varies by area — only {total_pois_2km} mapped POIs within 2 km here, so smaller local amenities may be undercounted.",
        )
    return (False, None)


def fetch_locality_layer_metrics(
    db: Session, locality_ids: list[int] | None = None
) -> dict[int, list[AmenityLayerMetricOut]]:
    """Load precomputed 1km / 2km / nearest metrics grouped by locality_id in display order."""
    if locality_ids is not None and not locality_ids:
        return {}

    sql = """
        SELECT locality_id, layer, count_1km, count_2km, nearest_m, nearest_name
        FROM locality_amenity_metrics
    """
    params: dict[str, Any] = {}
    if locality_ids is not None:
        sql += " WHERE locality_id = ANY(:loc_ids)"
        params["loc_ids"] = locality_ids

    rows = db.execute(text(sql), params).mappings().all()
    by_loc: dict[int, dict[str, AmenityLayerMetricOut]] = defaultdict(dict)
    for r in rows:
        layer_key = str(r["layer"])
        if layer_key not in _LAYER_LABEL_MAP:
            continue
        by_loc[int(r["locality_id"])][layer_key] = AmenityLayerMetricOut(
            layer=layer_key,
            label=_LAYER_LABEL_MAP[layer_key],
            count_1km=int(r["count_1km"]),
            count_2km=int(r["count_2km"]),
            nearest_m=int(r["nearest_m"]) if r["nearest_m"] is not None else None,
            nearest_name=str(r["nearest_name"]) if r["nearest_name"] else None,
        )

    ordered: dict[int, list[AmenityLayerMetricOut]] = {}
    target_ids = locality_ids if locality_ids is not None else list(by_loc.keys())
    for lid in target_ids:
        loc_map = by_loc.get(lid, {})
        ordered[lid] = [
            loc_map.get(
                item["key"],
                AmenityLayerMetricOut(
                    layer=item["key"],
                    label=item["label"],
                    count_1km=0,
                    count_2km=0,
                    nearest_m=None,
                    nearest_name=None,
                ),
            )
            for item in EXPLORER_LAYER_CATALOG
        ]
    return ordered


def _scale_raw_amenity_score(raw: float | None, p5: float, p95: float) -> float | None:
    if raw is None:
        return None
    if p95 <= p5:
        return 50.0
    norm = (raw - p5) / (p95 - p5)
    norm = max(0.0, min(1.0, norm))
    return round(norm * 100.0, 1)


@router.get("/amenities/pois")
def get_amenity_pois_geojson(
    response: Response,
    layers: str = Query(
        default="hospitals,supermarkets,parks",
        description=(
            "Comma-separated list of Explorer layers to return from cached OSM data: "
            "hospitals, supermarkets, restaurants_cafes, gyms, parks, schools."
        ),
    ),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return cached OSM amenity POIs as a GeoJSON FeatureCollection for MapLibre clustering."""
    requested = [part.strip().lower() for part in layers.split(",") if part.strip()]
    if not requested:
        requested = ["hospitals", "supermarkets", "parks"]

    invalid = [layer for layer in requested if layer not in _LAYER_SQL_MAP]
    if invalid:
        raise ApiError(
            status_code=422,
            code="INVALID_AMENITY_LAYER",
            message=(
                f"Unknown amenity layer(s): {', '.join(invalid)}. "
                f"Valid layers: {', '.join(_LAYER_SQL_MAP.keys())}."
            ),
        )

    # Canonicalize cache key order so permutations hit the same server cache entry
    unique_layers = sorted(set(requested))
    cache_key = f"amenities:pois:v1:{','.join(unique_layers)}"
    response.headers["Cache-Control"] = "public, max-age=600"
    cached = api_response_cache.get(cache_key)
    if isinstance(cached, dict):
        return cached

    where_sql = " OR ".join(f"({_LAYER_SQL_MAP[l]})" for l in unique_layers)
    rows = (
        db.execute(
            text(
                f"""
                SELECT
                    CASE
                        WHEN category = 'healthcare' THEN 'hospitals'
                        WHEN category = 'groceries' THEN 'supermarkets'
                        WHEN category = 'restaurants_cafes' THEN 'restaurants_cafes'
                        WHEN subcategory IN ('fitness_centre', 'sports_centre') THEN 'gyms'
                        WHEN subcategory IN ('park', 'garden') THEN 'parks'
                        WHEN category = 'schools' THEN 'schools'
                        ELSE 'other'
                    END AS layer,
                    subcategory,
                    name,
                    lng,
                    lat
                FROM osm_pois
                WHERE {where_sql}
                """
            )
        )
        .mappings()
        .all()
    )

    features = [
        {
            "type": "Feature",
            "geometry": {
                "type": "Point",
                "coordinates": [round(float(r["lng"]), 5), round(float(r["lat"]), 5)],
            },
            "properties": {
                "l": str(r["layer"]),
                "s": str(r["subcategory"]),
                "n": str(r["name"]) if r["name"] else "",
            },
        }
        for r in rows
    ]

    payload = {
        "type": "FeatureCollection",
        "layers": unique_layers,
        "count": len(features),
        "features": features,
    }
    api_response_cache.set(cache_key, payload)
    return payload


@router.get("/amenities/localities", response_model=AmenitiesLocalitiesResponse)
def list_locality_amenities(
    response: Response, db: Session = Depends(get_db)
) -> AmenitiesLocalitiesResponse:
    """Return all geocoded localities with 1km/2km metrics, nearest distances, and Amenity Score."""
    response.headers["Cache-Control"] = "public, max-age=300"
    cached = api_response_cache.get("amenities:localities:v1")
    if isinstance(cached, AmenitiesLocalitiesResponse):
        return cached

    loc_rows = (
        db.execute(
            text(
                """
                SELECT l.id, l.slug, l.name, l.zone, l.lat, l.lng,
                       l.nearest_metro_km, m.name AS metro_name, m.line AS metro_line,
                       a.raw_amenity_score
                FROM localities l
                LEFT JOIN metro_stations m ON m.id = l.nearest_metro_id
                LEFT JOIN locality_amenities a ON a.locality_id = l.id
                WHERE l.lat IS NOT NULL AND l.lng IS NOT NULL
                ORDER BY l.name ASC
                """
            )
        )
        .mappings()
        .all()
    )

    raw_scores = [
        float(r["raw_amenity_score"])
        for r in loc_rows
        if r["raw_amenity_score"] is not None
    ]
    if raw_scores:
        arr = np.asarray(raw_scores, dtype=float)
        p5, p95 = float(np.percentile(arr, 5)), float(np.percentile(arr, 95))
    else:
        p5, p95 = 0.5, 4.5

    loc_ids = [int(r["id"]) for r in loc_rows]
    metrics_by_loc = fetch_locality_layer_metrics(db, loc_ids)

    items: list[LocalityExplorerSummaryOut] = []
    for r in loc_rows:
        lid = int(r["id"])
        layers = metrics_by_loc.get(lid, [])
        total_2km = sum(m.count_2km for m in layers)
        is_sparse, note = compute_sparse_osm_note(total_2km)
        raw_val = (
            float(r["raw_amenity_score"])
            if r["raw_amenity_score"] is not None
            else None
        )
        items.append(
            LocalityExplorerSummaryOut(
                id=lid,
                slug=str(r["slug"]),
                name=str(r["name"]),
                zone=str(r["zone"]) if r["zone"] else None,
                lat=float(r["lat"]),
                lng=float(r["lng"]),
                amenity_score=_scale_raw_amenity_score(raw_val, p5, p95),
                raw_amenity_score=raw_val,
                total_pois_2km=total_2km,
                is_sparse_osm=is_sparse,
                osm_coverage_note=note,
                metro=NearestMetroOut(
                    station_name=str(r["metro_name"]) if r["metro_name"] else None,
                    line=str(r["metro_line"]) if r["metro_line"] else None,
                    distance_km=(
                        float(r["nearest_metro_km"])
                        if r["nearest_metro_km"] is not None
                        else None
                    ),
                ),
                layers=layers,
            )
        )

    out = AmenitiesLocalitiesResponse(
        total_localities=len(items),
        layer_catalog=EXPLORER_LAYER_CATALOG,
        localities=items,
    )
    api_response_cache.set("amenities:localities:v1", out)
    return out


@router.get("/amenities/localities/{id_or_slug}", response_model=LocalityExplorerSummaryOut)
def get_locality_amenities_detail(
    response: Response,
    id_or_slug: str = Path(description="Canonical locality slug or ID."),
    db: Session = Depends(get_db),
) -> LocalityExplorerSummaryOut:
    """Return 1km/2km metrics and nearest distances for a single geocoded locality."""
    all_summary = list_locality_amenities(response=response, db=db)
    ident = id_or_slug.strip().lower()
    for item in all_summary.localities:
        if (ident.isdigit() and item.id == int(ident)) or item.slug == ident:
            return item
    raise ApiError(
        status_code=404,
        code="LOCALITY_NOT_FOUND",
        message=f"Geocoded locality '{id_or_slug}' was not found.",
    )
