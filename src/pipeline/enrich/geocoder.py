"""OpenStreetMap locality geocoder (regional Overpass place dump + rate-limited Nominatim fallback)."""

import logging
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import httpx
from sqlalchemy import Engine, text

from src.config import Settings, get_settings
from src.db.session import get_engine
from src.pipeline.enrich.cache import JsonDiskCache, stable_hash_key

logger = logging.getLogger(__name__)

# Fallback resilience mirrors for Overpass API in case primary instance is busy
OVERPASS_MIRRORS = [
    "https://lz4.overpass-api.de/api/interpreter",
    "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
    "https://overpass-api.de/api/interpreter",
    "https://overpass.kumi.systems/api/interpreter",
]

NOMINATIM_SEARCH_URL = "https://nominatim.openstreetmap.org/search"

# Bengaluru civic center (Majestic / MG Road area) used to disambiguate duplicate village names
BLR_CENTER_LAT = 12.9716
BLR_CENTER_LNG = 77.5946


@dataclass(frozen=True)
class GeocodedPoint:
    lat: float
    lng: float
    source: str


def is_within_bengaluru_bbox(lat: float, lng: float) -> bool:
    """Validate coordinate lies strictly inside Greater Bengaluru schema bounds."""
    return 12.70 <= lat <= 13.25 and 77.35 <= lng <= 77.88


def _clean_match_key(name: str) -> str:
    cleaned = name.lower().strip()
    cleaned = re.sub(r"\b(?:bengaluru|bangalore|layout|nagar|nagagara)\b", lambda m: m.group(0), cleaned)
    cleaned = re.sub(r"[^a-z0-9]+", " ", cleaned)
    return re.sub(r"\s+", " ", cleaned).strip()


def _compact_key(name: str) -> str:
    """Space-insensitive alphanumeric key (matches 'Indira Nagar' == 'Indiranagar')."""
    return re.sub(r"[^a-z0-9]+", "", name.lower())


def fetch_overpass_json(
    query: str,
    cache: JsonDiskCache,
    cache_name: str,
    settings: Settings | None = None,
    force_refresh: bool = False,
) -> dict[str, Any]:
    """Execute an Overpass QL query with disk caching and polite mirror failover."""
    cfg = settings or get_settings()
    key = f"{cache_name}_{stable_hash_key('overpass', query)[:12]}"
    if not force_refresh:
        cached = cache.get(key)
        if cached is not None:
            logger.info("Overpass cache HIT for %s", cache_name)
            return dict(cached)

    urls = [u for u in OVERPASS_MIRRORS]
    if cfg.overpass_url not in urls:
        urls.insert(0, cfg.overpass_url)
    last_exc: Exception | None = None

    # Polite pause before uncached Overpass request to respect public slot limits
    time.sleep(2.0)

    for idx, url in enumerate(urls):
        try:
            logger.info("Querying Overpass (%s) via %s ...", cache_name, url)
            with httpx.Client(
                timeout=90.0,
                headers={"User-Agent": cfg.osm_user_agent},
                follow_redirects=True,
            ) as client:
                resp = client.post(url, data={"data": query})
                resp.raise_for_status()
                payload = resp.json()
            cache.set(key, payload, metadata={"source_url": url, "cache_name": cache_name})
            return dict(payload)
        except Exception as exc:
            last_exc = exc
            logger.warning("Overpass attempt %d (%s) failed: %s", idx + 1, url, exc)
            time.sleep(3.0 * (idx + 1))

    raise RuntimeError(f"All Overpass endpoints failed for {cache_name}: {last_exc}")


