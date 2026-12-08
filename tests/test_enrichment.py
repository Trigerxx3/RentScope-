"""Unit, cache-isolation, and post-enrichment data-quality tests for M3 Spatial Enrichment.

NOTE: Any inline coordinates/mock payloads in unit tests below are SYNTHETIC TEST FIXTURES
isolated to `tmp_path` and never written to the production database (Rule 3).
"""

from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy import Engine, text

from src.pipeline.enrich.cache import JsonDiskCache
from src.pipeline.enrich.geocoder import fetch_overpass_json, is_within_bengaluru_bbox
from src.pipeline.enrich.osm_amenities import (
    _is_under_construction,
    compute_raw_amenity_score,
    fetch_and_parse_metro_stations,
)
from src.pipeline.enrich.routing import (
    compute_commutes_to_custom_point,
    fetch_matrix_chunk,
)


def test_json_disk_cache_hit_and_miss_accounting(tmp_path: Path) -> None:
    cache = JsonDiskCache(tmp_path / "cache_test")
    assert cache.get("missing_key") is None
    assert cache.cache_misses == 1
    assert cache.cache_hits == 0

    cache.set("sample_key", {"hello": "bengaluru", "count": 42})
    loaded = cache.get("sample_key")
    assert loaded == {"hello": "bengaluru", "count": 42}
    assert cache.cache_hits == 1
    assert cache.cache_misses == 1


