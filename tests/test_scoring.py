"""Unit tests for `src/scoring/value_score.py` including edge cases.

NOTE: All inline `LocalityCandidate` objects in this file are pure in-memory
SYNTHETIC TEST FIXTURES (never persisted to PostgreSQL).
"""

import pytest

from src.scoring.value_score import (
    LocalityCandidate,
    NormalizationBounds,
    PriorityWeights,
    compute_cohort_bounds,
    generate_locality_explanation,
    score_and_rank_localities,
    score_single_locality,
)


def _make_candidate(
    *,
    locality_id: int = 1,
    slug: str = "sample-loc",
    name: str = "Sample Loc",
    listing_count: int = 25,
    confidence: str = "medium",
    median_rent: float = 28000.0,
    median_rent_per_sqft: float = 25.0,
    commute_min: float = 20.0,
    raw_amenity_score: float | None = 2.8,
    nearest_metro_km: float | None = 1.2,
) -> LocalityCandidate:
    return LocalityCandidate(
        locality_id=locality_id,
        slug=slug,
        name=name,
        zone="East",
        lat=12.97,
        lng=77.70,
        listing_count=listing_count,
        listings_in_budget_count=listing_count,
        confidence=confidence,
        median_rent=median_rent,
        p25_rent=median_rent * 0.85,
        p75_rent=median_rent * 1.15,
        median_area_sqft=round(median_rent / median_rent_per_sqft, 1),
        median_rent_per_sqft=median_rent_per_sqft,
        commute_min=commute_min,
        commute_km=round(commute_min * 0.5, 1),
        routing_source="osrm",
        raw_amenity_score=raw_amenity_score,
        total_pois_1_5km=120 if raw_amenity_score is not None else None,
        groceries_count=15,
        healthcare_count=12,
        restaurants_cafes_count=50,
        parks_fitness_count=13,
        banks_transit_count=30,
        nearest_metro_name="Sample Metro" if nearest_metro_km is not None else None,
        nearest_metro_line="Purple" if nearest_metro_km is not None else None,
        nearest_metro_km=nearest_metro_km,
    )


DEFAULT_BOUNDS = NormalizationBounds(
    rps_p5=15.0,
    rps_p95=45.0,
    rps_median=28.0,
    amenity_p5=1.0,
    amenity_p95=4.0,
    amenity_median=2.5,
)


def test_priority_weights_validation_and_normalization() -> None:
    with pytest.raises(ValueError, match="greater than zero"):
        PriorityWeights(rent=0, commute=0, amenity=0, metro=0)

    with pytest.raises(ValueError, match="non-negative"):
        PriorityWeights(rent=-1.0, commute=1.0, amenity=1.0, metro=1.0)

    w = PriorityWeights(rent=70, commute=70, amenity=30, metro=30)
    assert w.normalized() == {
        "rent": 0.35,
        "commute": 0.35,
        "amenity": 0.15,
        "metro": 0.15,
    }


def test_monotonicity_across_all_four_sub_scores() -> None:
    w = PriorityWeights()

    cheaper = _make_candidate(median_rent_per_sqft=18.0)
    pricier = _make_candidate(median_rent_per_sqft=38.0)
    assert score_single_locality(cheaper, w, DEFAULT_BOUNDS)[0] > score_single_locality(
        pricier, w, DEFAULT_BOUNDS
    )[0]

    closer_work = _make_candidate(commute_min=12.0)
    farther_work = _make_candidate(commute_min=55.0)
    assert score_single_locality(
        closer_work, w, DEFAULT_BOUNDS
    )[0] > score_single_locality(farther_work, w, DEFAULT_BOUNDS)[0]

    richer_amenities = _make_candidate(raw_amenity_score=3.8)
    sparser_amenities = _make_candidate(raw_amenity_score=1.2)
    assert score_single_locality(
        richer_amenities, w, DEFAULT_BOUNDS
    )[0] > score_single_locality(sparser_amenities, w, DEFAULT_BOUNDS)[0]

    closer_metro = _make_candidate(nearest_metro_km=0.5)
    farther_metro = _make_candidate(nearest_metro_km=6.5)
    assert score_single_locality(
        closer_metro, w, DEFAULT_BOUNDS
    )[0] > score_single_locality(farther_metro, w, DEFAULT_BOUNDS)[0]