def build_overpass_place_lookup(
    cache: JsonDiskCache,
    settings: Settings | None = None,
    force_refresh: bool = False,
) -> dict[str, tuple[float, float]]:
    """
    Fetch all named OSM places/suburbs/neighbourhoods in Greater Bengaluru in a single query.

    Returns a lookup keyed by compact lowercase name -> (lat, lng).
    """
    overpass_ql = """
    [out:json][timeout:60];
    (
      node["place"~"^(suburb|neighbourhood|quarter|town|village|locality)$"](12.70,77.35,13.25,77.88);
      way["place"~"^(suburb|neighbourhood|quarter|town|village|locality)$"](12.70,77.35,13.25,77.88);
      relation["place"~"^(suburb|neighbourhood|quarter|town|village|locality)$"](12.70,77.35,13.25,77.88);
    );
    out center tags;
    """.strip()

    data = fetch_overpass_json(
        overpass_ql, cache=cache, cache_name="bengaluru_places", settings=settings, force_refresh=force_refresh
    )

    place_rank = {
        "suburb": 1,
        "quarter": 2,
        "neighbourhood": 3,
        "town": 4,
        "village": 5,
        "locality": 6,
    }
    candidates: dict[str, list[tuple[int, float, float, float]]] = {}

    for elem in data.get("elements", []):
        tags = elem.get("tags") or {}
        lat = elem.get("lat") or (elem.get("center") or {}).get("lat")
        lng = elem.get("lon") or (elem.get("center") or {}).get("lon")
        if lat is None or lng is None:
            continue
        lat_f, lng_f = float(lat), float(lng)
        if not is_within_bengaluru_bbox(lat_f, lng_f):
            continue

        rank = place_rank.get(str(tags.get("place", "")), 9)
        dist_sq = (lat_f - BLR_CENTER_LAT) ** 2 + (lng_f - BLR_CENTER_LNG) ** 2

        for tag_field in ("name", "name:en", "alt_name", "old_name"):
            raw_val = tags.get(tag_field)
            if not raw_val:
                continue
            for part in str(raw_val).split(";"):
                ckey = _compact_key(part)
                if len(ckey) >= 3:
                    candidates.setdefault(ckey, []).append((rank, dist_sq, lat_f, lng_f))

    # Pick highest-priority place type (suburb > neighbourhood > village), tie-breaking closer to BLR center
    lookup: dict[str, tuple[float, float]] = {}
    for ckey, items in candidates.items():
        items.sort(key=lambda t: (t[0], t[1]))
        lookup[ckey] = (round(items[0][2], 6), round(items[0][3], 6))

    logger.info("Indexed %d unique OSM place names in Greater Bengaluru", len(lookup))
    return lookup


def query_nominatim_locality(
    locality_name: str,
    cache: JsonDiskCache,
    settings: Settings | None = None,
    min_delay_sec: float = 1.1,
) -> GeocodedPoint | None:
    """
    Geocode a single Bengaluru locality via OSM Nominatim with persistent caching
    and >= 1.1s rate-limit compliance per Nominatim Usage Policy.
    """
    cfg = settings or get_settings()
    norm_key = _compact_key(locality_name)
    cache_key = f"nominatim_{norm_key}_{stable_hash_key('nominatim', locality_name)[:10]}"

    cached = cache.get(cache_key)
    if cached is not None:
        if cached.get("found"):
            return GeocodedPoint(
                lat=float(cached["lat"]),
                lng=float(cached["lng"]),
                source="osm_nominatim",
            )
        return None

    # Polite rate-limiting before hitting public Nominatim
    time.sleep(min_delay_sec)

    queries = [
        f"{locality_name}, Bengaluru, Karnataka, India",
        f"{locality_name}, Bangalore, Karnataka, India",
    ]

    with httpx.Client(
        timeout=20.0,
        headers={"User-Agent": cfg.osm_user_agent},
        follow_redirects=True,
    ) as client:
        for idx, q in enumerate(queries):
            if idx > 0:
                time.sleep(min_delay_sec)
            resp = client.get(
                NOMINATIM_SEARCH_URL,
                params={
                    "q": q,
                    "format": "jsonv2",
                    "limit": 5,
                    "viewbox": "77.35,13.25,77.88,12.70",
                    "bounded": 1,
                },
            )
            resp.raise_for_status()
            results = resp.json()
            for hit in results:
                lat_f = float(hit["lat"])
                lng_f = float(hit["lon"])
                if is_within_bengaluru_bbox(lat_f, lng_f):
                    cache.set(
                        cache_key,
                        {"found": True, "lat": round(lat_f, 6), "lng": round(lng_f, 6), "query": q},
                    )
                    return GeocodedPoint(
                        lat=round(lat_f, 6),
                        lng=round(lng_f, 6),
                        source="osm_nominatim",
                    )

    cache.set(cache_key, {"found": False, "locality_name": locality_name})
    return None


