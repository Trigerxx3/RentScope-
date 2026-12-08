"""Cleaning, normalization, deduplication, and drop-reason auditing for rental datasets."""

import csv
import hashlib
import logging
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

import pandas as pd

from src.config import Settings, get_settings
from src.pipeline.locality_normalizer import LocalityNormalizer

logger = logging.getLogger(__name__)

VALID_FURNISHING = {
    "unfurnished": "Unfurnished",
    "semi-furnished": "Semi-Furnished",
    "semifurnished": "Semi-Furnished",
    "semi furnished": "Semi-Furnished",
    "furnished": "Furnished",
    "fully furnished": "Furnished",
}


@dataclass
class CleaningResult:
    """Output of cleaning a single dataset: cleaned DataFrame + full drop accounting."""

    dataset_slug: str
    total_file_rows: int
    raw_bangalore_rows: int
    cleaned_df: pd.DataFrame
    dropped_breakdown: dict[str, int] = field(default_factory=dict)
    repaired_lakh_prices: int = 0

    @property
    def cleaned_row_count(self) -> int:
        return int(len(self.cleaned_df))

    @property
    def total_dropped(self) -> int:
        return int(sum(self.dropped_breakdown.values()))


def _parse_float(raw: str | None) -> float | None:
    if raw is None:
        return None
    cleaned = str(raw).strip().replace(",", "")
    if not cleaned or cleaned.lower() in ("nan", "null", "none", "na"):
        return None
    try:
        return float(cleaned)
    except ValueError:
        return None


def _extract_property_type_from_magicbricks(house_type: str) -> str:
    low = house_type.lower()
    if "villa" in low:
        return "Villa"
    if "builder floor" in low or "independent floor" in low:
        return "Independent Floor"
    if "house" in low:
        return "Independent House"
    if "penthouse" in low:
        return "Penthouse"
    return "Apartment"