def test_low_sample_size_never_ranked_above_sufficient_sample() -> None:
    # Thin-data locality (n=5 < 15) has "perfect" numbers across every dimension
    thin_perfect = _make_candidate(
        locality_id=1,
        slug="thin-cheap-colony",
        name="Thin Cheap Colony",
        listing_count=5,
        confidence="low",
        median_rent=12000.0,
        median_rent_per_sqft=12.0,
        commute_min=5.0,
        raw_amenity_score=4.5,
        nearest_metro_km=0.2,
    )
    # Reliable locality (n=20 >= 15) has modest, average numbers
    reliable_modest = _make_candidate(
        locality_id=2,
        slug="established-hub",
        name="Established Hub",
        listing_count=20,
        confidence="medium",
        median_rent=36000.0,
        median_rent_per_sqft=35.0,
        commute_min=35.0,
        raw_amenity_score=2.2,
        nearest_metro_km=3.5,
    )
    # Insufficient sample (n=2 < 3) must be excluded completely
    noise_two_rows = _make_candidate(
        locality_id=3,
        slug="two-row-noise",
        name="Two Row Noise",
        listing_count=2,
        confidence="insufficient",
    )

    ranked = score_and_rank_localities(
        [thin_perfect, reliable_modest, noise_two_rows],
        PriorityWeights(),
        DEFAULT_BOUNDS,
    )

    assert len(ranked) == 2
    # Reliable locality MUST be Rank #1 despite lower raw Value Score!
    assert ranked[0].candidate.slug == "established-hub"
    assert ranked[0].rank == 1
    assert ranked[0].ranking_tier == 1
    assert ranked[0].is_sufficient_sample is True

    # Thin-sample locality MUST be Rank #2 with explicit low-confidence warning
    assert ranked[1].candidate.slug == "thin-cheap-colony"
    assert ranked[1].rank == 2
    assert ranked[1].ranking_tier == 2
    assert ranked[1].is_sufficient_sample is False
    assert ranked[1].value_score == 100.0
    assert any("Low confidence" in msg for msg in ranked[1].warnings)


def test_missing_amenity_and_metro_data_edge_cases() -> None:
    missing_both = _make_candidate(raw_amenity_score=None, nearest_metro_km=None)
    score, subs, eff_w, warnings = score_single_locality(
        missing_both,
        PriorityWeights(rent=0.35, commute=0.35, amenity=0.15, metro=0.15),
        DEFAULT_BOUNDS,
    )

    assert subs["amenity"] is None
    assert subs["metro"] is None
    assert eff_w["amenity"] == 0.0
    assert eff_w["metro"] == 0.0
    # Rent and commute were equal (0.35 each), so redistributed effective weights are 0.5 / 0.5
    assert eff_w["rent"] == 0.5
    assert eff_w["commute"] == 0.5
    assert 0.0 <= score <= 100.0
    assert len(warnings) == 2

    # Extreme case: user puts 100% weight ONLY on amenity while amenity data is None
    only_amenity_weights = PriorityWeights(rent=0, commute=0, amenity=100, metro=0)
    zero_score, _, zero_eff, zero_warn = score_single_locality(
        missing_both, only_amenity_weights, DEFAULT_BOUNDS
    )
    assert zero_score == 0.0
    assert zero_eff["amenity"] == 0.0
    assert any("no data" in w for w in zero_warn)


def test_degenerate_cohort_bounds_and_plain_language_explanation() -> None:
    # Degenerate P5 == P95 (all localities have identical ₹/sqft) must not divide by zero
    bounds = compute_cohort_bounds([25.0, 25.0, 25.0], [2.0, 2.0])
    cand = _make_candidate(listing_count=8, confidence="low", median_rent_per_sqft=25.0)
    ranked = score_and_rank_localities([cand], PriorityWeights(), bounds)
    assert len(ranked) == 1
    assert ranked[0].sub_scores["rent"] == 0.5

    expl = generate_locality_explanation(
        scored=ranked[0],
        total_ranked=1,
        workplace_name="Whitefield (ITPL / EPIP Zone)",
        bhk=2,
        bounds=bounds,
    )
    assert "ranks #1" in str(expl["summary"])
    assert "low-confidence tier" in str(expl["summary"])
