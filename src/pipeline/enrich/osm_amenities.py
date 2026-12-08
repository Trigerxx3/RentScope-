"""Operational Namma Metro & 1.5 km OpenStreetMap amenity enrichment using GeoPandas."""

import logging
import math
from pathlib import Path
from typing import Any

import geopandas as gpd
import pandas as pd
from shapely.geometry import Point
from sqlalchemy import Engine, text

from src.config import Settings, get_settings
from src.db.session import get_engine
from src.pipeline.enrich.cache import JsonDiskCache
from src.pipeline.enrich.geocoder import fetch_overpass_json, is_within_bengaluru_bbox

logger = logging.getLogger(__name__)

# UTM Zone 43N covers Bengaluru (77.6°E) with metric accuracy
BENGALURU_METRIC_CRS = "EPSG:32643"
AMENITY_RADIUS_METERS = 1500.0


def _infer_metro_line(tags: dict[str, Any]) -> str:
    """Extract readable Namma Metro line label (Purple, Green, Yellow, Pink) from OSM tags."""
    haystack = " ".join(
        str(tags.get(k, ""))
        for k in ("line", "colour", "color", "ref", "route_ref", "description", "name")
    ).lower()
    lines: list[str] = []
    for color in ("purple", "green", "yellow", "pink"):
        if color in haystack:
            lines.append(color.capitalize())
    return " / ".join(lines) if lines else "Namma Metro"


def _is_under_construction(tags: dict[str, Any]) -> bool:
    """Filter out proposed or under-construction metro stations from operational access."""
    if any(k in tags for k in ("construction", "proposed", "disused", "abandoned")):
        return True
    if str(tags.get("railway", "")).lower() in ("construction", "proposed", "disused"):
        return True
    status = str(tags.get("operational_status", "")).lower()
    if status in ("under_construction", "proposed", "closed", "construction"):
        return True
    name_low = str(tags.get("name", "")).lower()
    if "under construction" in name_low or "(u/c)" in name_low or "proposed" in name_low:
        return True
    # Blue Line (ORR-Airport) is under construction
    line_low = str(tags.get("line", "")).lower() + " " + str(tags.get("colour", "")).lower()
    if "blue" in line_low or "orange" in line_low:
        return True
    return False


def fetch_and_parse_metro_stations(
    cache: JsonDiskCache,
    settings: Settings | None = None,
    force_refresh: bool = False,
) -> list[dict[str, object]]:
    """Fetch operational Namma Metro stations in Greater Bengaluru from Overpass."""
    overpass_ql = """
    [out:json][timeout:60];
    (
      node["railway"="station"]["station"="subway"](12.70,77.35,13.25,77.88);
      way["railway"="station"]["station"="subway"](12.70,77.35,13.25,77.88);
      node["railway"="station"]["network"~"Namma Metro|BMRCL",i](12.70,77.35,13.25,77.88);
      way["railway"="station"]["network"~"Namma Metro|BMRCL",i](12.70,77.35,13.25,77.88);
    );
    out center tags;
    """.strip()

    payload = fetch_overpass_json(
        overpass_ql,
        cache=cache,
        cache_name="namma_metro_stations",
        settings=settings,
        force_refresh=force_refresh,
    )

    raw_stations: list[dict[str, object]] = []
    for elem in payload.get("elements", []):
        tags = elem.get("tags") or {}
        if _is_under_construction(tags):
            continue
        name = str(tags.get("name:en") or tags.get("name") or "").strip()
        if not name:
            continue
        lat = elem.get("lat") or (elem.get("center") or {}).get("lat")
        lng = elem.get("lon") or (elem.get("center") or {}).get("lon")
        if lat is None or lng is None:
            continue
        lat_f, lng_f = float(lat), float(lng)
        if not is_within_bengaluru_bbox(lat_f, lng_f):
            continue

        raw_stations.append(
            {
                "osm_id": int(elem["id"]),
                "name": name[:150],
                "line": _infer_metro_line(tags)[:60],
                "lat": round(lat_f, 6),
                "lng": round(lng_f, 6),
            }
        )

    # Deduplicate interchange / dual-platform nodes sharing the same clean station name
    by_name: dict[str, dict[str, object]] = {}
    for st in raw_stations:
        norm_name = str(st["name"]).lower().replace(" metro station", "").strip()
        if norm_name not in by_name:
            by_name[norm_name] = st
        else:
            existing_line = str(by_name[norm_name]["line"])
            new_line = str(st["line"])
            if new_line != "Namma Metro" and new_line not in existing_line:
                merged = (
                    new_line
                    if existing_line == "Namma Metro"
                    else f"{existing_line} / {new_line}"
                )
                by_name[norm_name]["line"] = merged[:60]

    stations = list(by_name.values())
    logger.info("Parsed %d operational Namma Metro stations", len(stations))
    return stations


