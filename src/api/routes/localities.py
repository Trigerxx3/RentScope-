"""GET /localities/{id_or_slug} endpoint for deep locality inspection & plain-language explanation."""

from datetime import date

import numpy as np
from fastapi import APIRouter, Depends, Path, Query, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.cache import api_response_cache
from src.api.errors import ApiError
from src.api.helpers import (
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
    AmenitySummaryOut,
    BhkDistributionOut,
    DatasetMetaOut,
    ExplanationOut,
    FurnishingSliceOut,
    HistogramBinOut,
    LocalityDetailResponse,
    NearbyLandmarkOut,
    NearestMetroOut,
    RankingContextOut,
    SecondaryCohortCheckOut,
    SubScoresOut,
    WorkplaceCommuteItemOut,
)
from src.db.session import get_db
from src.scoring.value_score import (
    generate_locality_explanation,
    score_and_rank_localities,
)

router = APIRouter(tags=["Locality Details"])


def _build_histogram(rents: list[float], max_bins: int = 6) -> list[HistogramBinOut]:
    if not rents:
        return []
    arr = np.asarray(rents, dtype=float)
    lo, hi = float(arr.min()), float(arr.max())
    if hi <= lo:
        return [
            HistogramBinOut(
                bin_start=lo,
                bin_end=hi,
                label=f"₹{lo:,.0f}",
                count=len(rents),
            )
        ]

    n_bins = min(max_bins, max(3, int(np.sqrt(len(rents)))))
    counts, edges = np.histogram(arr, bins=n_bins)
    out: list[HistogramBinOut] = []
    for idx, cnt in enumerate(counts):
        b_start = round(float(edges[idx]), -2)
        b_end = round(float(edges[idx + 1]), -2)
        out.append(
            HistogramBinOut(
                bin_start=b_start,
                bin_end=b_end,
                label=f"₹{b_start / 1000:.0f}k–₹{b_end / 1000:.0f}k",
                count=int(cnt),
            )
        )
    return out


def _fetch_bhk_distributions(
    db: Session, dataset_id: int, locality_id: int
) -> list[BhkDistributionOut]:
    rows = (
        db.execute(
            text(
                """
                SELECT bhk, listing_count, confidence,
                       min_rent, p10_rent, p25_rent, median_rent, p75_rent, p90_rent, max_rent,
                       median_area_sqft, p25_rent_per_sqft, median_rent_per_sqft, p75_rent_per_sqft
                FROM locality_rent_stats
                WHERE dataset_id = :ds_id
                  AND locality_id = :loc_id
                  AND furnishing_filter = 'any'
                  AND bhk IN (1, 2, 3)
                ORDER BY bhk ASC
                """
            ),
            {"ds_id": dataset_id, "loc_id": locality_id},
        )
        .mappings()
        .all()
    )
    return [
        BhkDistributionOut(
            bhk=int(r["bhk"]),
            listing_count=int(r["listing_count"]),
            confidence=str(r["confidence"]),
            min_rent=float(r["min_rent"]),
            p10_rent=float(r["p10_rent"]),
            p25_rent=float(r["p25_rent"]),
            median_rent=float(r["median_rent"]),
            p75_rent=float(r["p75_rent"]),
            p90_rent=float(r["p90_rent"]),
            max_rent=float(r["max_rent"]),
            median_area_sqft=float(r["median_area_sqft"]),
            p25_rent_per_sqft=float(r["p25_rent_per_sqft"]),
            median_rent_per_sqft=float(r["median_rent_per_sqft"]),
            p75_rent_per_sqft=float(r["p75_rent_per_sqft"]),
        )
        for r in rows
    ]


