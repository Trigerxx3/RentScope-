# M5a — Website Design System, Component Inventory & Page Wireframes

**Status:** Draft — Awaiting Approval Before Implementation (M5b–M5e)  
**Primary Goal:** A first-time visitor with zero data background lands on the site and gets a trustworthy, explainable Bengaluru rental shortlist in under 30 seconds — on mobile or desktop.

---

## 1. Data Gap Audit & Honest Plan (Before Building)

Per our working rules, here is what we already have in PostgreSQL/OSM cache vs. what the Amenities Explorer needs:

| Requirement | Current Status in Pipeline | Plan (No Fabricated Data) |
| :--- | :--- | :--- |
| **Parks vs. Gyms separation** | Already in `osm_pois.subcategory` (`park`/`garden` vs. `fitness_centre`/`sports_centre`) | Split locally from existing cached OSM data — **0 API calls**. |
| **1 km & 2 km counts + nearest distance per type** | Currently only 1.5 km totals are pre-computed in `locality_amenities` | Compute `count_1km`, `count_2km`, and `nearest_m` per category locally via GeoPandas (`EPSG:32643`) and store in a `locality_amenity_metrics` table (plus `/api/v1/amenities/pois` GeoJSON/clustered endpoint). |
| **Schools layer** | **Not yet fetched** from OpenStreetMap | Add 1 regional cached Overpass query (`amenity=school`, Greater Bengaluru bbox) in M5c pipeline extension. If Overpass times out or is sparse in outskirts, show *"OSM coverage varies; N mapped schools"* honestly. |
| **Must-near-metro & max-commute filters + "unlocks X localities"** | Supported in DB (`nearest_metro_km`, `commute_matrix`), not yet exposed as filter chips + counterfactual counts | Add server-computed `unlock_suggestions` in `/api/v1/search` empty states (counts how many localities widening budget by +20%, increasing max commute by +15 min, or disabling "Near Metro" unlocks). |
| **Report an issue with this data** | Not yet built | Lightweight `POST /api/v1/feedback` storing `(page_url, locality_slug, issue_type, note, created_at)` in PostgreSQL (no user account, no PII/tracking required; privacy notice on Methodology page). |

---

## 2. Design Tokens (Light + Dark Mode, Colorblind-Safe)

### 2.1 Color System (Single Accent + Okabe-Ito-Inspired Non-Red/Green Status)

We deliberately **avoid relying on red vs. green alone** for Value Scores, confidence badges, or Compare winners (supporting deuteranopia/protanopia). Every tier uses **color + icon + text label + pattern/border**:

| Token | Light Mode | Dark Mode | Usage |
| :--- | :--- | :--- | :--- |
| `--bg-canvas` | `#F8FAFC` (`slate-50`) | `#0B1120` (`#0B1120`) | Page background (calm, low glare) |
| `--bg-surface` | `#FFFFFF` (`white`) | `#111827` (`gray-900`) | Cards, search bar, modals |
| `--bg-subtle` | `#F1F5F9` (`slate-100`) | `#1E293B` (`slate-800`) | Metric wells, filter chips, table headers |
| `--border-default` | `#E2E8F0` (`slate-200`) | `#334155` (`slate-700`) | 1px calm card borders |
| `--text-primary` | `#0F172A` (`slate-900`) | `#F8FAFC` (`slate-50`) | Headings, rent figures (contrast >= 12:1) |
| `--text-secondary` | `#475569` (`slate-600`) | `#94A3B8` (`slate-400`) | Labels, subtitles (contrast >= 4.8:1) |
| `--accent-primary` | `#2563EB` (`blue-600`) | `#3B82F6` (`blue-500`) | Primary CTA, active chips, sliders, links |
| `--accent-hover` | `#1D4ED8` (`blue-700`) | `#60A5FA` (`blue-400`) | Hover/focus ring (`2px solid` visible focus) |
| `--score-top` *(75–100)* | `#0284C7` (`sky-600` + `★`) | `#38BDF8` (`sky-400`) | Strong value (blue, never red/green pair) |
| `--score-good` *(60–74)* | `#0D9488` (`teal-600` + `●`) | `#2DD4BF` (`teal-400`) | Good value |
| `--score-mid` *(45–59)* | `#D97706` (`amber-600` + `◆`) | `#FBBF24` (`amber-400`) | Trade-off / moderate |
| `--score-low` *(< 45)* | `#64748B` (`slate-500` + `▽`) | `#94A3B8` (`slate-400`) | Lower value |
| `--warn-limited` *(< 15 listings)* | `#B45309` / `#FFFBEB` (`amber`) | `#FCD34D` / `#451A03` | **"Limited data (n)"** badge + dashed card border |

