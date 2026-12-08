# BLR Rent Finder — Product Specification & Implementation Plan (M1)

**Status:** Approved (M1 Signed Off — Option 1B: Dual-Cohort with `magicbricks_2024` as Default)  
**Last Updated:** 2026-12-02  

---

## 1. Product Overview

### 1.1 Problem Statement
People relocating to Bengaluru (especially software engineers and students) face overwhelming neighborhood sprawl, severe traffic bottlenecks, and noisy listing portals optimized for brokers rather than relocation decisions. Asking *"Where should I live if my office is in Bellandur and my 2 BHK budget is ₹25k–₹40k?"* requires cross-referencing asking rents, square footage, realistic commute times, metro connectivity, and neighborhood walkability/amenities.

### 1.2 Solution
**BLR Rent Finder** is an explainable, data-driven decision tool that ranks Bengaluru localities by **Value Score** — balancing **rent per sq ft**, **commute time to workplace**, **nearby amenities (1.5 km radius)**, and **operational Namma Metro access**. Every score is decomposable, sample-size confidence is surfaced upfront, and priority weights are user-adjustable in real time.

### 1.3 Target Users & Core Use Cases
- **Relocating Software Engineers:** Commuting 3–5 days/week to major tech corridors (Whitefield, Manyata Tech Park, Electronic City, ORR/Bellandur, Koramangala, or a custom office pin) who want maximum living space and convenience per rupee without a 90-minute commute.
- **Students & Early-Career Graduates:** Tight monthly budgets (1 BHK or shared 2/3 BHK) prioritizing metro access, affordable food/groceries, and transparent confidence indicators.

### 1.4 MVP Scope vs. Post-MVP
| In MVP (M2–M6) | Deferred (Post-MVP Nice-to-Have) |
| :--- | :--- |
| Search by Workplace (5 presets + custom map pin/coords), Budget range, BHK (1/2/3), Furnishing | Side-by-side comparison table for 2–3 localities |
| Ranked locality cards with Value Score, median rent, ₹/sq ft, commute, amenities, listing count, confidence badge | Shareable URL state presets / saved searches |
| Interactive MapLibre map colored by Value Score + workplace & metro markers | Monthly non-rent cost-of-living estimator (if open, verifiable Bengaluru micro-data is available) |
| Locality Detail page: rent distribution (P10/P25/P50/P75/P90 + histogram), amenity breakdown, nearest metro, plain-English ranking explanation | Peak-hour empirical travel-time multiplier profiles |
| Live priority sliders (Rent, Commute, Amenities, Metro) with instant score recalculation | |
| Methodology page documenting sources, vintage, exact formula, and limitations | |

---

## 2. Empirical Dataset Verification & Recommendation

All candidate datasets were downloaded and programmatically inspected via Kaggle's public API prior to writing this spec (no numbers estimated from secondary summaries).

### 2.1 Candidate Comparison Matrix