@router.get("/localities/{id_or_slug}", response_model=LocalityDetailResponse)
def get_locality_detail(
    response: Response,
    id_or_slug: str = Path(
        description="Canonical locality slug (e.g. 'whitefield') or numeric locality ID."
    ),
    bhk: int = Query(default=2, description="Selected BHK context (1, 2, or 3)."),
    workplace: str = Query(
        default="orr-bellandur",
        description="Workplace slug used for contextual ranking explanation.",
    ),
    dataset: str | None = Query(default=None, description="Dataset cohort slug."),
    w_rent: float | None = Query(default=None),
    w_commute: float | None = Query(default=None),
    w_amenity: float | None = Query(default=None),
    w_metro: float | None = Query(default=None),
    db: Session = Depends(get_db),
) -> LocalityDetailResponse:
    """Return full rent distributions, amenities, nearest metro, commutes, and plain-English explanation."""
    if bhk not in (1, 2, 3):
        raise ApiError(
            status_code=422,
            code="INVALID_BHK",
            message=f"Unsupported BHK '{bhk}'. Must be 1, 2, or 3.",
        )

    identifier = id_or_slug.strip()
    if identifier.isdigit():
        loc_row = (
            db.execute(
                text(
                    """
                    SELECT l.id, l.slug, l.name, l.zone, l.lat, l.lng,
                           l.nearest_metro_km, m.name AS metro_name, m.line AS metro_line
                    FROM localities l
                    LEFT JOIN metro_stations m ON m.id = l.nearest_metro_id
                    WHERE l.id = :lid
                    """
                ),
                {"lid": int(identifier)},
            )
            .mappings()
            .first()
        )
    else:
        loc_row = (
            db.execute(
                text(
                    """
                    SELECT l.id, l.slug, l.name, l.zone, l.lat, l.lng,
                           l.nearest_metro_km, m.name AS metro_name, m.line AS metro_line
                    FROM localities l
                    LEFT JOIN metro_stations m ON m.id = l.nearest_metro_id
                    WHERE l.slug = :slug
                    """
                ),
                {"slug": identifier.lower()},
            )
            .mappings()
            .first()
        )

    if loc_row is None:
        raise ApiError(
            status_code=404,
            code="LOCALITY_NOT_FOUND",
            message=f"Locality '{id_or_slug}' was not found.",
        )

    loc_id = int(loc_row["id"])
    dataset_id, dataset_meta = resolve_dataset(db, dataset)
    weights = build_priority_weights(w_rent, w_commute, w_amenity, w_metro)
    wp_id, wp_out = resolve_workplace(db, workplace, None, None)

    response.headers["Cache-Control"] = "public, max-age=180"
    cache_key = (
        f"detail:{loc_id}:{dataset_meta.slug}:{bhk}:{wp_out.slug}"
        f":{weights.rent}:{weights.commute}:{weights.amenity}:{weights.metro}"
    )
    cached_detail = api_response_cache.get(cache_key)
    if isinstance(cached_detail, LocalityDetailResponse):
        return cached_detail

    distributions = _fetch_bhk_distributions(db, dataset_id, loc_id)

    # Individual rents for histogram on selected BHK
    rent_values = [
        float(r[0])
        for r in db.execute(
            text(
                """
                SELECT rent_inr
                FROM listings
                WHERE dataset_id = :ds_id AND locality_id = :loc_id AND bhk = :bhk
                ORDER BY rent_inr ASC
                """
            ),
            {"ds_id": dataset_id, "loc_id": loc_id, "bhk": bhk},
        ).all()
    ]
    histogram = _build_histogram(rent_values)

    # Furnishing breakdown for selected BHK
    furn_rows = (
        db.execute(
            text(
                """
                SELECT furnishing_filter, listing_count, median_rent, median_rent_per_sqft
                FROM locality_rent_stats
                WHERE dataset_id = :ds_id
                  AND locality_id = :loc_id
                  AND bhk = :bhk
                  AND furnishing_filter <> 'any'
                ORDER BY listing_count DESC
                """
            ),
            {"ds_id": dataset_id, "loc_id": loc_id, "bhk": bhk},
        )
        .mappings()
        .all()
    )
    furnishing_breakdown = [
        FurnishingSliceOut(
            furnishing=str(r["furnishing_filter"]),
            listing_count=int(r["listing_count"]),
            median_rent=float(r["median_rent"]),
            median_rent_per_sqft=float(r["median_rent_per_sqft"]),
        )
        for r in furn_rows
    ]

    # Secondary cohort cross-check (e.g. show makaan_2021 deep sample alongside magicbricks_2024)
    other_ds = (
        db.execute(
            text(
                """
                SELECT id, slug, title, source_url, license, snapshot_date,
                       is_default, cleaned_row_count
                FROM datasets
                WHERE id <> :ds_id
                ORDER BY id ASC
                LIMIT 1
                """
            ),
            {"ds_id": dataset_id},
        )
        .mappings()
        .first()
    )
    secondary_check: SecondaryCohortCheckOut | None = None
    if other_ds is not None:
        other_dists = _fetch_bhk_distributions(db, int(other_ds["id"]), loc_id)
        if other_dists:
            secondary_check = SecondaryCohortCheckOut(
                dataset=DatasetMetaOut(
                    slug=str(other_ds["slug"]),
                    title=str(other_ds["title"]),
                    source_url=str(other_ds["source_url"]),
                    license=str(other_ds["license"]),
                    snapshot_date=other_ds["snapshot_date"],
                    data_age_days=max((date.today() - other_ds["snapshot_date"]).days, 0),
                    is_default=bool(other_ds["is_default"]),
                    cleaned_row_count=int(other_ds["cleaned_row_count"]),
                ),
                distributions_by_bhk=other_dists,
            )

    # Amenity summary + nearby named landmarks (using GIST `earth_box` + `earth_distance`)
    am_row = (
        db.execute(
            text(
                """
                SELECT groceries_count, healthcare_count, restaurants_cafes_count,
                       parks_fitness_count, banks_transit_count, total_pois, raw_amenity_score
                FROM locality_amenities
                WHERE locality_id = :loc_id
                """
            ),
            {"loc_id": loc_id},
        )
        .mappings()
        .first()
    )
    if am_row is not None:
        amenities_out = AmenitySummaryOut(
            available=True,
            total_pois_1_5km=int(am_row["total_pois"]),
            groceries=int(am_row["groceries_count"]),
            healthcare=int(am_row["healthcare_count"]),
            restaurants_cafes=int(am_row["restaurants_cafes_count"]),
            parks_fitness=int(am_row["parks_fitness_count"]),
            banks_transit=int(am_row["banks_transit_count"]),
            raw_amenity_score=float(am_row["raw_amenity_score"]),
        )
    else:
        amenities_out = AmenitySummaryOut(
            available=False,
            total_pois_1_5km=None,
            groceries=0,
            healthcare=0,
            restaurants_cafes=0,
            parks_fitness=0,
            banks_transit=0,
            raw_amenity_score=None,
        )

    landmarks_out: list[NearbyLandmarkOut] = []
    if loc_row["lat"] is not None and loc_row["lng"] is not None:
        lm_rows = (
            db.execute(
                text(
                    """
                    SELECT DISTINCT ON (category, name)
                        name, category, subcategory,
                        ROUND(earth_distance(
                            ll_to_earth(:lat, :lng),
                            ll_to_earth(lat, lng)
                        ))::int AS dist_m
                    FROM osm_pois
                    WHERE name IS NOT NULL
                      AND ll_to_earth(lat, lng) <@ earth_box(ll_to_earth(:lat, :lng), 1500)
                      AND earth_distance(ll_to_earth(:lat, :lng), ll_to_earth(lat, lng)) <= 1500
                    ORDER BY category, name, dist_m ASC
                    """
                ),
                {"lat": float(loc_row["lat"]), "lng": float(loc_row["lng"])},
            )
            .mappings()
            .all()
        )
        lm_sorted = sorted(lm_rows, key=lambda item: int(item["dist_m"]))[:15]
        landmarks_out = [
            NearbyLandmarkOut(
                name=str(r["name"]),
                category=str(r["category"]),
                subcategory=str(r["subcategory"]),
                distance_m=int(r["dist_m"]),
            )
            for r in lm_sorted
        ]

    # Commute times to all 5 workplaces
    commute_rows = (
        db.execute(
            text(
                """
                SELECT w.slug, w.name, w.short_name,
                       cm.distance_km, cm.duration_min, cm.routing_source
                FROM commute_matrix cm
                JOIN workplaces w ON w.id = cm.workplace_id
                WHERE cm.locality_id = :loc_id
                ORDER BY cm.duration_min ASC
                """
            ),
            {"loc_id": loc_id},
        )
        .mappings()
        .all()
    )
    commutes_out = [
        WorkplaceCommuteItemOut(
            workplace_slug=str(r["slug"]),
            workplace_name=str(r["name"]),
            short_name=str(r["short_name"]),
            distance_km=float(r["distance_km"]),
            duration_min=float(r["duration_min"]),
            routing_source=str(r["routing_source"]),
        )
        for r in commute_rows
    ]

    # Compute city-wide ranking context for this locality + BHK + workplace
    candidates, bounds, _ = fetch_cohort_candidates_and_bounds(
        db=db,
        dataset_id=dataset_id,
        bhk=bhk,
        furnishing_filter="any",
        workplace_id=wp_id,
        workplace_out=wp_out,
    )
    scored_all = score_and_rank_localities(candidates, weights, bounds)
    matched_scored = next(
        (s for s in scored_all if s.candidate.locality_id == loc_id), None
    )

    ranking_ctx: RankingContextOut | None = None
    if matched_scored is not None:
        expl = generate_locality_explanation(
            scored=matched_scored,
            total_ranked=len(scored_all),
            workplace_name=wp_out.name,
            bhk=bhk,
            bounds=bounds,
        )
        ranking_ctx = RankingContextOut(
            bhk=bhk,
            workplace=wp_out,
            rank=matched_scored.rank,
            total_ranked=len(scored_all),
            ranking_tier=matched_scored.ranking_tier,
            is_sufficient_sample=matched_scored.is_sufficient_sample,
            value_score=matched_scored.value_score,
            sub_scores=SubScoresOut(
                rent=matched_scored.sub_scores["rent"],
                commute=matched_scored.sub_scores["commute"],
                amenity=matched_scored.sub_scores["amenity"],
                metro=matched_scored.sub_scores["metro"],
            ),
            warnings=matched_scored.warnings,
            explanation=ExplanationOut(
                summary=str(expl["summary"]),
                highlights=list(expl["highlights"]),  # type: ignore[arg-type]
                good_for=list(expl.get("good_for", [])),  # type: ignore[arg-type]
                watch_out_for=list(expl.get("watch_out_for", [])),  # type: ignore[arg-type]
            ),
        )
    else:
        # Locality exists in DB, but either has <3 listings for this BHK or lacks coordinates
        bhk_stat = next((d for d in distributions if d.bhk == bhk), None)
        good_fallback: list[str] = []
        watch_fallback: list[str] = []
        if loc_row["lat"] is None or loc_row["lng"] is None:
            reason_msg = (
                f"{loc_row['name']} is not ranked on the map because its exact coordinates "
                "could not be verified within Greater Bengaluru bounds from OpenStreetMap."
            )
            watch_fallback.append("Unmapped neighborhood coordinates in OpenStreetMap.")
        elif bhk_stat is None or bhk_stat.listing_count < 3:
            cnt = bhk_stat.listing_count if bhk_stat else 0
            reason_msg = (
                f"{loc_row['name']} is excluded from {bhk} BHK rankings in {dataset_meta.slug} "
                f"because only {cnt} asking listing(s) were available (minimum 3 required)."
            )
            watch_fallback.append(
                f"Only {cnt} {bhk} BHK listing(s) in {dataset_meta.slug}; switch BHK or cohort for larger samples."
            )
        else:
            reason_msg = f"{loc_row['name']} could not be ranked for {bhk} BHK."

        if loc_row["nearest_metro_km"] is not None and float(loc_row["nearest_metro_km"]) <= 1.2:
            good_fallback.append(
                f"Walkable Namma Metro: {loc_row['metro_name']} is {float(loc_row['nearest_metro_km']):.1f} km away."
            )
        if am_row is not None and int(am_row["total_pois"]) >= 30:
            good_fallback.append(
                f"{int(am_row['total_pois'])} OpenStreetMap amenities mapped within 1.5 km."
            )
        if commutes_out:
            fastest = commutes_out[0]
            good_fallback.append(
                f"Closest tech hub in dataset: {fastest.short_name} (~{fastest.duration_min:.0f} min off-peak)."
            )

        ranking_ctx = RankingContextOut(
            bhk=bhk,
            workplace=wp_out,
            rank=None,
            total_ranked=len(scored_all),
            ranking_tier=None,
            is_sufficient_sample=False,
            value_score=None,
            sub_scores=None,
            warnings=[reason_msg],
            explanation=ExplanationOut(
                summary=reason_msg,
                highlights=(
                    ["Try switching to another BHK type or toggling to the deep-coverage makaan_2021 cohort."]
                ),
                good_for=good_fallback or ["Amenity and transit metrics are still mapped below."],
                watch_out_for=watch_fallback or ["Insufficient asking-rent listings to compute a reliable Value Score."],
            ),
        )

    layer_metrics = fetch_locality_layer_metrics(db, [loc_id]).get(loc_id, [])
    amenity_score_100 = _scale_raw_amenity_score(
        amenities_out.raw_amenity_score, bounds.amenity_p5, bounds.amenity_p95
    )

    detail_resp = LocalityDetailResponse(
        id=loc_id,
        slug=str(loc_row["slug"]),
        name=str(loc_row["name"]),
        zone=str(loc_row["zone"]) if loc_row["zone"] else None,
        lat=float(loc_row["lat"]) if loc_row["lat"] is not None else None,
        lng=float(loc_row["lng"]) if loc_row["lng"] is not None else None,
        dataset=dataset_meta,
        distributions_by_bhk=distributions,
        selected_bhk_histogram=histogram,
        furnishing_breakdown=furnishing_breakdown,
        secondary_cohort_check=secondary_check,
        amenities=amenities_out,
        amenity_score=amenity_score_100,
        layer_metrics=layer_metrics,
        osm_coverage_note=compute_sparse_osm_note(sum(m.count_2km for m in layer_metrics))[1],
        nearby_landmarks=landmarks_out,
        metro=NearestMetroOut(
            station_name=str(loc_row["metro_name"]) if loc_row["metro_name"] else None,
            line=str(loc_row["metro_line"]) if loc_row["metro_line"] else None,
            distance_km=(
                float(loc_row["nearest_metro_km"])
                if loc_row["nearest_metro_km"] is not None
                else None
            ),
        ),
        workplace_commutes=commutes_out,
        ranking_context=ranking_ctx,
    )
    api_response_cache.set(cache_key, detail_resp)
    return detail_resp
