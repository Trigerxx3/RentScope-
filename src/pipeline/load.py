"""Atomic, idempotent PostgreSQL loader for cleaned listings and locality rent stats."""

import json
import logging
import uuid
from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import text
from sqlalchemy.engine import Engine

from src.api.cache import api_response_cache
from src.config import Settings, get_settings
from src.db.session import apply_schema, get_engine
from src.pipeline.clean import CleaningResult
from src.pipeline.ingest import DatasetSpec

logger = logging.getLogger(__name__)


def classify_confidence(listing_count: int, settings: Settings | None = None) -> str:
    """Classify sample size into high, medium, low, or insufficient confidence."""
    cfg = settings or get_settings()
    if listing_count >= cfg.min_listings_high_confidence:
        return "high"
    if listing_count >= cfg.min_listings_medium_confidence:
        return "medium"
    if listing_count >= cfg.min_listings_low_confidence:
        return "low"
    return "insufficient"


def compute_locality_rent_stats_df(
    cleaned_df: pd.DataFrame,
    locality_slug_to_id: dict[str, int],
    dataset_id: int,
    settings: Settings | None = None,
) -> pd.DataFrame:
    """
    Pre-aggregate untruncated rent & rent_per_sqft percentiles per (locality, bhk, furnishing_filter).

    Computes both `furnishing_filter = 'any'` and per-furnishing slices so budget searches
    never suffer from right-tail truncation bias.
    """
    cfg = settings or get_settings()
    if cleaned_df.empty:
        return pd.DataFrame()

    df = cleaned_df.copy()
    df["locality_id"] = df["locality_slug"].map(locality_slug_to_id)

    rows: list[dict[str, object]] = []

    def _agg_slice(sub: pd.DataFrame, loc_id: int, bhk: int, furn_filter: str) -> dict[str, object]:
        rents = sub["rent_inr"].to_numpy(dtype=float)
        areas = sub["area_sqft"].to_numpy(dtype=float)
        rps = sub["rent_per_sqft"].to_numpy(dtype=float)
        n = len(sub)
        p10, p25, p50, p75, p90 = np.percentile(rents, [10, 25, 50, 75, 90])
        rps_p25, rps_p50, rps_p75 = np.percentile(rps, [25, 50, 75])
        return {
            "dataset_id": dataset_id,
            "locality_id": int(loc_id),
            "bhk": int(bhk),
            "furnishing_filter": furn_filter,
            "listing_count": int(n),
            "median_rent": round(float(p50), 2),
            "p10_rent": round(float(p10), 2),
            "p25_rent": round(float(p25), 2),
            "p75_rent": round(float(p75), 2),
            "p90_rent": round(float(p90), 2),
            "min_rent": round(float(rents.min()), 2),
            "max_rent": round(float(rents.max()), 2),
            "median_area_sqft": round(float(np.median(areas)), 2),
            "median_rent_per_sqft": round(float(rps_p50), 2),
            "p25_rent_per_sqft": round(float(rps_p25), 2),
            "p75_rent_per_sqft": round(float(rps_p75), 2),
            "confidence": classify_confidence(n, cfg),
        }

    # 1. All-furnishing ('any') cohort per (locality_id, bhk)
    for (loc_id, bhk), grp in df.groupby(["locality_id", "bhk"], sort=False):
        rows.append(_agg_slice(grp, int(loc_id), int(bhk), "any"))

    # 2. Specific furnishing slices per (locality_id, bhk, furnishing)
    for (loc_id, bhk, furn), grp in df.groupby(["locality_id", "bhk", "furnishing"], sort=False):
        rows.append(_agg_slice(grp, int(loc_id), int(bhk), str(furn)))

    return pd.DataFrame(rows)


