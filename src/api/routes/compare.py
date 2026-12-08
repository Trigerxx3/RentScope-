"""GET /compare endpoint returning side-by-side locality metrics and highlight winners."""

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.cache import api_response_cache
from src.api.errors import ApiError
from src.api.helpers import (
    COMMUTE_NOTICE,
    build_priority_weights,
    fetch_cohort_candidates_and_bounds,
    resolve_dataset,
    resolve_workplace,
)
from src.api.routes.amenities import (
    _scale_raw_amenity_score,
    compute_sparse_osm_note,
    fetch_locality_layer_metrics,
)
from src.api.schemas import (
    CompareLocalityItemOut,
    CompareResponse,
    NearestMetroOut,
)
from src.db.session import get_db
from src.scoring.value_score import SUFFICIENT_SAMPLE_THRESHOLD, score_and_rank_localities

router = APIRouter(tags=["Compare Localities"])


def _pick_winners(
    pairs: list[tuple[str, float | None]], mode: str
) -> list[str]:
    """Return winning slug(s) when >=2 valid values exist and not all items tie."""
    valid = [(slug, val) for slug, val in pairs if val is not None]
    if len(valid) < 2:
        return []
    vals = [v for _, v in valid]
    if max(vals) == min(vals):
        return []
    best = min(vals) if mode == "min" else max(vals)
    return [slug for slug, val in valid if val == best]


