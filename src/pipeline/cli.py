"""Command-line entrypoint for the idempotent BLR Rent Finder data pipeline (M2 + M3)."""

import argparse
import json
import logging
import sys
import uuid
from datetime import datetime, timezone

from sqlalchemy import text

from src.db.session import apply_schema, get_engine
from src.pipeline.clean import clean_dataset_csv
from src.pipeline.enrich.geocoder import enrich_locality_coordinates
from src.pipeline.enrich.osm_amenities import enrich_metro_and_amenities
from src.pipeline.enrich.routing import enrich_workplace_commutes
from src.pipeline.ingest import DATASET_SPECS, ensure_raw_dataset
from src.pipeline.load import load_cleaned_dataset


def configure_logging() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)-7s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )


def run_m2_pipeline(
    dataset_slugs: list[str] | None = None,
    force_download: bool = False,
) -> list[dict[str, object]]:
    """Execute M2: download -> clean -> load for the requested datasets."""
    targets = dataset_slugs or list(DATASET_SPECS.keys())
    summaries: list[dict[str, object]] = []

    for slug in targets:
        if slug not in DATASET_SPECS:
            raise ValueError(
                f"Unknown dataset '{slug}'. Valid options: {list(DATASET_SPECS.keys())}"
            )
        spec = DATASET_SPECS[slug]
        csv_path = ensure_raw_dataset(spec, force_download=force_download)
        cleaned = clean_dataset_csv(spec.slug, csv_path)
        summary = load_cleaned_dataset(spec, cleaned)
        summaries.append(summary)

    return summaries


