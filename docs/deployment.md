# Deployment & Data Refresh Guide

This guide covers deploying **BLR Rent Finder** on free or low-cost cloud infrastructure, as well as keeping rental, OpenStreetMap, and commute data fresh.

---

## 1. Free / Low-Cost Cloud Architecture (~$0–$5/month)

Because the data pipeline populates PostgreSQL ahead of time and the FastAPI + Next.js runtime serves pre-aggregated tables + cached routing, the production footprint is very lightweight:

| Component | Recommended Free / Low-Cost Host | Resource Needs |
| :--- | :--- | :--- |
| **PostgreSQL 16+ (`cube` + `earthdistance` or PostGIS)** | **[Neon](https://neon.tech)** (Free tier: 0.5 GB storage) or **[Supabase](https://supabase.com)** (Free tier: 500 MB) | ~50 MB total DB size (15,148 listings + 24,515 OSM POIs + 2,712 layer metrics + indexes) |
| **FastAPI Backend (`Dockerfile.api`)** | **[Render](https://render.com)** (Free Web Service) or **[Fly.io](https://fly.io)** (`shared-cpu-1x`, 512 MB) | ~180 MB RAM idle; stateless |
| **Next.js Frontend (`frontend/`)** | **[Vercel](https://vercel.com)** (Hobby Free Tier) | Root Directory: `frontend/` |

### Step-by-Step Deployment

#### A. Database (Neon or Supabase)
1. Create a PostgreSQL 16+ project on Neon or Supabase.
2. Enable the spatial extensions (`cube` and `earthdistance`, plus `postgis` if desired) by applying [src/db/schema.sql](../src/db/schema.sql):
   ```bash
   psql "$PROD_DATABASE_URL" -f src/db/schema.sql
   ```
3. Run the M2 + M3 pipeline once from your local machine pointing `DATABASE_URL` at the cloud database (it reuses your local `data/raw/` and `data/cache/` directories so OSM/OSRM APIs are not re-hit):
   ```bash
   DATABASE_URL="$PROD_DATABASE_URL" python -m src.pipeline.cli
   ```

#### B. FastAPI Backend (Render / Fly.io / Docker VPS)
1. Deploy using [Dockerfile.api](../Dockerfile.api).
2. Configure environment variables:
   - `DATABASE_URL`: Cloud PostgreSQL connection string (`postgresql+psycopg://...`)
   - `DEFAULT_DATASET_SLUG`: `magicbricks_2024`
   - `ORS_API_KEY`: Optional free OpenRouteService API key (for custom map pin routing; falls back to OSRM if omitted)
   - `CORS_ORIGINS`: Your Vercel frontend URL (e.g., `https://blr-rent-finder.vercel.app`)
3. Set the healthcheck path to `/api/v1/health`.

#### C. Next.js Frontend (Vercel)
1. Import the repository in Vercel and set **Root Directory** to `frontend`.
2. Set environment variables:
   - `NEXT_PUBLIC_API_URL`: `https://<your-backend-host>/api/v1`
   - `INTERNAL_API_URL`: `https://<your-backend-host>/api/v1` *(used by server metadata & `/sitemap.xml`)*
   - `NEXT_PUBLIC_SITE_URL`: `https://<your-frontend-domain>`
3. Deploy — Vercel runs `npm run build` automatically.

### Single-Server Low-Cost Alternative (Hetzner / DigitalOcean $4–$6/mo VPS)
If you prefer self-hosting everything together with Docker Compose:
```bash
cp .env.example .env
# Edit .env with strong POSTGRES_PASSWORD & domain NEXT_PUBLIC_API_URL
docker compose up -d --build
docker compose --profile pipeline run --rm pipeline
```

---

## 2. Data Refresh Runbook

The pipeline in [src/pipeline/cli.py](../src/pipeline/cli.py) is **idempotent and atomic**. You can refresh individual layers without duplicating rows or wiping geocoded coordinates:

### Refresh Rental Datasets Only (No External Geo/Routing Calls)
When new dataset snapshots are added or updated in `DATASET_SPECS` ([src/pipeline/ingest.py](../src/pipeline/ingest.py)):
```bash
python -m src.pipeline.cli --force-download --skip-enrich
```
This re-downloads the Kaggle archives, validates SHA-256 checksums, re-cleans & logs drop statistics, and atomically replaces `listings` and `locality_rent_stats` while preserving existing coordinates, amenities, and commutes.

### Refresh OpenStreetMap Metro Stations, POIs & Commutes
Run quarterly (e.g., when a new Namma Metro extension opens or OSM coverage expands):
```bash
python -m src.pipeline.cli --enrich-only --force-download
```
This refreshes operational Metro stations, geocoded coordinates, all 6 OSM POI categories (including `schools` and split `parks` / `gyms`), pre-computed `1 km` & `2 km` + nearest-distance metrics in `locality_amenity_metrics`, and cached commutes.
- **Rate Limits:**
  - Regional Overpass queries use automatic failover across public mirrors (`lz4.overpass-api.de`, `maps.mail.ru`, `overpass-api.de`, `overpass.kumi.systems`) with a polite pause between requests.
  - Nominatim fallback enforces a strict `>= 1.1s` delay per query with a descriptive `User-Agent`.
  - OSRM Table / ORS Matrix batches requests and caches results permanently under `data/cache/`.
- **Cache-Only Fast Reload:** Running `python -m src.pipeline.cli` without `--force-download` rebuilds PostgreSQL from `data/raw/` and `data/cache/` with **zero external API calls**.

### Verify Data Quality After Any Refresh
```bash
pytest -v
```
All post-load data-quality invariants (`test_data_quality.py`, `test_enrichment.py`, `test_e2e.py`) verify row conservation, percentile monotonicity, confidence tier labeling, Bengaluru bounding-box bounds, and API response schemas.

