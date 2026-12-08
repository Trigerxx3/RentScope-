"use client";

import { useCallback, useEffect, useState } from "react";
import {
  AlertCircle,
  AlertTriangle,
  Calculator,
  ChevronDown,
  Database,
  ExternalLink,
  Layers,
  Lock,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import { ReportIssueModal } from "@/components/ReportIssueModal";
import { fetchMethodology, formatSnapshotMonthYear } from "@/lib/api";
import { MethodologyResponse } from "@/lib/types";

export default function MethodologyPage() {
  const [data, setData] = useState<MethodologyResponse | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const loadData = useCallback(() => {
    setLoading(true);
    setError(null);
    fetchMethodology()
      .then(setData)
      .catch((err: unknown) =>
        setError(
          err instanceof Error
            ? err.message
            : "Failed to load methodology audit."
        )
      )
      .finally(() => setLoading(false));
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  if (error) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-10 sm:px-6">
        <div className="flex flex-col items-start justify-between gap-4 rounded-xl border border-amber-300 bg-amber-50 p-5 text-sm text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-100 sm:flex-row sm:items-center">
          <div className="flex items-start gap-2.5">
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600 dark:text-amber-400" />
            <div>
              <p className="font-bold">Could not load live methodology audit</p>
              <p className="mt-0.5 text-xs opacity-90">{error}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={loadData}
            className="inline-flex min-h-[42px] items-center gap-1.5 rounded-lg bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (loading || !data) {
    return (
      <div className="mx-auto max-w-5xl space-y-4 px-4 py-8 sm:px-6">
        <div className="h-10 w-72 animate-pulse rounded bg-slate-200 dark:bg-slate-800" />
        <div className="h-56 animate-pulse rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900" />
        <div className="h-56 animate-pulse rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900" />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl space-y-8 px-4 py-8 sm:px-6">
      <div>
        <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-3xl">
          Methodology, Data Sources &amp; Limitations
        </h1>
        <p className="mt-2 text-sm leading-relaxed text-slate-600 dark:text-slate-300">
          Every rent median, commute estimate, amenity count, and Value Score is calculated deterministically from open-licensed datasets — never guessed or padded.
        </p>
      </div>

      {/* 1. Data Sources & Freshness Audit */}
      <section className="space-y-4">
        <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900 dark:text-white">
          <Database className="h-5 w-5 text-blue-600 dark:text-blue-400" />
          1. Asking Rent Datasets &amp; Cleaning Audit
        </h2>

        <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
          {data.datasets.map((ds) => (
            <div
              key={ds.slug}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900"
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <span className="font-mono text-xs font-semibold text-blue-600 dark:text-blue-400">
                    {ds.slug}
                  </span>
                  {ds.is_default && (
                    <span className="ml-2 rounded-full bg-blue-600 px-2 py-0.5 text-[10px] font-semibold text-white">
                      DEFAULT COHORT
                    </span>
                  )}
                  <h3 className="mt-1 text-sm font-bold text-slate-900 dark:text-white">
                    {ds.title}
                  </h3>
                </div>
                <a
                  href={ds.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="inline-flex shrink-0 items-center gap-1 text-xs font-semibold text-blue-600 hover:underline dark:text-blue-400"
                >
                  Source
                  <ExternalLink className="h-3 w-3" />
                </a>
              </div>

              <dl className="mt-3 grid grid-cols-2 gap-2 rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800/80">
                <div>
                  <dt className="text-slate-500 dark:text-slate-400">
                    Data Snapshot Date
                  </dt>
                  <dd className="font-semibold text-slate-900 tabular-nums dark:text-white">
                    {formatSnapshotMonthYear(ds.snapshot_date)} ({ds.data_age_days}d ago)
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500 dark:text-slate-400">License</dt>
                  <dd className="font-semibold text-slate-900 dark:text-white">
                    {ds.license}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500 dark:text-slate-400">
                    Raw BLR Rows
                  </dt>
                  <dd className="font-semibold text-slate-900 tabular-nums dark:text-white">
                    {ds.raw_row_count.toLocaleString()}
                  </dd>
                </div>
                <div>
                  <dt className="text-slate-500 dark:text-slate-400">
                    Cleaned Rows Kept
                  </dt>
                  <dd className="font-semibold text-teal-700 tabular-nums dark:text-teal-300">
                    {ds.cleaned_row_count.toLocaleString()}
                  </dd>
                </div>
              </dl>

              <div className="mt-3">
                <div className="text-xs font-semibold text-slate-700 dark:text-slate-200">
                  Row Cleaning &amp; Repair Log:
                </div>
                <ul className="mt-1.5 space-y-1 text-xs text-slate-600 dark:text-slate-300">
                  {Object.entries(ds.dropped_breakdown).map(([reason, cnt]) => (
                    <li
                      key={reason}
                      className="flex justify-between font-mono text-[11px]"
                    >
                      <span>{reason}</span>
                      <span className="font-semibold tabular-nums text-slate-800 dark:text-slate-100">
                        {cnt.toLocaleString()}
                      </span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* 2. Spatial Enrichment & Amenities Explorer */}
      <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900 dark:text-white">
          <Layers className="h-5 w-5 text-teal-600 dark:text-teal-400" />
          2. OpenStreetMap Amenities Explorer &amp; Routing Coverage
        </h2>

        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
          <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800/80">
            <div className="text-xs text-slate-500 dark:text-slate-400">
              Geocoded Localities
            </div>
            <div className="mt-1 text-xl font-bold tabular-nums text-slate-900 dark:text-white">
              {data.enrichment_coverage.geocoded_localities?.toLocaleString()}
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800/80">
            <div className="text-xs text-slate-500 dark:text-slate-400">
              Operational Metro Stops
            </div>
            <div className="mt-1 text-xl font-bold tabular-nums text-slate-900 dark:text-white">
              {data.enrichment_coverage.operational_metro_stations?.toLocaleString()}
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800/80">
            <div className="text-xs text-slate-500 dark:text-slate-400">
              Cached OSM Amenities
            </div>
            <div className="mt-1 text-xl font-bold tabular-nums text-slate-900 dark:text-white">
              {data.enrichment_coverage.openstreetmap_pois?.toLocaleString()}
            </div>
          </div>
          <div className="rounded-lg bg-slate-50 p-3 dark:bg-slate-800/80">
            <div className="text-xs text-slate-500 dark:text-slate-400">
              Precomputed Commute Pairs
            </div>
            <div className="mt-1 text-xl font-bold tabular-nums text-slate-900 dark:text-white">
              {data.enrichment_coverage.precomputed_commute_pairs?.toLocaleString()}
            </div>
          </div>
        </div>

        <div className="rounded-lg border border-slate-200 bg-slate-50 p-4 text-xs leading-relaxed text-slate-700 dark:border-slate-700 dark:bg-slate-800/60 dark:text-slate-300">
          <p>
            <strong>How the Amenity Score works (plain English):</strong> We count mapped OpenStreetMap essentials around each neighborhood center using metric distances (UTM Zone 43N). Instead of letting 200 restaurants outweigh zero clinics or groceries, each category uses diminishing returns — a balanced area with clinics, supermarkets, parks, gyms, and schools beats an area with just cafes.
          </p>
          <p className="mt-2">
            <strong>1 km vs. 2 km Explorer Layers:</strong> The Explore Map, Compare table, and Locality breakdown pre-compute exact counts within <strong>1 km</strong> and <strong>2 km</strong> plus distance to the nearest mapped Hospital/Clinic, Supermarket/Grocery, Restaurant/Cafe, Gym/Fitness center, Park/Garden, and School. OpenStreetMap snapshots are cached locally and never call Overpass per page view.
          </p>
        </div>
      </section>

      {/* 3. How the Value Score Works */}
      <section className="space-y-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900 dark:text-white">
          <Calculator className="h-5 w-5 text-blue-600 dark:text-blue-400" />
          3. How the Value Score (0–100) Works
        </h2>
        <p className="text-sm leading-relaxed text-slate-700 dark:text-slate-300">
          Each neighborhood is scored from <strong>0 to 100</strong> by combining four simple dimensions according to your priority sliders (by default: <strong>35% Space per Rupee</strong>, <strong>35% Commute Time</strong>, <strong>15% Nearby Amenities</strong>, <strong>15% Metro Access</strong>). If a metric is unavailable for an area, its weight is redistributed proportionally among known metrics instead of assuming zero.
        </p>

        <div className="rounded-lg border border-blue-100 bg-blue-50/70 p-3.5 text-xs text-blue-950 dark:border-blue-900/60 dark:bg-blue-950/30 dark:text-blue-100">
          <strong>Fair Budget Filtering:</strong> {data.formula.budget_filter_rule}
        </div>

        <details className="group rounded-xl border border-slate-200 bg-slate-50 p-4 dark:border-slate-700 dark:bg-slate-800/60">
          <summary className="flex cursor-pointer items-center justify-between text-xs font-bold uppercase tracking-wide text-slate-800 dark:text-slate-100">
            <span>Technical Formulas &amp; Sub-Score Equations</span>
            <ChevronDown className="h-4 w-4 transition-transform group-open:rotate-180" />
          </summary>

          <p className="mt-3 text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            {data.formula.overview}
          </p>

          <div className="mt-3 grid grid-cols-1 gap-3 sm:grid-cols-2">
            {Object.entries(data.formula.sub_scores).map(([dim, expr]) => (
              <div
                key={dim}
                className="rounded-lg border border-slate-200 bg-white p-3.5 dark:border-slate-700 dark:bg-slate-900"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold uppercase tracking-wider text-slate-800 dark:text-slate-100">
                    {dim} Sub-Score
                  </span>
                  <span className="rounded bg-blue-100 px-2 py-0.5 text-[11px] font-semibold tabular-nums text-blue-800 dark:bg-blue-950 dark:text-blue-200">
                    Default:{" "}
                    {Math.round((data.formula.default_weights[dim] ?? 0) * 100)}%
                  </span>
                </div>
                <p className="mt-2 font-mono text-xs leading-relaxed text-slate-700 dark:text-slate-300">
                  {expr}
                </p>
              </div>
            ))}
          </div>
        </details>
      </section>

      {/* 4. Confidence Tiers */}
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <h2 className="flex items-center gap-2 text-lg font-bold text-slate-900 dark:text-white">
          <ShieldCheck className="h-5 w-5 text-sky-600 dark:text-sky-400" />
          4. Sample-Size Confidence Rules
        </h2>
        <div className="mt-4 overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead>
              <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                <th className="pb-2 font-semibold">Confidence Label</th>
                <th className="pb-2 font-semibold">Listings Count (n)</th>
                <th className="pb-2 font-semibold">Ranking Behavior</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
              {data.confidence_tiers.map((ct) => (
                <tr key={ct.tier}>
                  <td className="py-2.5 font-bold uppercase text-slate-900 dark:text-white">
                    {ct.tier}
                  </td>
                  <td className="py-2.5 font-mono tabular-nums text-slate-700 dark:text-slate-200">
                    {ct.max_listings
                      ? `${ct.min_listings} – ${ct.max_listings} listings`
                      : `>= ${ct.min_listings} listings`}
                  </td>
                  <td className="py-2.5 text-slate-600 dark:text-slate-300">
                    {ct.ranking_behavior}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {/* 5. Known Limitations */}
      <section className="rounded-xl border border-amber-200 bg-amber-50/70 p-5 shadow-sm dark:border-amber-800 dark:bg-amber-950/50">
        <h2 className="flex items-center gap-2 text-lg font-bold text-amber-950 dark:text-amber-100">
          <AlertTriangle className="h-5 w-5 text-amber-600 dark:text-amber-400" />
          5. Honest Limitations &amp; Caveats
        </h2>
        <ul className="mt-3 space-y-2.5 text-xs leading-relaxed text-amber-950 dark:text-amber-100">
          {data.limitations.map((lim, i) => (
            <li key={i} className="flex items-start gap-2">
              <span
                aria-hidden="true"
                className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-600 dark:bg-amber-400"
              />
              <span>{lim}</span>
            </li>
          ))}
        </ul>
      </section>

      {/* 6. Privacy & Error Reporting */}
      <section className="flex flex-col justify-between gap-4 rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 sm:flex-row sm:items-center">
        <div className="space-y-1">
          <h2 className="flex items-center gap-2 text-base font-bold text-slate-900 dark:text-white">
            <Lock className="h-4 w-4 text-blue-600 dark:text-blue-400" />
            Privacy &amp; Data Corrections
          </h2>
          <p className="text-xs leading-relaxed text-slate-600 dark:text-slate-300">
            No user account or sign-in is required. We do not set tracking cookies or collect personal data. Theme and Compare selections stay in your browser; issue reports only save the page path, optional locality, issue category, and your note.
          </p>
        </div>
        <div className="shrink-0">
          <ReportIssueModal
            triggerClassName="inline-flex min-h-[42px] items-center gap-1.5 rounded-xl bg-blue-600 px-4 py-2 text-xs font-semibold text-white hover:bg-blue-700"
            triggerLabel="Report an issue with this data"
          />
        </div>
      </section>
    </div>
  );
}
