"""Shared query and validation helpers for FastAPI route handlers."""

from datetime import date
from typing import Any

from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.errors import ApiError
from src.api.schemas import (
    DatasetMetaOut,
    ResolvedWorkplaceOut,
    UnlockSuggestionOut,
)
from src.config import Settings, get_settings
from src.pipeline.enrich.geocoder import is_within_bengaluru_bbox
from src.pipeline.enrich.routing import compute_commutes_to_custom_point
from src.scoring.value_score import (
    LocalityCandidate,
    NormalizationBounds,
    PriorityWeights,
    compute_cohort_bounds,
)

WORKPLACE_SLUG_ALIASES = {
    "bellandur": "orr-bellandur",
    "orr": "orr-bellandur",
    "outer-ring-road": "orr-bellandur",
    "orr_bellandur": "orr-bellandur",
    "manyata": "manyata-tech-park",
    "manyata_tech_park": "manyata-tech-park",
    "electronic_city": "electronic-city",
    "ecity": "electronic-city",
}

COMMUTE_NOTICE = (
    "Baseline non-peak driving duration via OSRM/OpenRouteService; Bengaluru "
    "peak-hour traffic typically takes 1.5x–2.5x longer."
)

FURNISHING_LOOKUP = {
    "any": "any",
    "all": "any",
    "unfurnished": "Unfurnished",
    "semi-furnished": "Semi-Furnished",
    "semifurnished": "Semi-Furnished",
    "semi furnished": "Semi-Furnished",
    "furnished": "Furnished",
}


def normalize_furnishing_param(raw: str) -> str:
    val = FURNISHING_LOOKUP.get(raw.strip().lower())
    if val is None:
        raise ApiError(
            status_code=422,
            code="INVALID_FURNISHING",
            message=f"Unsupported furnishing '{raw}'. Must be one of: any, Unfurnished, Semi-Furnished, Furnished.",
            details={"valid_options": ["any", "Unfurnished", "Semi-Furnished", "Furnished"]},
        )
    return val


def build_priority_weights(
    w_rent: float | None,
    w_commute: float | None,
    w_amenity: float | None,
    w_metro: float | None,
    settings: Settings | None = None,
) -> PriorityWeights:
    cfg = settings or get_settings()
    r = cfg.default_weight_rent if w_rent is None else w_rent
    c = cfg.default_weight_commute if w_commute is None else w_commute
    a = cfg.default_weight_amenity if w_amenity is None else w_amenity
    m = cfg.default_weight_metro if w_metro is None else w_metro
    try:
        return PriorityWeights(rent=r, commute=c, amenity=a, metro=m)
    except ValueError as exc:
        raise ApiError(
            status_code=422,
            code="INVALID_WEIGHTS",
            message=str(exc),
        ) from exc


def resolve_dataset(db: Session, slug: str | None) -> tuple[int, DatasetMetaOut]:
    if slug:
        row = (
            db.execute(
                text(
                    """
                    SELECT id, slug, title, source_url, license, snapshot_date,
                           is_default, cleaned_row_count
                    FROM datasets
                    WHERE slug = :slug
                    """
                ),
                {"slug": slug.strip()},
            )
            .mappings()
            .first()
        )
        if row is None:
            valid = [
                r[0]
                for r in db.execute(text("SELECT slug FROM datasets ORDER BY slug")).all()
            ]
            raise ApiError(
                status_code=404,
                code="DATASET_NOT_FOUND",
                message=f"Dataset '{slug}' was not found.",
                details={"valid_datasets": valid},
            )
    else:
        row = (
            db.execute(
                text(
                    """
                    SELECT id, slug, title, source_url, license, snapshot_date,
                           is_default, cleaned_row_count
                    FROM datasets
                    ORDER BY is_default DESC, id ASC
                    LIMIT 1
                    """
                )
            )
            .mappings()
            .first()
        )
        if row is None:
            raise ApiError(
                status_code=503,
                code="DATASETS_NOT_LOADED",
                message="No rental datasets are loaded in PostgreSQL. Run `python -m src.pipeline.cli`.",
            )

    snap: date = row["snapshot_date"]
    age_days = max((date.today() - snap).days, 0)
    return int(row["id"]), DatasetMetaOut(
        slug=str(row["slug"]),
        title=str(row["title"]),
        source_url=str(row["source_url"]),
        license=str(row["license"]),
        snapshot_date=snap,
        data_age_days=age_days,
        is_default=bool(row["is_default"]),
        cleaned_row_count=int(row["cleaned_row_count"]),
    )


