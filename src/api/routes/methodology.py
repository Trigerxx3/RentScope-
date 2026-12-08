"""GET /methodology and GET /health endpoints."""

from datetime import date
from typing import Any

from fastapi import APIRouter, Depends, Response
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.cache import api_response_cache
from src.api.schemas import MethodologyDatasetAuditOut, MethodologyResponse
from src.config import get_settings
from src.db.session import get_db
from src.scoring.value_score import (
    COMMUTE_MAX_BOUND,
    COMMUTE_MIN_BOUND,
    METRO_MAX_KM_BOUND,
    METRO_MIN_KM_BOUND,
    SUFFICIENT_SAMPLE_THRESHOLD,
)

router = APIRouter(tags=["Methodology & Health"])


@router.get("/health")
def health_check(db: Session = Depends(get_db)) -> dict[str, Any]:
    """Verify PostgreSQL connectivity and data pipeline readiness."""
    counts = (
        db.execute(
            text(
                """
                SELECT
                  (SELECT COUNT(*) FROM datasets) AS datasets_count,
                  (SELECT COUNT(*) FROM listings) AS listings_count,
                  (SELECT COUNT(*) FROM localities WHERE lat IS NOT NULL) AS geocoded_localities,
                  (SELECT COUNT(*) FROM commute_matrix) AS commute_pairs
                """
            )
        )
        .mappings()
        .one()
    )
    ready = int(counts["datasets_count"]) > 0 and int(counts["listings_count"]) > 0
    return {
        "status": "ok" if ready else "degraded",
        "database": "connected",
        "counts": {k: int(v) for k, v in counts.items()},
    }


