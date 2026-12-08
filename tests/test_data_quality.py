"""Post-load data-quality invariant tests against the real loaded PostgreSQL database."""

from sqlalchemy import Engine, text


def test_both_verified_datasets_loaded_and_option_1b_default(prod_db_engine: Engine) -> None:
    with prod_db_engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT slug, is_default, raw_row_count, cleaned_row_count, dropped_breakdown
                FROM datasets
                ORDER BY slug
                """
            )
        ).mappings().all()

    by_slug = {r["slug"]: r for r in rows}
    assert "magicbricks_2024" in by_slug, "Default Oct 2024 cohort missing from PostgreSQL"
    assert "makaan_2021" in by_slug, "Secondary Jun 2021 cohort missing from PostgreSQL"

    # Option 1B verification: magicbricks_2024 is sole default
    assert by_slug["magicbricks_2024"]["is_default"] is True
    assert by_slug["makaan_2021"]["is_default"] is False

    # No test/synthetic fixture datasets allowed in production DB (Rule 3)
    for slug in by_slug:
        assert "test" not in slug.lower() and "synthetic" not in slug.lower()

    with prod_db_engine.connect() as conn:
        nan_zones = conn.execute(
            text("SELECT COUNT(*) FROM localities WHERE zone = 'NaN'")
        ).scalar_one()
        assert nan_zones == 0


def test_exact_row_conservation_law_in_db(prod_db_engine: Engine) -> None:
    """Every raw Bangalore row must be accounted for as either cleaned or dropped with a reason."""
    with prod_db_engine.connect() as conn:
        rows = conn.execute(
            text(
                """
                SELECT id, slug, raw_row_count, cleaned_row_count, dropped_breakdown
                FROM datasets
                """
            )
        ).mappings().all()

        for ds in rows:
            drops = {
                k: int(v)
                for k, v in dict(ds["dropped_breakdown"]).items()
                if not str(k).startswith("_")
            }
            assert ds["raw_row_count"] == ds["cleaned_row_count"] + sum(drops.values()), (
                f"Conservation mismatch for {ds['slug']}"
            )
            actual_listings = conn.execute(
                text("SELECT COUNT(*) FROM listings WHERE dataset_id = :id"),
                {"id": ds["id"]},
            ).scalar_one()
            assert actual_listings == ds["cleaned_row_count"]


def test_listings_plausibility_and_rent_per_sqft_accuracy(prod_db_engine: Engine) -> None:
    with prod_db_engine.connect() as conn:
        total = conn.execute(text("SELECT COUNT(*) FROM listings")).scalar_one()
        assert total > 14000

        bad_bounds = conn.execute(
            text(
                """
                SELECT COUNT(*) FROM listings
                WHERE rent_inr < 3500 OR rent_inr > 500000
                   OR area_sqft < 200 OR area_sqft > 8000
                   OR area_sqft < (180 * bhk)
                   OR rent_per_sqft < 5.0 OR rent_per_sqft > 150.0
                   OR bhk < 1 OR bhk > 6
                """
            )
        ).scalar_one()
        assert bad_bounds == 0

        # Verify rent_per_sqft matches rent_inr / area_sqft within rounding tolerance
        bad_math = conn.execute(
            text(
                """
                SELECT COUNT(*) FROM listings
                WHERE ABS(rent_per_sqft - (rent_inr / area_sqft)) > 0.02
                """
            )
        ).scalar_one()
        assert bad_math == 0


def test_locality_rent_stats_percentile_monotonicity_and_confidence(
    prod_db_engine: Engine,
) -> None:
    with prod_db_engine.connect() as conn:
        stats_count = conn.execute(
            text("SELECT COUNT(*) FROM locality_rent_stats")
        ).scalar_one()
        assert stats_count > 4000

        # Monotonicity invariant: min <= p10 <= p25 <= median <= p75 <= p90 <= max
        non_monotonic = conn.execute(
            text(
                """
                SELECT COUNT(*) FROM locality_rent_stats
                WHERE min_rent > p10_rent
                   OR p10_rent > p25_rent
                   OR p25_rent > median_rent
                   OR median_rent > p75_rent
                   OR p75_rent > p90_rent
                   OR p90_rent > max_rent
                   OR p25_rent_per_sqft > median_rent_per_sqft
                   OR median_rent_per_sqft > p75_rent_per_sqft
                """
            )
        ).scalar_one()
        assert non_monotonic == 0

        # Confidence label accuracy invariant
        bad_confidence = conn.execute(
            text(
                """
                SELECT COUNT(*) FROM locality_rent_stats
                WHERE (listing_count >= 30 AND confidence <> 'high')
                   OR (listing_count BETWEEN 15 AND 29 AND confidence <> 'medium')
                   OR (listing_count BETWEEN 3 AND 14 AND confidence <> 'low')
                   OR (listing_count < 3 AND confidence <> 'insufficient')
                """
            )
        ).scalar_one()
        assert bad_confidence == 0
