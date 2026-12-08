# RentScope BLR

**Live Demo:** https://rent-scope1.vercel.app/ · **API Docs:** https://rentscope-blr-api.onrender.com/docs

A public, explainable neighborhood and rental decision website for anyone looking to rent in Bengaluru. Built so a first-time visitor with zero data background can find trustworthy neighborhood options, understand daily walkability/commutes, and compare 2–3 areas side by side in under 30 seconds.

> **Data Honesty & Transparency Notice:** All rent figures represent **listed asking rents from public listings** (excluding monthly maintenance and security deposits), never closed lease contracts or synthetic rows. Commutes represent **baseline non-peak driving durations** via OSRM / OpenRouteService. Areas with fewer than `15` listings display a **Limited data** badge and never outrank high-confidence neighborhoods.

---

## Screenshots

### Home & Quick Search (`/`)
![RentScope BLR Home Search](docs/screenshots/home.png)

### Ranked Results, Priority Sliders & Interactive Map (`/results`)
![Ranked Results with Filters, Priority Sliders, and Map](docs/screenshots/results.png)

### Amenities Explorer Map (`/map` — Clustered OSM Layers + 1 km / 2 km Rings)
![Amenities Explorer Map centered on Indiranagar](docs/screenshots/map.png)

### Locality Breakdown & Data-Driven Tradeoffs (`/localities/[slug]`)
![Locality Detail Page with Good For / Watch Out For and Rent Breakdown](docs/screenshots/locality.png)

### Side-by-Side Neighborhood Compare (`/compare`)
![Compare 3 Neighborhoods Side by Side](docs/screenshots/compare.png)

---

## Key Features

- **Under-30-Second Search (`/` & `/results`):**
  - Typo-tolerant autocomplete (`"Kormangala"` → `"Koramangala"`, `"Ecity"` → `"Electronic City"`) across 5 preset tech hubs (`Whitefield`, `ORR / Bellandur`, `Manyata Tech Park`, `Electronic City`, `Koramangala`) and 246 searchable Bengaluru localities.
  - Plain-language filters (Budget slider, BHK chips, Furnishing, Max Commute limit, `Must be near Metro ≤ 2 km`, Dataset Cohort toggle) with removable active filter tags and shareable URLs.
  - Real-time `"What matters most?"` priority sliders + presets (`Balanced`, `Save money`, `Short commute`, `Lively area`) that re-rank in client state with `0 ms` latency.
  - Actionable empty states computing exact counterfactual unlock counts (e.g., *"Widen budget to ₹13,000/mo → unlocks 2 localities"*).
- **Amenities Explorer (`/map`):**
  - Full-screen clustered MapLibre map using locally cached OpenStreetMap snapshots (never calls Overpass live on page views).
  - Toggleable layers for **Hospitals & Clinics**, **Supermarkets & Groceries**, **Restaurants & Cafes**, **Gyms & Fitness**, **Parks & Gardens**, **Schools**, and **Operational Namma Metro Stations**.
  - Geodesic `1 km` and `2 km` rings around any selected locality alongside exact `1 km` count, `2 km` count, nearest mapped amenity distance, and honest sparse-OSM coverage notices.
- **Deep Locality Breakdown (`/localities/[slug]`):**
  - Asking rent percentiles (`P25`–`P75` + histogram), furnishing breakdown, `1 km`/`2 km` amenity table, nearest metro, commute matrix to all 5 tech hubs, and deterministic **Good for / Watch out for** takeaways generated strictly from database numbers.
- **Side-by-Side Comparison (`/compare`):**
  - Shortlist up to 3 localities from search cards or via fuzzy search, compare them across rent, rent per sq ft, commute, metro, and `1 km` essentials with colorblind-safe (`★` + blue/teal/amber Okabe-Ito-inspired) highlights.
- **Methodology, Privacy & Issue Reporting (`/methodology`):**
  - Full dataset audit tables, plain-language + collapsible formulas, zero-account / zero-cookie privacy guarantee, `sitemap.xml`, and a `Report an issue with this data` workflow persisted to PostgreSQL (`data_feedback`).

---

## Architecture

```text
Kaggle Open Datasets ──┐
(MagicBricks 2024 +    ├─▶ src/pipeline (Python/GeoPandas) ──▶ PostgreSQL 16/17
 Makaan 2021)          │   (clean, dedup, OSM 1km/2km          (cube/earthdistance
OpenStreetMap Overpass ┤    + 1.5km POIs, 88 Metro,             GIST + covering index)
+ Nominatim + OSRM/ORS ┘    schools/parks/gyms, routing)               │
                                                                       ▼
Next.js 15 + Tailwind + MapLibre + Recharts (frontend/) ◀── FastAPI REST API (src/api)
  - Light & Dark mode, accessibility, SEO                    + Pure Scoring (src/scoring)
```

- **Backend REST API (`src/api/`):** FastAPI + Pydantic v2 serving `/api/v1/workplaces`, `/api/v1/search`, `/api/v1/localities/{id_or_slug}`, `/api/v1/amenities/pois`, `/api/v1/amenities/localities`, `/api/v1/compare`, `/api/v1/methodology`, `/api/v1/feedback`, and `/api/v1/health`.
- **Frontend (`frontend/`):** Next.js 15 App Router, TypeScript, Tailwind CSS (Light + Dark mode), MapLibre GL JS (native GeoJSON clustering), Recharts, dynamic per-locality SEO metadata, `sitemap.xml`, and `robots.txt`.

---

## Quick Start (< 10 Minutes)

### Option A: Docker Compose (Recommended)