### 2.2 Typography & Spacing Scale
- **Font Family:** `Inter` (`next/font/google`) for crisp tabular UI numbers (`font-variant-numeric: tabular-nums` on all ₹ rents, sq ft, and minutes) + `JetBrains Mono` strictly on Methodology formulas.
- **Type Scale:**
  - Page Hero `h1`: `clamp(1.625rem, 3vw, 2.25rem)` (`26px–36px`), `font-weight: 700`, `line-height: 1.2`
  - Section Title `h2`: `1.125rem–1.25rem` (`18px–20px`), `font-weight: 600`
  - Card Title `h3`: `1rem` (`16px`), `font-weight: 600`
  - Body / Summary: `0.9375rem` (`15px`), `line-height: 1.6`
  - Metric Value: `1rem–1.25rem`, `font-weight: 700`, `tabular-nums`
  - Micro Labels / Badges: `0.75rem` (`12px`), `font-weight: 500` (never smaller than `11px` for readability)
- **Spacing & Radii:**
  - `4px` base grid (`gap-2` = 8px, `gap-3` = 12px, `gap-4` = 16px, `gap-6` = 24px)
  - Container max-width: `1280px` (`max-w-7xl`) with `16px` mobile / `24px` desktop horizontal padding
  - Touch targets: minimum `44px × 44px` on all mobile buttons, chips, and sliders
  - Radii: `8px` (`rounded-lg`) for inputs/chips, `12px` (`rounded-xl`) for cards, `9999px` for pills/badges

---

## 3. Core Component Inventory

| Component | Purpose & Behavior |
| :--- | :--- |
| `ThemeToggle` | Persists Light/Dark preference (`localStorage` + `prefers-color-scheme`), toggles `.dark` class cleanly with zero flash. |
| `SiteHeader` & `DataHonestyBanner` | Top nav (`Home`, `Results`, `Explore Map`, `Compare (n)`, `Methodology`), dark-mode toggle, and concise data-vintage strip (*"Asking rents from listings · Oct 2024 snapshot"*). |
| `FuzzyCombobox` | Accessible keyboard-navigable (`↑/↓/Enter/Esc`) autocomplete for **Workplaces** and **Localities** using Levenshtein/trigram tolerance (`"Kormangala"` → `"Koramangala"`, `"Indranagar"` → `"Indiranagar"`, `"Ecity"` → `"Electronic City"`). |
| `FilterBar` & `ActiveFilterTags` | Budget slider (`₹5k–₹1L+`), BHK chips (`1 / 2 / 3`), Furnishing chips (`Any / Semi / Furnished / Unfurnished`), Max Commute slider (`15–90 min`), `"Near Metro (≤ 2 km)"` toggle, plus removable pill tags (`× Max ₹35,000`, `× ≤ 35 min commute`). |
| `PrioritySliders` | Plain-language *"What matters most?"* panel with 4 sliders (`Low rent`, `Short commute`, `Walkable amenities`, `Metro access`) and presets (`Balanced`, `Save money`, `Short commute`, `Lively area`). |
| `InfoTooltip` | Accessible hover + tap tooltip explaining `"Rent per sq ft"` (monthly rent ÷ apartment size in sq ft — helps compare a spacious ₹30k flat vs. a cramped ₹28k flat) and `"Confidence label"`. |
| `ConfidenceBadge` | Clear badge with icon + count: `Reliable · 25 listings`, `Strong · 120 listings`, or amber dashed `Limited data · 6 listings` (for `< 15`). |
| `LocalityResultCard` | Clean card showing Rank, Locality + Zone, `ConfidenceBadge`, Value Score pill, Median Rent + ₹/sqft (with tooltip), Commute time, **Top 3 amenity highlights**, **"Compare +" checkbox** (up to 3), and **"View details →"**. Cards with `< 15` listings have muted opacity/dashed border and sit below a clear divider. |
| `SkeletonResults` | Shimmering skeleton placeholders for cards, map, and detail sections (zero spinners). |
| `EmptyStateWithUnlocks` | Actionable empty state showing exact counterfactual unlocks (*"Widen budget to ₹42,000 → unlocks 9 localities"*, *"Increase max commute to 45 min → unlocks 14 localities"*). |
| `CompareTray` | Floating bottom bar showing `1–3` shortlisted localities with `"Compare Now →"` button (persisted in URL `?compare=slug1,slug2`). |
| `ReportIssueModal` | Accessible modal triggered by `"Report an issue with this data"` on any card/detail/methodology page; posts to PostgreSQL without collecting personal data. |

