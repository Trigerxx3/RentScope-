"""GET /search endpoint returning ranked Bengaluru localities with Value Score & metadata."""

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from src.api.cache import api_response_cache
from src.api.errors import ApiError
from src.api.helpers import (
    build_priority_weights,
    compute_unlock_suggestions,
    fetch_cohort_candidates_and_bounds,
    normalize_furnishing_param,
    resolve_dataset,
    resolve_workplace,
)
from src.api.schemas import (
    AmenitySummaryOut,
    CommuteOut,
    EmptyStateInfoOut,
    NearestMetroOut,
    NormalizationBoundsOut,
    RankedLocalityOut,
    RentStatsSummaryOut,
    SearchMetaOut,
    SearchResponse,
    SubScoresOut,
)
from src.db.session import get_db
from src.scoring.value_score import score_and_rank_localities

router = APIRouter(tags=["Search & Ranking"])


@router.get("/search", response_model=SearchResponse)
def search_localities(
    response: Response,
    workplace: str | None = Query(
        default=None,
        description="Preset workplace slug (e.g. orr-bellandur, whitefield, manyata-tech-park, electronic-city, koramangala).",
    ),
    custom_lat: float | None = Query(
        default=None, description="Custom workplace latitude inside Greater Bengaluru."
    ),
    custom_lng: float | None = Query(
        default=None, description="Custom workplace longitude inside Greater Bengaluru."
    ),
    custom_label: str | None = Query(
        default=None, max_length=120, description="Optional label for custom workplace."
    ),
    bhk: int = Query(default=2, description="Apartment configuration: 1, 2, or 3 BHK."),
    min_rent: float = Query(default=0.0, description="Minimum monthly asking rent (INR)."),
    max_rent: float = Query(
        default=200_000.0, description="Maximum monthly asking rent (INR)."
    ),
    furnishing: str = Query(
        default="any",
        description="Furnishing filter: any | Unfurnished | Semi-Furnished | Furnished.",
    ),
    max_commute: float | None = Query(
        default=None,
        ge=5.0,
        le=120.0,
        description="Optional maximum baseline road commute in minutes.",
    ),
    near_metro: bool = Query(
        default=False,
        description="If true, restrict to localities within max_metro_km of an operational Namma Metro station.",
    ),
    max_metro_km: float = Query(
        default=2.0,
        ge=0.5,
        le=10.0,
        description="Distance threshold in km when near_metro=true (default 2.0 km).",
    ),
    dataset: str | None = Query(
        default=None,
        description="Dataset cohort slug (defaults to magicbricks_2024 per Option 1B).",
    ),
    w_rent: float | None = Query(default=None, description="Priority weight for rent per sq ft."),
    w_commute: float | None = Query(default=None, description="Priority weight for commute time."),
    w_amenity: float | None = Query(default=None, description="Priority weight for nearby amenities."),
    w_metro: float | None = Query(default=None, description="Priority weight for metro proximity."),
    include_low_confidence: bool = Query(
        default=True,
        description="Include low-confidence (3..14 listings) localities in secondary tier.",
    ),
    db: Session = Depends(get_db),
) -> SearchResponse:
    """Rank Bengaluru localities by Value Score given workplace, budget, BHK, and priorities."""
    if bhk not in (1, 2, 3):
        raise ApiError(
            status_code=422,
            code="INVALID_BHK",
            message=f"Unsupported BHK '{bhk}'. Supported options are 1, 2, or 3.",
            details={"supported_bhk": [1, 2, 3]},
        )

    if min_rent < 0 or max_rent <= 0 or min_rent > max_rent:
        raise ApiError(
            status_code=422,
            code="INVALID_BUDGET_RANGE",
            message=(
                f"Invalid budget range (min_rent=₹{min_rent:,.0f}, max_rent=₹{max_rent:,.0f}). "
                "Ensure min_rent >= 0, max_rent > 0, and min_rent <= max_rent."
            ),
        )

    furn_norm = normalize_furnishing_param(furnishing)
    weights = build_priority_weights(w_rent, w_commute, w_amenity, w_metro)
    dataset_id, dataset_meta = resolve_dataset(db, dataset)
    wp_id, wp_out = resolve_workplace(
        db, workplace, custom_lat, custom_lng, custom_label
    )

    response.headers["Cache-Control"] = "public, max-age=180"
    cache_key = (
        f"search:{dataset_meta.slug}:{wp_out.mode}:{wp_out.slug or f'{wp_out.lat:.3f},{wp_out.lng:.3f}'}"
        f":{bhk}:{min_rent}:{max_rent}:{furn_norm}:{max_commute}:{near_metro}:{max_metro_km}:{include_low_confidence}"
        f":{weights.rent}:{weights.commute}:{weights.amenity}:{weights.metro}"
    )
    cached_resp = api_response_cache.get(cache_key)
    if isinstance(cached_resp, SearchResponse):
        return cached_resp

    candidates, bounds, (avail_min, avail_max) = fetch_cohort_candidates_and_bounds(
        db=db,
        dataset_id=dataset_id,
        bhk=bhk,
        furnishing_filter=furn_norm,
        workplace_id=wp_id,
        workplace_out=wp_out,
        min_rent=min_rent,
        max_rent=max_rent,
        max_commute=max_commute,
        near_metro=near_metro,
        max_metro_km=max_metro_km,
    )

    scored = score_and_rank_localities(candidates, weights, bounds)
    if not include_low_confidence:
        scored = [s for s in scored if s.is_sufficient_sample]

    sufficient_cnt = sum(1 for s in scored if s.is_sufficient_sample)
    low_cnt = sum(1 for s in scored if not s.is_sufficient_sample)

    empty_state: EmptyStateInfoOut | None = None
    if not scored:
        unlocks = compute_unlock_suggestions(
            db=db,
            dataset_id=dataset_id,
            bhk=bhk,
            furnishing_filter=furn_norm,
            workplace_id=wp_id,
            min_rent=min_rent,
            max_rent=max_rent,
            max_commute=max_commute,
            near_metro=near_metro,
            max_metro_km=max_metro_km,
            include_low_confidence=include_low_confidence,
        )
        if avail_min is not None and avail_max is not None:
            empty_state = EmptyStateInfoOut(
                reason="NO_LOCALITIES_MATCH_FILTERS",
                message=(
                    f"No localities match {bhk} BHK between ₹{min_rent:,.0f} and ₹{max_rent:,.0f}/month"
                    + (f" within {int(max_commute)} min" if max_commute else "")
                    + (" near a Metro station" if near_metro else "")
                    + (f" ({furn_norm})" if furn_norm != "any" else "")
                    + "."
                ),
                available_min_median_rent=avail_min,
                available_max_median_rent=avail_max,
                suggestion=(
                    f"Available {bhk} BHK locality medians in {dataset_meta.slug} span "
                    f"₹{avail_min:,.0f} – ₹{avail_max:,.0f}/month. Adjust a filter below to unlock matches:"
                ),
                unlock_suggestions=unlocks,
            )
        else:
            empty_state = EmptyStateInfoOut(
                reason="NO_COHORT_DATA",
                message=f"No localities with >= 3 listings found for {bhk} BHK ({furn_norm}).",
                suggestion="Try switching furnishing to 'any' or selecting the deep-coverage makaan_2021 dataset.",
                unlock_suggestions=unlocks,
            )

    results_out = [
        RankedLocalityOut(
            id=item.candidate.locality_id,
            slug=item.candidate.slug,
            name=item.candidate.name,
            zone=item.candidate.zone,
            lat=item.candidate.lat,
            lng=item.candidate.lng,
            rank=item.rank,
            ranking_tier=item.ranking_tier,
            is_sufficient_sample=item.is_sufficient_sample,
            value_score=item.value_score,
            sub_scores=SubScoresOut(
                rent=item.sub_scores["rent"],
                commute=item.sub_scores["commute"],
                amenity=item.sub_scores["amenity"],
                metro=item.sub_scores["metro"],
            ),
            effective_weights=item.effective_weights,
            rent_stats=RentStatsSummaryOut(
                median_rent=item.candidate.median_rent,
                p25_rent=item.candidate.p25_rent,
                p75_rent=item.candidate.p75_rent,
                median_area_sqft=item.candidate.median_area_sqft,
                median_rent_per_sqft=item.candidate.median_rent_per_sqft,
                listing_count=item.candidate.listing_count,
                listings_in_budget_count=item.candidate.listings_in_budget_count,
                confidence=item.candidate.confidence,
            ),
            commute=CommuteOut(
                duration_min=item.candidate.commute_min,
                distance_km=item.candidate.commute_km,
                routing_source=item.candidate.routing_source,
            ),
            amenities=AmenitySummaryOut(
                available=item.candidate.raw_amenity_score is not None,
                total_pois_1_5km=item.candidate.total_pois_1_5km,
                groceries=item.candidate.groceries_count,
                healthcare=item.candidate.healthcare_count,
                restaurants_cafes=item.candidate.restaurants_cafes_count,
                parks_fitness=item.candidate.parks_fitness_count,
                banks_transit=item.candidate.banks_transit_count,
                raw_amenity_score=item.candidate.raw_amenity_score,
            ),
            metro=NearestMetroOut(
                station_name=item.candidate.nearest_metro_name,
                line=item.candidate.nearest_metro_line,
                distance_km=item.candidate.nearest_metro_km,
            ),
            warnings=item.warnings,
        )
        for item in scored
    ]

    meta_out = SearchMetaOut(
        dataset=dataset_meta,
        workplace=wp_out,
        bhk=bhk,
        min_rent=min_rent,
        max_rent=max_rent,
        furnishing=furn_norm,
        max_commute=max_commute,
        near_metro=near_metro,
        max_metro_km=max_metro_km,
        requested_weights={
            "rent": weights.rent,
            "commute": weights.commute,
            "amenity": weights.amenity,
            "metro": weights.metro,
        },
        normalized_weights=weights.normalized(),
        normalization_bounds=NormalizationBoundsOut(
            rps_p5=bounds.rps_p5,
            rps_median=bounds.rps_median,
            rps_p95=bounds.rps_p95,
            amenity_p5=bounds.amenity_p5,
            amenity_median=bounds.amenity_median,
            amenity_p95=bounds.amenity_p95,
            commute_min_bound=bounds.commute_min_bound,
            commute_max_bound=bounds.commute_max_bound,
            metro_min_km=bounds.metro_min_km,
            metro_max_km=bounds.metro_max_km,
        ),
        total_matching=len(results_out),
        sufficient_confidence_count=sufficient_cnt,
        low_confidence_count=low_cnt,
        empty_state=empty_state,
    )

    search_resp = SearchResponse(meta=meta_out, results=results_out)
    api_response_cache.set(cache_key, search_resp)
    return search_resp