def _classify_poi(tags: dict[str, Any]) -> tuple[str, str] | None:
    """Classify an OSM element's tags into our Value Score & Explorer amenity categories."""
    shop = str(tags.get("shop", "")).lower()
    amenity = str(tags.get("amenity", "")).lower()
    leisure = str(tags.get("leisure", "")).lower()
    highway = str(tags.get("highway", "")).lower()

    if shop in ("supermarket", "convenience", "greengrocer", "department_store"):
        return ("groceries", shop)
    if amenity in ("hospital", "clinic", "doctors", "pharmacy"):
        return ("healthcare", amenity)
    if amenity in ("restaurant", "cafe", "fast_food"):
        return ("restaurants_cafes", amenity)
    if leisure in ("park", "fitness_centre", "sports_centre", "garden"):
        return ("parks_fitness", leisure)
    if amenity == "school":
        return ("schools", "school")
    if amenity in ("bank", "atm"):
        return ("banks_transit", amenity)
    if highway == "bus_stop":
        return ("banks_transit", "bus_stop")
    return None


def fetch_and_parse_bengaluru_pois(
    cache: JsonDiskCache,
    settings: Settings | None = None,
    force_refresh: bool = False,
) -> list[dict[str, object]]:
    """
    Fetch all target amenity POIs across Greater Bengaluru using exact B-tree-indexed
    Overpass tag filters (much faster & lighter on public Overpass servers than regexes).
    """
    bbox = "(12.70,77.35,13.25,77.88)"
    category_queries = {
        "bengaluru_pois_groceries": f"""
            [out:json][timeout:60];
            (
              nwr["shop"="supermarket"]{bbox};
              nwr["shop"="convenience"]{bbox};
              nwr["shop"="greengrocer"]{bbox};
              nwr["shop"="department_store"]{bbox};
            );
            out center tags;
        """.strip(),
        "bengaluru_pois_healthcare": f"""
            [out:json][timeout:60];
            (
              nwr["amenity"="hospital"]{bbox};
              nwr["amenity"="clinic"]{bbox};
              nwr["amenity"="doctors"]{bbox};
              nwr["amenity"="pharmacy"]{bbox};
            );
            out center tags;
        """.strip(),
        "bengaluru_pois_parks_fitness": f"""
            [out:json][timeout:60];
            (
              nwr["leisure"="park"]{bbox};
              nwr["leisure"="fitness_centre"]{bbox};
              nwr["leisure"="sports_centre"]{bbox};
              nwr["leisure"="garden"]{bbox};
            );
            out center tags;
        """.strip(),
        "bengaluru_pois_restaurants_cafes": f"""
            [out:json][timeout:60];
            (
              nwr["amenity"="restaurant"]{bbox};
              nwr["amenity"="cafe"]{bbox};
              nwr["amenity"="fast_food"]{bbox};
            );
            out center tags;
        """.strip(),
        "bengaluru_pois_banks_transit": f"""
            [out:json][timeout:60];
            (
              nwr["amenity"="bank"]{bbox};
              node["amenity"="atm"]{bbox};
              node["highway"="bus_stop"]{bbox};
            );
            out center tags;
        """.strip(),
        "bengaluru_pois_schools": f"""
            [out:json][timeout:60];
            (
              nwr["amenity"="school"]{bbox};
            );
            out center tags;
        """.strip(),
    }

    all_elements: list[dict[str, Any]] = []
    for cache_name, ql in category_queries.items():
        payload = fetch_overpass_json(
            ql,
            cache=cache,
            cache_name=cache_name,
            settings=settings,
            force_refresh=force_refresh,
        )
        all_elements.extend(payload.get("elements", []))

    dedup: dict[tuple[str, int], dict[str, object]] = {}
    for elem in all_elements:
        tags = elem.get("tags") or {}
        classified = _classify_poi(tags)
        if classified is None:
            continue
        lat = elem.get("lat") or (elem.get("center") or {}).get("lat")
        lng = elem.get("lon") or (elem.get("center") or {}).get("lon")
        if lat is None or lng is None:
            continue
        lat_f, lng_f = float(lat), float(lng)
        if not is_within_bengaluru_bbox(lat_f, lng_f):
            continue

        osm_type = str(elem.get("type", "node"))[:15]
        osm_id = int(elem["id"])
        name_raw = tags.get("name:en") or tags.get("name")
        dedup[(osm_type, osm_id)] = {
            "osm_type": osm_type,
            "osm_id": osm_id,
            "category": classified[0],
            "subcategory": classified[1],
            "name": str(name_raw).strip() if name_raw else None,
            "lat": round(lat_f, 6),
            "lng": round(lng_f, 6),
        }

    pois = list(dedup.values())
    logger.info("Parsed %d unique Greater Bengaluru amenity POIs across 6 categories", len(pois))
    return pois