def resolve_workplace(
    db: Session,
    workplace_slug: str | None,
    custom_lat: float | None,
    custom_lng: float | None,
    custom_label: str | None = None,
) -> tuple[int | None, ResolvedWorkplaceOut]:
    """
    Resolve either a preset workplace (returning its DB id) or a validated custom map pin.
    """
    if (custom_lat is None) ^ (custom_lng is None):
        raise ApiError(
            status_code=422,
            code="INCOMPLETE_CUSTOM_COORDINATES",
            message="Both custom_lat and custom_lng must be provided together for a custom workplace.",
        )

    if custom_lat is not None and custom_lng is not None:
        if not is_within_bengaluru_bbox(custom_lat, custom_lng):
            raise ApiError(
                status_code=422,
                code="OUTSIDE_BENGALURU_BOUNDS",
                message=(
                    f"Custom workplace ({custom_lat:.4f}, {custom_lng:.4f}) lies outside "
                    "Greater Bengaluru bounds (lat 12.70..13.25, lng 77.35..77.88)."
                ),
            )
        label = (custom_label or "").strip() or f"Custom Pin ({custom_lat:.4f}, {custom_lng:.4f})"
        return None, ResolvedWorkplaceOut(
            mode="custom",
            slug=None,
            name=label[:120],
            lat=round(custom_lat, 6),
            lng=round(custom_lng, 6),
        )

    if not workplace_slug or not workplace_slug.strip():
        raise ApiError(
            status_code=422,
            code="MISSING_WORKPLACE",
            message="Provide either a preset 'workplace' slug or 'custom_lat' & 'custom_lng' coordinates.",
        )

    raw_slug = workplace_slug.strip().lower()
    canonical_slug = WORKPLACE_SLUG_ALIASES.get(raw_slug, raw_slug)

    wp = (
        db.execute(
            text(
                "SELECT id, slug, name, short_name, lat, lng FROM workplaces WHERE slug = :slug"
            ),
            {"slug": canonical_slug},
        )
        .mappings()
        .first()
    )
    if wp is None:
        valid_wps = [
            r[0]
            for r in db.execute(text("SELECT slug FROM workplaces ORDER BY id")).all()
        ]
        raise ApiError(
            status_code=404,
            code="WORKPLACE_NOT_FOUND",
            message=f"Workplace '{workplace_slug}' is not supported.",
            details={"valid_workplaces": valid_wps},
        )

    return int(wp["id"]), ResolvedWorkplaceOut(
        mode="preset",
        slug=str(wp["slug"]),
        name=str(wp["name"]),
        lat=float(wp["lat"]),
        lng=float(wp["lng"]),
    )


