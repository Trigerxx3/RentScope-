"""Unit and isolated DB idempotency tests for M2 cleaning, normalization, and loading.

NOTE: All inline rows in this file are SYNTHETIC TEST FIXTURES used exclusively
in `tmp_path` or `blr_rent_finder_test` (never loaded into user-facing tables).
"""

import csv
from datetime import date
from pathlib import Path

from sqlalchemy import Engine, text

from src.pipeline.clean import clean_dataset_csv
from src.pipeline.ingest import DatasetSpec
from src.pipeline.load import classify_confidence, load_cleaned_dataset
from src.pipeline.locality_normalizer import LocalityNormalizer


def test_locality_normalizer_aliases_and_subareas() -> None:
    norm = LocalityNormalizer()

    # Sub-sector / stage / phase / block rollups
    assert norm.normalize("Sector 2 HSR Layout").name == "HSR Layout"  # type: ignore[union-attr]
    assert norm.normalize("Electronic City Phase II").name == "Electronic City"  # type: ignore[union-attr]
    assert norm.normalize("Phase 7 JP Nagar").name == "JP Nagar"  # type: ignore[union-attr]
    assert norm.normalize("Indira nagar Stage 2").name == "Indiranagar"  # type: ignore[union-attr]
    assert norm.normalize("1A Block Koramangala").name == "Koramangala"  # type: ignore[union-attr]
    assert norm.normalize("Whitefield Hope Farm Junction").name == "Whitefield"  # type: ignore[union-attr]
    assert norm.normalize("Krishnarajapura").name == "KR Puram"  # type: ignore[union-attr]
    assert norm.normalize("C V Raman Nagar").name == "CV Raman Nagar"  # type: ignore[union-attr]

    # Fallback parent extraction from MagicBricks `house_type`
    res = norm.normalize(
        "Some Unknown Society Name",
        fallback_context="3 BHK Flat for Rent in Some Unknown Society Name Bellandur Bangalore",
    )
    assert res is not None
    assert res.name == "Bellandur"
    assert res.zone == "South-East"

    # Garbage & highway rejection
    assert norm.normalize("State Highway 104") is None
    assert norm.normalize("Bangalore") is None
    assert norm.normalize("null") is None
    assert norm.normalize("") is None


def test_clean_makaan_dedup_lakh_repair_and_drop_accounting(tmp_path: Path) -> None:
    # SYNTHETIC TEST FIXTURE — isolated in pytest tmp_path
    csv_file = tmp_path / "synthetic_makaan_fixture.csv"
    fieldnames = [
        "seller_type",
        "bedroom",
        "layout_type",
        "property_type",
        "locality",
        "price",
        "area",
        "furnish_type",
        "bathroom",
    ]
    rows = [
        # Valid row 1
        ["OWNER", "2", "BHK", "Apartment", "Whitefield", "24,000", "1200", "Semi-Furnished", "2 bathrooms"],
        # Exact duplicate of row 1 -> dropped as exact_duplicates
        ["OWNER", "2", "BHK", "Apartment", "Whitefield", "24,000", "1200", "Semi-Furnished", "2 bathrooms"],
        # Lakh-encoded luxury villa ("1.5" = ₹1,50,000 for 3000 sqft 4BHK) -> repaired & kept!
        ["AGENT", "4", "BHK", "Villa", "Indira Nagar", "1.5", "3000", "Furnished", "4 bathrooms"],
        # 1 RK studio -> dropped as non_bhk_studio_or_rk
        ["OWNER", "1", "RK", "Studio Apartment", "BTM Layout", "8,000", "350", "Unfurnished", "1 bathrooms"],
        # Extreme BHK (8 BHK) -> dropped as invalid_or_extreme_bhk
        ["OWNER", "8", "BHK", "Independent House", "Hebbal", "90,000", "4000", "Semi-Furnished", "6 bathrooms"],
        # Invalid locality -> dropped as unmapped_or_invalid_locality
        ["OWNER", "2", "BHK", "Apartment", "State Highway 104", "18,000", "1000", "Unfurnished", "2 bathrooms"],
        # Outlier tiny area for 3BHK (300 sqft < 180*3) -> dropped as outlier_area_bounds
        ["OWNER", "3", "BHK", "Apartment", "Koramangala", "30,000", "300", "Furnished", "2 bathrooms"],
        # Outlier rent_per_sqft (₹250/sqft > 150) -> dropped as outlier_rent_per_sqft
        ["OWNER", "2", "BHK", "Apartment", "Koramangala", "250,000", "1000", "Furnished", "2 bathrooms"],
    ]
    with csv_file.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(fieldnames)
        writer.writerows(rows)

    result = clean_dataset_csv("makaan_2021", csv_file)

    assert result.raw_bangalore_rows == 8
    assert result.cleaned_row_count == 2
    assert result.total_dropped == 6
    assert result.raw_bangalore_rows == result.cleaned_row_count + result.total_dropped
    assert result.repaired_lakh_prices == 1

    assert result.dropped_breakdown == {
        "exact_duplicates": 1,
        "non_bhk_studio_or_rk": 1,
        "invalid_or_extreme_bhk": 1,
        "unmapped_or_invalid_locality": 1,
        "outlier_area_bounds": 1,
        "outlier_rent_per_sqft": 1,
    }

    indiranagar_row = result.cleaned_df[
        result.cleaned_df["locality_slug"] == "indiranagar"
    ].iloc[0]
    assert indiranagar_row["rent_inr"] == 150000.0
    assert indiranagar_row["rent_per_sqft"] == 50.0