def enrich_locality_coordinates(
    engine: Engine | None = None,
    cache_root: Path | None = None,
    settings: Settings | None = None,
    force_refresh: bool = False,
) -> dict[str, int]:
    """
    Populate `localities.lat`, `localities.lng`, and `localities.geocode_source`.

    1. Matches ALL localities against the cached Overpass Greater Bengaluru place index.
    2. Runs Nominatim fallback (cached, 1.1s rate-limited) for any remaining locality
       that has >= 3 listings in any cohort (i.e. all searchable localities).
    """
    cfg = settings or get_settings()
    target_engine = engine or get_engine()
    osm_cache_dir = (cache_root or cfg.cache_dir) / "osm"
    overpass_cache = JsonDiskCache(osm_cache_dir)
    nominatim_cache = JsonDiskCache(osm_cache_dir / "nominatim")

    place_lookup = build_overpass_place_lookup(
        cache=overpass_cache, settings=cfg, force_refresh=force_refresh
    )

    with target_engine.connect() as conn:
        all_locs = conn.execute(
            text(
                """
                SELECT l.id, l.slug, l.name, l.lat, l.lng,
                       EXISTS (
                           SELECT 1 FROM locality_rent_stats s
                           WHERE s.locality_id = l.id
                             AND s.furnishing_filter = 'any'
                             AND s.listing_count >= 3
                       ) AS is_searchable
                FROM localities l
                ORDER BY l.id
                """
            )
        ).mappings().all()

    updates: list[dict[str, object]] = []
    matched_overpass = 0
    matched_nominatim = 0
    already_geocoded = 0
    unresolved_searchable = 0

    for loc in all_locs:
        if loc["lat"] is not None and loc["lng"] is not None and not force_refresh:
            already_geocoded += 1
            continue

        name = str(loc["name"])
        ckey = _compact_key(name)
        # Strip trailing road/village/directional broker suffixes + common Kannada/English transliteration variants
        stripped_phrase = re.sub(
            r"\s+(?:on|near|off|till|post|beyond|at)\s+.*$", "", name, flags=re.IGNORECASE
        )
        alt_key = _compact_key(
            re.sub(
                r"\b(?:main\s+road|main\s+rd|road|rd|layout|colony|village|extension|satellite\s+town)\b",
                "",
                stripped_phrase,
                flags=re.IGNORECASE,
            )
        )
        parent_road_match = re.search(
            r"\b(?:on|near|off)\s+([a-zA-Z ]+?)(?:\s+main\s+road|\s+road)?$",
            name,
            flags=re.IGNORECASE,
        )
        parent_key = _compact_key(parent_road_match.group(1)) if parent_road_match else ""

        translit_variants = [
            ckey,
            f"{ckey}a",  # e.g. munnekollal -> munnekollala
            ckey.replace("talaghatta", "thalaghatta"),
            ckey.replace("chik", "chikka"),
            ckey.replace("kammman", "kamman"),
            ckey.replace("nager", "nagar"),
            ckey.replace("sampangiram", "sampangirama"),
        ]
        if len(alt_key) >= 4:
            translit_variants.extend([alt_key, f"{alt_key}a"])
        if len(parent_key) >= 4:
            translit_variants.append(parent_key)

        coords = next((place_lookup[k] for k in translit_variants if k in place_lookup), None)
        if coords is not None:
            updates.append(
                {
                    "id": int(loc["id"]),
                    "lat": coords[0],
                    "lng": coords[1],
                    "geocode_source": "osm_overpass_place",
                }
            )
            matched_overpass += 1
            continue

        if loc["is_searchable"]:
            nom_pt = query_nominatim_locality(name, cache=nominatim_cache, settings=cfg)
            if nom_pt is not None:
                updates.append(
                    {
                        "id": int(loc["id"]),
                        "lat": nom_pt.lat,
                        "lng": nom_pt.lng,
                        "geocode_source": nom_pt.source,
                    }
                )
                matched_nominatim += 1
            else:
                unresolved_searchable += 1
                logger.warning("Could not geocode searchable locality within BLR bbox: %s", name)

    if updates:
        with target_engine.begin() as conn:
            conn.execute(
                text(
                    """
                    UPDATE localities
                    SET lat = :lat,
                        lng = :lng,
                        geocode_source = :geocode_source,
                        updated_at = NOW()
                    WHERE id = :id
                    """
                ),
                updates,
            )

    summary = {
        "total_localities": len(all_locs),
        "already_geocoded": already_geocoded,
        "matched_overpass_place": matched_overpass,
        "matched_nominatim": matched_nominatim,
        "unresolved_searchable": unresolved_searchable,
        "overpass_cache_hits": overpass_cache.cache_hits,
        "overpass_cache_misses": overpass_cache.cache_misses,
        "nominatim_cache_hits": nominatim_cache.cache_hits,
        "nominatim_cache_misses": nominatim_cache.cache_misses,
    }
    logger.info("Locality geocoding summary: %s", summary)
    return summary