def load_cleaned_dataset(
    spec: DatasetSpec,
    result: CleaningResult,
    engine: Engine | None = None,
    settings: Settings | None = None,
) -> dict[str, object]:
    """
    Idempotently load a cleaned dataset, canonical localities, aliases, listings,
    and locality_rent_stats into PostgreSQL inside an atomic transaction.
    """
    cfg = settings or get_settings()
    target_engine = engine or get_engine()
    apply_schema(target_engine)

    run_id = uuid.uuid4()
    started_at = datetime.now(timezone.utc)
    is_default = spec.slug == cfg.default_dataset_slug

    # Record pipeline run start
    with target_engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO pipeline_runs (id, stage, started_at, status, summary)
                VALUES (:id, :stage, :started_at, 'running', '{}'::jsonb)
                """
            ),
            {"id": run_id, "stage": f"load:{spec.slug}", "started_at": started_at},
        )

    try:
        df = result.cleaned_df
        dropped_payload = dict(result.dropped_breakdown)
        if result.repaired_lakh_prices > 0:
            dropped_payload["_repaired_lakh_prices_kept"] = result.repaired_lakh_prices

        with target_engine.begin() as conn:
            # Ensure default dataset flag stays exclusive when setting is_default=True
            if is_default:
                conn.execute(
                    text("UPDATE datasets SET is_default = FALSE WHERE slug <> :slug"),
                    {"slug": spec.slug},
                )

            # 1. Upsert dataset record
            ds_row = conn.execute(
                text(
                    """
                    INSERT INTO datasets (
                        slug, title, source_url, license, snapshot_date,
                        is_default, raw_row_count, cleaned_row_count, dropped_breakdown, loaded_at
                    )
                    VALUES (
                        :slug, :title, :source_url, :license, :snapshot_date,
                        :is_default, :raw_row_count, :cleaned_row_count, CAST(:dropped_breakdown AS jsonb), NOW()
                    )
                    ON CONFLICT (slug) DO UPDATE SET
                        title = EXCLUDED.title,
                        source_url = EXCLUDED.source_url,
                        license = EXCLUDED.license,
                        snapshot_date = EXCLUDED.snapshot_date,
                        is_default = EXCLUDED.is_default,
                        raw_row_count = EXCLUDED.raw_row_count,
                        cleaned_row_count = EXCLUDED.cleaned_row_count,
                        dropped_breakdown = EXCLUDED.dropped_breakdown,
                        loaded_at = NOW()
                    RETURNING id
                    """
                ),
                {
                    "slug": spec.slug,
                    "title": spec.title,
                    "source_url": spec.source_url,
                    "license": spec.license,
                    "snapshot_date": spec.snapshot_date,
                    "is_default": is_default,
                    "raw_row_count": result.raw_bangalore_rows,
                    "cleaned_row_count": result.cleaned_row_count,
                    "dropped_breakdown": json.dumps(dropped_payload),
                },
            ).one()
            dataset_id = int(ds_row[0])

            # 2. Upsert canonical localities (preserving M3 coordinates/metro fields if already enriched!)
            conn.execute(text("UPDATE localities SET zone = NULL WHERE zone = 'NaN'"))
            unique_locs = (
                [
                    {
                        "locality_slug": str(r["locality_slug"]),
                        "locality_name": str(r["locality_name"]),
                        "locality_zone": (
                            None
                            if pd.isna(r["locality_zone"]) or str(r["locality_zone"]) == "NaN"
                            else str(r["locality_zone"])
                        ),
                    }
                    for r in df[["locality_slug", "locality_name", "locality_zone"]]
                    .drop_duplicates(subset=["locality_slug"])
                    .to_dict(orient="records")
                ]
                if not df.empty
                else []
            )
            if unique_locs:
                conn.execute(
                    text(
                        """
                        INSERT INTO localities (slug, name, zone, updated_at)
                        VALUES (:locality_slug, :locality_name, :locality_zone, NOW())
                        ON CONFLICT (slug) DO UPDATE SET
                            name = EXCLUDED.name,
                            zone = COALESCE(EXCLUDED.zone, localities.zone),
                            updated_at = NOW()
                        """
                    ),
                    unique_locs,
                )

            # Fetch slug -> id map
            loc_rows = conn.execute(text("SELECT slug, id FROM localities")).all()
            slug_to_id = {str(r[0]): int(r[1]) for r in loc_rows}

            # 3. Upsert locality aliases
            if not df.empty:
                alias_records = [
                    {
                        "raw_name_normalized": str(rec["raw_locality_key"])[:200],
                        "locality_id": slug_to_id[str(rec["locality_slug"])],
                    }
                    for rec in df[["raw_locality_key", "locality_slug"]]
                    .drop_duplicates(subset=["raw_locality_key"])
                    .to_dict(orient="records")
                ]
                conn.execute(
                    text(
                        """
                        INSERT INTO locality_aliases (raw_name_normalized, locality_id)
                        VALUES (:raw_name_normalized, :locality_id)
                        ON CONFLICT (raw_name_normalized) DO UPDATE SET
                            locality_id = EXCLUDED.locality_id
                        """
                    ),
                    alias_records,
                )

            # 4. Replace listings for this dataset atomically & idempotently
            conn.execute(
                text("DELETE FROM listings WHERE dataset_id = :dataset_id"),
                {"dataset_id": dataset_id},
            )
            if not df.empty:
                listing_params = [
                    {
                        "dataset_id": dataset_id,
                        "record_hash": str(rec["record_hash"]),
                        "locality_id": slug_to_id[str(rec["locality_slug"])],
                        "raw_locality": str(rec["raw_locality"]),
                        "bhk": int(rec["bhk"]),
                        "rent_inr": float(rec["rent_inr"]),
                        "area_sqft": float(rec["area_sqft"]),
                        "rent_per_sqft": float(rec["rent_per_sqft"]),
                        "furnishing": str(rec["furnishing"]),
                        "property_type": str(rec["property_type"]),
                        "posted_on": rec["posted_on"],
                    }
                    for rec in df.to_dict(orient="records")
                ]
                conn.execute(
                    text(
                        """
                        INSERT INTO listings (
                            dataset_id, record_hash, locality_id, raw_locality,
                            bhk, rent_inr, area_sqft, rent_per_sqft,
                            furnishing, property_type, posted_on
                        )
                        VALUES (
                            :dataset_id, :record_hash, :locality_id, :raw_locality,
                            :bhk, :rent_inr, :area_sqft, :rent_per_sqft,
                            :furnishing, :property_type, :posted_on
                        )
                        """
                    ),
                    listing_params,
                )

            # 5. Rebuild locality_rent_stats for this dataset
            conn.execute(
                text("DELETE FROM locality_rent_stats WHERE dataset_id = :dataset_id"),
                {"dataset_id": dataset_id},
            )
            stats_df = compute_locality_rent_stats_df(df, slug_to_id, dataset_id, cfg)
            if not stats_df.empty:
                conn.execute(
                    text(
                        """
                        INSERT INTO locality_rent_stats (
                            dataset_id, locality_id, bhk, furnishing_filter,
                            listing_count, median_rent, p10_rent, p25_rent, p75_rent, p90_rent,
                            min_rent, max_rent, median_area_sqft,
                            median_rent_per_sqft, p25_rent_per_sqft, p75_rent_per_sqft, confidence
                        )
                        VALUES (
                            :dataset_id, :locality_id, :bhk, :furnishing_filter,
                            :listing_count, :median_rent, :p10_rent, :p25_rent, :p75_rent, :p90_rent,
                            :min_rent, :max_rent, :median_area_sqft,
                            :median_rent_per_sqft, :p25_rent_per_sqft, :p75_rent_per_sqft, :confidence
                        )
                        """
                    ),
                    stats_df.to_dict(orient="records"),
                )

            summary = {
                "dataset_slug": spec.slug,
                "dataset_id": dataset_id,
                "is_default": is_default,
                "total_file_rows": result.total_file_rows,
                "raw_bangalore_rows": result.raw_bangalore_rows,
                "cleaned_rows": result.cleaned_row_count,
                "total_dropped": result.total_dropped,
                "dropped_breakdown": result.dropped_breakdown,
                "repaired_lakh_prices": result.repaired_lakh_prices,
                "distinct_localities_in_dataset": int(df["locality_slug"].nunique()) if not df.empty else 0,
                "stats_rows_generated": int(len(stats_df)),
            }

            conn.execute(
                text(
                    """
                    UPDATE pipeline_runs
                    SET finished_at = NOW(), status = 'succeeded', summary = CAST(:summary AS jsonb)
                    WHERE id = :id
                    """
                ),
                {"id": run_id, "summary": json.dumps(summary)},
            )

        api_response_cache.clear()
        logger.info("Loaded dataset %s into PostgreSQL: %s", spec.slug, summary)
        return summary

    except Exception as exc:
        with target_engine.begin() as conn:
            conn.execute(
                text(
                    """
                    UPDATE pipeline_runs
                    SET finished_at = NOW(), status = 'failed', summary = CAST(:summary AS jsonb)
                    WHERE id = :id
                    """
                ),
                {"id": run_id, "summary": json.dumps({"error": str(exc)})},
            )
        raise
