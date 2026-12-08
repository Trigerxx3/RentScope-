"use client";

import { Suspense, useEffect, useState } from "react";
import Link from "next/link";
import { useParams, useSearchParams } from "next/navigation";
import {
  AlertTriangle,
  ArrowLeft,
  Building2,
  Check,
  Database,
  Info,
  Map as MapIcon,
  MapPin,
  Plus,
  Scale,
  Sparkles,
  ThumbsUp,
  TrainFront,
  Trees,
} from "lucide-react";
import { useCompare } from "@/components/CompareContext";
import { ConfidenceBadge } from "@/components/ConfidenceBadge";
import { InfoTooltip } from "@/components/InfoTooltip";
import {
  AmenityBreakdownChart,
  RentHistogramChart,
} from "@/components/LocalityCharts";
import { ReportIssueModal } from "@/components/ReportIssueModal";
import {
  fetchLocalityDetail,
  formatDistanceMeters,
  formatInr,
  formatSnapshotMonthYear,
  scoreTierMeta,
} from "@/lib/api";
import { LocalityDetailResponse } from "@/lib/types";

function LocalityDetailContent() {
  const params = useParams<{ slug: string }>();
  const searchParams = useSearchParams();
  const { isSelected, toggleItem } = useCompare();

  const slug = params.slug;
  const initialBhk = Number(searchParams.get("bhk")) || 2;
  const initialWp = searchParams.get("workplace") || "orr-bellandur";
  const initialDataset = searchParams.get("dataset") || "magicbricks_2024";

  const [bhk, setBhk] = useState<number>(
    [1, 2, 3].includes(initialBhk) ? initialBhk : 2
  );
  const [workplace, setWorkplace] = useState<string>(initialWp);
  const [dataset, setDataset] = useState<string>(initialDataset);

  const [detail, setDetail] = useState<LocalityDetailResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError(null);
    fetchLocalityDetail(slug, bhk, workplace, dataset)
      .then((res) => {
        if (active) setDetail(res);
      })
      .catch((err: unknown) => {
        if (active) {
          setError(
            err instanceof Error
              ? err.message
              : "Failed to load locality details."
          );
        }
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [slug, bhk, workplace, dataset]);

  if (loading && !detail) {
    return (
      <div className="mx-auto max-w-6xl space-y-4 px-4 py-8 sm:px-6">
        <div className="h-8 w-48 animate-pulse rounded bg-slate-200 dark:bg-slate-800" />
        <div className="h-44 animate-pulse rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900" />
        <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
          <div className="h-72 animate-pulse rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900" />
          <div className="h-72 animate-pulse rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900" />
        </div>
      </div>
    );
  }

  if (error || !detail) {
    return (
      <div className="mx-auto max-w-4xl px-4 py-12 sm:px-6">
        <Link
          href="/results"
          className="inline-flex items-center gap-1.5 text-sm font-medium text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
        >
          <ArrowLeft className="h-4 w-4" />
          Back to Results
        </Link>
        <div className="mt-6 rounded-xl border border-amber-300 bg-amber-50 p-6 text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-100">
          <h1 className="text-lg font-bold">Locality Not Available</h1>
          <p className="mt-1 text-sm opacity-90">
            {error || "Could not find the requested locality."}
          </p>
        </div>
      </div>
    );
  }

  const ctx = detail.ranking_context;
  const activeDist = detail.distributions_by_bhk.find((d) => d.bhk === bhk);
  const snapshotLabel = formatSnapshotMonthYear(detail.dataset.snapshot_date);
  const inCompare = isSelected(detail.slug);
  const limitedSample = activeDist ? activeDist.listing_count < 15 : true;
  const maxP75 = Math.max(
    ...detail.distributions_by_bhk.map((d) => d.p75_rent),
    1
  );

  const backHref = `/results?bhk=${bhk}&workplace=${encodeURIComponent(
    workplace
  )}&dataset=${encodeURIComponent(dataset)}`;

  return (
    <div className="mx-auto max-w-6xl space-y-6 px-4 py-6 sm:px-6">
      {/* Breadcrumb + Quick Context Switchers */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          <Link
            href={backHref}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Results
          </Link>

          <Link
            href={`/map?locality=${encodeURIComponent(detail.slug)}`}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <MapIcon className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
            Explore on Map
          </Link>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="Select BHK type"
            className="inline-flex rounded-lg border border-slate-200 bg-white p-0.5 shadow-sm dark:border-slate-700 dark:bg-slate-900"
          >
            {[1, 2, 3].map((b) => (
              <button
                key={b}
                type="button"
                onClick={() => setBhk(b)}
                className={`min-h-[34px] rounded-md px-3 text-xs font-semibold transition-colors ${
                  bhk === b
                    ? "bg-blue-600 text-white"
                    : "text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
                }`}
              >
                {b} BHK
              </button>
            ))}
          </div>

          <button
            type="button"
            onClick={() =>
              setDataset(
                dataset === "magicbricks_2024"
                  ? "makaan_2021"
                  : "magicbricks_2024"
              )
            }
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200 dark:hover:bg-slate-800"
          >
            <Database className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
            Cohort: {snapshotLabel} (Switch)
          </button>

          <button
            type="button"
            onClick={() => toggleItem({ slug: detail.slug, name: detail.name })}
            className={`inline-flex min-h-[38px] items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-xs font-semibold transition-colors shadow-sm ${
              inCompare
                ? "bg-blue-600 text-white hover:bg-blue-700"
                : "border border-slate-200 bg-white text-slate-700 hover:border-blue-400 hover:text-blue-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
            }`}
          >
            {inCompare ? (
              <>
                <Check className="h-3.5 w-3.5" />
                <span>In Compare Tray</span>
              </>
            ) : (
              <>
                <Plus className="h-3.5 w-3.5" />
                <span>Add to Compare</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Header Overview Card */}
      <section
        className={`rounded-2xl bg-white p-5 shadow-sm dark:bg-slate-900 sm:p-6 ${
          limitedSample
            ? "border border-dashed border-amber-400 dark:border-amber-700"
            : "border border-slate-200 dark:border-slate-800"
        }`}
      >
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
          <div>
            <div className="flex flex-wrap items-center gap-2.5">
              <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-3xl">
                {detail.name}
              </h1>
              {detail.zone && (
                <span className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                  <MapPin className="h-3 w-3 text-slate-500 dark:text-slate-400" />
                  {detail.zone} Bengaluru
                </span>
              )}
            </div>

            <div className="mt-2.5 flex flex-wrap items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
              {activeDist ? (
                <ConfidenceBadge
                  confidence={activeDist.confidence}
                  listingCount={activeDist.listing_count}
                />
              ) : (
                <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-900 ring-1 ring-amber-500/30 dark:bg-amber-950/60 dark:text-amber-200">
                  <AlertTriangle className="h-3.5 w-3.5" />
                  Limited data · Not enough {bhk} BHK listings
                </span>
              )}
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                Asking rent from listings (data from{" "}
                <strong>{snapshotLabel}</strong> · {detail.dataset.license})
              </span>
            </div>
          </div>

          {/* Score Pills */}
          <div className="flex flex-wrap items-center gap-2.5 self-start">
            {detail.amenity_score !== null &&
              detail.amenity_score !== undefined && (
                <div
                  className={`rounded-xl px-3.5 py-2 text-center ${
                    scoreTierMeta(detail.amenity_score).classes
                  }`}
                >
                  <div className="text-[10px] font-semibold uppercase tracking-wider">
                    Amenity Score
                  </div>
                  <div className="text-lg font-bold tabular-nums">
                    {scoreTierMeta(detail.amenity_score).symbol}{" "}
                    {detail.amenity_score.toFixed(0)}/100
                  </div>
                </div>
              )}

            {ctx && ctx.value_score !== null ? (
              (() => {
                const tier = scoreTierMeta(ctx.value_score);
                return (
                  <div className="flex items-center gap-3">
                    {ctx.rank !== null && (
                      <div className="text-right">
                        <div className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
                          Rank ({bhk} BHK)
                        </div>
                        <div className="text-lg font-bold tabular-nums text-slate-900 dark:text-white">
                          #{ctx.rank}{" "}
                          <span className="text-xs font-normal text-slate-500 dark:text-slate-400">
                            of {ctx.total_ranked}
                          </span>
                        </div>
                      </div>
                    )}
                    <div
                      className={`rounded-xl px-4 py-2 text-center ${tier.classes}`}
                    >
                      <div className="text-[10px] font-semibold uppercase tracking-wider">
                        {tier.symbol} Value Score
                      </div>
                      <div className="text-2xl font-bold tabular-nums">
                        {ctx.value_score.toFixed(1)}
                      </div>
                    </div>
                  </div>
                );
              })()
            ) : (
              <div className="rounded-xl bg-slate-100 px-4 py-2 text-center text-slate-700 dark:bg-slate-800 dark:text-slate-200">
                <div className="text-[10px] font-semibold uppercase tracking-wider">
                  Value Score
                </div>
                <div className="text-sm font-bold">Not enough data</div>
              </div>
            )}
          </div>
        </div>

        {/* Plain-Language Summary */}
        {ctx && (
          <div className="mt-5 rounded-xl border border-blue-100 bg-blue-50/70 p-4 dark:border-blue-900/60 dark:bg-blue-950/30">
            <div className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-blue-800 dark:text-blue-300">
              <Sparkles className="h-4 w-4 text-blue-600 dark:text-blue-400" />
              Data Summary ({bhk} BHK · {ctx.workplace.name})
            </div>
            <p className="mt-1.5 text-sm leading-relaxed text-slate-800 dark:text-slate-100">
              {ctx.explanation.summary}
            </p>
            {ctx.warnings.length > 0 && (
              <div className="mt-3 space-y-1 border-t border-blue-200/70 pt-2.5 dark:border-blue-900">
                {ctx.warnings.map((w, i) => (
                  <p
                    key={i}
                    className="flex items-center gap-1.5 text-xs font-medium text-amber-900 dark:text-amber-200"
                  >
                    <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-amber-600 dark:text-amber-400" />
                    {w}
                  </p>
                ))}
              </div>
            )}
          </div>
        )}

        {/* Good For / Watch Out For (Strictly computed from dataset metrics) */}
        {ctx &&
          ((ctx.explanation.good_for?.length ?? 0) > 0 ||
            (ctx.explanation.watch_out_for?.length ?? 0) > 0) && (
            <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2">
              <div className="rounded-xl border border-sky-200 bg-sky-50/70 p-4 dark:border-sky-900/60 dark:bg-sky-950/30">
                <h2 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-sky-900 dark:text-sky-200">
                  <ThumbsUp className="h-4 w-4 text-sky-600 dark:text-sky-400" />
                  Good for
                </h2>
                <ul className="mt-2.5 space-y-2 text-xs leading-relaxed text-slate-800 dark:text-slate-200">
                  {(ctx.explanation.good_for ?? []).map((item, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span
                        aria-hidden="true"
                        className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-sky-600 dark:bg-sky-400"
                      />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>

              <div className="rounded-xl border border-amber-200 bg-amber-50/70 p-4 dark:border-amber-900/60 dark:bg-amber-950/30">
                <h2 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-amber-900 dark:text-amber-200">
                  <Scale className="h-4 w-4 text-amber-600 dark:text-amber-400" />
                  Not so good for / Watch out for
                </h2>
                <ul className="mt-2.5 space-y-2 text-xs leading-relaxed text-slate-800 dark:text-slate-200">
                  {(ctx.explanation.watch_out_for ?? []).map((item, idx) => (
                    <li key={idx} className="flex items-start gap-2">
                      <span
                        aria-hidden="true"
                        className="mt-1 h-1.5 w-1.5 shrink-0 rounded-full bg-amber-600 dark:bg-amber-400"
                      />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
              </div>
            </div>
          )}
      </section>

      {/* Rent Distribution & Histogram */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-7">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">
            Asking Rent Range by BHK ({snapshotLabel} Snapshot)
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            Monthly asking rent from listings (excludes deposit &amp; maintenance). Middle 50% spans P25 to P75.
          </p>

          {detail.distributions_by_bhk.length > 0 ? (
            <>
              {/* Percentile Table */}
              <div className="mt-4 overflow-x-auto">
                <table className="w-full text-left text-xs">
                  <thead>
                    <tr className="border-b border-slate-200 text-slate-500 dark:border-slate-800 dark:text-slate-400">
                      <th className="pb-2 font-semibold">Type</th>
                      <th className="pb-2 font-semibold">P25</th>
                      <th className="pb-2 font-semibold">Median</th>
                      <th className="pb-2 font-semibold">P75</th>
                      <th className="pb-2 font-semibold">
                        <span className="inline-flex items-center gap-1">
                          Rent / sq ft
                          <InfoTooltip
                            label="What is rent per sq ft?"
                            explanation="Monthly asking rent divided by listed area in sq ft. Lets you compare spacious apartments fairly against smaller flats."
                          />
                        </span>
                      </th>
                      <th className="pb-2 font-semibold">Sample</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {detail.distributions_by_bhk.map((d) => (
                      <tr
                        key={d.bhk}
                        className={
                          d.bhk === bhk
                            ? "bg-blue-50/70 font-medium dark:bg-blue-950/35"
                            : ""
                        }
                      >
                        <td className="py-2.5 font-semibold text-slate-900 dark:text-white">
                          {d.bhk} BHK
                        </td>
                        <td className="py-2.5 tabular-nums text-slate-600 dark:text-slate-300">
                          {formatInr(d.p25_rent)}
                        </td>
                        <td className="py-2.5 font-bold tabular-nums text-slate-900 dark:text-white">
                          {formatInr(d.median_rent)}
                        </td>
                        <td className="py-2.5 tabular-nums text-slate-600 dark:text-slate-300">
                          {formatInr(d.p75_rent)}
                        </td>
                        <td className="py-2.5 tabular-nums text-slate-700 dark:text-slate-200">
                          ₹{d.median_rent_per_sqft.toFixed(1)}/sqft
                        </td>
                        <td className="py-2.5">
                          <ConfidenceBadge
                            confidence={d.confidence}
                            listingCount={d.listing_count}
                            compact
                          />
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>

              {/* Visual P25–P75 Range Comparison Bars */}
              <div className="mt-4 space-y-2 border-t border-slate-100 pt-3 dark:border-slate-800">
                <div className="text-[11px] font-semibold uppercase tracking-wide text-slate-500 dark:text-slate-400">
                  Typical P25–P75 Asking Range Visual
                </div>
                {detail.distributions_by_bhk.map((d) => {
                  const leftPct = Math.round((d.p25_rent / maxP75) * 100);
                  const widthPct = Math.max(
                    6,
                    Math.round(((d.p75_rent - d.p25_rent) / maxP75) * 100)
                  );
                  const medPct = Math.round((d.median_rent / maxP75) * 100);
                  return (
                    <div
                      key={d.bhk}
                      className="flex items-center gap-3 text-xs"
                    >
                      <span className="w-12 shrink-0 font-semibold text-slate-700 dark:text-slate-200">
                        {d.bhk} BHK
                      </span>
                      <div className="relative h-3 flex-1 rounded-full bg-slate-100 dark:bg-slate-800">
                        <div
                          className={`absolute top-0 h-3 rounded-full ${
                            d.bhk === bhk
                              ? "bg-blue-600/80"
                              : "bg-slate-400/70 dark:bg-slate-600"
                          }`}
                          style={{
                            left: `${leftPct}%`,
                            width: `${widthPct}%`,
                          }}
                        />
                        <span
                          title={`Median ${formatInr(d.median_rent)}`}
                          className="absolute -top-0.5 h-4 w-1 rounded-full bg-slate-900 dark:bg-white"
                          style={{ left: `${medPct}%` }}
                        />
                      </div>
                      <span className="w-24 shrink-0 text-right tabular-nums text-[11px] text-slate-600 dark:text-slate-300">
                        {formatInr(d.median_rent)}
                      </span>
                    </div>
                  );
                })}
              </div>
            </>
          ) : (
            <p className="mt-4 rounded-lg bg-slate-50 p-4 text-xs text-slate-600 dark:bg-slate-800 dark:text-slate-300">
              Not enough data: no 1/2/3 BHK asking listings recorded for this cohort.
            </p>
          )}

          {/* Furnishing Breakdown */}
          {detail.furnishing_breakdown.length > 0 && (
            <div className="mt-5 border-t border-slate-100 pt-4 dark:border-slate-800">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                {bhk} BHK Breakdown by Furnishing
              </h3>
              <div className="mt-2.5 grid grid-cols-1 gap-2 sm:grid-cols-3">
                {detail.furnishing_breakdown.map((f) => (
                  <div
                    key={f.furnishing}
                    className="rounded-lg border border-slate-200 bg-slate-50 p-2.5 text-xs dark:border-slate-700 dark:bg-slate-800/70"
                  >
                    <div className="font-semibold text-slate-800 dark:text-slate-100">
                      {f.furnishing}
                    </div>
                    <div className="mt-0.5 text-sm font-bold tabular-nums text-slate-900 dark:text-white">
                      {formatInr(f.median_rent)}
                    </div>
                    <div className="text-[11px] tabular-nums text-slate-500 dark:text-slate-400">
                      ₹{f.median_rent_per_sqft.toFixed(1)}/sqft ·{" "}
                      {f.listing_count} listings
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Secondary Cohort Cross-Check */}
          {detail.secondary_cohort_check && (
            <div className="mt-5 rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-xs dark:border-slate-700 dark:bg-slate-800/70">
              <div className="font-semibold text-slate-800 dark:text-slate-100">
                Cross-Cohort Reference (
                {detail.secondary_cohort_check.dataset.slug} ·{" "}
                {formatSnapshotMonthYear(
                  detail.secondary_cohort_check.dataset.snapshot_date
                )}
                ):
              </div>
              <div className="mt-1.5 flex flex-wrap gap-4 tabular-nums text-slate-600 dark:text-slate-300">
                {detail.secondary_cohort_check.distributions_by_bhk.map(
                  (sd) => (
                    <span key={sd.bhk}>
                      <strong>{sd.bhk} BHK:</strong> {formatInr(sd.median_rent)}{" "}
                      median ({sd.listing_count} listings, {sd.confidence})
                    </span>
                  )
                )}
              </div>
            </div>
          )}
        </section>

        {/* Right: Histogram Chart */}
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-5">
          <h2 className="text-base font-semibold text-slate-900 dark:text-white">
            {bhk} BHK Asking Rent Distribution
          </h2>
          <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
            Count of individual cleaned {bhk} BHK listings across monthly rent brackets ({snapshotLabel}).
          </p>
          <div className="mt-4">
            <RentHistogramChart bins={detail.selected_bhk_histogram} bhk={bhk} />
          </div>
        </section>
      </div>

      {/* Amenities Explorer Breakdown + Metro / Commute */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:col-span-7">
          <div className="flex flex-wrap items-start justify-between gap-2">
            <div>
              <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900 dark:text-white">
                <Trees className="h-4 w-4 text-teal-600 dark:text-teal-400" />
                Amenities &amp; Nearest Distances (OpenStreetMap)
              </h2>
              <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
                Counts within 1 km &amp; 2 km plus distance to the nearest mapped essential.
              </p>
            </div>
            <Link
              href={`/map?locality=${encodeURIComponent(detail.slug)}`}
              className="text-xs font-semibold text-blue-600 hover:underline dark:text-blue-400"
            >
              View pins on Explore Map →
            </Link>
          </div>

          {detail.osm_coverage_note && (
            <div className="mt-3 flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-100">
              <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
              <span>{detail.osm_coverage_note}</span>
            </div>
          )}

          {detail.layer_metrics && detail.layer_metrics.length > 0 ? (
            <div className="mt-3 overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wide text-slate-500 dark:border-slate-800 dark:text-slate-400">
                    <th className="py-2 pr-2 font-semibold">Category</th>
                    <th className="px-2 py-2 text-right font-semibold">1 km</th>
                    <th className="px-2 py-2 text-right font-semibold">2 km</th>
                    <th className="py-2 pl-2 text-right font-semibold">
                      Nearest Mapped
                    </th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                  {detail.layer_metrics.map((m) => (
                    <tr key={m.layer}>
                      <td className="py-2.5 pr-2 font-medium text-slate-900 dark:text-slate-100">
                        {m.label}
                      </td>
                      <td className="px-2 py-2.5 text-right font-semibold tabular-nums text-slate-900 dark:text-white">
                        {m.count_1km}
                      </td>
                      <td className="px-2 py-2.5 text-right tabular-nums text-slate-600 dark:text-slate-300">
                        {m.count_2km}
                      </td>
                      <td className="py-2.5 pl-2 text-right tabular-nums text-slate-700 dark:text-slate-200">
                        <span className="font-semibold">
                          {formatDistanceMeters(m.nearest_m)}
                        </span>
                        {m.nearest_name && (
                          <div className="text-[11px] text-slate-500 dark:text-slate-400">
                            {m.nearest_name}
                          </div>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="mt-3">
              <AmenityBreakdownChart amenities={detail.amenities} />
            </div>
          )}

          {detail.nearby_landmarks.length > 0 && (
            <div className="mt-4 border-t border-slate-100 pt-4 dark:border-slate-800">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
                Closest Named Landmarks (within 1.5 km)
              </h3>
              <div className="mt-2.5 flex flex-wrap gap-1.5">
                {detail.nearby_landmarks.slice(0, 12).map((lm, idx) => (
                  <span
                    key={`${lm.name}-${idx}`}
                    className="inline-flex items-center gap-1 rounded-md border border-slate-200 bg-slate-50 px-2 py-1 text-[11px] text-slate-700 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
                  >
                    <strong className="font-medium text-slate-900 dark:text-white">
                      {lm.name}
                    </strong>
                    <span className="text-slate-400">·</span>
                    <span className="tabular-nums">{lm.distance_m}m</span>
                  </span>
                ))}
              </div>
            </div>
          )}
        </section>

        {/* Metro & All 5 Tech Hub Commutes */}
        <section className="space-y-5 lg:col-span-5">
          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900 dark:text-white">
              <TrainFront className="h-4 w-4 text-purple-600 dark:text-purple-400" />
              Nearest Operational Namma Metro
            </h2>
            {detail.metro.station_name && detail.metro.distance_km !== null ? (
              <div className="mt-3 rounded-lg bg-slate-50 p-3.5 dark:bg-slate-800/80">
                <div className="text-sm font-bold text-slate-900 dark:text-white">
                  {detail.metro.station_name}
                </div>
                <div className="mt-1 flex items-center justify-between text-xs text-slate-600 dark:text-slate-300">
                  <span>
                    Line: <strong>{detail.metro.line || "Namma Metro"}</strong>
                  </span>
                  <span className="tabular-nums">
                    Distance:{" "}
                    <strong>{detail.metro.distance_km.toFixed(2)} km</strong>
                  </span>
                </div>
              </div>
            ) : (
              <p className="mt-2 text-xs text-slate-500 dark:text-slate-400">
                Not enough data: metro proximity unavailable for this locality.
              </p>
            )}
          </div>

          <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <h2 className="flex items-center gap-2 text-base font-semibold text-slate-900 dark:text-white">
              <Building2 className="h-4 w-4 text-blue-600 dark:text-blue-400" />
              Commute to Major Bengaluru Hubs
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 dark:text-slate-400">
              Click any hub to recalculate Value Score &amp; Good for / Watch out for above. Non-peak baseline; expect 1.5x–2.5x longer in peak traffic.
            </p>
            {detail.workplace_commutes.length > 0 ? (
              <div className="mt-3 divide-y divide-slate-100 dark:divide-slate-800">
                {detail.workplace_commutes.map((wc) => {
                  const isActive = wc.workplace_slug === workplace;
                  return (
                    <button
                      key={wc.workplace_slug}
                      type="button"
                      onClick={() => setWorkplace(wc.workplace_slug)}
                      className={`flex min-h-[40px] w-full items-center justify-between rounded-md px-2.5 py-2 text-left text-xs transition-colors ${
                        isActive
                          ? "bg-blue-50 font-semibold text-blue-950 dark:bg-blue-950/60 dark:text-blue-200"
                          : "text-slate-700 hover:bg-slate-50 dark:text-slate-300 dark:hover:bg-slate-800/70"
                      }`}
                    >
                      <span>{wc.short_name}</span>
                      <span className="tabular-nums">
                        <strong>{Math.round(wc.duration_min)} min</strong> (
                        {wc.distance_km.toFixed(1)} km)
                      </span>
                    </button>
                  );
                })}
              </div>
            ) : (
              <p className="mt-3 text-xs text-slate-500 dark:text-slate-400">
                Not enough data: road commute estimates unavailable.
              </p>
            )}
          </div>

          <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-3 text-xs shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <span className="text-slate-600 dark:text-slate-300">
              Spot an inaccurate rent, coordinate, or station?
            </span>
            <ReportIssueModal
              localitySlug={detail.slug}
              localityName={detail.name}
            />
          </div>
        </section>
      </div>
    </div>
  );
}

export function LocalityDetailClient() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-6xl space-y-4 px-4 py-8 sm:px-6">
          <div className="h-8 w-48 animate-pulse rounded bg-slate-200 dark:bg-slate-800" />
          <div className="h-44 animate-pulse rounded-xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900" />
        </div>
      }
    >
      <LocalityDetailContent />
    </Suspense>
  );
}