**Prerequisites:** Docker Desktop (or Docker Engine + Compose v2).

1. **Configure environment:**
   ```bash
   cp .env.example .env
   ```
2. **Start PostgreSQL/PostGIS, FastAPI, and Next.js:**
   ```bash
   docker compose up -d --build
   ```
3. **Populate the database (downloads open datasets, cleans, enriches with OSM/OSRM caches):**
   ```bash
   docker compose --profile pipeline run --rm pipeline
   ```
4. **Open the app:**
   - Web UI: **http://localhost:3000**
   - Amenities Map: **http://localhost:3000/map**
   - API Docs: **http://localhost:8000/docs**

---

### Option B: Local Windows / Python Setup (No Docker Required)

**Prerequisites:** Python 3.11+, Node.js 20+, PostgreSQL 16/17.

1. **Configure environment & install Python dependencies:**
   ```powershell
   copy .env.example .env
   # Update DATABASE_URL in .env to match your local PostgreSQL port/user
   # e.g. postgresql+psycopg://postgres@127.0.0.1:55432/blr_rent_finder

   python -m venv .venv
   .\.venv\Scripts\pip.exe install -e ".[dev]"
   ```
2. **Initialize local PostgreSQL & apply schema (`src/db/schema.sql`):**
   ```powershell
   powershell -ExecutionPolicy Bypass -File .\scripts\dev_db.ps1 start
   ```
3. **Run the data & spatial enrichment pipeline:**
   ```powershell
   .\.venv\Scripts\python.exe -m src.pipeline.cli
   ```
   *(Inspect loaded data anytime via `.\.venv\Scripts\python.exe -m src.pipeline.cli --inspect --bhk 2`)*
4. **Start FastAPI backend:**
   ```powershell
   .\.venv\Scripts\uvicorn.exe src.api.main:app --host 127.0.0.1 --port 8000
   ```
5. **Build & start Next.js frontend:**
   ```powershell
   cd frontend
   npm ci
   npm run build
   npm run start
   ```
6. **Open the app:** **http://localhost:3000**

---

## Data Refresh & Testing

Full deployment, cloud hosting (~$0–$5/mo on Neon/Supabase + Render/Fly + Vercel), and quarterly refresh instructions are in **[docs/deployment.md](docs/deployment.md)**:

- **Refresh rental datasets only (keep cached OSM & commutes):**
  ```powershell
  .\.venv\Scripts\python.exe -m src.pipeline.cli --force-download --skip-enrich
  ```
- **Refresh OpenStreetMap Metro stops, POIs, 1 km/2 km metrics & commutes:**
  ```powershell
  .\.venv\Scripts\python.exe -m src.pipeline.cli --enrich-only --force-download
  ```
- **Zero-network fast reload from disk cache (`data/raw/` & `data/cache/`):**
  ```powershell
  .\.venv\Scripts\python.exe -m src.pipeline.cli
  ```
- **Run full verification suite:**
  ```powershell
  .\.venv\Scripts\pytest.exe -v
  cd frontend; npm run typecheck; npm run build
  ```

---

## Data Sources & Provenance

| Source | Cohort / Usage | License | Coverage & Notes |
| :--- | :--- | :--- | :--- |
| **[Indian Rental Housing Price Dataset](https://www.kaggle.com/datasets/pranayjagtap06/indian-rental-housing-price-dataset)** *(MagicBricks, Oct 2024)* | **`magicbricks_2024` (Default)** | Apache 2.0 | **1,748** cleaned Bengaluru rows (from 1,790 raw). Reflects recent asking rents (~₹35k–₹42k 2BHK in IT hubs); smaller sample counts per locality. |
| **[House Rent Prices of Metropolitan Cities](https://www.kaggle.com/datasets/saisaathvik/house-rent-prices-of-metropolitan-cities-in-india)** *(Makaan, Jun 2021)* | **`makaan_2021` (Cohort Toggle)** | CC0: Public Domain | **13,400** cleaned unique Bengaluru rows (from 23,540 raw; repaired 190 Lakh-encoded rents). High sample depth across 100+ localities; COVID-era nominal ₹ rents. |
| **OpenStreetMap (Overpass + Nominatim)** | **452** localities, **24,515** POIs, **2,712** 1km/2km layer metrics, **88** Metro stations | ODbL | Cached locally (`data/cache/osm`). Excludes under-construction/proposed metro lines (e.g., Blue Line). |
| **OSRM / OpenRouteService** | **2,260** workplace commute pairs + custom office routing | Open / Free Tier | Set `ORS_API_KEY` in `.env` for OpenRouteService; falls back cleanly to cached OSRM Table API. |

---

## Known Limitations

1. **Asking Rents vs. Closed Leases:** Portal asking prices exclude maintenance charges and security deposits and often sit above final negotiated rents.
2. **Cohort Vintage vs. Sample Depth:** The Oct 2024 and Jun 2021 datasets are kept strictly separate so newer and older rent levels never mix into a biased median.
3. **Non-Peak Commutes:** Routing APIs estimate baseline road times without live rush-hour jams (peak travel along ORR, Silk Board, Hebbal, and Whitefield typically takes `1.5×–2.5×` longer).
4. **OpenStreetMap Coverage Variance:** Community mapping density varies between core areas and outer Bengaluru wards (`34` of `452` geocoded localities show fewer than `15` mapped POIs within 2 km and surface a sparse-OSM notice).
5. **Unresolved Peripheral Localities:** Strings outside Greater Bengaluru's bounding box are left unmapped rather than assigned guessed coordinates.