@router.get("/compare", response_model=CompareResponse)
def compare_localities(
    response: Response,
    ids: str = Query(
        default="",
        description="Comma-separated list of up to 3 canonical locality slugs (e.g. 'jp-nagar,whitefield,hsr-layout').",
    ),
    bhk: int = Query(default=2, description="BHK configuration (1, 2, or 3)."),
    workplace: str = Query(
        default="orr-bellandur",
        description="Workplace preset slug for commute and Value Score comparison.",
    ),
    dataset: str | None = Query(default=None, description="Dataset cohort slug."),
    db: Session = Depends(get_db),
) -> CompareResponse:
    """Compare 1–3 Bengaluru localities side by side with clear winner indicators."""
    if bhk not in (1, 2, 3):
        raise ApiError(
            status_code=422,
            code="INVALID_BHK",
            message=f"Unsupported BHK '{bhk}'. Must be 1, 2, or 3.",
        )

    raw_slugs = [part.strip().lower() for part in ids.split(",") if part.strip()]
    slugs: list[str] = []
    for s in raw_slugs:
        if s not in slugs:
            slugs.append(s)

    if len(slugs) > 3:
        raise ApiError(
            status_code=422,
            code="TOO_MANY_COMPARE_ITEMS",
            message="You can compare up to 3 localities side by side at once.",
        )

    dataset_id, dataset_meta = resolve_dataset(db, dataset)
    wp_id, wp_out = resolve_workplace(db, workplace, None, None)

    response.headers["Cache-Control"] = "public, max-age=180"
    cache_key = f"compare:v1:{','.join(slugs)}:{dataset_meta.slug}:{bhk}:{wp_out.slug}"
    cached = api_response_cache.get(cache_key)
    if isinstance(cached, CompareResponse):
        return cached

    if not slugs:
        empty_resp = CompareResponse(
            dataset=dataset_meta,
            bhk=bhk,
            workplace=wp_out,
            commute_notice=COMMUTE_NOTICE,
            items=[],
            winners={},
        )
        return empty_resp

    loc_rows = (
        db.execute(
            text(
                """
                SELECT l.id, l.slug, l.name, l.zone, l.lat, l.lng,
                       l.nearest_metro_km, m.name AS metro_name, m.line AS metro_line,
                       a.raw_amenity_score,
                       cm.duration_min, cm.distance_km, cm.routing_source
                FROM localities l
                LEFT JOIN metro_stations m ON m.id = l.nearest_metro_id
                LEFT JOIN locality_amenities a ON a.locality_id = l.id
                LEFT JOIN commute_matrix cm
                  ON cm.locality_id = l.id AND cm.workplace_id = :wp_id
                WHERE l.slug = ANY(:slugs)
                """
            ),
            {"slugs": slugs, "wp_id": wp_id},
        )
        .mappings()
        .all()
    )
    by_slug = {str(r["slug"]): r for r in loc_rows}
    missing = [s for s in slugs if s not in by_slug]
    if missing:
        raise ApiError(
            status_code=404,
            code="LOCALITY_NOT_FOUND",
            message=f"Locality not found: {', '.join(missing)}.",
        )

    loc_ids = [int(by_slug[s]["id"]) for s in slugs]
    stat_rows = (
        db.execute(
            text(
                """
                SELECT locality_id, listing_count, confidence,
                       median_rent, p25_rent, p75_rent,
                       median_area_sqft, median_rent_per_sqft
                FROM locality_rent_stats
                WHERE dataset_id = :ds_id
                  AND bhk = :bhk
                  AND furnishing_filter = 'any'
                  AND locality_id = ANY(:loc_ids)
                """
            ),
            {"ds_id": dataset_id, "bhk": bhk, "loc_ids": loc_ids},
        )
        .mappings()
        .all()
    )
    stats_by_loc = {int(r["locality_id"]): r for r in stat_rows}

    # Cohort bounds & Value Score ranking context
    candidates, bounds, _ = fetch_cohort_candidates_and_bounds(
        db=db,
        dataset_id=dataset_id,
        bhk=bhk,
        furnishing_filter="any",
        workplace_id=wp_id,
        workplace_out=wp_out,
    )
    weights = build_priority_weights(None, None, None, None)
    scored_all = score_and_rank_localities(candidates, weights, bounds)
    scored_by_loc = {s.candidate.locality_id: s for s in scored_all}

    layer_metrics_map = fetch_locality_layer_metrics(db, loc_ids)

    items: list[CompareLocalityItemOut] = []
    for s in slugs:
        r = by_slug[s]
        lid = int(r["id"])
        st = stats_by_loc.get(lid)
        scored = scored_by_loc.get(lid)
        layers = layer_metrics_map.get(lid, [])
        total_2km = sum(m.count_2km for m in layers)
        is_sparse, osm_note = compute_sparse_osm_note(total_2km)

        listing_count = int(st["listing_count"]) if st else 0
        confidence = str(st["confidence"]) if st else "insufficient"
        has_rent = st is not None and listing_count >= 3
        is_sufficient = listing_count >= SUFFICIENT_SAMPLE_THRESHOLD

        raw_am = float(r["raw_amenity_score"]) if r["raw_amenity_score"] is not None else None
        am_score_100 = _scale_raw_amenity_score(raw_am, bounds.amenity_p5, bounds.amenity_p95)

        items.append(
            CompareLocalityItemOut(
                id=lid,
                slug=str(r["slug"]),
                name=str(r["name"]),
                zone=str(r["zone"]) if r["zone"] else None,
                lat=float(r["lat"]) if r["lat"] is not None else None,
                lng=float(r["lng"]) if r["lng"] is not None else None,
                has_rent_data=has_rent,
                listing_count=listing_count,
                confidence=confidence,
                is_sufficient_sample=is_sufficient,
                median_rent=float(st["median_rent"]) if has_rent and st else None,
                p25_rent=float(st["p25_rent"]) if has_rent and st else None,
                p75_rent=float(st["p75_rent"]) if has_rent and st else None,
                median_area_sqft=float(st["median_area_sqft"]) if has_rent and st else None,
                median_rent_per_sqft=float(st["median_rent_per_sqft"]) if has_rent and st else None,
                value_score=scored.value_score if scored else None,
                commute_min=float(r["duration_min"]) if r["duration_min"] is not None else None,
                commute_km=float(r["distance_km"]) if r["distance_km"] is not None else None,
                routing_source=str(r["routing_source"]) if r["routing_source"] else None,
                metro=NearestMetroOut(
                    station_name=str(r["metro_name"]) if r["metro_name"] else None,
                    line=str(r["metro_line"]) if r["metro_line"] else None,
                    distance_km=(
                        float(r["nearest_metro_km"])
                        if r["nearest_metro_km"] is not None
                        else None
                    ),
                ),
                amenity_score=am_score_100,
                total_pois_2km=total_2km,
                is_sparse_osm=is_sparse,
                osm_coverage_note=osm_note,
                layer_metrics=layers,
            )
        )

    winners: dict[str, list[str]] = {
        "median_rent": _pick_winners([(i.slug, i.median_rent) for i in items], "min"),
        "median_rent_per_sqft": _pick_winners([(i.slug, i.median_rent_per_sqft) for i in items], "min"),
        "value_score": _pick_winners([(i.slug, i.value_score) for i in items], "max"),
        "commute_min": _pick_winners([(i.slug, i.commute_min) for i in items], "min"),
        "metro_distance_km": _pick_winners([(i.slug, i.metro.distance_km) for i in items], "min"),
        "amenity_score": _pick_winners([(i.slug, i.amenity_score) for i in items], "max"),
    }
    for layer_key in ("hospitals", "supermarkets", "restaurants_cafes", "gyms", "parks", "schools"):
        winners[f"{layer_key}_1km"] = _pick_winners(
            [
                (
                    i.slug,
                    next((float(m.count_1km) for m in i.layer_metrics if m.layer == layer_key), None),
                )
                for i in items
            ],
            "max",
        )

    resp_obj = CompareResponse(
        dataset=dataset_meta,
        bhk=bhk,
        workplace=wp_out,
        commute_notice=COMMUTE_NOTICE,
        items=items,
        winners=winners,
    )
    api_response_cache.set(cache_key, resp_obj)
    return resp_obj