---

## 4. Page Wireframes (Mobile & Desktop)

### 4.1 Home Page (`/`) — *"Answer in < 30 seconds"*
```text
+-----------------------------------------------------------------------+
| [RentScope BLR]     Explore Map   Compare(0)   Methodology   [☀/🌙]   |
+-----------------------------------------------------------------------+
|  Moving to Bangalore? Find neighborhoods worth your rent.             |
|  Compare asking rents per sq ft, commute times, metro & amenities.    |
|                                                                       |
|  +-----------------------------------------------------------------+  |
|  | Where do you work?   [ 🔍 Type office or tech park...        v] |  |
|  |                        (Whitefield, Manyata, E-City, ORR, Kora) |  |
|  |                                                                 |  |
|  | BHK:  [ 1 BHK ]  [● 2 BHK ]  [ 3 BHK ]                          |  |
|  | Monthly budget up to:  ₹35,000  [=======●---------------]       |  |
|  |                                                                 |  |
|  |           [ Find Best Localities → ]  (Primary Blue CTA)        |  |
|  +-----------------------------------------------------------------+  |
|                                                                       |
|  Popular searches (1-click):                                          |
|  [Whitefield under ₹25k] [ORR/Bellandur 2BHK] [Students: Near Metro]  |
|                                                                       |
|  How it works (3 calm cards):                                         |
|  [1. Real asking listings] [2. OSM amenities+metro] [3. No black box] |
+-----------------------------------------------------------------------+
```
- Submitting jumps straight to `/results?workplace=...&bhk=...&max_rent=...` (shareable URL).

---