@router.get("/methodology", response_model=MethodologyResponse)
def get_methodology(
    response: Response, db: Session = Depends(get_db)
) -> MethodologyResponse:
    """Return live dataset audits, spatial coverage, Value Score formula, and limitations."""
    response.headers["Cache-Control"] = "public, max-age=300"
    cached = api_response_cache.get("methodology:v1")
    if isinstance(cached, MethodologyResponse):
        return cached
    cfg = get_settings()
    today = date.today()

    ds_rows = (
        db.execute(
            text(
                """
                SELECT slug, title, source_url, license, snapshot_date,
                       is_default, raw_row_count, cleaned_row_count, dropped_breakdown
                FROM datasets
                ORDER BY is_default DESC, slug ASC
                """
            )
        )
        .mappings()
        .all()
    )

    cov = (
        db.execute(
            text(
                """
                SELECT
                  (SELECT COUNT(*) FROM localities) AS total_canonical_localities,
                  (SELECT COUNT(*) FROM localities WHERE lat IS NOT NULL) AS geocoded_localities,
                  (SELECT COUNT(DISTINCT locality_id) FROM locality_rent_stats WHERE furnishing_filter = 'any' AND listing_count >= 3) AS searchable_localities_ge3,
                  (SELECT COUNT(*) FROM metro_stations) AS operational_metro_stations,
                  (SELECT COUNT(*) FROM osm_pois) AS openstreetmap_pois,
                  (SELECT COUNT(*) FROM commute_matrix) AS precomputed_commute_pairs
                """
            )
        )
        .mappings()
        .one()
    )

    result = MethodologyResponse(
        datasets=[
            MethodologyDatasetAuditOut(
                slug=str(r["slug"]),
                title=str(r["title"]),
                source_url=str(r["source_url"]),
                license=str(r["license"]),
                snapshot_date=r["snapshot_date"],
                data_age_days=max((today - r["snapshot_date"]).days, 0),
                is_default=bool(r["is_default"]),
                raw_row_count=int(r["raw_row_count"]),
                cleaned_row_count=int(r["cleaned_row_count"]),
                dropped_breakdown=dict(r["dropped_breakdown"]),
            )
            for r in ds_rows
        ],
        enrichment_coverage={k: int(v) for k, v in cov.items()},
        formula={
            "overview": (
                "Value Score (0–100) is a weighted linear combination of four normalized [0, 1] "
                "sub-scores. Rent per sq ft and amenity density use city-wide Winsorized P5–P95 "
                "bounds per (dataset, BHK) cohort so narrow budget filters never distort scores."
            ),
            "default_weights": {
                "rent": cfg.default_weight_rent,
                "commute": cfg.default_weight_commute,
                "amenity": cfg.default_weight_amenity,
                "metro": cfg.default_weight_metro,
            },
            "sub_scores": {
                "rent": "clamp_0_1(1 - (median_rent_per_sqft - P5_rps) / (P95_rps - P5_rps)) — lower ₹/sq ft scores higher.",
                "commute": f"clamp_0_1(1 - (duration_min - {COMMUTE_MIN_BOUND}) / ({COMMUTE_MAX_BOUND} - {COMMUTE_MIN_BOUND})) — shorter drive scores higher.",
                "amenity": (
                    "Category-balanced log index A = 0.25*ln(1+groceries) + 0.25*ln(1+healthcare) + "
                    "0.20*ln(1+restaurants_cafes) + 0.15*ln(1+parks_fitness) + 0.15*ln(1+banks_transit) "
                    "within 1.5 km, scaled via clamp_0_1((A - P5_A) / (P95_A - P5_A))."
                ),
                "metro": f"clamp_0_1(1 - (nearest_metro_km - {METRO_MIN_KM_BOUND}) / ({METRO_MAX_KM_BOUND} - {METRO_MIN_KM_BOUND})) — <=300m scores 1.0, >=8km scores 0.0.",
            },
            "budget_filter_rule": (
                "Locality medians are always computed over the untruncated (dataset, locality, BHK, furnishing) "
                "cohort before filtering by [min_rent, max_rent], preventing survivorship/truncation bias."
            ),
        },
        confidence_tiers=[
            {
                "tier": "high",
                "min_listings": cfg.min_listings_high_confidence,
                "max_listings": None,
                "ranking_behavior": "Primary tier (Tier 1) — ranked directly by Value Score.",
            },
            {
                "tier": "medium",
                "min_listings": SUFFICIENT_SAMPLE_THRESHOLD,
                "max_listings": cfg.min_listings_high_confidence - 1,
                "ranking_behavior": "Primary tier (Tier 1) — ranked directly by Value Score.",
            },
            {
                "tier": "low",
                "min_listings": cfg.min_listings_low_confidence,
                "max_listings": SUFFICIENT_SAMPLE_THRESHOLD - 1,
                "ranking_behavior": (
                    "Secondary tier (Tier 2) — always shown with a Low Confidence warning "
                    "and strictly ranked below Tier 1 (15+ listing) localities."
                ),
            },
            {
                "tier": "insufficient",
                "min_listings": 1,
                "max_listings": cfg.min_listings_low_confidence - 1,
                "ranking_behavior": "Excluded from ranked results (1–2 listings cannot form a reliable median).",
            },
        ],
        limitations=[
            "Asking Rents vs. Closed Leases: Figures represent landlord/broker asking rents on public portals (excluding monthly maintenance and security deposits), typically 5%–12% above negotiated lease amounts.",
            "Dataset Vintage Trade-off: The default Oct 2024 MagicBricks cohort (1,748 cleaned listings) reflects recent post-RTO rent levels (~₹35k–₹42k 2BHK in IT hubs) with smaller per-locality sample sizes, whereas the Jun 2021 Makaan cohort (13,400 cleaned listings) offers deep neighborhood coverage at COVID-era nominal rent levels. Cohorts are kept separate to avoid composition bias.",
            "Baseline Non-Peak Road Routing: OSRM / OpenRouteService free routing computes baseline road travel durations without commercial live traffic feeds. Peak-hour Bengaluru commutes along Silk Board, ORR, Hebbal, and Whitefield are typically 1.5x–2.5x longer.",
            "OpenStreetMap Volunteer Coverage: Amenity counts within 1.5 km reflect mapped POIs in OpenStreetMap, which can be denser in central/established neighborhoods than newly developing outskirts.",
            "Unresolved Exurban Strings: 31 peripheral/exurban strings (e.g., Chikballapur, Doddaballapur Main Road) lie outside Greater Bengaluru's bounding box or lack unambiguous OSM centroids and are excluded from map rankings rather than guessed.",
        ],
    )
    api_response_cache.set("methodology:v1", result)
    return result
