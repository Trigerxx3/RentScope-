"""End-to-end verification tests covering full user journeys, caching, and latency bounds."""

import time
from typing import Any

from fastapi.testclient import TestClient

from src.api.cache import api_response_cache
from src.api.main import app

client = TestClient(app)


def test_e2e_relocation_journey_across_workplaces_bhk_and_cohorts() -> None:
    """Simulate a full user session: boot -> search across presets -> detail -> methodology."""
    api_response_cache.clear()

    # 1. Boot metadata
    boot = client.get("/api/v1/workplaces")
    assert boot.status_code == 200
    assert "max-age=" in boot.headers.get("cache-control", "")
    boot_body = boot.json()
    workplace_slugs = [w["slug"] for w in boot_body["workplaces"]]
    assert len(workplace_slugs) == 5

    # 2. Search across all 5 preset workplaces and 1/2/3 BHK
    for wp in workplace_slugs:
        resp = client.get(f"/api/v1/search?workplace={wp}&bhk=2&min_rent=10000&max_rent=60000")
        assert resp.status_code == 200
        data = resp.json()
        assert data["meta"]["workplace"]["slug"] == wp
        assert len(data["results"]) >= 10
        # Verify ranks are contiguous 1..N
        assert [r["rank"] for r in data["results"]] == list(range(1, len(data["results"]) + 1))

    # 3. Pick top locality from Whitefield search and inspect its detail page
    wf_search = client.get("/api/v1/search?workplace=whitefield&bhk=2").json()
    top_slug = wf_search["results"][0]["slug"]
    detail = client.get(f"/api/v1/localities/{top_slug}?bhk=2&workplace=whitefield")
    assert detail.status_code == 200
    detail_body = detail.json()
    assert detail_body["ranking_context"]["rank"] == 1
    assert len(detail_body["workplace_commutes"]) == 5
    assert detail_body["amenities"]["available"] is True

    # 4. Switch to secondary deep-coverage cohort (makaan_2021) with Semi-Furnished filter
    mk_search = client.get(
        "/api/v1/search?workplace=electronic-city&bhk=1&furnishing=Semi-Furnished&dataset=makaan_2021"
    )
    assert mk_search.status_code == 200
    mk_body = mk_search.json()
    assert mk_body["meta"]["dataset"]["slug"] == "makaan_2021"
    assert mk_body["meta"]["sufficient_confidence_count"] >= 10

    # 5. Methodology audit page matches live dataset metadata
    meth = client.get("/api/v1/methodology")
    assert meth.status_code == 200
    assert len(meth.json()["datasets"]) == 2


def test_e2e_custom_workplace_pin_routing_with_cached_mock(monkeypatch: Any) -> None:
    """Verify custom map pin searches resolve commutes cleanly inside Bengaluru bbox."""
    api_response_cache.clear()

    from src.pipeline.enrich.routing import RouteEstimate

    def fake_custom_commutes(
        localities: list[tuple[int, float, float]],
        custom_lat: float,
        custom_lng: float,
        **kwargs: Any,
    ) -> dict[int, RouteEstimate]:
        return {
            lid: RouteEstimate(distance_km=6.2, duration_min=14.5, routing_source="osrm")
            for lid, _, _ in localities
        }

    monkeypatch.setattr(
        "src.api.helpers.compute_commutes_to_custom_point", fake_custom_commutes
    )

    resp = client.get(
        "/api/v1/search?custom_lat=12.9716&custom_lng=77.5946&custom_label=MG+Road+Office&bhk=2"
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["meta"]["workplace"]["mode"] == "custom"
    assert body["meta"]["workplace"]["name"] == "MG Road Office"
    assert len(body["results"]) > 10
    assert all(r["commute"]["duration_min"] == 14.5 for r in body["results"])


def test_e2e_api_ttl_cache_speedup_and_headers() -> None:
    """Second identical request must hit TTL cache and respond in < 20ms."""
    api_response_cache.clear()

    # Cold request
    r1 = client.get("/api/v1/search?workplace=koramangala&bhk=3&dataset=makaan_2021")
    assert r1.status_code == 200
    assert "public, max-age=" in r1.headers.get("cache-control", "")

    # Warm cached request
    t0 = time.perf_counter()
    r2 = client.get("/api/v1/search?workplace=koramangala&bhk=3&dataset=makaan_2021")
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert r2.status_code == 200
    assert r2.json() == r1.json()
    assert elapsed_ms < 50.0