def run_m3_enrichment(force_refresh: bool = False) -> dict[str, object]:
    """Execute M3: geocode localities -> OSM metro & 1.5km amenities -> workplace commute matrix."""
    engine = get_engine()
    apply_schema(engine)
    run_id = uuid.uuid4()
    started_at = datetime.now(timezone.utc)

    with engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO pipeline_runs (id, stage, started_at, status, summary)
                VALUES (:id, 'enrich:m3', :started_at, 'running', '{}'::jsonb)
                """
            ),
            {"id": run_id, "started_at": started_at},
        )

    try:
        geo_summary = enrich_locality_coordinates(
            engine=engine, force_refresh=force_refresh
        )
        osm_summary = enrich_metro_and_amenities(
            engine=engine, force_refresh=force_refresh
        )
        commute_summary = enrich_workplace_commutes(
            engine=engine, force_refresh=force_refresh
        )
        combined: dict[str, object] = {
            "geocoding": geo_summary,
            "osm_metro_and_amenities": osm_summary,
            "commute_matrix": commute_summary,
        }
        with engine.begin() as conn:
            conn.execute(
                text(
                    """
                    UPDATE pipeline_runs
                    SET finished_at = NOW(), status = 'succeeded', summary = CAST(:summary AS jsonb)
                    WHERE id = :id
                    """
                ),
                {"id": run_id, "summary": json.dumps(combined)},
            )
        return combined
    except Exception as exc:
        with engine.begin() as conn:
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


def print_db_inspection(
    bhk: int = 2, workplace_slug: str = "orr-bellandur", limit: int = 12
) -> None:
    """Print a human-readable summary of loaded datasets, spatial enrichment, and top localities."""
    engine = get_engine()
    with engine.connect() as conn:
        datasets = conn.execute(
            text(
                """
                SELECT id, slug, snapshot_date, license, is_default,
                       raw_row_count, cleaned_row_count, dropped_breakdown
                FROM datasets
                ORDER BY is_default DESC, slug
                """
            )
        ).mappings().all()

        if not datasets:
            print("No datasets loaded yet. Run `python -m src.pipeline.cli` first.")
            return

        enrichment_counts = conn.execute(
            text(
                """
                SELECT
                  (SELECT COUNT(*) FROM localities WHERE lat IS NOT NULL) AS geocoded_locs,
                  (SELECT COUNT(*) FROM metro_stations) AS metro_cnt,
                  (SELECT COUNT(*) FROM osm_pois) AS poi_cnt,
                  (SELECT COUNT(*) FROM locality_amenities) AS amenity_locs,
                  (SELECT COUNT(*) FROM commute_matrix) AS commute_pairs
                """
            )
        ).mappings().one()

        print("\n=== SPATIAL ENRICHMENT STATUS (M3) ===")
        print(
            f"Geocoded Localities: {enrichment_counts['geocoded_locs']} | "
            f"Operational Metro Stations: {enrichment_counts['metro_cnt']} | "
            f"Cached OSM POIs: {enrichment_counts['poi_cnt']:,} | "
            f"Commute Pairs: {enrichment_counts['commute_pairs']:,}"
        )

        print("\n=== LOADED DATASETS IN POSTGRESQL ===")
        for ds in datasets:
            default_tag = " [DEFAULT]" if ds["is_default"] else ""
            print(
                f"- {ds['slug']}{default_tag} | vintage={ds['snapshot_date']} | "
                f"license={ds['license']} | raw_blr={ds['raw_row_count']:,} -> "
                f"cleaned={ds['cleaned_row_count']:,}"
            )

            top_rows = conn.execute(
                text(
                    """
                    SELECT l.name,
                           COALESCE(l.zone, '-') AS zone,
                           s.listing_count,
                           s.median_rent,
                           s.median_rent_per_sqft,
                           s.confidence,
                           COALESCE(a.total_pois, 0) AS pois_1_5km,
                           COALESCE(m.name, '-') AS nearest_metro,
                           l.nearest_metro_km,
                           cm.duration_min AS commute_min,
                           cm.distance_km AS commute_km
                    FROM locality_rent_stats s
                    JOIN localities l ON l.id = s.locality_id
                    LEFT JOIN locality_amenities a ON a.locality_id = l.id
                    LEFT JOIN metro_stations m ON m.id = l.nearest_metro_id
                    LEFT JOIN workplaces w ON w.slug = :wp_slug
                    LEFT JOIN commute_matrix cm ON cm.locality_id = l.id AND cm.workplace_id = w.id
                    WHERE s.dataset_id = :ds_id
                      AND s.bhk = :bhk
                      AND s.furnishing_filter = 'any'
                      AND s.confidence <> 'insufficient'
                    ORDER BY
                      CASE WHEN s.listing_count >= 15 THEN 1 ELSE 0 END DESC,
                      s.median_rent_per_sqft ASC,
                      s.listing_count DESC
                    LIMIT :lim
                    """
                ),
                {
                    "ds_id": ds["id"],
                    "bhk": bhk,
                    "wp_slug": workplace_slug,
                    "lim": limit,
                },
            ).mappings().all()

            print(
                f"\n  Top {len(top_rows)} Localities ({bhk} BHK, commute to '{workplace_slug}'):"
            )
            print(
                f"  {'Locality':<20} {'Rent':>9} {'₹/SqFt':>7} {'N':>4} {'Conf':<6} "
                f"{'Commute':>14} {'POIs(1.5k)':>10} {'Nearest Metro':<26}"
            )
            print("  " + "-" * 105)
            for r in top_rows:
                comm_str = (
                    f"{float(r['commute_min']):.0f}m ({float(r['commute_km']):.1f}km)"
                    if r["commute_min"] is not None
                    else "-"
                )
                metro_str = (
                    f"{str(r['nearest_metro'])[:17]} ({float(r['nearest_metro_km']):.1f}km)"
                    if r["nearest_metro_km"] is not None
                    else "-"
                )
                print(
                    f"  {str(r['name'])[:20]:<20} "
                    f"₹{float(r['median_rent']):>8,.0f} "
                    f"₹{float(r['median_rent_per_sqft']):>6.2f} "
                    f"{int(r['listing_count']):>4} "
                    f"{str(r['confidence']):<6} "
                    f"{comm_str:>14} "
                    f"{int(r['pois_1_5km']):>10} "
                    f"{metro_str:<26}"
                )
            print()


def main(argv: list[str] | None = None) -> int:
    configure_logging()
    parser = argparse.ArgumentParser(
        description="BLR Rent Finder — Idempotent Data & Spatial Enrichment Pipeline CLI"
    )
    parser.add_argument(
        "--datasets",
        nargs="+",
        choices=list(DATASET_SPECS.keys()),
        default=list(DATASET_SPECS.keys()),
        help="Dataset cohorts to ingest, clean, and load (default: all verified datasets).",
    )
    parser.add_argument(
        "--force-download",
        action="store_true",
        help="Re-download raw CSVs / API caches even if cached on disk.",
    )
    parser.add_argument(
        "--skip-enrich",
        action="store_true",
        help="Run only M2 ingestion/cleaning/load and skip M3 spatial enrichment.",
    )
    parser.add_argument(
        "--enrich-only",
        action="store_true",
        help="Run only M3 spatial enrichment against already-loaded localities.",
    )
    parser.add_argument(
        "--inspect",
        action="store_true",
        help="Inspect loaded PostgreSQL datasets and spatial enrichment without running ingestion.",
    )
    parser.add_argument(
        "--bhk",
        type=int,
        default=2,
        choices=[1, 2, 3],
        help="BHK filter when using --inspect (default: 2).",
    )
    parser.add_argument(
        "--workplace",
        type=str,
        default="orr-bellandur",
        help="Workplace slug when using --inspect (default: orr-bellandur).",
    )
    args = parser.parse_args(argv)

    if args.inspect:
        print_db_inspection(bhk=args.bhk, workplace_slug=args.workplace)
        return 0

    output: dict[str, object] = {}
    if not args.enrich_only:
        output["m2_datasets"] = run_m2_pipeline(
            dataset_slugs=args.datasets,
            force_download=args.force_download,
        )
    if not args.skip_enrich:
        output["m3_enrichment"] = run_m3_enrichment(
            force_refresh=args.force_download
        )

    print("\n=== PIPELINE EXECUTION SUMMARY ===")
    print(json.dumps(output, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