def compute_raw_amenity_score(
    groceries: int,
    healthcare: int,
    restaurants_cafes: int,
    parks_fitness: int,
    banks_transit: int,
) -> float:
    """
    Category-balanced log-damped amenity index (Section 7.1 of spec.md).

    Log-transform prevents 150 restaurants from drowning out zero hospitals or supermarkets.
    """
    score = (
        0.25 * math.log1p(max(groceries, 0))
        + 0.25 * math.log1p(max(healthcare, 0))
        + 0.20 * math.log1p(max(restaurants_cafes, 0))
        + 0.15 * math.log1p(max(parks_fitness, 0))
        + 0.15 * math.log1p(max(banks_transit, 0))
    )
    return round(score, 4)


def enrich_metro_and_amenities(
    engine: Engine | None = None,
    cache_root: Path | None = None,
    settings: Settings | None = None,
    force_refresh: bool = False,
) -> dict[str, int]:
    """
    Populate `metro_stations`, `osm_pois`, `localities.nearest_metro_*`, and
    `locality_amenities` (1.5 km radius) using GeoPandas in EPSG:32643 (UTM 43N).
    """
    cfg = settings or get_settings()
    target_engine = engine or get_engine()
    osm_cache = JsonDiskCache((cache_root or cfg.cache_dir) / "osm")

    stations = fetch_and_parse_metro_stations(
        cache=osm_cache, settings=cfg, force_refresh=force_refresh
    )
    pois = fetch_and_parse_bengaluru_pois(
        cache=osm_cache, settings=cfg, force_refresh=force_refresh
    )

    with target_engine.begin() as conn:
        # 1. Upsert operational Namma Metro stations
        if stations:
            conn.execute(
                text(
                    """
                    INSERT INTO metro_stations (osm_id, name, line, lat, lng, fetched_at)
                    VALUES (:osm_id, :name, :line, :lat, :lng, NOW())
                    ON CONFLICT (osm_id) DO UPDATE SET
                        name = EXCLUDED.name,
                        line = EXCLUDED.line,
                        lat = EXCLUDED.lat,
                        lng = EXCLUDED.lng,
                        fetched_at = NOW()
                    """
                ),
                stations,
            )

        # 2. Upsert OSM POIs in batches of 5,000 for crisp memory/statement bounds
        batch_size = 5000
        for start in range(0, len(pois), batch_size):
            batch = pois[start : start + batch_size]
            conn.execute(
                text(
                    """
                    INSERT INTO osm_pois (osm_type, osm_id, category, subcategory, name, lat, lng, fetched_at)
                    VALUES (:osm_type, :osm_id, :category, :subcategory, :name, :lat, :lng, NOW())
                    ON CONFLICT (osm_type, osm_id) DO UPDATE SET
                        category = EXCLUDED.category,
                        subcategory = EXCLUDED.subcategory,
                        name = EXCLUDED.name,
                        lat = EXCLUDED.lat,
                        lng = EXCLUDED.lng,
                        fetched_at = NOW()
                    """
                ),
                batch,
            )

    # Load geocoded localities and DB metro stations into GeoDataFrames
    with target_engine.connect() as conn:
        loc_rows = conn.execute(
            text(
                "SELECT id, slug, name, lat, lng FROM localities WHERE lat IS NOT NULL AND lng IS NOT NULL"
            )
        ).mappings().all()
        metro_rows = conn.execute(
            text("SELECT id, osm_id, name, line, lat, lng FROM metro_stations")
        ).mappings().all()

    if not loc_rows:
        return {
            "metro_stations_loaded": len(stations),
            "osm_pois_loaded": len(pois),
            "localities_enriched": 0,
            "cache_hits": osm_cache.cache_hits,
            "cache_misses": osm_cache.cache_misses,
        }

    loc_df = pd.DataFrame(loc_rows)
    loc_gdf = gpd.GeoDataFrame(
        loc_df,
        geometry=[Point(xy) for xy in zip(loc_df["lng"], loc_df["lat"])],
        crs="EPSG:4326",
    ).to_crs(BENGALURU_METRIC_CRS)

    # Nearest operational Namma Metro via GeoPandas metric sjoin_nearest
    metro_updates: list[dict[str, object]] = []
    if metro_rows:
        m_df = pd.DataFrame(metro_rows)
        m_gdf = gpd.GeoDataFrame(
            m_df[["id", "name"]],
            geometry=[Point(xy) for xy in zip(m_df["lng"], m_df["lat"])],
            crs="EPSG:4326",
        ).to_crs(BENGALURU_METRIC_CRS)
        m_gdf = m_gdf.rename(columns={"id": "metro_id", "name": "metro_name"})

        nearest = gpd.sjoin_nearest(
            loc_gdf[["id", "geometry"]],
            m_gdf[["metro_id", "geometry"]],
            how="left",
            distance_col="dist_m",
        )
        # Deduplicate in case two stations are equidistant to the millimeter
        nearest = nearest.drop_duplicates(subset=["id"], keep="first")
        for rec in nearest.to_dict(orient="records"):
            metro_updates.append(
                {
                    "id": int(rec["id"]),
                    "nearest_metro_id": int(rec["metro_id"]),
                    "nearest_metro_km": round(float(rec["dist_m"]) / 1000.0, 2),
                }
            )

    # 1.5 km Amenity counts via GeoPandas 1500m metric buffers
    amenity_records: list[dict[str, object]] = []
    if pois:
        poi_df = pd.DataFrame(pois)
        poi_gdf = gpd.GeoDataFrame(
            poi_df[["category"]],
            geometry=[Point(xy) for xy in zip(poi_df["lng"], poi_df["lat"])],
            crs="EPSG:4326",
        ).to_crs(BENGALURU_METRIC_CRS)

        buffers_gdf = loc_gdf[["id", "geometry"]].copy()
        buffers_gdf["geometry"] = buffers_gdf.geometry.buffer(AMENITY_RADIUS_METERS)

        joined = gpd.sjoin(buffers_gdf, poi_gdf, how="left", predicate="intersects")
        grouped = (
            joined.dropna(subset=["category"])
            .groupby(["id", "category"])
            .size()
            .unstack(fill_value=0)
        )
    else:
        grouped = pd.DataFrame()

    for loc_id in loc_df["id"].tolist():
        lid = int(loc_id)
        if not grouped.empty and lid in grouped.index:
            row_counts = grouped.loc[lid]
            g_cnt = int(row_counts.get("groceries", 0))
            h_cnt = int(row_counts.get("healthcare", 0))
            r_cnt = int(row_counts.get("restaurants_cafes", 0))
            p_cnt = int(row_counts.get("parks_fitness", 0))
            b_cnt = int(row_counts.get("banks_transit", 0))
        else:
            g_cnt = h_cnt = r_cnt = p_cnt = b_cnt = 0

        total_cnt = g_cnt + h_cnt + r_cnt + p_cnt + b_cnt
        amenity_records.append(
            {
                "locality_id": lid,
                "groceries_count": g_cnt,
                "healthcare_count": h_cnt,
                "restaurants_cafes_count": r_cnt,
                "parks_fitness_count": p_cnt,
                "banks_transit_count": b_cnt,
                "total_pois": total_cnt,
                "raw_amenity_score": compute_raw_amenity_score(
                    g_cnt, h_cnt, r_cnt, p_cnt, b_cnt
                ),
            }
        )

    # 1 km, 2 km counts & nearest distance per Explorer layer (EPSG:32643 metric CRS)
    explorer_metrics_records = _compute_explorer_layer_metrics(loc_df=loc_df, loc_gdf=loc_gdf, pois=pois)

    with target_engine.begin() as conn:
        if metro_updates:
            conn.execute(
                text(
                    """
                    UPDATE localities
                    SET nearest_metro_id = :nearest_metro_id,
                        nearest_metro_km = :nearest_metro_km,
                        updated_at = NOW()
                    WHERE id = :id
                    """
                ),
                metro_updates,
            )
        if amenity_records:
            conn.execute(
                text(
                    """
                    INSERT INTO locality_amenities (
                        locality_id, groceries_count, healthcare_count,
                        restaurants_cafes_count, parks_fitness_count,
                        banks_transit_count, total_pois, raw_amenity_score, enriched_at
                    )
                    VALUES (
                        :locality_id, :groceries_count, :healthcare_count,
                        :restaurants_cafes_count, :parks_fitness_count,
                        :banks_transit_count, :total_pois, :raw_amenity_score, NOW()
                    )
                    ON CONFLICT (locality_id) DO UPDATE SET
                        groceries_count = EXCLUDED.groceries_count,
                        healthcare_count = EXCLUDED.healthcare_count,
                        restaurants_cafes_count = EXCLUDED.restaurants_cafes_count,
                        parks_fitness_count = EXCLUDED.parks_fitness_count,
                        banks_transit_count = EXCLUDED.banks_transit_count,
                        total_pois = EXCLUDED.total_pois,
                        raw_amenity_score = EXCLUDED.raw_amenity_score,
                        enriched_at = NOW()
                    """
                ),
                amenity_records,
            )
        if explorer_metrics_records:
            conn.execute(
                text(
                    """
                    INSERT INTO locality_amenity_metrics (
                        locality_id, layer, count_1km, count_2km, nearest_m, nearest_name, enriched_at
                    )
                    VALUES (
                        :locality_id, :layer, :count_1km, :count_2km, :nearest_m, :nearest_name, NOW()
                    )
                    ON CONFLICT (locality_id, layer) DO UPDATE SET
                        count_1km = EXCLUDED.count_1km,
                        count_2km = EXCLUDED.count_2km,
                        nearest_m = EXCLUDED.nearest_m,
                        nearest_name = EXCLUDED.nearest_name,
                        enriched_at = NOW()
                    """
                ),
                explorer_metrics_records,
            )

    summary = {
        "metro_stations_loaded": len(stations),
        "osm_pois_loaded": len(pois),
        "localities_enriched": len(amenity_records),
        "explorer_metric_rows": len(explorer_metrics_records),
        "osm_cache_hits": osm_cache.cache_hits,
        "osm_cache_misses": osm_cache.cache_misses,
    }
    logger.info("Metro & amenity enrichment summary: %s", summary)
    return summary