def fetch_cohort_candidates_and_bounds(
    db: Session,
    dataset_id: int,
    bhk: int,
    furnishing_filter: str,
    workplace_id: int | None,
    workplace_out: ResolvedWorkplaceOut,
    min_rent: float = 0.0,
    max_rent: float = 500_000.0,
    max_commute: float | None = None,
    near_metro: bool = False,
    max_metro_km: float = 2.0,
) -> tuple[list[LocalityCandidate], NormalizationBounds, tuple[float | None, float | None]]:
    """
    Fetch all geocoded `n >= 3` localities in the `(dataset, bhk, furnishing)` cohort,
    compute city-wide untruncated P5/P95 normalization bounds, and return candidates
    matching `[min_rent, max_rent]`, `max_commute`, and `near_metro` constraints.
    """
    # City-wide rows for `(dataset_id, bhk, furnishing_filter)` with n >= 3 and valid coordinates
    base_rows = (
        db.execute(
            text(
                """
                SELECT
                    l.id AS locality_id,
                    l.slug,
                    l.name,
                    l.zone,
                    l.lat,
                    l.lng,
                    l.nearest_metro_km,
                    m.name AS metro_name,
                    m.line AS metro_line,
                    s.listing_count,
                    s.confidence,
                    s.median_rent,
                    s.p25_rent,
                    s.p75_rent,
                    s.median_area_sqft,
                    s.median_rent_per_sqft,
                    a.raw_amenity_score,
                    a.total_pois,
                    a.groceries_count,
                    a.healthcare_count,
                    a.restaurants_cafes_count,
                    a.parks_fitness_count,
                    a.banks_transit_count,
                    cm.duration_min AS preset_commute_min,
                    cm.distance_km AS preset_commute_km,
                    cm.routing_source AS preset_routing_source
                FROM locality_rent_stats s
                JOIN localities l ON l.id = s.locality_id
                LEFT JOIN metro_stations m ON m.id = l.nearest_metro_id
                LEFT JOIN locality_amenities a ON a.locality_id = l.id
                LEFT JOIN commute_matrix cm
                    ON cm.locality_id = l.id AND cm.workplace_id = :wp_id
                WHERE s.dataset_id = :ds_id
                  AND s.bhk = :bhk
                  AND s.furnishing_filter = :furn
                  AND s.listing_count >= 3
                  AND l.lat IS NOT NULL
                  AND l.lng IS NOT NULL
                """
            ),
            {
                "ds_id": dataset_id,
                "bhk": bhk,
                "furn": furnishing_filter,
                "wp_id": workplace_id,
            },
        )
        .mappings()
        .all()
    )

    if not base_rows:
        bounds = compute_cohort_bounds([], [])
        return [], bounds, (None, None)

    all_rps = [float(r["median_rent_per_sqft"]) for r in base_rows]
    all_amenities = [
        float(r["raw_amenity_score"])
        for r in base_rows
        if r["raw_amenity_score"] is not None
    ]
    bounds = compute_cohort_bounds(all_rps, all_amenities)

    all_medians = [float(r["median_rent"]) for r in base_rows]
    cohort_min_max = (min(all_medians), max(all_medians))

    # Filter untruncated locality median rent + metro proximity before budget count query
    budget_rows = [
        r
        for r in base_rows
        if min_rent <= float(r["median_rent"]) <= max_rent
        and (
            not near_metro
            or (
                r["nearest_metro_km"] is not None
                and float(r["nearest_metro_km"]) <= max_metro_km
            )
        )
        and (
            max_commute is None
            or workplace_id is None
            or (
                r["preset_commute_min"] is not None
                and float(r["preset_commute_min"]) <= max_commute
            )
        )
    ]
    if not budget_rows:
        return [], bounds, cohort_min_max

    # Count individual listings inside [min_rent, max_rent] per matching locality
    loc_ids = [int(r["locality_id"]) for r in budget_rows]
    furn_clause = "" if furnishing_filter == "any" else "AND furnishing = :furn"
    in_budget_params: dict[str, Any] = {
        "ds_id": dataset_id,
        "bhk": bhk,
        "min_r": min_rent,
        "max_r": max_rent,
        "loc_ids": loc_ids,
    }
    if furnishing_filter != "any":
        in_budget_params["furn"] = furnishing_filter

    in_budget_rows = db.execute(
        text(
            f"""
            SELECT locality_id, COUNT(*) AS cnt
            FROM listings
            WHERE dataset_id = :ds_id
              AND bhk = :bhk
              AND rent_inr BETWEEN :min_r AND :max_r
              AND locality_id = ANY(:loc_ids)
              {furn_clause}
            GROUP BY locality_id
            """
        ),
        in_budget_params,
    ).all()
    in_budget_map = {int(r[0]): int(r[1]) for r in in_budget_rows}

    # Resolve custom commutes if workplace_id is None
    custom_commutes = {}
    if workplace_id is None:
        loc_coords = [
            (int(r["locality_id"]), float(r["lat"]), float(r["lng"]))
            for r in budget_rows
        ]
        custom_commutes = compute_commutes_to_custom_point(
            loc_coords, custom_lat=workplace_out.lat, custom_lng=workplace_out.lng
        )

    candidates: list[LocalityCandidate] = []
    for r in budget_rows:
        lid = int(r["locality_id"])
        if workplace_id is not None and r["preset_commute_min"] is not None:
            c_min = float(r["preset_commute_min"])
            c_km = float(r["preset_commute_km"])
            c_src = str(r["preset_routing_source"])
        elif lid in custom_commutes:
            est = custom_commutes[lid]
            c_min = est.duration_min
            c_km = est.distance_km
            c_src = est.routing_source
            if max_commute is not None and c_min > max_commute:
                continue
        else:
            continue

        candidates.append(
            LocalityCandidate(
                locality_id=lid,
                slug=str(r["slug"]),
                name=str(r["name"]),
                zone=str(r["zone"]) if r["zone"] else None,
                lat=float(r["lat"]),
                lng=float(r["lng"]),
                listing_count=int(r["listing_count"]),
                listings_in_budget_count=in_budget_map.get(lid, 0),
                confidence=str(r["confidence"]),
                median_rent=float(r["median_rent"]),
                p25_rent=float(r["p25_rent"]),
                p75_rent=float(r["p75_rent"]),
                median_area_sqft=float(r["median_area_sqft"]),
                median_rent_per_sqft=float(r["median_rent_per_sqft"]),
                commute_min=c_min,
                commute_km=c_km,
                routing_source=c_src,
                raw_amenity_score=(
                    float(r["raw_amenity_score"])
                    if r["raw_amenity_score"] is not None
                    else None
                ),
                total_pois_1_5km=(
                    int(r["total_pois"]) if r["total_pois"] is not None else None
                ),
                groceries_count=int(r["groceries_count"] or 0),
                healthcare_count=int(r["healthcare_count"] or 0),
                restaurants_cafes_count=int(r["restaurants_cafes_count"] or 0),
                parks_fitness_count=int(r["parks_fitness_count"] or 0),
                banks_transit_count=int(r["banks_transit_count"] or 0),
                nearest_metro_name=str(r["metro_name"]) if r["metro_name"] else None,
                nearest_metro_line=str(r["metro_line"]) if r["metro_line"] else None,
                nearest_metro_km=(
                    float(r["nearest_metro_km"])
                    if r["nearest_metro_km"] is not None
                    else None
                ),
            )
        )

    return candidates, bounds, cohort_min_max