def clean_dataset_csv(
    dataset_slug: str,
    csv_path: Path,
    normalizer: LocalityNormalizer | None = None,
    settings: Settings | None = None,
) -> CleaningResult:
    """
    Parse, deduplicate, normalize, and validate a rental CSV file.

    Guarantees exact row conservation over Bangalore records:
        raw_bangalore_rows == len(cleaned_df) + sum(dropped_breakdown.values())
    """
    cfg = settings or get_settings()
    loc_norm = normalizer or LocalityNormalizer()

    with csv_path.open("r", encoding="utf-8", errors="replace", newline="") as fh:
        reader = csv.DictReader(fh)
        cols = reader.fieldnames or []
        all_rows = list(reader)

    total_file_rows = len(all_rows)

    # Isolate Bangalore rows first if multi-city file
    if dataset_slug == "magicbricks_2024":
        blr_rows = [
            r
            for r in all_rows
            if str(r.get("city", "")).strip().lower() in ("bangalore", "bengaluru")
        ]
    elif dataset_slug == "makaan_2021":
        blr_rows = all_rows
    else:
        city_col = next((c for c in cols if c.lower() == "city"), None)
        blr_rows = (
            [
                r
                for r in all_rows
                if str(r.get(city_col, "")).strip().lower() in ("bangalore", "bengaluru")
            ]
            if city_col
            else all_rows
        )

    raw_blr_count = len(blr_rows)
    drops: Counter[str] = Counter()
    repaired_lakh = 0
    seen_raw_tuples: set[tuple[str, ...]] = set()
    cleaned_records: list[dict[str, object]] = []

    for row in blr_rows:
        # 1. Exact duplicate check across all source columns
        raw_tuple = tuple(str(row.get(c, "")).strip() for c in cols)
        if raw_tuple in seen_raw_tuples:
            drops["exact_duplicates"] += 1
            continue
        seen_raw_tuples.add(raw_tuple)

        # Dataset-specific field extraction
        if dataset_slug == "magicbricks_2024":
            house_type = str(row.get("house_type", "")).strip()
            if re.search(r"\b1\s*rk\b|\bstudio\b", house_type, re.IGNORECASE):
                drops["non_bhk_studio_or_rk"] += 1
                continue
            bhk_float = _parse_float(row.get("beds"))
            raw_rent = _parse_float(row.get("rent"))
            raw_area = _parse_float(row.get("area"))
            raw_furn = str(row.get("furnishing", "")).strip().lower()
            raw_loc = str(row.get("locality", "")).strip()
            fallback_ctx = house_type
            prop_type = _extract_property_type_from_magicbricks(house_type)
            posted_on: date | None = None
        elif dataset_slug == "makaan_2021":
            layout = str(row.get("layout_type", "")).strip().upper()
            if layout != "BHK":
                drops["non_bhk_studio_or_rk"] += 1
                continue
            bhk_float = _parse_float(row.get("bedroom"))
            raw_rent = _parse_float(row.get("price"))
            raw_area = _parse_float(row.get("area"))
            raw_furn = str(row.get("furnish_type", "")).strip().lower()
            raw_loc = str(row.get("locality", "")).strip()
            fallback_ctx = None
            prop_type = str(row.get("property_type", "Apartment")).strip() or "Apartment"
            posted_on = None
        else:
            raise ValueError(f"Unsupported dataset_slug: {dataset_slug}")

        # 2. BHK validation (1..6 residential BHKs)
        if bhk_float is None or not bhk_float.is_integer():
            drops["invalid_or_extreme_bhk"] += 1
            continue
        bhk = int(bhk_float)
        if bhk < 1 or bhk > 6:
            drops["invalid_or_extreme_bhk"] += 1
            continue

        # 3. Missing numeric rent or area
        if raw_rent is None or raw_area is None or raw_area <= 0 or raw_rent <= 0:
            drops["missing_or_nonpositive_rent_area"] += 1
            continue

        # 4. Repair Makaan Lakh-encoded luxury prices (e.g. "2.5" = ₹2,50,000 for 4BHK 5121 sqft)
        rent_inr = raw_rent
        if (
            dataset_slug == "makaan_2021"
            and 0.8 <= rent_inr <= 20.0
            and raw_area >= 1000.0
            and bhk >= 2
        ):
            rent_inr = round(rent_inr * 100_000.0, 2)
            repaired_lakh += 1

        # 5. Furnishing validation
        furnishing = VALID_FURNISHING.get(raw_furn)
        if furnishing is None:
            drops["invalid_furnishing"] += 1
            continue

        # 6. Locality normalization & garbage rejection
        norm_loc = loc_norm.normalize(raw_loc, fallback_context=fallback_ctx)
        if norm_loc is None:
            drops["unmapped_or_invalid_locality"] += 1
            continue

        # 7. Outlier rules: Rent, Area, Minimum Area per BHK, and Rent per sq ft
        if rent_inr < cfg.min_rent_inr or rent_inr > cfg.max_rent_inr:
            drops["outlier_rent_bounds"] += 1
            continue

        if (
            raw_area < cfg.min_area_sqft
            or raw_area > cfg.max_area_sqft
            or raw_area < (180.0 * bhk)
        ):
            drops["outlier_area_bounds"] += 1
            continue

        rent_per_sqft = round(rent_inr / raw_area, 2)
        if rent_per_sqft < cfg.min_rent_per_sqft or rent_per_sqft > cfg.max_rent_per_sqft:
            drops["outlier_rent_per_sqft"] += 1
            continue

        # Deterministic SHA-256 record hash from dataset_slug + deduplicated raw source tuple
        hash_payload = f"{dataset_slug}|" + "|".join(raw_tuple)
        record_hash = hashlib.sha256(hash_payload.encode("utf-8")).hexdigest()

        cleaned_records.append(
            {
                "record_hash": record_hash,
                "locality_slug": norm_loc.slug,
                "locality_name": norm_loc.name,
                "locality_zone": norm_loc.zone,
                "raw_locality": raw_loc,
                "raw_locality_key": norm_loc.raw_key,
                "bhk": bhk,
                "rent_inr": round(rent_inr, 2),
                "area_sqft": round(raw_area, 2),
                "rent_per_sqft": rent_per_sqft,
                "furnishing": furnishing,
                "property_type": prop_type[:60],
                "posted_on": posted_on,
            }
        )

    df = pd.DataFrame(cleaned_records)
    dropped_dict = dict(sorted(drops.items(), key=lambda kv: kv[1], reverse=True))

    # Enforce strict row-accounting invariant
    accounted = len(df) + sum(dropped_dict.values())
    if accounted != raw_blr_count:
        raise RuntimeError(
            f"Row accounting mismatch for {dataset_slug}: "
            f"raw={raw_blr_count}, cleaned={len(df)}, dropped={sum(dropped_dict.values())}"
        )

    logger.info(
        "Cleaned %s: raw_blr=%d -> cleaned=%d, dropped=%d %s (repaired_lakh=%d)",
        dataset_slug,
        raw_blr_count,
        len(df),
        sum(dropped_dict.values()),
        dropped_dict,
        repaired_lakh,
    )

    return CleaningResult(
        dataset_slug=dataset_slug,
        total_file_rows=total_file_rows,
        raw_bangalore_rows=raw_blr_count,
        cleaned_df=df,
        dropped_breakdown=dropped_dict,
        repaired_lakh_prices=repaired_lakh,
    )