### 4.2 Results Page (`/results`) — Split Desktop / Toggle Mobile
```text
Desktop (>= 1024px):
+-----------------------------------------------------------------------+
| Header + "Asking rents from listings (data from Oct 2024)"            |
+-----------------------------------------------------------------------+
| Filters: [Workplace ▾] [1|2|3 BHK] [Budget Slider] [Furnishing ▾]     |
|          [Max Commute: 45m ▾] [🚇 Near Metro ≤2km] [Cohort: 2024|2021]|
| Active:  [Max ₹35k ×] [≤45 min ×] [2 BHK ×]         [Copy Share Link] |
+-----------------------------------------------------------------------+
| What matters most? [Save money] [Short commute] [Lively area]         |
| [Low rent: 35%] [Commute: 35%] [Amenities: 15%] [Metro: 15%]          |
+-----------------------------------+-----------------------------------+
| LEFT (58%): Ranked Cards          | RIGHT (42%): Sticky MapLibre Map  |
| 12 localities match (5 reliable)  |                                   |
|                                   |   [🏢 Office Pin]                 |
| +-------------------------------+ |      ● 84  ● 78  ● 69             |
| | #1 JP Nagar         [Score 84]| |    (Click marker highlights card; |
| | Reliable · 18 listings   South| |     hover shows quick stats)      |
| | ₹26,500/mo · ₹23.2/sqft (?)   | |                                   |
| | 🚗 15 min · 🚇 Ragigudda 0.8km| |                                   |
| | Top amenities: 18 supermarkets| |   [Open Full Amenities Map →]     |
| | 24 clinics · 14 parks         | |                                   |
| | [☑ Compare]   [View Area →]   | +-----------------------------------+
| +-------------------------------+ |
| --- Limited data (<15 listings) - |
| + - - - - - - - - - - - - - - - + |
| | #6 BTM Layout  [Limited data] | |
| + - - - - - - - - - - - - - - - + |
+-----------------------------------+
| Floating Compare Tray (when >=1 selected): [JP Nagar ×] [BTM ×] [Compare]|
+-----------------------------------------------------------------------+

Mobile (< 1024px):
- Compact summary bar + sticky `[ ≡ List (12) | 🗺 Map ]` segmented toggle
- `[ Filters (3) ]` & `[ Priorities ]` open clean bottom-sheet drawers so cards appear immediately above the fold
```

---

### 4.3 Explore Map & Amenities Explorer (`/map`)
```text
+-----------------------------------------------------------------------+
| Header                                                                |
+-----------------------------------+-----------------------------------+
| SIDEBAR / MOBILE DRAWER:          | FULL-SCREEN MAPLIBRE CANVAS:      |
| [🔍 Jump to locality (fuzzy)...]  |                                   |
|                                   |  (Clustered amenity markers +     |
| Amenity Layers (toggleable):      |   locality Value Score pins +     |
| [☑] 🏥 Hospitals & Clinics        |   operational Metro lines/stops)  |
| [☑] 🛒 Supermarkets & Groceries   |                                   |
| [ ] ☕ Restaurants & Cafes        |  Click a locality -> 1km vs 2km   |
| [ ] 🏋️ Gyms & Fitness             |  ring preview + quick card:       |
| [☑] 🌳 Parks                      |  "Indiranagar · 2km: 19 clinics,  |
| [ ] 🎓 Schools                    |   nearest supermarket 240m"       |
| [☑] 🚇 Operational Metro          |                                   |
|                                   |  ⓘ OSM coverage note when sparse  |
+-----------------------------------+-----------------------------------+
```
- Uses MapLibre native GeoJSON clustering (`cluster: true`, `clusterRadius: 45`) so 22,000+ POIs never clutter the map.

---

### 4.4 Locality Detail Page (`/localities/[slug]`)
```text
+-----------------------------------------------------------------------+
| ← Back to Results | Switch: [1|2|3 BHK] [Cohort: Oct 2024 | Jun 2021] |
+-----------------------------------------------------------------------+
| JP Nagar (South Bengaluru) · Reliable (18 listings) · Data: Oct 2024  |
| [☑ Add to Compare]                                                    |
|                                                                       |
| Plain-language summary + "Good for / Not so good for" (data-driven):  |
| +---------------------------------+---------------------------------+ |
| | 👍 Good for                     | ⚖️ Watch out for                | |
| | • Space for money (₹23.2/sqft,  | • 15–30+ min drive to ORR/ITPL  | |
| |   15% below BLR median)         |   in peak traffic               | |
| | • Walkable metro (0.8km)        | • Sample size n=18 (medium)     | |
| +---------------------------------+---------------------------------+ |
|                                                                       |
| 1. Asking Rent Range by BHK (P25–P75 range bars + Histogram chart)    |
| 2. Amenities Explorer Table (1 km count | 2 km count | Nearest dist): |
|    Hospitals (8 / 24 / 310m), Supermarkets (6 / 19 / 240m),           |
|    Restaurants (18 / 65 / 150m), Gyms (4 / 12 / 420m),                |
|    Parks (5 / 14 / 380m), Schools (4 / 11 / 510m)                     |
|    ⓘ "OSM coverage varies by area" notice if total POIs is sparse     |
| 3. Nearest Metro & Commute Times to All 5 Tech Hubs                   |
| 4. [⚠ Report an issue with this data]                                 |
+-----------------------------------------------------------------------+
```