| Dataset (`owner/slug`) | BLR Rows (Raw / Unique) | Date Range / Vintage | Key Columns | License | Verified Findings & Data Quality Problems |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **1. `iamsouravbanerjee/house-rent-prediction-dataset`** *(User Candidate #1)* | **886** / 886 *(out of 4,746 total)* | `Posted On`: **2022-04-27 to 2022-07-09** (MagicBricks) | `Posted On`, `BHK`, `Rent`, `Size`, `Floor`, `Area Type`, `Area Locality`, `City`, `Furnishing Status`, `Tenant Preferred`, `Bathroom`, `Point of Contact` (12 cols) | `Other (specified in description)` — research/educational | **Too sparse alone:** 886 rows across 429 raw localities. Only **2 localities** (`Electronic City`: 24, `K R Puram`: 19) have ≥15 listings before normalization (<10 after normalization). Mixes `Super Area`, `Carpet Area`, and `Built Area`. |
| **2. `bhavyadhingra00020/india-rental-house-price`** *(User Candidate #2)* | **0** / 0 *(13,910 non-BLR)* | Uploaded `2024-04-07` (`Posted X ago`) | `house_type`, `house_size`, `location`, `city`, `latitude`, `longitude`, `price`, `Status`, etc. (16 cols) | **Apache 2.0** | **Unusable — Zero Bangalore data.** Archive contains only `Indian_housing_Delhi_data.csv` (5,000), `Indian_housing_Mumbai_data.csv` (5,000), and `Indian_housing_Pune_data.csv` (3,910). |
| **3. `saisaathvik/house-rent-prices-of-metropolitan-cities-in-india`** (`Bangalore_rent.csv`) | **23,540** raw / **14,203** unique | Uploaded **2021-06-01** (Makaan Q2 2021; no per-row date) | `seller_type`, `bedroom`, `layout_type`, `property_type`, `locality`, `price`, `area`, `furnish_type`, `bathroom` (9 cols) | **CC0: Public Domain** | **Best statistical depth:** 158 raw localities have ≥15 unique listings (**59** in 1BHK, **92** in 2BHK, **54** in 3BHK). **Issues uncovered:** (a) **39.7% exact duplicates** (9,337 rows); (b) **252 Lakh-encoded prices** (e.g., `price="2.5"` meaning ₹2,50,000/mo for 4BHK villas); (c) 434 null `bathroom` rows; (d) 1,023 `1 RK` studios; (e) **COVID-era 2021 nominal rent levels** (Whitefield 2BHK median = ₹20,000 vs ~₹42,000 in 2024). |
| **4. `pranayjagtap06/indian-rental-housing-price-dataset`** (`cities_magicbricks_rental_prices.csv`) | **1,790** / 1,790 *(out of 7,691 total)* | Uploaded **2024-10-30** (MagicBricks Oct 2024; no per-row date) | `house_type`, `locality`, `city`, `area`, `beds`, `bathrooms`, `balconies`, `furnishing`, `area_rate`, `rent` (10 cols) | **Apache 2.0** *(also MIT mirror at `pranavshinde36`)* | **Best recent nominal ₹ rents:** Whitefield 2BHK median = ₹42,000 (`n=18`), Koramangala = ₹41,000 (`n=10`). **Sparsity issue:** Sliced by BHK, only **0** raw localities (1BHK), **1** (2BHK), and **3** (3BHK) reach `n >= 15` before normalization (~5–12 after mapping societies/sub-localities). |
| **5. `hiflatmate/bengaluru-room-and-flat-rents-by-locality-2026`** | 354 summary rows | `2026-11-20` to `2026-11-30` | `area`, `kind`, `places`, `rent_n`, `rent_median_inr`, `rent_p25_inr`, `rent_p75_inr`, etc. (25 cols) | **CC BY 4.0** | **Not usable as primary listing dataset:** Pre-aggregated mostly for single shared rooms (`room_in_shared_flat`); lacks `area` (sq ft) and `furnishing`; 289/354 rows suppress `rent_median_inr`. |

### 2.2 Audited & Rejected Datasets (Rule 3 & Rule 4 Compliance)
During discovery, we also inspected and **explicitly rejected** the following Kaggle datasets:
- **`sayeedmohammad/house-rent-in-indian-cities-and-localities` (5,887 "Bangalore" rows):** **Fabricated/relabeled geography.** Contains Brazilian `houses_to_rent` records (`animal_allowance = "not acept"`, `association_tax`, `fire_insurance`) relabeled with Indian city/locality names.
- **`srinivassateesh/housing-rent-india` (1.05M rows) & `chaitanyapamarthi/10-million-house-rent-data-of-40-cities`:** **Synthetic** randomly generated / expanded floating-point data.
- **`suhaibvbm/bangalore-rental-data-2025` (5,210 rows):** Unstructured OLX HTML/markdown dump, `License: Unknown`, mixes Mysuru and other cities.
- **`yamengoel/bangalore-housing-rent` (17,197 rows):** `License: Unknown` and lacks a `furnishing` column (required for MVP search).

### 2.3 Dataset Recommendation & Handling the Vintage vs. Sample-Size Trade-off

**Why we must NOT blindly pool 2021 and 2024 listings into one unweighted median:**  
Between Q2 2021 (`saisaathvik`, COVID dip) and Oct 2024 (`pranayjagtap06`, post-RTO surge), nominal asking rents in Bengaluru tech corridors roughly doubled (e.g., Whitefield 2 BHK median rose from ₹20,000 to ₹42,000). Pooling 14,203 rows from 2021 with 1,790 rows from 2024 into a single median creates **composition bias**: localities well-represented in the 2024 file appear artificially twice as expensive as localities dominated by 2021 rows.

**Recommended Strategy (Dual-Cohort Architecture, Zero Fabrication):**
1. **Ingest both permissive, verified datasets** into PostgreSQL under distinct `dataset_id` records with full provenance (`license`, `snapshot_date`, `source_url`):
   - **`makaan_2021` (`saisaathvik`, CC0 Public Domain, 14,203 unique BLR rows):** Default cohort for **Broad Neighborhood Ranking** because it provides **59–92+ high/medium-confidence (`n >= 15`) localities per BHK**, enabling reliable spatial comparisons, furnishing filters, and rent distributions.
   - **`magicbricks_2024` (`pranayjagtap06`, Apache 2.0, 1,790 BLR rows):** Available via an explicit **"Dataset Cohort" toggle** (`2024 Recent Snapshot — 1,790 listings` vs. `2021 Deep Coverage — 14,203 listings`) AND surfaced automatically on every **Locality Detail page** as a *"2024 Market Check"* side-by-side indicator whenever that locality has 2024 listings.
2. **UI Honesty (Rule 6):** Every search result header and card prominently displays the active dataset's snapshot date (e.g., *"Asking rents from Oct 2024 MagicBricks snapshot"* or *"Asking rents from Jun 2021 Makaan snapshot — relative locality value remains informative, but nominal ₹ rents have risen since 2021"*), sample size `n`, and confidence badge.

*(Decision Check #1 at end of document: Confirm whether you want `magicbricks_2024` or `makaan_2021` selected as the default landing cohort in the UI.)*

---

## 3. Repository & Folder Structure

```text
blr-rent-finder/
├── docker-compose.yml              # PostgreSQL 16 + PostGIS 3.4, FastAPI backend, Next.js frontend
├── .env.example                    # Committed template (DB URL, ORS_API_KEY, NEXT_PUBLIC_API_URL, etc.)
├── .gitignore
├── pyproject.toml                  # Python 3.11+, dependencies (fastapi, sqlalchemy, psycopg, pandas, geopandas, httpx, pydantic-settings, pytest)
├── README.md                       # <10-minute setup, architecture, data refresh, limitations, roadmap
├── docs/
│   ├── spec.md                     # This product & technical specification
│   └── deployment.md               # Low-cost/free cloud deployment & data refresh runbook (M6)
├── data/
│   ├── raw/                        # Git-ignored downloaded Kaggle archives/CSVs
│   ├── reference/                  # Committed static reference maps:
│   │   ├── locality_aliases.json   # Deterministic raw-string -> canonical Bengaluru locality mapping
│   │   ├── workplaces.json         # 5 canonical tech hub coordinates & metadata
│   │   └── locality_centroids_seed.json # Verified fallback centroids within Bengaluru bbox
│   └── cache/                      # Git-ignored API response caches (Overpass & ORS/OSRM) for idempotent reruns
├── src/
│   ├── config.py                   # Pydantic BaseSettings (.env loading, default scoring weights, bbox constants)
│   ├── db/
│   │   ├── session.py              # SQLAlchemy 2.0 engine & session management
│   │   ├── models.py               # ORM + GeoAlchemy2 PostGIS models
│   │   └── schema.sql              # Idempotent DDL + PostGIS extension + indexes
│   ├── scoring/
│   │   └── value_score.py          # Pure, side-effect-free Value Score & confidence tier engine + plain-text explainer
│   ├── pipeline/
│   │   ├── cli.py                  # `python -m src.pipeline.cli run --all` (idempotent orchestrator)
│   │   ├── ingest.py               # Kaggle download / local CSV verification & SHA256 checksums
│   │   ├── clean.py                # Locality normalization, Lakh-price fix, BHK/RK parsing, outlier rules, dedup + drop logging
│   │   ├── load.py                 # Upsert listings & rebuild `locality_rent_stats` atomically
│   │   └── enrich/
│   │       ├── geocoder.py         # OSM Nominatim / Overpass place centroids + bbox validation + disk cache
│   │       ├── osm_amenities.py    # Batched Bengaluru Overpass POI & operational Namma Metro ingestion
│   │       └── routing.py          # OpenRouteService Matrix API / OSRM Table API commute builder + cache
│   └── api/
│       ├── main.py                 # FastAPI app, CORS, structured error handlers, lifespan health check
│       ├── dependencies.py         # DB session & config injection
│       ├── schemas.py              # Pydantic v2 request/response schemas & validation
│       └── routes/
│           ├── search.py           # GET /api/v1/search
│           ├── localities.py       # GET /api/v1/localities/{slug}
│           ├── workplaces.py       # GET /api/v1/workplaces
│           └── methodology.py      # GET /api/v1/methodology & GET /api/v1/health
├── tests/
│   ├── conftest.py                 # Clearly labeled test fixtures (isolated from production data)
│   ├── test_cleaning.py            # Unit tests for Lakh conversion, dedup, locality aliases, outlier rejection
│   ├── test_data_quality.py        # Post-load invariants (no negative rents, valid BLR bbox, stats consistency)
│   ├── test_scoring.py             # Value Score math, weight normalization, <15 confidence ordering, missing amenities
│   └── test_api.py                 # FastAPI TestClient endpoint & edge-case validation tests
└── frontend/
    ├── Dockerfile
    ├── package.json                # Next.js (App Router), TypeScript, Tailwind CSS, maplibre-gl, recharts, lucide-react
    ├── tsconfig.json
    └── src/
        ├── app/
        │   ├── layout.tsx          # Global nav, dataset vintage banner, footer disclaimer
        │   ├── page.tsx            # Main Search + Priority Sliders + Split Ranked List / Map View
        │   ├── localities/[slug]/page.tsx # Locality Detail Page
        │   └── methodology/page.tsx       # Data sources, formula, confidence rules & limitations
        ├── components/
        │   ├── SearchForm.tsx
        │   ├── PrioritySliders.tsx
        │   ├── LocalityCard.tsx
        │   ├── ConfidenceBadge.tsx
        │   ├── RentMap.tsx         # MapLibre GL JS interactive map + custom workplace pin picker
        │   ├── RentDistributionChart.tsx
        │   └── AmenityBreakdownChart.tsx
        └── lib/
            ├── api.ts              # Typed fetch client & structured error handling
            ├── scoringClient.ts    # Mirrors `value_score.py` for 0ms slider responsiveness
            └── types.ts            # Shared TypeScript interfaces matching FastAPI OpenAPI schemas
```

---

## 4. System Architecture

```mermaid
flowchart TD
    subgraph Sources["Free Open Data Sources"]
        KAG["Kaggle Open Datasets\n(saisaathvik CC0 + pranayjagtap06 Apache 2.0)"]
        OSM["OpenStreetMap Overpass API\n(Bengaluru POIs + Operational Metro)"]
        ROUT["OpenRouteService Matrix API\n(or OSRM Table API Fallback)"]
    end

    subgraph Pipeline["Idempotent Data Pipeline (src/pipeline)"]
        ING["1. Ingest & Checksum"]
        CLN["2. Clean, Normalize & Deduplicate\n(Logs exact drop reasons)"]
        ENR["3. Spatial Enrichment\n(Disk-cached JSON + PostGIS ST_DWithin)"]
        AGG["4. Upsert & Pre-aggregate\nlocality_rent_stats"]
    end

    subgraph DB["PostgreSQL 16 + PostGIS 3.4"]
        TBL_L[("listings &\ndatasets")]
        TBL_S[("locality_rent_stats &\nlocalities")]
        TBL_E[("locality_amenities,\nmetro_stations, commute_matrix")]
    end

    subgraph Backend["FastAPI Backend (src/api)"]
        API["REST Endpoints (/api/v1/*)"]
        SCR["Scoring Engine (src/scoring/value_score.py)"]
    end

    subgraph UI["Next.js + TypeScript Frontend (frontend/)"]
        SEARCH["Search & Priority Sliders"]
        MAP["MapLibre GL Map"]
        DETAIL["Locality Detail & Recharts"]
        METH["Methodology Page"]
    end

    KAG --> ING --> CLN --> AGG
    OSM --> ENR
    ROUT --> ENR
    ENR --> TBL_E
    AGG --> TBL_L & TBL_S
    TBL_L & TBL_S & TBL_E --> API
    SCR <--> API
    API <--> SEARCH & MAP & DETAIL & METH
```

---

## 5. Database Schema (PostgreSQL 16 + PostGIS 3.4)

We enable `CREATE EXTENSION IF NOT EXISTS postgis;` so geodesic radius queries (`ST_DWithin` in meters) and nearest-station queries (`<->` KNN index) execute natively with `GIST` spatial indexes.

### 5.1 Core Tables

#### 1. `datasets`
Tracks data provenance, age, license, and cleaning audit metrics.
- `id` `SERIAL PRIMARY KEY`
- `slug` `VARCHAR(50) UNIQUE NOT NULL` (e.g., `'magicbricks_2024'`, `'makaan_2021'`)
- `title` `TEXT NOT NULL`
- `source_url` `TEXT NOT NULL`
- `license` `VARCHAR(100) NOT NULL`
- `snapshot_date` `DATE NOT NULL` (displayed in UI as data age)
- `is_default` `BOOLEAN NOT NULL DEFAULT FALSE`
- `raw_row_count` `INTEGER NOT NULL`
- `cleaned_row_count` `INTEGER NOT NULL`
- `dropped_breakdown` `JSONB NOT NULL` (e.g., `{"exact_duplicates": 9337, "non_residential_or_rk": 1023, "outlier_rent_per_sqft": 84, "unmapped_locality": 41}`)
- `loaded_at` `TIMESTAMPTZ NOT NULL DEFAULT NOW()`

#### 2. `metro_stations`
Operational Namma Metro stations (Purple, Green, Yellow, and operational Pink Line elevated stations; excludes `construction`/`proposed` tags).
- `id` `SERIAL PRIMARY KEY`
- `osm_id` `BIGINT UNIQUE NOT NULL`
- `name` `VARCHAR(120) NOT NULL`
- `line` `VARCHAR(50)` (e.g., `'Purple'`, `'Green'`, `'Yellow'`, `'Pink'`)
- `geom` `GEOGRAPHY(POINT, 4326) NOT NULL` — `GIST` indexed
- `fetched_at` `TIMESTAMPTZ NOT NULL DEFAULT NOW()`

#### 3. `localities`
Canonical Bengaluru neighborhoods.
- `id` `SERIAL PRIMARY KEY`
- `slug` `VARCHAR(100) UNIQUE NOT NULL` (e.g., `'whitefield'`, `'hsr-layout'`, `'electronic-city'`)
- `name` `VARCHAR(120) UNIQUE NOT NULL`
- `zone` `VARCHAR(40)` (`'East'`, `'South'`, `'North'`, `'West'`, `'Central'`)
- `centroid` `GEOGRAPHY(POINT, 4326) NOT NULL` — `GIST` indexed; constrained to Bengaluru bounding box (`lat BETWEEN 12.70 AND 13.25`, `lng BETWEEN 77.35 AND 77.85`)
- `geocode_source` `VARCHAR(40) NOT NULL` (`'osm_place'`, `'nominatim'`, `'seed_verified'`)
- `nearest_metro_id` `INTEGER REFERENCES metro_stations(id)`
- `nearest_metro_km` `NUMERIC(6, 2)` (geodesic distance via `ST_Distance`)
- `updated_at` `TIMESTAMPTZ NOT NULL DEFAULT NOW()`

#### 4. `locality_aliases`
Deterministic lookup table mapping raw listing locality strings to canonical `localities.id`.
- `raw_name_normalized` `VARCHAR(200) PRIMARY KEY` (lowercased, punctuation-stripped)
- `locality_id` `INTEGER NOT NULL REFERENCES localities(id) ON DELETE CASCADE`

#### 5. `listings`
Cleaned, deduplicated individual asking-rent listings.
- `id` `BIGSERIAL PRIMARY KEY`
- `dataset_id` `INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE`
- `record_hash` `CHAR(64) UNIQUE NOT NULL` (SHA-256 of canonicalized source fields for idempotent `ON CONFLICT DO UPDATE`)
- `locality_id` `INTEGER NOT NULL REFERENCES localities(id)`
- `raw_locality` `TEXT NOT NULL`
- `bhk` `SMALLINT NOT NULL CHECK (bhk BETWEEN 1 AND 6)`
- `rent_inr` `NUMERIC(10, 2) NOT NULL CHECK (rent_inr > 0)`
- `area_sqft` `NUMERIC(10, 2) NOT NULL CHECK (area_sqft > 0)`
- `rent_per_sqft` `NUMERIC(8, 2) NOT NULL CHECK (rent_per_sqft > 0)`
- `furnishing` `VARCHAR(20) NOT NULL CHECK (furnishing IN ('Unfurnished', 'Semi-Furnished', 'Furnished'))`
- `property_type` `VARCHAR(50)`
- `posted_on` `DATE NULL`
- **Indexes:** `idx_listings_dataset_locality_bhk (dataset_id, locality_id, bhk, furnishing)`

#### 6. `locality_rent_stats`
Pre-computed distribution summary per `(dataset_id, locality_id, bhk, furnishing_filter)` where `furnishing_filter` is `'any'`, `'Unfurnished'`, `'Semi-Furnished'`, or `'Furnished'`.
- `dataset_id` `INTEGER NOT NULL REFERENCES datasets(id) ON DELETE CASCADE`
- `locality_id` `INTEGER NOT NULL REFERENCES localities(id) ON DELETE CASCADE`
- `bhk` `SMALLINT NOT NULL`
- `furnishing_filter` `VARCHAR(20) NOT NULL`
- `listing_count` `INTEGER NOT NULL`
- `median_rent` `NUMERIC(10, 2) NOT NULL`
- `p10_rent` `NUMERIC(10, 2) NOT NULL`
- `p25_rent` `NUMERIC(10, 2) NOT NULL`
- `p75_rent` `NUMERIC(10, 2) NOT NULL`
- `p90_rent` `NUMERIC(10, 2) NOT NULL`
- `median_area_sqft` `NUMERIC(10, 2) NOT NULL`
- `median_rent_per_sqft` `NUMERIC(8, 2) NOT NULL`
- `p25_rent_per_sqft` `NUMERIC(8, 2) NOT NULL`
- `p75_rent_per_sqft` `NUMERIC(8, 2) NOT NULL`
- `confidence` `VARCHAR(15) NOT NULL CHECK (confidence IN ('high', 'medium', 'low', 'insufficient'))`
- `PRIMARY KEY (dataset_id, locality_id, bhk, furnishing_filter)`

#### 7. `osm_pois` & `locality_amenities`
- `osm_pois`: Raw cached OpenStreetMap points/polygons (`osm_id`, `category`, `subcategory`, `name`, `geom GEOGRAPHY(POINT, 4326)` with `GIST` index).
- `locality_amenities`: 1-to-1 with `localities` storing 1.5 km geodesic radius counts (`groceries_count`, `healthcare_count`, `restaurants_cafes_count`, `parks_fitness_count`, `banks_transit_count`, `total_pois`, `raw_amenity_score NUMERIC(8, 4)`, `enriched_at TIMESTAMPTZ`).

#### 8. `workplaces` & `commute_matrix`
- `workplaces`: `id`, `slug` (`'whitefield'`, `'manyata-tech-park'`, `'electronic-city'`, `'orr-bellandur'`, `'koramangala'`), `name`, `geom GEOGRAPHY(POINT, 4326)`.
- `commute_matrix`: `locality_id`, `workplace_id`, `distance_km NUMERIC(6, 2)`, `duration_min NUMERIC(6, 1)`, `routing_source VARCHAR(30)` (`'openrouteservice'`, `'osrm'`), `fetched_at TIMESTAMPTZ`, `PRIMARY KEY (locality_id, workplace_id)`.

#### 9. `pipeline_runs`
Audit table recording every pipeline execution (`id UUID`, `started_at`, `finished_at`, `status`, `summary JSONB`).

---

## 6. Data Pipeline & Spatial Enrichment Design

### 6.1 Cleaning & Outlier Rules (M2)
Every dropped or transformed row is counted by reason and written to `datasets.dropped_breakdown` and structured pipeline logs:
1. **Exact Deduplication:** Drop exact duplicate rows before aggregation (removes 9,337 duplicates in `saisaathvik`).
2. **Layout Filtering:** Keep residential `BHK` units (`1`, `2`, `3` for MVP search; `4+` stored or logged separately). Exclude `1 RK` studio rooms (`1,023` rows in `saisaathvik`) from `1 BHK` so tiny 250 sq ft rooms do not skew 1 BHK apartment medians.
3. **Lakh-Encoded Price Repair (`saisaathvik`):** In `Bangalore_rent.csv`, 252 high-end listings exported from Makaan store Lakhed decimals (`price < 100` such as `2.5` for 5,121 sq ft 4 BHKs). Rule: if `0.8 <= price <= 20.0` and `area_sqft >= 1000` and `bhk >= 2`, convert `rent_inr = price * 100_000` and log as `repaired_lakh_price`; if `price < 2000` otherwise, drop as `corrupt_price`.
4. **Physical & Market Plausibility Bounds (Bengaluru Residential):**
   - `area_sqft`: must be `200 <= area_sqft <= 8,000` (and `area_sqft >= 180 * bhk`).
   - `rent_inr`: must be `3,500 <= rent_inr <= 500,000`.
   - `rent_per_sqft`: must be `5.0 <= rent_per_sqft <= 150.0` INR/sq ft (catches typos like ₹15,00,000/month for a 1,000 sq ft flat or 10,000 sq ft entered for a 1 BHK).
5. **Locality Name Normalization:** Strip noise prefixes/suffixes (`"Bangalore"`, `"Bengaluru"`, `"Near ..."`, society prefixes), unify spelling/phase variants (`"Indira Nagar"` → `"Indiranagar"`, `"Electronic City Phase II"` / `"Phase 1"` → `"Electronic City"` or keep distinct major phases only where OSM centroids are distinct >2.5 km — see Section 10 Decision #2), and reject unmappable junk strings (e.g., `"null"`, `"Bangalore"`, broker phone numbers).

### 6.2 Why Budget Filtering Uses Locality Medians (Avoiding Truncation Bias)
If a user searches `2 BHK` with max budget `₹25,000`, filtering *individual listings* `<= ₹25,000` before computing medians would take an expensive locality like Indiranagar (true median ₹41,000), isolate its 3 cheapest outlier listings (₹22,000), report Indiranagar's "median rent" as ₹22,000, and rank it near the top!  
To prevent **survivorship/truncation bias**:
- Locality statistics (`median_rent`, `median_rent_per_sqft`, `p25_rent`, `p75_rent`, `listing_count`) are always computed over the **full untruncated `(dataset, locality, bhk, furnishing)` cohort**.
- A search with `[min_rent, max_rent]` returns localities whose **untruncated `median_rent` falls within `[min_rent, max_rent]`** (plus we include `listings_in_budget_count` so users see how many individual listings fell inside their exact range).

### 6.3 Rate-Limit-Friendly Spatial Enrichment (M3)
1. **OSM Overpass (2 Regional Queries Instead of 300+ Per-Locality Queries):**
   - Query 1 fetches all operational Namma Metro stations inside Greater Bengaluru (`12.75,77.40,13.20,77.85`), explicitly excluding `[construction]` and `[proposed]` tags.
   - Query 2 fetches all target amenity nodes/ways/relations across Greater Bengaluru in a single regional pass, cached to `data/cache/osm/bengaluru_pois.json`.
   - PostGIS `ST_DWithin(locality.centroid, poi.geom, 1500)` computes exact 1.5 km counts locally in milliseconds with zero Overpass rate-limit risk.
2. **Commute Matrix (ORS Primary + OSRM Zero-Key Fallback):**
   - **With `ORS_API_KEY`:** OpenRouteService `/v2/matrix/driving-car` resolves up to 3,500 pairs per call (`~250 localities × 5 workplaces = 1,250 pairs` = **1 HTTP request**), cached in `data/cache/routing/` and `commute_matrix`.
   - **Without `ORS_API_KEY` (Out-of-the-Box Local Setup):** Falls back to OSRM Table API (`/table/v1/driving`, chunked politely at 50 origins/request with `1.5s` delay + disk cache) or optional local OSRM container.
   - **Custom Workplace Coordinates at Runtime:** Queries 1-to-N matrix for rounded `(lat_3dp, lng_3dp)` grid cells (cached in PostgreSQL so repeat searches don't re-hit external APIs), with graceful road-circuity fallback (`haversine_km * 1.35` at `22 km/h` urban average, explicitly flagged `"routing_mode": "estimated_fallback"`) if external routing is unreachable.

---

## 7. Value Score Formula & Confidence Specification

All scoring lives in `src/scoring/value_score.py` and is documented verbatim on `/methodology`.

### 7.1 Sub-Score Normalization ($[0, 1]$)
To ensure scores have stable city-wide meaning (even if a strict budget filter returns only 3 localities), `rent_per_sqft` and `amenity` sub-scores are normalized against **Bengaluru-wide $P_5$ and $P_{95}$ bounds** for the active `(dataset_id, bhk)` cohort:

1. **Rent Efficiency ($S_{\text{rent}}$ — lower `median_rent_per_sqft` is better):**
   $$S_{\text{rent}}(i) = \text{clamp}_{[0,1]}\left(1 - \frac{\text{rps}_i - P_5(\text{rps})}{P_{95}(\text{rps}) - P_5(\text{rps})}\right)$$

2. **Commute Score ($S_{\text{commute}}$ — lower travel duration $t_i$ in minutes is better):**
   $$S_{\text{commute}}(i) = \text{clamp}_{[0,1]}\left(1 - \frac{t_i - 5}{90 - 5}\right)$$

3. **Amenity Score ($S_{\text{amenity}}$ — higher 1.5 km category-balanced density is better):**
   Log-damping prevents 150 restaurants from masking zero hospitals or grocery stores:
   $$A_i = 0.25\ln(1 + c_{\text{grocery}}) + 0.25\ln(1 + c_{\text{health}}) + 0.20\ln(1 + c_{\text{food}}) + 0.15\ln(1 + c_{\text{parks}}) + 0.15\ln(1 + c_{\text{transit\_bank}})$$
   $$S_{\text{amenity}}(i) = \text{clamp}_{[0,1]}\left(\frac{A_i - P_5(A)}{P_{95}(A) - P_5(A)}\right)$$

4. **Metro Access Score ($S_{\text{metro}}$ — closer operational metro distance $d_i$ in km is better):**
   $$S_{\text{metro}}(i) = \text{clamp}_{[0,1]}\left(1 - \frac{d_i - 0.3}{8.0 - 0.3}\right)$$
   *(Stations within 300 m walk score `1.0`; ≥ 8.0 km away score `0.0`.)*

### 7.2 Weighted Composite Score ($[0, 100]$)
Default weights in `src/config.py`:
- `w_rent = 0.35`, `w_commute = 0.35`, `w_amenity = 0.15`, `w_metro = 0.15`

For any non-zero user priority vector $\mathbf{w} = (w_{\text{rent}}, w_{\text{commute}}, w_{\text{amenity}}, w_{\text{metro}}) \ge 0$:
$$\hat{w}_k = \frac{w_k}{\sum_j w_j}, \qquad \text{ValueScore}(i) = \text{round}\left(100 \times \sum_k \hat{w}_k S_k(i),\; 1\right)$$
*(Missing-data edge case: if `locality_amenities` is missing for a locality, `amenity_available = false` is flagged on the response, `w_amenity` is redistributed proportionally across available dimensions, and a warning note is attached.)*

### 7.3 Sample-Size Confidence Tiers & Ranking Rule
| Tier | Sample Size (`listing_count`) | Ranking & UI Behavior |
| :--- | :--- | :--- |
| **`high`** | `n >= 30` | Ranked in primary tier (`tier = 1`); green `"High confidence (n listings)"` badge. |
| **`medium`** | `15 <= n <= 29` | Ranked in primary tier (`tier = 1`); neutral/blue `"Medium confidence (n listings)"` badge. |
| **`low`** | `3 <= n <= 14` | **Never ranked above `n >= 15` localities** (`tier = 2`, sorted below primary tier or under explicit Low-Confidence divider); amber `"Low confidence — thin sample (n listings)"` warning badge. |
| **`insufficient`** | `n < 3` | Excluded from ranked results (`1–2` listings cannot form a meaningful distribution). |

Deterministic sort key: `(is_sufficient_sample DESC, value_score DESC, listing_count DESC, slug ASC)`.

---

## 8. REST API Design (`/api/v1`)

All endpoints return JSON, validate query/path parameters via Pydantic v2, and use a consistent error envelope:
```json
{
  "error": {
    "code": "INVALID_BUDGET_RANGE",
    "message": "min_rent (45000) cannot be greater than max_rent (30000).",
    "details": {}
  }
}
```

### 8.1 `GET /api/v1/workplaces`
Returns the 5 preset Bengaluru workplaces (coordinates, corridor description) plus supported custom-pin bounding box limits.

### 8.2 `GET /api/v1/search`
**Query Parameters:**
- `workplace` (`string`, optional): Preset slug (`whitefield`, `manyata-tech-park`, `electronic-city`, `orr-bellandur`, `koramangala`). Required unless `custom_lat` & `custom_lng` are provided.
- `custom_lat`, `custom_lng` (`float`, optional): Custom workplace inside Bengaluru bbox (`12.70..13.25`, `77.35..77.85`).
- `bhk` (`int`, required): `1`, `2`, or `3`.
- `min_rent` (`int`, default `0`), `max_rent` (`int`, default `200000`).
- `furnishing` (`string`, default `'any'`): `'any' | 'Unfurnished' | 'Semi-Furnished' | 'Furnished'`.
- `dataset` (`string`, optional): Defaults to configured default cohort (`magicbricks_2024` or `makaan_2021`).
- `w_rent`, `w_commute`, `w_amenity`, `w_metro` (`float`, `0..100`, optional): Priority weights.
- `include_low_confidence` (`bool`, default `true`): Whether to include `3 <= n < 15` localities below the primary tier.

**Response (`200 OK`):**
- `meta`: active `dataset` metadata (`slug`, `title`, `snapshot_date`, `license`, *"asking rents, not confirmed lease transactions"* notice), resolved `workplace` coordinates, normalized `weights`, `total_matching`, `sufficient_confidence_count`, `low_confidence_count`, `routing_mode`.
- `results`: ordered array of localities, each containing:
  - `slug`, `name`, `zone`, `lat`, `lng`
  - `value_score` (`0..100`), `rank`, `sub_scores` (`rent`, `commute`, `amenity`, `metro` in `0..1`)
  - `rent_stats`: `median_rent`, `p25_rent`, `p75_rent`, `median_rent_per_sqft`, `median_area_sqft`, `listing_count`, `listings_in_budget_count`, `confidence` (`high | medium | low`)
  - `commute`: `duration_min`, `distance_km`, `routing_source`
  - `amenities_summary`: `total_pois_1_5km`, `groceries`, `healthcare`, `restaurants_cafes`, `parks_fitness`, `banks_transit`
  - `metro`: `nearest_station_name`, `nearest_station_line`, `distance_km`

### 8.3 `GET /api/v1/localities/{slug}`
**Query Parameters:** `bhk` (default `2`), `workplace` (optional, for contextual plain-language explanation), `dataset` (optional).  
**Response (`200 OK`):**
- Canonical locality metadata, coordinates, nearest operational metro station.
- Full rent distributions across `1 BHK`, `2 BHK`, `3 BHK` (`P10, P25, P50, P75, P90`, histogram bins, furnishing breakdown) for the active dataset **plus** a cross-check summary from the secondary dataset cohort if available.
- Detailed 1.5 km OSM amenity breakdown + top named landmarks (e.g., hospitals, parks, supermarkets).
- Commute times to **all 5 preset workplaces**.
- **Plain-language explanation** generated deterministically from sub-score percentiles (e.g., *"Ranks #2 for Whitefield 2 BHKs because its median rent per sq ft (₹18.4/sq ft, based on 182 asking listings) is 24% cheaper than nearby hubs while keeping road commute to ~19 minutes (7.8 km), offsetting moderate metro distance (2.1 km to Kadugodi Tree Park station)."*).

### 8.4 `GET /api/v1/methodology` & `GET /api/v1/health`
- `/methodology`: Structured documentation payload (active datasets, snapshot dates, drop statistics from `datasets.dropped_breakdown`, exact normalization percentiles, formula parameters, and known limitations) so the frontend Methodology page displays live pipeline audit numbers rather than hardcoded prose.
- `/health`: Checks PostgreSQL + PostGIS connectivity and verifies data tables are populated.

---

## 9. Frontend UX & Honesty Guardrails

1. **Upfront Data Transparency (Rule 6):**
   - Persistent top context bar showing: **Dataset Vintage** (e.g., `Jun 2021` or `Oct 2024`), **Source & License**, and a clear callout: *"All rent figures represent listed asking rents (excluding maintenance & security deposit), not closed lease contracts."*
   - Commute durations are labeled *"Baseline road time (non-peak)"* with an explicit note on Bengaluru peak-hour congestion variability.
2. **Instant Priority Sliders:**
   - Four sliders (`Rent Value`, `Short Commute`, `Walkable Amenities`, `Metro Proximity`) recompute scores client-side in `< 2 ms` using the exact sub-scores returned by `/api/v1/search`, preserving the two-tier (`n >= 15` above `n < 15`) ordering rule.
3. **Graceful Empty, Loading & Error States (Rule 7):**
   - Skeleton loaders for cards and map.
   - Sensible empty state when budget is too restrictive (e.g., *"No localities have a 2 BHK median rent below ₹8,000/month. The lowest 2 BHK locality median in this dataset is ₹11,500 — click to widen budget."*).
   - Responsive mobile layout (tabbed toggle between Ranked List and Map View on screens `< 1024px`; side-by-side split view on desktop).

---

## 10. Implementation Plan (Milestones M2–M6)

| Milestone | Scope & Deliverables | Verification Gate |
| :--- | :--- | :--- |
| **M2 — Data Pipeline** | `pyproject.toml`, Docker Compose Postgres+PostGIS, schema DDL, Kaggle download/ingest, cleaning & Lakh-price repair, locality alias map, deduplication, drop-reason audit logging, atomic load + `locality_rent_stats`, `pytest` cleaning & data-quality suite. | Stop, show pipeline CLI run output, row drop breakdown, DB table counts, and passing `pytest` report. |
| **M3 — Spatial Enrichment** | Locality centroid geocoding + Bengaluru bbox verification, regional Overpass POI + operational Namma Metro ingestion, ORS Matrix / OSRM Table commute calculation for all 5 workplaces, persistent disk/DB caching, enrichment tests. | Stop, show cache hit/miss behavior on rerun, metro/amenity/commute coverage stats, and `pytest` results. |
| **M4 — Backend API** | `src/scoring/value_score.py` + unit tests (low sample sizes, missing amenities, zero weights, extreme budgets), FastAPI `/search`, `/localities/{slug}`, `/workplaces`, `/methodology`, `/health`, API integration tests. | Stop, show `curl`/OpenAPI examples, latency, and full `pytest` suite results. |
| **M5 — Frontend** | Next.js + TypeScript + Tailwind app: Search form, live Priority Sliders, Confidence badges, MapLibre GL map (with custom workplace pin), Locality Detail page (Recharts distributions + plain-English explanation), Methodology page, mobile responsiveness, empty/error states. | Stop, show running app walkthrough, build/typecheck output, and responsive checks. |
| **M6 — Quality & Deployment** | Full `docker-compose up --build` orchestration, DB index/query performance pass, end-to-end smoke tests, `docs/deployment.md` (free/low-cost hosting + data refresh guide), comprehensive `README.md` (<10 min setup). | Final verification & handoff. |

---

## 11. Open Questions & Decisions for Your Approval (Before M2)

Before I write any application code in M2, please review this spec and let me know your preferences on these three decisions:

1. **Default Dataset Cohort (`makaan_2021` vs. `magicbricks_2024`):**
   - **Option 1A (Recommended):** Load **both** open datasets (`saisaathvik` CC0 Public Domain with **14,203 unique BLR rows** from Jun 2021 + `pranayjagtap06` Apache 2.0 with **1,790 BLR rows** from Oct 2024) as separate selectable cohorts, defaulting to **`makaan_2021`** so searches have rich statistical power (**59–92 localities with `n >= 15` per BHK**), while prominently displaying the Jun 2021 vintage warning AND showing Oct 2024 MagicBricks medians side-by-side where available (plus a 1-click toggle to search the Oct 2024 dataset directly).
   - **Option 1B:** Same dual-dataset setup, but default the search UI to **`magicbricks_2024`** (realistic recent ₹ asking rents, accepting honestly that most localities will carry `Low Confidence (n < 15)` badges when filtered by BHK).
   - **Option 1C:** Load only a single dataset of your choice.

2. **Sub-Locality Granularity in Normalization:**
   - Should major distinct phases/sectors > 2.5 km apart (e.g., *Electronic City Phase 1* vs. *Electronic City Phase 2*, *JP Nagar Phase 1* vs. *JP Nagar Phase 7*) remain separate localities if they have distinct centroids, or should sub-phases be rolled up into parent neighborhoods (*Electronic City*, *JP Nagar*) to maximize sample size per locality? *(Recommendation: Roll up minor stages/blocks/societies into canonical parent neighborhoods, keeping only geographically distinct hubs >3 km apart separate if both have sufficient listings.)*

3. **Routing Provider for Local Dev:**
   - I plan to support `ORS_API_KEY` (OpenRouteService free tier — 1 Matrix call for all localities) in `.env` **with an automatic zero-key fallback to OSRM Table API** (cached to disk) so the project works immediately out of the box even without signing up for an API key. Does that work for you?