EXPLORER_LAYERS: dict[str, tuple[str, tuple[str, ...]]] = {
    "hospitals": ("category", ("healthcare",)),
    "supermarkets": ("category", ("groceries",)),
    "restaurants_cafes": ("category", ("restaurants_cafes",)),
    "gyms": ("subcategory", ("fitness_centre", "sports_centre")),
    "parks": ("subcategory", ("park", "garden")),
    "schools": ("category", ("schools",)),
}


def _compute_explorer_layer_metrics(
    loc_df: pd.DataFrame,
    loc_gdf: gpd.GeoDataFrame,
    pois: list[dict[str, object]],
) -> list[dict[str, object]]:
    """Compute count_1km, count_2km, nearest_m, and nearest_name per Explorer layer."""
    loc_ids = [int(x) for x in loc_df["id"].tolist()]
    if not loc_ids:
        return []

    if not pois:
        return [
            {
                "locality_id": lid,
                "layer": layer,
                "count_1km": 0,
                "count_2km": 0,
                "nearest_m": None,
                "nearest_name": None,
            }
            for lid in loc_ids
            for layer in EXPLORER_LAYERS
        ]

    poi_df = pd.DataFrame(pois)
    buf_1km = loc_gdf[["id", "geometry"]].copy()
    buf_1km["geometry"] = buf_1km.geometry.buffer(1000.0)
    buf_2km = loc_gdf[["id", "geometry"]].copy()
    buf_2km["geometry"] = buf_2km.geometry.buffer(2000.0)

    records: list[dict[str, object]] = []
    for layer, (col, values) in EXPLORER_LAYERS.items():
        subset = poi_df[poi_df[col].isin(values)].copy()
        if subset.empty:
            for lid in loc_ids:
                records.append(
                    {
                        "locality_id": lid,
                        "layer": layer,
                        "count_1km": 0,
                        "count_2km": 0,
                        "nearest_m": None,
                        "nearest_name": None,
                    }
                )
            continue

        layer_gdf = gpd.GeoDataFrame(
            subset[["name"]],
            geometry=[Point(xy) for xy in zip(subset["lng"], subset["lat"])],
            crs="EPSG:4326",
        ).to_crs(BENGALURU_METRIC_CRS)

        j1 = gpd.sjoin(buf_1km, layer_gdf[["geometry"]], how="left", predicate="intersects")
        c1_map = j1.dropna(subset=["index_right"]).groupby("id").size().to_dict()

        j2 = gpd.sjoin(buf_2km, layer_gdf[["geometry"]], how="left", predicate="intersects")
        c2_map = j2.dropna(subset=["index_right"]).groupby("id").size().to_dict()

        # Prefer named POIs first if equidistant; compute true nearest distance across all layer POIs
        nearest = gpd.sjoin_nearest(
            loc_gdf[["id", "geometry"]],
            layer_gdf[["name", "geometry"]],
            how="left",
            distance_col="dist_m",
        )
        nearest["has_name"] = nearest["name"].notna().astype(int)
        nearest = nearest.sort_values(
            by=["id", "dist_m", "has_name"], ascending=[True, True, False]
        ).drop_duplicates(subset=["id"], keep="first")

        nearest_map: dict[int, tuple[int | None, str | None]] = {}
        for rec in nearest.to_dict(orient="records"):
            lid = int(rec["id"])
            dist_val = rec.get("dist_m")
            name_val = rec.get("name")
            nearest_map[lid] = (
                int(round(float(dist_val))) if pd.notna(dist_val) else None,
                str(name_val).strip() if isinstance(name_val, str) and name_val.strip() else None,
            )

        for lid in loc_ids:
            n_dist, n_name = nearest_map.get(lid, (None, None))
            records.append(
                {
                    "locality_id": lid,
                    "layer": layer,
                    "count_1km": int(c1_map.get(lid, 0)),
                    "count_2km": int(c2_map.get(lid, 0)),
                    "nearest_m": n_dist,
                    "nearest_name": n_name,
                }
            )

    return records
