-- =============================================================================
-- BLR Rent Finder — Idempotent PostgreSQL Spatial Schema
-- Uses built-in `cube` + `earthdistance` GIST geodesic indexing (universally
-- bundled in native PostgreSQL and Docker images) and enables `postgis` when
-- installed (e.g., postgis/postgis:16-3.4-alpine container).
-- =============================================================================

CREATE EXTENSION IF NOT EXISTS cube;
CREATE EXTENSION IF NOT EXISTS earthdistance;

DO $$
BEGIN
    CREATE EXTENSION IF NOT EXISTS postgis;
EXCEPTION
    WHEN OTHERS THEN
        RAISE NOTICE 'PostGIS extension not installed on host; using cube + earthdistance GIST spatial indexing.';
END
$$;

CREATE TABLE IF NOT EXISTS datasets (
    id SERIAL PRIMARY KEY,
    slug VARCHAR(50) UNIQUE NOT NULL,
    title TEXT NOT NULL,
    source_url TEXT NOT NULL,
    license VARCHAR(100) NOT NULL,
    snapshot_date DATE NOT NULL,
    is_default BOOLEAN NOT NULL DEFAULT FALSE,
    raw_row_count INTEGER NOT NULL CHECK (raw_row_count >= 0),
    cleaned_row_count INTEGER NOT NULL CHECK (cleaned_row_count >= 0),
    dropped_breakdown JSONB NOT NULL DEFAULT '{}'::jsonb,
    loaded_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS metro_stations (
    id SERIAL PRIMARY KEY,
    osm_id BIGINT UNIQUE NOT NULL,
    name VARCHAR(150) NOT NULL,
    line VARCHAR(60),
    lat DOUBLE PRECISION NOT NULL CHECK (lat BETWEEN 12.70 AND 13.25),
    lng DOUBLE PRECISION NOT NULL CHECK (lng BETWEEN 77.35 AND 77.88),
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_metro_stations_earth
    ON metro_stations USING gist (ll_to_earth(lat, lng));

CREATE TABLE IF NOT EXISTS localities (
    id SERIAL PRIMARY KEY,
    slug VARCHAR(100) UNIQUE NOT NULL,
    name VARCHAR(120) UNIQUE NOT NULL,
    zone VARCHAR(40),
    lat DOUBLE PRECISION CHECK (lat IS NULL OR (lat BETWEEN 12.70 AND 13.25)),
    lng DOUBLE PRECISION CHECK (lng IS NULL OR (lng BETWEEN 77.35 AND 77.88)),
    geocode_source VARCHAR(40),
    nearest_metro_id INTEGER REFERENCES metro_stations(id) ON DELETE SET NULL,
    nearest_metro_km NUMERIC(6, 2) CHECK (nearest_metro_km IS NULL OR nearest_metro_km >= 0),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_localities_earth
    ON localities USING gist (ll_to_earth(lat, lng))
    WHERE lat IS NOT NULL AND lng IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_localities_geocoded_id
    ON localities (id)
    WHERE lat IS NOT NULL AND lng IS NOT NULL;

CREATE TABLE IF NOT EXISTS locality_aliases (
    raw_name_normalized VARCHAR(200) PRIMARY KEY,
    locality_id INTEGER NOT NULL REFERENCES localities(id) ON DELETE CASCADE
);

CREATE TABLE IF NOT EXISTS listings (
    id BIGSERIAL PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    record_hash CHAR(64) UNIQUE NOT NULL,
    locality_id INTEGER NOT NULL REFERENCES localities(id) ON DELETE CASCADE,
    raw_locality TEXT NOT NULL,
    bhk SMALLINT NOT NULL CHECK (bhk BETWEEN 1 AND 6),
    rent_inr NUMERIC(10, 2) NOT NULL CHECK (rent_inr >= 3500 AND rent_inr <= 500000),
    area_sqft NUMERIC(10, 2) NOT NULL CHECK (area_sqft >= 200 AND area_sqft <= 8000),
    rent_per_sqft NUMERIC(8, 2) NOT NULL CHECK (rent_per_sqft >= 5.0 AND rent_per_sqft <= 150.0),
    furnishing VARCHAR(20) NOT NULL CHECK (furnishing IN ('Unfurnished', 'Semi-Furnished', 'Furnished')),
    property_type VARCHAR(60),
    posted_on DATE,
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_listings_cohort
    ON listings (dataset_id, locality_id, bhk, furnishing);

CREATE INDEX IF NOT EXISTS idx_listings_budget_cover
    ON listings (dataset_id, bhk, locality_id, rent_inr, furnishing);

CREATE TABLE IF NOT EXISTS locality_rent_stats (
    dataset_id INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE,
    locality_id INTEGER NOT NULL REFERENCES localities(id) ON DELETE CASCADE,
    bhk SMALLINT NOT NULL CHECK (bhk BETWEEN 1 AND 6),
    furnishing_filter VARCHAR(20) NOT NULL CHECK (
        furnishing_filter IN ('any', 'Unfurnished', 'Semi-Furnished', 'Furnished')
    ),
    listing_count INTEGER NOT NULL CHECK (listing_count > 0),
    median_rent NUMERIC(10, 2) NOT NULL,
    p10_rent NUMERIC(10, 2) NOT NULL,
    p25_rent NUMERIC(10, 2) NOT NULL,
    p75_rent NUMERIC(10, 2) NOT NULL,
    p90_rent NUMERIC(10, 2) NOT NULL,
    min_rent NUMERIC(10, 2) NOT NULL,
    max_rent NUMERIC(10, 2) NOT NULL,
    median_area_sqft NUMERIC(10, 2) NOT NULL,
    median_rent_per_sqft NUMERIC(8, 2) NOT NULL,
    p25_rent_per_sqft NUMERIC(8, 2) NOT NULL,
    p75_rent_per_sqft NUMERIC(8, 2) NOT NULL,
    confidence VARCHAR(15) NOT NULL CHECK (
        confidence IN ('high', 'medium', 'low', 'insufficient')
    ),
    PRIMARY KEY (dataset_id, locality_id, bhk, furnishing_filter)
);

CREATE INDEX IF NOT EXISTS idx_rent_stats_search
    ON locality_rent_stats (dataset_id, bhk, furnishing_filter, median_rent);

CREATE INDEX IF NOT EXISTS idx_rent_stats_searchable
    ON locality_rent_stats (dataset_id, bhk, furnishing_filter, locality_id)
    WHERE listing_count >= 3;

CREATE TABLE IF NOT EXISTS osm_pois (
    osm_type VARCHAR(15) NOT NULL,
    osm_id BIGINT NOT NULL,
    category VARCHAR(40) NOT NULL,
    subcategory VARCHAR(60) NOT NULL,
    name TEXT,
    lat DOUBLE PRECISION NOT NULL CHECK (lat BETWEEN 12.70 AND 13.25),
    lng DOUBLE PRECISION NOT NULL CHECK (lng BETWEEN 77.35 AND 77.88),
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (osm_type, osm_id)
);

CREATE INDEX IF NOT EXISTS idx_osm_pois_earth
    ON osm_pois USING gist (ll_to_earth(lat, lng));

CREATE INDEX IF NOT EXISTS idx_osm_pois_named_earth
    ON osm_pois USING gist (ll_to_earth(lat, lng))
    WHERE name IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_osm_pois_category_sub
    ON osm_pois (category, subcategory);

CREATE TABLE IF NOT EXISTS locality_amenities (
    locality_id INTEGER PRIMARY KEY REFERENCES localities(id) ON DELETE CASCADE,
    groceries_count INTEGER NOT NULL DEFAULT 0,
    healthcare_count INTEGER NOT NULL DEFAULT 0,
    restaurants_cafes_count INTEGER NOT NULL DEFAULT 0,
    parks_fitness_count INTEGER NOT NULL DEFAULT 0,
    banks_transit_count INTEGER NOT NULL DEFAULT 0,
    total_pois INTEGER NOT NULL DEFAULT 0,
    raw_amenity_score NUMERIC(8, 4) NOT NULL DEFAULT 0,
    enriched_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE IF NOT EXISTS locality_amenity_metrics (
    locality_id INTEGER NOT NULL REFERENCES localities(id) ON DELETE CASCADE,
    layer VARCHAR(30) NOT NULL CHECK (
        layer IN ('hospitals', 'supermarkets', 'restaurants_cafes', 'gyms', 'parks', 'schools')
    ),
    count_1km INTEGER NOT NULL DEFAULT 0,
    count_2km INTEGER NOT NULL DEFAULT 0,
    nearest_m INTEGER,
    nearest_name TEXT,
    enriched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (locality_id, layer)
);

CREATE TABLE IF NOT EXISTS workplaces (
    id SERIAL PRIMARY KEY,
    slug VARCHAR(60) UNIQUE NOT NULL,
    name VARCHAR(120) NOT NULL,
    short_name VARCHAR(60) NOT NULL,
    corridor_description TEXT,
    lat DOUBLE PRECISION NOT NULL CHECK (lat BETWEEN 12.70 AND 13.25),
    lng DOUBLE PRECISION NOT NULL CHECK (lng BETWEEN 77.35 AND 77.88)
);

CREATE TABLE IF NOT EXISTS commute_matrix (
    locality_id INTEGER NOT NULL REFERENCES localities(id) ON DELETE CASCADE,
    workplace_id INTEGER NOT NULL REFERENCES workplaces(id) ON DELETE CASCADE,
    distance_km NUMERIC(6, 2) NOT NULL CHECK (distance_km >= 0),
    duration_min NUMERIC(6, 1) NOT NULL CHECK (duration_min > 0),
    routing_source VARCHAR(30) NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    PRIMARY KEY (locality_id, workplace_id)
);

CREATE TABLE IF NOT EXISTS pipeline_runs (
    id UUID PRIMARY KEY,
    stage VARCHAR(50) NOT NULL,
    started_at TIMESTAMPTZ NOT NULL,
    finished_at TIMESTAMPTZ,
    status VARCHAR(20) NOT NULL,
    summary JSONB NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS data_feedback (
    id BIGSERIAL PRIMARY KEY,
    page_url VARCHAR(300) NOT NULL,
    locality_slug VARCHAR(100),
    issue_type VARCHAR(50) NOT NULL,
    note TEXT NOT NULL CHECK (char_length(note) BETWEEN 5 AND 1000),
    created_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);