def compute_unlock_suggestions(
    db: Session,
    dataset_id: int,
    bhk: int,
    furnishing_filter: str,
    workplace_id: int | None,
    min_rent: float,
    max_rent: float,
    max_commute: float | None,
    near_metro: bool,
    max_metro_km: float,
    include_low_confidence: bool,
) -> list[UnlockSuggestionOut]:
    """
    Compute exact counterfactual locality counts unlocked by relaxing individual filters.
    """
    min_n = 3 if include_low_confidence else 15

    def _count_matching(
        m_rent: float,
        m_commute: float | None,
        m_near_metro: bool,
        m_furn: str,
    ) -> int:
        clauses = [
            "s.dataset_id = :ds_id",
            "s.bhk = :bhk",
            "s.furnishing_filter = :furn",
            "s.listing_count >= :min_n",
            "l.lat IS NOT NULL",
            "l.lng IS NOT NULL",
            "s.median_rent BETWEEN :min_r AND :max_r",
        ]
        params: dict[str, Any] = {
            "ds_id": dataset_id,
            "bhk": bhk,
            "furn": m_furn,
            "min_n": min_n,
            "min_r": min_rent,
            "max_r": m_rent,
        }
        if m_near_metro:
            clauses.append("l.nearest_metro_km IS NOT NULL AND l.nearest_metro_km <= :max_metro_km")
            params["max_metro_km"] = max_metro_km
        if m_commute is not None and workplace_id is not None:
            clauses.append("cm.duration_min IS NOT NULL AND cm.duration_min <= :max_commute")
            params["max_commute"] = m_commute

        where_sql = " AND ".join(clauses)
        wp_join = (
            "LEFT JOIN commute_matrix cm ON cm.locality_id = l.id AND cm.workplace_id = :wp_id"
            if workplace_id is not None
            else ""
        )
        if workplace_id is not None:
            params["wp_id"] = workplace_id

        row = db.execute(
            text(
                f"""
                SELECT COUNT(*)
                FROM locality_rent_stats s
                JOIN localities l ON l.id = s.locality_id
                {wp_join}
                WHERE {where_sql}
                """
            ),
            params,
        ).scalar_one()
        return int(row)

    suggestions: list[UnlockSuggestionOut] = []

    # 1. Widen budget (+₹10k or +25%, rounded up to nearest ₹1k)
    wider_rent = float(round(max(max_rent + 10_000.0, max_rent * 1.25), -3))
    cnt_rent = _count_matching(wider_rent, max_commute, near_metro, furnishing_filter)
    if cnt_rent == 0 and wider_rent < 100_000:
        wider_rent = 100_000.0
        cnt_rent = _count_matching(wider_rent, max_commute, near_metro, furnishing_filter)
    if cnt_rent > 0:
        suggestions.append(
            UnlockSuggestionOut(
                action_key="widen_budget",
                label=f"Widen budget to ₹{wider_rent:,.0f}/mo",
                unlocked_count=cnt_rent,
                new_max_rent=wider_rent,
            )
        )

    # 2. Relax max commute (+15 min, or remove limit)
    if max_commute is not None:
        wider_comm = max_commute + 15.0
        cnt_comm = _count_matching(max_rent, wider_comm, near_metro, furnishing_filter)
        if cnt_comm > 0:
            suggestions.append(
                UnlockSuggestionOut(
                    action_key="widen_commute",
                    label=f"Increase commute limit to {int(wider_comm)} min",
                    unlocked_count=cnt_comm,
                    new_max_commute=wider_comm,
                )
            )
        else:
            cnt_no_comm = _count_matching(max_rent, None, near_metro, furnishing_filter)
            if cnt_no_comm > 0:
                suggestions.append(
                    UnlockSuggestionOut(
                        action_key="clear_commute",
                        label="Remove max commute limit",
                        unlocked_count=cnt_no_comm,
                        new_max_commute=90.0,
                    )
                )

    # 3. Disable "near metro" requirement
    if near_metro:
        cnt_no_metro = _count_matching(max_rent, max_commute, False, furnishing_filter)
        if cnt_no_metro > 0:
            suggestions.append(
                UnlockSuggestionOut(
                    action_key="disable_near_metro",
                    label="Include areas > 2 km from Metro",
                    unlocked_count=cnt_no_metro,
                    new_near_metro=False,
                )
            )

    # 4. Reset furnishing to 'any'
    if furnishing_filter != "any":
        cnt_any_furn = _count_matching(max_rent, max_commute, near_metro, "any")
        if cnt_any_furn > 0:
            suggestions.append(
                UnlockSuggestionOut(
                    action_key="any_furnishing",
                    label="Allow any furnishing type",
                    unlocked_count=cnt_any_furn,
                    new_furnishing="any",
                )
            )

    return suggestions