def test_metro_under_construction_filter_and_interchange_dedup(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # SYNTHETIC TEST FIXTURE — mocked Overpass response
    fake_overpass_payload: dict[str, Any] = {
        "elements": [
            {
                "type": "node",
                "id": 1001,
                "lat": 12.9757,
                "lon": 77.5728,
                "tags": {
                    "name": "Nadaprabhu Kempegowda Station, Majestic",
                    "railway": "station",
                    "station": "subway",
                    "line": "Purple",
                },
            },
            {
                "type": "node",
                "id": 1002,
                "lat": 12.9758,
                "lon": 77.5729,
                "tags": {
                    "name": "Nadaprabhu Kempegowda Station, Majestic",
                    "railway": "station",
                    "station": "subway",
                    "line": "Green",
                },
            },
            {
                "type": "node",
                "id": 2001,
                "lat": 12.9300,
                "lon": 77.6800,
                "tags": {
                    "name": "Bellandur Metro Station",
                    "railway": "station",
                    "station": "subway",
                    "construction": "station",
                    "line": "Blue",
                },
            },
        ]
    }

    assert _is_under_construction({"construction": "station"}) is True
    assert _is_under_construction({"operational_status": "under_construction"}) is True
    assert _is_under_construction({"line": "Blue Line"}) is True
    assert _is_under_construction({"station": "subway", "line": "Purple"}) is False

    monkeypatch.setattr(
        "src.pipeline.enrich.osm_amenities.fetch_overpass_json",
        lambda *args, **kwargs: fake_overpass_payload,
    )
    cache = JsonDiskCache(tmp_path / "osm")
    stations = fetch_and_parse_metro_stations(cache=cache)

    # Under-construction Blue Line station excluded; Majestic Purple+Green merged into 1 entry
    assert len(stations) == 1
    assert stations[0]["name"] == "Nadaprabhu Kempegowda Station, Majestic"
    assert stations[0]["line"] == "Purple / Green"


def test_raw_amenity_score_log_damping_prefers_balanced_neighborhood() -> None:
    assert compute_raw_amenity_score(0, 0, 0, 0, 0) == 0.0

    # 150 restaurants alone (zero groceries, zero healthcare, zero parks, zero transit)
    restaurants_only = compute_raw_amenity_score(
        groceries=0, healthcare=0, restaurants_cafes=150, parks_fitness=0, banks_transit=0
    )
    # Balanced neighborhood with modest counts across all 5 essential categories
    balanced = compute_raw_amenity_score(
        groceries=8, healthcare=8, restaurants_cafes=15, parks_fitness=5, banks_transit=10
    )
    assert balanced > restaurants_only


def test_cached_overpass_and_routing_make_zero_network_calls_on_rerun(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    call_counter = {"overpass": 0, "osrm": 0}

    class DummyResponse:
        def __init__(self, payload: dict[str, Any]) -> None:
            self._payload = payload

        def raise_for_status(self) -> None:
            return None

        def json(self) -> dict[str, Any]:
            return self._payload

    class CountingClient:
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            pass

        def __enter__(self) -> "CountingClient":
            return self

        def __exit__(self, *args: Any) -> None:
            return None

        def post(self, url: str, **kwargs: Any) -> DummyResponse:
            call_counter["overpass"] += 1
            return DummyResponse({"elements": []})

        def get(self, url: str, **kwargs: Any) -> DummyResponse:
            call_counter["osrm"] += 1
            return DummyResponse(
                {"code": "Ok", "distances": [[8500.0]], "durations": [[1140.0]]}
            )

    monkeypatch.setattr(httpx, "Client", CountingClient)
    monkeypatch.setattr("src.pipeline.enrich.routing.time.sleep", lambda _: None)

    osm_cache = JsonDiskCache(tmp_path / "osm")
    # 1st call -> misses cache, invokes HTTP POST once
    fetch_overpass_json("[out:json];node(1,1,2,2);out;", osm_cache, "unit_test_q")
    assert call_counter["overpass"] == 1
    assert osm_cache.cache_misses == 1

    # 2nd call -> hits disk cache, 0 additional HTTP calls
    fetch_overpass_json("[out:json];node(1,1,2,2);out;", osm_cache, "unit_test_q")
    assert call_counter["overpass"] == 1
    assert osm_cache.cache_hits == 1

    routing_cache = JsonDiskCache(tmp_path / "routing")
    origins = [(1, 12.9352, 77.6245)]
    dests = [(10, 12.9850, 77.7369)]

    # Force OSRM mode (no ORS key)
    from src.config import Settings

    no_key_cfg = Settings(ORS_API_KEY="")
    res1 = fetch_matrix_chunk(origins, dests, cache=routing_cache, settings=no_key_cfg)
    assert call_counter["osrm"] == 1
    assert res1[(1, 10)].distance_km == 8.5
    assert res1[(1, 10)].duration_min == 19.0

    # 2nd call -> hits disk cache, 0 additional HTTP calls
    res2 = fetch_matrix_chunk(origins, dests, cache=routing_cache, settings=no_key_cfg)
    assert call_counter["osrm"] == 1
    assert routing_cache.cache_hits == 1
    assert res2[(1, 10)] == res1[(1, 10)]


def test_custom_workplace_routing_graceful_fallback_on_network_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _boom(*args: Any, **kwargs: Any) -> Any:
        raise httpx.ConnectError("Simulated network outage")

    monkeypatch.setattr("src.pipeline.enrich.routing.fetch_matrix_chunk", _boom)
    locs = [(101, 12.9352, 77.6245), (102, 12.9850, 77.7369)]
    estimates = compute_commutes_to_custom_point(
        locs, custom_lat=12.9279, custom_lng=77.6784, cache_root=tmp_path
    )
    assert set(estimates.keys()) == {101, 102}
    for est in estimates.values():
        assert est.routing_source == "estimated_fallback"
        assert est.distance_km > 0
        assert est.duration_min >= 1.0


def test_m3_spatial_enrichment_populated_in_postgres(prod_db_engine: Engine) -> None:
    """Verify real OpenStreetMap + OSRM/ORS enrichment invariants in PostgreSQL."""
    with prod_db_engine.connect() as conn:
        # 1. All 5 preset workplaces present inside Bengaluru bbox
        wps = conn.execute(
            text("SELECT slug, lat, lng FROM workplaces ORDER BY slug")
        ).mappings().all()
        assert len(wps) == 5
        assert {w["slug"] for w in wps} == {
            "electronic-city",
            "koramangala",
            "manyata-tech-park",
            "orr-bellandur",
            "whitefield",
        }
        for w in wps:
            assert is_within_bengaluru_bbox(float(w["lat"]), float(w["lng"]))

        # 2. Operational Namma Metro stations loaded (>= 50 operational stations)
        metro_cnt = conn.execute(text("SELECT COUNT(*) FROM metro_stations")).scalar_one()
        assert metro_cnt >= 50

        # 3. Real OSM amenity POIs loaded across all 5 categories
        cat_rows = conn.execute(
            text("SELECT category, COUNT(*) AS cnt FROM osm_pois GROUP BY category")
        ).mappings().all()
        by_cat = {r["category"]: int(r["cnt"]) for r in cat_rows}
        assert set(by_cat.keys()) == {
            "groceries",
            "healthcare",
            "restaurants_cafes",
            "parks_fitness",
            "banks_transit",
            "schools",
        }
        assert sum(by_cat.values()) >= 5000

        # 4. Searchable localities (n >= 3) have high geocoding + metro + amenity + commute coverage
        coverage = conn.execute(
            text(
                """
                WITH searchable AS (
                    SELECT DISTINCT locality_id
                    FROM locality_rent_stats
                    WHERE furnishing_filter = 'any' AND listing_count >= 3
                )
                SELECT
                    COUNT(*) AS total_searchable,
                    COUNT(l.lat) AS geocoded,
                    COUNT(l.nearest_metro_id) AS with_metro,
                    COUNT(a.locality_id) AS with_amenities,
                    (
                        SELECT COUNT(DISTINCT cm.locality_id)
                        FROM commute_matrix cm
                        JOIN searchable s2 ON s2.locality_id = cm.locality_id
                    ) AS with_commutes
                FROM searchable s
                JOIN localities l ON l.id = s.locality_id
                LEFT JOIN locality_amenities a ON a.locality_id = l.id
                """
            )
        ).mappings().one()

        total_s = int(coverage["total_searchable"])
        geocoded_s = int(coverage["geocoded"])
        assert total_s >= 250
        # At least 85% of searchable localities must resolve inside BLR bbox (exurban towns like Chikballapur stay NULL honestly)
        assert geocoded_s >= int(total_s * 0.85)
        assert int(coverage["with_metro"]) == geocoded_s
        assert int(coverage["with_amenities"]) == geocoded_s
        assert int(coverage["with_commutes"]) == geocoded_s

        # 5. Amenity sum conservation invariant
        bad_amenity_sums = conn.execute(
            text(
                """
                SELECT COUNT(*) FROM locality_amenities
                WHERE total_pois <> (
                    groceries_count + healthcare_count + restaurants_cafes_count +
                    parks_fitness_count + banks_transit_count
                ) OR raw_amenity_score < 0
                """
            )
        ).scalar_one()
        assert bad_amenity_sums == 0

        # 6. Every geocoded locality has commute rows to all 5 workplaces
        geocoded_total = conn.execute(
            text("SELECT COUNT(*) FROM localities WHERE lat IS NOT NULL")
        ).scalar_one()
        commute_total = conn.execute(
            text("SELECT COUNT(*) FROM commute_matrix")
        ).scalar_one()
        assert commute_total == geocoded_total * 5