def test_confidence_classification_thresholds() -> None:
    assert classify_confidence(1) == "insufficient"
    assert classify_confidence(2) == "insufficient"
    assert classify_confidence(3) == "low"
    assert classify_confidence(14) == "low"
    assert classify_confidence(15) == "medium"
    assert classify_confidence(29) == "medium"
    assert classify_confidence(30) == "high"
    assert classify_confidence(200) == "high"


def test_load_idempotency_and_coordinate_preservation(
    clean_test_db: Engine, tmp_path: Path
) -> None:
    # SYNTHETIC TEST FIXTURE — loaded strictly into isolated `blr_rent_finder_test`
    csv_file = tmp_path / "synthetic_mb_fixture.csv"
    with csv_file.open("w", encoding="utf-8", newline="") as fh:
        writer = csv.writer(fh)
        writer.writerow(
            [
                "house_type",
                "locality",
                "city",
                "area",
                "beds",
                "bathrooms",
                "balconies",
                "furnishing",
                "area_rate",
                "rent",
            ]
        )
        for idx in range(16):
            writer.writerow(
                [
                    "2 BHK Flat for Rent in Whitefield Bangalore",
                    "Whitefield",
                    "Bangalore",
                    str(1100 + idx * 10),
                    "2",
                    "2",
                    "1",
                    "Semi-Furnished",
                    "35",
                    str(38000 + idx * 500),
                ]
            )
        # Non-Bangalore row must be ignored cleanly
        writer.writerow(
            [
                "2 BHK Flat for Rent in Baner Pune",
                "Baner",
                "Pune",
                "1000",
                "2",
                "2",
                "1",
                "Furnished",
                "25",
                "25000",
            ]
        )

    spec = DatasetSpec(
        slug="test_fixture_cohort",
        kaggle_ref="test/synthetic-fixture",
        csv_filename=csv_file.name,
        title="SYNTHETIC TEST FIXTURE — DO NOT DISPLAY TO USERS",
        source_url="https://example.invalid/fixture",
        license="MIT",
        snapshot_date=date(2024, 10, 30),
    )

    cleaned = clean_dataset_csv("magicbricks_2024", csv_file)
    summary_1 = load_cleaned_dataset(spec, cleaned, engine=clean_test_db)
    assert summary_1["cleaned_rows"] == 16

    # Simulate M3 populating coordinates on Whitefield
    with clean_test_db.begin() as conn:
        conn.execute(
            text(
                """
                UPDATE localities
                SET lat = 12.9698, lng = 77.7500, geocode_source = 'test_seed'
                WHERE slug = 'whitefield'
                """
            )
        )

    # Re-run load a second time: counts must not double, and M3 coordinates must survive!
    summary_2 = load_cleaned_dataset(spec, cleaned, engine=clean_test_db)
    assert summary_2["dataset_id"] == summary_1["dataset_id"]

    with clean_test_db.connect() as conn:
        listing_cnt = conn.execute(text("SELECT COUNT(*) FROM listings")).scalar_one()
        assert listing_cnt == 16

        loc_row = conn.execute(
            text("SELECT lat, lng, geocode_source FROM localities WHERE slug = 'whitefield'")
        ).one()
        assert float(loc_row[0]) == 12.9698
        assert float(loc_row[1]) == 77.7500
        assert loc_row[2] == "test_seed"

        stat_row = conn.execute(
            text(
                """
                SELECT listing_count, confidence
                FROM locality_rent_stats
                WHERE bhk = 2 AND furnishing_filter = 'any'
                """
            )
        ).one()
        assert stat_row[0] == 16
        assert stat_row[1] == "medium"
