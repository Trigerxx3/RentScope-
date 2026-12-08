"""Workplace seeding and cached OpenRouteService / OSRM commute matrix builder."""

import json
import logging
import math
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
from sqlalchemy import Engine, text

from src.config import Settings, get_settings
from src.db.session import get_engine
from src.pipeline.enrich.cache import JsonDiskCache, stable_hash_key

logger = logging.getLogger(__name__)

ORS_MATRIX_URL = "https://api.openrouteservice.org/v2/matrix/driving-car"
OSRM_CHUNK_SIZE = 55


@dataclass(frozen=True)
class RouteEstimate:
    distance_km: float
    duration_min: float
    routing_source: str


def haversine_km(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Compute spherical great-circle distance in kilometers."""
    r = 6371.0088
    phi1, phi2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlambda / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))


def fallback_road_estimate(lat1: float, lng1: float, lat2: float, lng2: float) -> RouteEstimate:
    """
    Bengaluru urban road-circuity fallback (1.35x Haversine at 22 km/h) used ONLY when
    external routing APIs fail or return null for an isolated road segment, explicitly tagged.
    """
    direct_km = haversine_km(lat1, lng1, lat2, lng2)
    road_km = round(max(direct_km * 1.35, 0.2), 2)
    dur_min = round(max((road_km / 22.0) * 60.0, 1.0), 1)
    return RouteEstimate(
        distance_km=road_km,
        duration_min=dur_min,
        routing_source="estimated_fallback",
    )


def seed_workplaces(
    engine: Engine | None = None,
    reference_path: Path | None = None,
    settings: Settings | None = None,
) -> list[dict[str, object]]:
    """Idempotently load the 5 canonical Bengaluru workplace hubs into `workplaces`."""
    cfg = settings or get_settings()
    target_engine = engine or get_engine()
    path = reference_path or (cfg.reference_dir / "workplaces.json")
    workplaces = json.loads(path.read_text(encoding="utf-8"))

    with target_engine.begin() as conn:
        conn.execute(
            text(
                """
                INSERT INTO workplaces (slug, name, short_name, corridor_description, lat, lng)
                VALUES (:slug, :name, :short_name, :corridor_description, :lat, :lng)
                ON CONFLICT (slug) DO UPDATE SET
                    name = EXCLUDED.name,
                    short_name = EXCLUDED.short_name,
                    corridor_description = EXCLUDED.corridor_description,
                    lat = EXCLUDED.lat,
                    lng = EXCLUDED.lng
                """
            ),
            workplaces,
        )
        rows = conn.execute(
            text("SELECT id, slug, name, short_name, lat, lng FROM workplaces ORDER BY id")
        ).mappings().all()

    return [dict(r) for r in rows]


def fetch_matrix_chunk(
    origins: list[tuple[int, float, float]],
    destinations: list[tuple[int, float, float]],
    cache: JsonDiskCache,
    settings: Settings | None = None,
    force_refresh: bool = False,
) -> dict[tuple[int, int], RouteEstimate]:
    """
    Compute driving distance & duration for a batch of (id, lat, lng) origins -> destinations.

    Uses OpenRouteService Matrix API when `ORS_API_KEY` is configured; otherwise uses
    OSRM Table API. Results are cached permanently to `data/cache/routing/` by rounded
    4-decimal coordinate pairs (~11m precision) so reruns make 0 HTTP calls.
    """
    cfg = settings or get_settings()
    provider = "openrouteservice" if cfg.ors_api_key.strip() else "osrm"

    fingerprint_payload = {
        "provider": provider,
        "origins": [[round(lat, 4), round(lng, 4)] for _, lat, lng in origins],
        "destinations": [[round(lat, 4), round(lng, 4)] for _, lat, lng in destinations],
    }
    cache_key = f"matrix_{provider}_{stable_hash_key('routing', fingerprint_payload)[:16]}"

    raw_matrix = None if force_refresh else cache.get(cache_key)

    if raw_matrix is None:
        if provider == "openrouteservice":
            locations = [[lng, lat] for _, lat, lng in origins] + [
                [lng, lat] for _, lat, lng in destinations
            ]
            src_idx = list(range(len(origins)))
            dst_idx = list(range(len(origins), len(origins) + len(destinations)))
            with httpx.Client(
                timeout=45.0,
                headers={
                    "Authorization": cfg.ors_api_key.strip(),
                    "User-Agent": cfg.osm_user_agent,
                    "Content-Type": "application/json",
                },
            ) as client:
                resp = client.post(
                    ORS_MATRIX_URL,
                    json={
                        "locations": locations,
                        "sources": src_idx,
                        "destinations": dst_idx,
                        "metrics": ["distance", "duration"],
                    },
                )
                resp.raise_for_status()
                body = resp.json()
            raw_matrix = {
                "distances": body["distances"],
                "durations": body["durations"],
                "source": "openrouteservice",
            }
            cache.set(cache_key, raw_matrix)
        else:
            # Polite delay before hitting public OSRM Table API
            time.sleep(1.0)
            all_pts = [(lng, lat) for _, lat, lng in origins] + [
                (lng, lat) for _, lat, lng in destinations
            ]
            coord_str = ";".join(f"{lng:.6f},{lat:.6f}" for lng, lat in all_pts)
            src_str = ";".join(str(i) for i in range(len(origins)))
            dst_str = ";".join(
                str(i) for i in range(len(origins), len(origins) + len(destinations))
            )
            url = f"{cfg.osrm_base_url.rstrip('/')}/table/v1/driving/{coord_str}"
            with httpx.Client(
                timeout=45.0,
                headers={"User-Agent": cfg.osm_user_agent},
                follow_redirects=True,
            ) as client:
                resp = client.get(
                    url,
                    params={
                        "sources": src_str,
                        "destinations": dst_str,
                        "annotations": "distance,duration",
                    },
                )
                resp.raise_for_status()
                body = resp.json()
            if body.get("code") != "Ok":
                raise RuntimeError(f"OSRM Table error: {body}")
            raw_matrix = {
                "distances": body["distances"],
                "durations": body["durations"],
                "source": "osrm",
            }
            cache.set(cache_key, raw_matrix)

    results: dict[tuple[int, int], RouteEstimate] = {}
    distances = raw_matrix["distances"]
    durations = raw_matrix["durations"]
    src_label = str(raw_matrix["source"])

    for i, (orig_id, o_lat, o_lng) in enumerate(origins):
        for j, (dest_id, d_lat, d_lng) in enumerate(destinations):
            dist_m = distances[i][j]
            dur_s = durations[i][j]
            if dist_m is None or dur_s is None:
                results[(orig_id, dest_id)] = fallback_road_estimate(
                    o_lat, o_lng, d_lat, d_lng
                )
            else:
                results[(orig_id, dest_id)] = RouteEstimate(
                    distance_km=round(max(float(dist_m) / 1000.0, 0.0), 2),
                    duration_min=round(max(float(dur_s) / 60.0, 1.0), 1),
                    routing_source=src_label,
                )
    return results


def compute_commutes_to_custom_point(
    localities: list[tuple[int, float, float]],
    custom_lat: float,
    custom_lng: float,
    cache_root: Path | None = None,
    settings: Settings | None = None,
) -> dict[int, RouteEstimate]:
    """
    Compute road commute from candidate localities to a user-chosen custom workplace pin.

    Rounds custom pin to 3 decimal places (~110m grid) so nearby map clicks hit the disk cache.
    Gracefully falls back to `estimated_fallback` if external routing is unreachable at runtime.
    """
    cfg = settings or get_settings()
    routing_cache = JsonDiskCache((cache_root or cfg.cache_dir) / "routing")
    grid_lat = round(custom_lat, 3)
    grid_lng = round(custom_lng, 3)
    dest = [(0, grid_lat, grid_lng)]

    out: dict[int, RouteEstimate] = {}
    chunk_sz = 450 if cfg.ors_api_key.strip() else OSRM_CHUNK_SIZE
    for start in range(0, len(localities), chunk_sz):
        chunk = localities[start : start + chunk_sz]
        try:
            res = fetch_matrix_chunk(chunk, dest, cache=routing_cache, settings=cfg)
            for orig_id, _, _ in chunk:
                out[orig_id] = res[(orig_id, 0)]
        except Exception as exc:
            logger.warning("Custom workplace routing fallback triggered: %s", exc)
            for orig_id, o_lat, o_lng in chunk:
                out[orig_id] = fallback_road_estimate(o_lat, o_lng, custom_lat, custom_lng)
    return out


def enrich_workplace_commutes(
    engine: Engine | None = None,
    cache_root: Path | None = None,
    settings: Settings | None = None,
    force_refresh: bool = False,
) -> dict[str, int | str]:
    """Seed workplaces and populate `commute_matrix` for all geocoded localities."""
    cfg = settings or get_settings()
    target_engine = engine or get_engine()
    routing_cache = JsonDiskCache((cache_root or cfg.cache_dir) / "routing")

    workplaces = seed_workplaces(engine=target_engine, settings=cfg)
    dest_tuples = [(int(w["id"]), float(w["lat"]), float(w["lng"])) for w in workplaces]

    with target_engine.connect() as conn:
        loc_rows = conn.execute(
            text(
                "SELECT id, lat, lng FROM localities WHERE lat IS NOT NULL AND lng IS NOT NULL ORDER BY id"
            )
        ).mappings().all()

    origins = [(int(r["id"]), float(r["lat"]), float(r["lng"])) for r in loc_rows]
    chunk_sz = 450 if cfg.ors_api_key.strip() else OSRM_CHUNK_SIZE

    matrix_records: list[dict[str, object]] = []
    for start in range(0, len(origins), chunk_sz):
        chunk = origins[start : start + chunk_sz]
        chunk_map = fetch_matrix_chunk(
            chunk,
            dest_tuples,
            cache=routing_cache,
            settings=cfg,
            force_refresh=force_refresh,
        )
        for (loc_id, wp_id), est in chunk_map.items():
            matrix_records.append(
                {
                    "locality_id": loc_id,
                    "workplace_id": wp_id,
                    "distance_km": est.distance_km,
                    "duration_min": est.duration_min,
                    "routing_source": est.routing_source,
                }
            )

    if matrix_records:
        with target_engine.begin() as conn:
            conn.execute(
                text(
                    """
                    INSERT INTO commute_matrix (
                        locality_id, workplace_id, distance_km, duration_min, routing_source, fetched_at
                    )
                    VALUES (
                        :locality_id, :workplace_id, :distance_km, :duration_min, :routing_source, NOW()
                    )
                    ON CONFLICT (locality_id, workplace_id) DO UPDATE SET
                        distance_km = EXCLUDED.distance_km,
                        duration_min = EXCLUDED.duration_min,
                        routing_source = EXCLUDED.routing_source,
                        fetched_at = NOW()
                    """
                ),
                matrix_records,
            )

    provider = "openrouteservice" if cfg.ors_api_key.strip() else "osrm"
    summary: dict[str, int | str] = {
        "routing_provider": provider,
        "workplaces_seeded": len(workplaces),
        "geocoded_localities_routed": len(origins),
        "commute_pairs_upserted": len(matrix_records),
        "routing_cache_hits": routing_cache.cache_hits,
        "routing_cache_misses": routing_cache.cache_misses,
    }
    logger.info("Workplace commute enrichment summary: %s", summary)
    return summary
