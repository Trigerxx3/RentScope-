"""Integration and input-validation tests for FastAPI endpoints (`src/api/`)."""

from fastapi.testclient import TestClient

from src.api.main import app

client = TestClient(app)


def test_health_and_workplaces_endpoints() -> None:
    health = client.get("/api/v1/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["counts"]["datasets_count"] >= 2
    assert body["counts"]["listings_count"] >= 14000

    # Root alias `/workplaces` and `/api/v1/workplaces` both work
    for path in ("/api/v1/workplaces", "/workplaces"):
        resp = client.get(path)
        assert resp.status_code == 200
        wp_data = resp.json()
        assert len(wp_data["workplaces"]) == 5
        assert len(wp_data["metro_stations"]) >= 50
        default_ds = [d for d in wp_data["datasets"] if d["is_default"]]
        assert len(default_ds) == 1
        assert default_ds[0]["slug"] == "magicbricks_2024"


def test_search_ranking_tier_order_and_live_weight_override() -> None:
    # Default Option 1B cohort (`magicbricks_2024`)
    resp = client.get("/api/v1/search?workplace=orr-bellandur&bhk=2")
    assert resp.status_code == 200
    payload = resp.json()
    assert payload["meta"]["dataset"]["slug"] == "magicbricks_2024"
    results = payload["results"]
    assert len(results) > 10

    # Verify strict two-tier ordering: all Tier 1 (n >= 15) appear before any Tier 2 (n < 15)
    tiers = [r["ranking_tier"] for r in results]
    assert tiers == sorted(tiers)
    for r in results:
        if r["rent_stats"]["listing_count"] < 15:
            assert r["ranking_tier"] == 2
            assert r["is_sufficient_sample"] is False
            assert any("Low confidence" in w for w in r["warnings"])
        else:
            assert r["ranking_tier"] == 1
            assert r["is_sufficient_sample"] is True

    # Verify 100% commute priority puts shortest commute #1 within Tier 1 on makaan_2021
    comm_resp = client.get(
        "/api/v1/search?workplace=whitefield&bhk=2&dataset=makaan_2021"
        "&w_rent=0&w_commute=100&w_amenity=0&w_metro=0&include_low_confidence=false"
    )
    assert comm_resp.status_code == 200
    tier1 = comm_resp.json()["results"]
    assert len(tier1) >= 40
    assert all(r["is_sufficient_sample"] for r in tier1)
    # Top result must have shorter or equal commute than the last result
    assert tier1[0]["commute"]["duration_min"] <= tier1[-1]["commute"]["duration_min"]


def test_search_extreme_budgets_return_sensible_empty_state() -> None:
    # Too low budget (₹0..₹3,000) -> 200 OK with helpful empty_state hint + counterfactual unlock counts
    low_resp = client.get("/api/v1/search?workplace=koramangala&bhk=2&min_rent=0&max_rent=3000")
    assert low_resp.status_code == 200
    low_body = low_resp.json()
    assert low_body["results"] == []
    assert low_body["meta"]["total_matching"] == 0
    empty = low_body["meta"]["empty_state"]
    assert empty is not None
    assert empty["reason"] == "NO_LOCALITIES_MATCH_FILTERS"
    assert empty["available_min_median_rent"] >= 3500
    assert len(empty["unlock_suggestions"]) >= 1
    assert empty["unlock_suggestions"][0]["unlocked_count"] > 0

    # Too high budget (₹4,80,000..₹5,00,000) -> 200 OK with helpful empty_state hint
    high_resp = client.get(
        "/api/v1/search?workplace=koramangala&bhk=2&min_rent=480000&max_rent=500000"
    )
    assert high_resp.status_code == 200
    assert high_resp.json()["results"] == []
    assert high_resp.json()["meta"]["empty_state"]["reason"] == "NO_LOCALITIES_MATCH_FILTERS"


def test_search_max_commute_and_near_metro_filters() -> None:
    resp = client.get(
        "/api/v1/search?workplace=orr-bellandur&bhk=2&max_commute=20&near_metro=true&max_metro_km=2.0"
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["meta"]["max_commute"] == 20.0
    assert body["meta"]["near_metro"] is True
    for r in body["results"]:
        assert r["commute"]["duration_min"] <= 20.0
        assert r["metro"]["distance_km"] is not None
        assert r["metro"]["distance_km"] <= 2.0


def test_workplaces_includes_searchable_localities_and_feedback_endpoint() -> None:
    wp_resp = client.get("/api/v1/workplaces")
    assert wp_resp.status_code == 200
    locs = wp_resp.json()["localities"]
    assert len(locs) >= 200
    assert any(loc["slug"] == "koramangala" for loc in locs)

    # Invalid issue_type rejected cleanly
    bad_fb = client.post(
        "/api/v1/feedback",
        json={
            "page_url": "/results",
            "locality_slug": "whitefield",
            "issue_type": "invalid_type",
            "note": "Testing invalid issue type.",
        },
    )
    assert bad_fb.status_code == 422

    # Valid feedback recorded (delete test record afterward so prod DB stays clean)
    ok_fb = client.post(
        "/api/v1/feedback",
        json={
            "page_url": "/localities/whitefield",
            "locality_slug": "whitefield",
            "issue_type": "other",
            "note": "Automated test feedback verification message.",
        },
    )
    assert ok_fb.status_code == 201
    fb_id = ok_fb.json()["id"]

    from sqlalchemy import text
    from src.db.session import get_engine

    with get_engine().begin() as conn:
        conn.execute(text("DELETE FROM data_feedback WHERE id = :id"), {"id": fb_id})


def test_search_input_validation_errors() -> None:
    # Inverted budget
    r1 = client.get("/api/v1/search?workplace=whitefield&bhk=2&min_rent=50000&max_rent=25000")
    assert r1.status_code == 422
    assert r1.json()["error"]["code"] == "INVALID_BUDGET_RANGE"

    # Invalid BHK
    r2 = client.get("/api/v1/search?workplace=whitefield&bhk=5")
    assert r2.status_code == 422
    assert r2.json()["error"]["code"] == "INVALID_BHK"

    # Missing workplace and custom coordinates
    r3 = client.get("/api/v1/search?bhk=2")
    assert r3.status_code == 422
    assert r3.json()["error"]["code"] == "MISSING_WORKPLACE"

    # Custom workplace outside Greater Bengaluru (Mumbai coordinates)
    r4 = client.get("/api/v1/search?custom_lat=19.0760&custom_lng=72.8777&bhk=2")
    assert r4.status_code == 422
    assert r4.json()["error"]["code"] == "OUTSIDE_BENGALURU_BOUNDS"

    # All-zero priority weights
    r5 = client.get(
        "/api/v1/search?workplace=whitefield&bhk=2&w_rent=0&w_commute=0&w_amenity=0&w_metro=0"
    )
    assert r5.status_code == 422
    assert r5.json()["error"]["code"] == "INVALID_WEIGHTS"

    # Unknown workplace slug
    r6 = client.get("/api/v1/search?workplace=atlantis-tech-park&bhk=2")
    assert r6.status_code == 404
    assert r6.json()["error"]["code"] == "WORKPLACE_NOT_FOUND"


def test_locality_detail_by_slug_and_numeric_id() -> None:
    resp = client.get("/api/v1/localities/whitefield?bhk=2&workplace=whitefield")
    assert resp.status_code == 200
    detail = resp.json()
    assert detail["slug"] == "whitefield"
    assert detail["name"] == "Whitefield"
    assert len(detail["distributions_by_bhk"]) >= 2
    assert len(detail["selected_bhk_histogram"]) >= 2
    assert detail["secondary_cohort_check"] is not None
    assert detail["secondary_cohort_check"]["dataset"]["slug"] == "makaan_2021"
    assert detail["amenities"]["available"] is True
    assert detail["amenities"]["total_pois_1_5km"] > 50
    assert len(detail["nearby_landmarks"]) > 0
    assert len(detail["workplace_commutes"]) == 5
    assert "Whitefield ranks #" in detail["ranking_context"]["explanation"]["summary"]

    # Also verify lookup by numeric ID via `/localities/{id}`
    loc_id = detail["id"]
    by_id = client.get(f"/localities/{loc_id}?bhk=2&workplace=orr-bellandur")
    assert by_id.status_code == 200
    assert by_id.json()["slug"] == "whitefield"

    # 404 on unknown locality
    missing = client.get("/api/v1/localities/nonexistent-narnia-layout")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "LOCALITY_NOT_FOUND"


def test_methodology_endpoint() -> None:
    resp = client.get("/api/v1/methodology")
    assert resp.status_code == 200
    body = resp.json()
    assert len(body["datasets"]) == 2
    assert body["enrichment_coverage"]["operational_metro_stations"] >= 50
    assert "rent" in body["formula"]["sub_scores"]
    assert len(body["confidence_tiers"]) == 4
    assert len(body["limitations"]) >= 4


def test_amenities_explorer_endpoints() -> None:
    # 1. POIs GeoJSON for filtered Explorer layers
    pois_resp = client.get("/api/v1/amenities/pois?layers=schools,parks")
    assert pois_resp.status_code == 200
    geojson = pois_resp.json()
    assert geojson["type"] == "FeatureCollection"
    assert set(geojson["layers"]) == {"parks", "schools"}
    assert geojson["count"] > 1000
    assert len(geojson["features"]) == geojson["count"]
    sample_props = geojson["features"][0]["properties"]
    assert sample_props["l"] in ("parks", "schools")

    # Unknown layer returns 422
    bad_layer = client.get("/api/v1/amenities/pois?layers=spaceships")
    assert bad_layer.status_code == 422
    assert bad_layer.json()["error"]["code"] == "INVALID_AMENITY_LAYER"

    # 2. Localities 1km/2km + nearest-distance Explorer summary & single detail
    locs_resp = client.get("/api/v1/amenities/localities")
    assert locs_resp.status_code == 200
    locs_body = locs_resp.json()
    assert locs_body["total_localities"] >= 200
    assert len(locs_body["layer_catalog"]) == 6

    indira_resp = client.get("/api/v1/amenities/localities/indiranagar")
    assert indira_resp.status_code == 200
    indira = indira_resp.json()
    assert indira["slug"] == "indiranagar"
    assert len(indira["layers"]) == 6
    for layer_row in indira["layers"]:
        assert layer_row["count_2km"] >= layer_row["count_1km"]
        assert layer_row["nearest_m"] is not None and layer_row["nearest_m"] >= 0


def test_locality_tradeoffs_and_compare_endpoint() -> None:
    # 1. Locality detail includes Good for / Watch out for and 1km/2km Explorer layers
    wf = client.get("/api/v1/localities/whitefield?bhk=2&workplace=whitefield")
    assert wf.status_code == 200
    wf_body = wf.json()
    assert len(wf_body["layer_metrics"]) == 6
    expl = wf_body["ranking_context"]["explanation"]
    assert len(expl["good_for"]) >= 1
    assert len(expl["watch_out_for"]) >= 1

    # 2. Side-by-side compare of 3 localities
    cmp_resp = client.get(
        "/api/v1/compare?ids=whitefield,indiranagar,electronic-city&bhk=2&workplace=orr-bellandur"
    )
    assert cmp_resp.status_code == 200
    cmp_body = cmp_resp.json()
    assert len(cmp_body["items"]) == 3
    assert [i["slug"] for i in cmp_body["items"]] == [
        "whitefield",
        "indiranagar",
        "electronic-city",
    ]
    assert len(cmp_body["winners"]["median_rent"]) >= 1
    assert len(cmp_body["winners"]["commute_min"]) >= 1
    assert len(cmp_body["items"][0]["layer_metrics"]) == 6

    # 3. Empty compare returns 200 cleanly
    empty_cmp = client.get("/api/v1/compare")
    assert empty_cmp.status_code == 200
    assert empty_cmp.json()["items"] == []

    # 4. >3 localities returns 422
    too_many = client.get(
        "/api/v1/compare?ids=whitefield,indiranagar,electronic-city,koramangala"
    )
    assert too_many.status_code == 422
    assert too_many.json()["error"]["code"] == "TOO_MANY_COMPARE_ITEMS"