---

### 4.5 Compare Page (`/compare?ids=jp-nagar,whitefield,hsr-layout`)
```text
+-----------------------------------------------------------------------+
| Compare up to 3 Localities Side by Side                               |
| [+ Add locality (fuzzy search)...]   Context: [2 BHK] [Office: ORR ▾] |
+-----------------------------------------------------------------------+
| Metric                | JP Nagar        | Whitefield     | HSR Layout |
|-----------------------|-----------------|----------------|------------|
| Sample & Confidence   | Reliable (18)   | Reliable (24)  | Limited(11)|
| Median 2BHK Rent      | ★ ₹26,500/mo    | ₹42,000/mo     | ₹38,000/mo |
| Rent per sq ft (?)    | ★ ₹23.2/sqft    | ₹34.8/sqft     | ₹34.7/sqft |
| Commute to ORR        | 15 min (11.6km) | 14 min (11.3km)| ★ 9 min    |
| Nearest Metro         | ★ 0.8km Ragigud | 1.8km Kadugodi | 3.4km Silk |
| Amenity Score (2km)   | ★ 82 / 100      | 64 / 100       | 79 / 100   |
|  - Hospitals (1km)    | 8 (nearest 310m)| 3 (nearest 680m)| 6 (410m)  |
|  - Supermarkets (1km) | 6 (nearest 240m)| 4 (nearest 520m)| 7 (210m)  |
|  - Parks (1km)        | 5               | 2              | 6          |
|  - Schools (1km)      | 4               | 3              | 4          |
+-----------------------------------------------------------------------+
| ★ = Best value in row (uses star icon + bold + blue highlight, not    |
|     red/green alone; shows "Not enough data" if any metric is missing)|
+-----------------------------------------------------------------------+
```

---

### 4.6 About & Methodology (`/methodology`)
- Explains data sources (MagicBricks Oct 2024 Apache 2.0 + Makaan Jun 2021 CC0 + OSM ODbL + OSRM/ORS), asking-rent caveat, **plain-language Value Score & Amenity Score formulas** (with an expandable technical math section), data freshness & drop audits, privacy note (*no accounts, no cookies, zero personal data collected*), and the `Report an issue with this data` form.

---

## 5. Planned Implementation Order (M5b → M6)
1. **M5b:** Theme & design tokens, `FuzzyCombobox`, **Home (`/`)**, **Results (`/results`)** with filters, active tags, priority sliders, shareable URLs, counterfactual empty states, and `ReportIssueModal`.
2. **M5c:** Pipeline + API extension for **1 km / 2 km + nearest distance** per amenity type (`hospitals`, `supermarkets`, `restaurants_cafes`, `gyms`, `parks`, `schools`), full-screen **Explore Map (`/map`)** with clustered toggleable amenity layers, and mobile list/map toggle.
3. **M5d:** Enhanced **Locality Detail (`/localities/[slug]`)** (`Good for / Watch out for`, 1 km/2 km amenity table + nearest distances) and **Compare (`/compare`)** side-by-side table.
4. **M5e:** Updated **Methodology (`/methodology`)**, accessibility audit (contrast, keyboard, non-color-only indicators), SEO (`sitemap.xml`, dynamic locality metadata, semantic HTML), and mobile Lighthouse >90 optimization pass.
5. **M6:** Finalize Docker, `README.md` with screenshots, `docs/deployment.md`, and refresh instructions.
