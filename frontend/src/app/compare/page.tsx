"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  ArrowLeft,
  Check,
  Database,
  GitCompare,
  RefreshCw,
  Share2,
  Star,
  X,
} from "lucide-react";
import { useCompare } from "@/components/CompareContext";
import { ConfidenceBadge } from "@/components/ConfidenceBadge";
import { ComboboxOption, FuzzyCombobox } from "@/components/FuzzyCombobox";
import { InfoTooltip } from "@/components/InfoTooltip";
import { ReportIssueModal } from "@/components/ReportIssueModal";
import {
  fetchCompare,
  fetchWorkplaces,
  formatDistanceMeters,
  formatInr,
  formatSnapshotMonthYear,
  scoreTierMeta,
} from "@/lib/api";
import { CompareResponse, WorkplacesResponse } from "@/lib/types";

const PRESET_COMPARISONS = [
  {
    label: "Tech Hubs: Whitefield vs Bellandur vs Electronic City",
    ids: ["whitefield", "bellandur", "electronic-city"],
    workplace: "orr-bellandur",
  },
  {
    label: "Metro Corridors: Indiranagar vs JP Nagar vs Rajajinagar",
    ids: ["indiranagar", "jp-nagar", "rajajinagar"],
    workplace: "koramangala",
  },
  {
    label: "North vs South Value: Yelahanka vs BTM Layout vs Hebbal",
    ids: ["yelahanka", "btm-layout", "hebbal"],
    workplace: "manyata-tech-park",
  },
];

function CompareContent() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const { items: contextItems, removeItem, clearItems } = useCompare();

  const urlIdsParam = searchParams.get("ids") || "";
  const urlIds = useMemo(
    () =>
      urlIdsParam
        .split(",")
        .map((s) => s.trim().toLowerCase())
        .filter(Boolean)
        .slice(0, 3),
    [urlIdsParam]
  );

  // Use ?ids=... from URL first; fall back to localStorage CompareContext if user opens /compare from nav
  const [selectedSlugs, setSelectedSlugs] = useState<string[]>(() =>
    urlIds.length > 0
      ? urlIds
      : contextItems.map((c) => c.slug).slice(0, 3)
  );
  const [bhk, setBhk] = useState<number>(() => {
    const n = Number(searchParams.get("bhk"));
    return [1, 2, 3].includes(n) ? n : 2;
  });
  const [workplace, setWorkplace] = useState<string>(
    () => searchParams.get("workplace") || "orr-bellandur"
  );
  const [dataset, setDataset] = useState<string>(
    () => searchParams.get("dataset") || "magicbricks_2024"
  );

  const [boot, setBoot] = useState<WorkplacesResponse | null>(null);
  const [compareData, setCompareData] = useState<CompareResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [copied, setCopied] = useState(false);

  // Keep synced if URL ids change externally or CompareContext hydrates after mount
  useEffect(() => {
    if (urlIds.length > 0) {
      setSelectedSlugs(urlIds);
    } else if (contextItems.length > 0 && selectedSlugs.length === 0) {
      setSelectedSlugs(contextItems.map((c) => c.slug).slice(0, 3));
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [urlIdsParam, contextItems]);

  useEffect(() => {
    fetchWorkplaces()
      .then(setBoot)
      .catch(() => {
        // Non-fatal
      });
  }, []);

  const syncUrl = useCallback(
    (nextIds: string[], nextBhk: number, nextWp: string, nextDs: string) => {
      const qs = new URLSearchParams();
      if (nextIds.length > 0) qs.set("ids", nextIds.join(","));
      qs.set("bhk", String(nextBhk));
      qs.set("workplace", nextWp);
      qs.set("dataset", nextDs);
      router.replace(`/compare?${qs.toString()}`, { scroll: false });
    },
    [router]
  );

  const loadComparison = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetchCompare(selectedSlugs, bhk, workplace, dataset);
      setCompareData(resp);
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not load comparison data."
      );
    } finally {
      setLoading(false);
    }
  }, [selectedSlugs, bhk, workplace, dataset]);

  useEffect(() => {
    loadComparison();
  }, [loadComparison]);

  const localityOptions: ComboboxOption[] = useMemo(() => {
    return (boot?.localities ?? [])
      .filter((l) => !selectedSlugs.includes(l.slug))
      .map((l) => ({
        value: l.slug,
        label: l.name,
        subtitle: l.zone ? `${l.zone} Bengaluru` : "Bengaluru locality",
      }));
  }, [boot, selectedSlugs]);

  const addLocality = (slug: string) => {
    if (!slug || selectedSlugs.includes(slug) || selectedSlugs.length >= 3) {
      return;
    }
    const next = [...selectedSlugs, slug];
    setSelectedSlugs(next);
    syncUrl(next, bhk, workplace, dataset);
  };

  const handleRemoveSlug = (slug: string) => {
    const next = selectedSlugs.filter((s) => s !== slug);
    setSelectedSlugs(next);
    removeItem(slug);
    syncUrl(next, bhk, workplace, dataset);
  };

  const handleClear = () => {
    setSelectedSlugs([]);
    clearItems();
    syncUrl([], bhk, workplace, dataset);
  };

  const handleCopyShare = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // Ignore clipboard failures
    }
  };

  const isWinner = (metricKey: string, slug: string): boolean => {
    const list = compareData?.winners?.[metricKey] || [];
    return list.includes(slug);
  };

  const items = compareData?.items ?? [];
  const snapshotLabel = compareData
    ? formatSnapshotMonthYear(compareData.dataset.snapshot_date)
    : dataset === "magicbricks_2024"
    ? "Oct 2024"
    : "Jun 2021";

  return (
    <div className="mx-auto max-w-7xl space-y-5 px-4 py-6 sm:px-6">
      {/* Header */}
      <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
        <div>
          <Link
            href="/results"
            className="inline-flex items-center gap-1 text-xs font-semibold text-slate-500 hover:text-blue-600 dark:text-slate-400 dark:hover:text-blue-400"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            Back to Ranked Results
          </Link>
          <h1 className="mt-1 flex items-center gap-2 text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
            <GitCompare className="h-6 w-6 text-blue-600 dark:text-blue-400" />
            Compare Neighborhoods Side by Side
          </h1>
          <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-300 sm:text-sm">
            Compare 2–3 Bengaluru localities on asking rent, rent per sq ft, commute time to your workplace, metro access, and 1 km essentials.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <button
            type="button"
            onClick={handleCopyShare}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 shadow-sm hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
          >
            {copied ? (
              <>
                <Check className="h-3.5 w-3.5 text-teal-600" />
                <span>Link Copied</span>
              </>
            ) : (
              <>
                <Share2 className="h-3.5 w-3.5" />
                <span>Share Comparison</span>
              </>
            )}
          </button>
          <ReportIssueModal triggerClassName="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200" />
        </div>
      </div>

      {/* Controls Bar: Add Locality + BHK + Workplace + Cohort */}
      <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <div className="grid grid-cols-1 gap-4 lg:grid-cols-12 lg:items-end">
          <div className="lg:col-span-5">
            <FuzzyCombobox
              id="compare-add-locality"
              label={`Add locality to compare (${selectedSlugs.length}/3 selected)`}
              placeholder={
                selectedSlugs.length >= 3
                  ? "Maximum 3 localities selected — remove one to add another"
                  : "Search locality (e.g. JP Nagar, Whitefield, Kormangala)..."
              }
              options={localityOptions}
              value=""
              onSelect={addLocality}
            />
          </div>

          <div className="flex flex-wrap items-center gap-3 lg:col-span-7 lg:justify-end">
            {/* BHK Chips */}
            <div
              role="group"
              aria-label="Comparison BHK"
              className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5 dark:border-slate-700 dark:bg-slate-800"
            >
              {[1, 2, 3].map((b) => (
                <button
                  key={b}
                  type="button"
                  onClick={() => {
                    setBhk(b);
                    syncUrl(selectedSlugs, b, workplace, dataset);
                  }}
                  className={`min-h-[36px] rounded-md px-3 text-xs font-semibold transition-colors ${
                    bhk === b
                      ? "bg-blue-600 text-white"
                      : "text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
                  }`}
                >
                  {b} BHK
                </button>
              ))}
            </div>

            {/* Workplace Select */}
            <label className="flex items-center gap-1.5 text-xs font-medium text-slate-600 dark:text-slate-300">
              <span>Office:</span>
              <select
                value={workplace}
                onChange={(e) => {
                  const wp = e.target.value;
                  setWorkplace(wp);
                  syncUrl(selectedSlugs, bhk, wp, dataset);
                }}
                className="min-h-[38px] rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100"
              >
                {(boot?.workplaces ?? []).map((w) => (
                  <option key={w.slug} value={w.slug}>
                    {w.short_name}
                  </option>
                ))}
              </select>
            </label>

            {/* Dataset Toggle */}
            <button
              type="button"
              onClick={() => {
                const nextDs =
                  dataset === "magicbricks_2024"
                    ? "makaan_2021"
                    : "magicbricks_2024";
                setDataset(nextDs);
                syncUrl(selectedSlugs, bhk, workplace, nextDs);
              }}
              className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-200"
            >
              <Database className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
              {snapshotLabel}
            </button>
          </div>
        </div>

        {/* Selected Locality Pills */}
        {selectedSlugs.length > 0 && (
          <div className="mt-3 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
            {selectedSlugs.map((slug) => {
              const matched =
                items.find((i) => i.slug === slug)?.name ||
                boot?.localities.find((l) => l.slug === slug)?.name ||
                slug;
              return (
                <span
                  key={slug}
                  className="inline-flex items-center gap-1.5 rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-900 ring-1 ring-inset ring-blue-600/20 dark:bg-blue-950/60 dark:text-blue-200 dark:ring-blue-400/30"
                >
                  <span>{matched}</span>
                  <button
                    type="button"
                    aria-label={`Remove ${matched}`}
                    onClick={() => handleRemoveSlug(slug)}
                    className="rounded-full p-0.5 hover:bg-blue-200/60 dark:hover:bg-blue-900"
                  >
                    <X className="h-3.5 w-3.5" />
                  </button>
                </span>
              );
            })}
            <button
              type="button"
              onClick={handleClear}
              className="text-xs font-medium text-slate-500 underline hover:text-slate-800 dark:text-slate-400 dark:hover:text-white"
            >
              Clear all
            </button>
          </div>
        )}
      </section>

      {error && (
        <div className="flex flex-col items-start justify-between gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 dark:border-amber-800 dark:bg-amber-950/60 sm:flex-row sm:items-center">
          <div className="flex items-start gap-2 text-sm text-amber-950 dark:text-amber-100">
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={loadComparison}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        </div>
      )}

      {/* Empty State with One-Click Preset Matchups */}
      {!loading && selectedSlugs.length === 0 && (
        <section className="rounded-2xl border border-dashed border-slate-300 bg-white p-8 text-center dark:border-slate-700 dark:bg-slate-900">
          <GitCompare className="mx-auto h-10 w-10 text-blue-600 dark:text-blue-400" />
          <h2 className="mt-3 text-lg font-bold text-slate-900 dark:text-white">
            Pick 2 or 3 neighborhoods to compare
          </h2>
          <p className="mx-auto mt-1 max-w-md text-xs text-slate-600 dark:text-slate-300 sm:text-sm">
            Use the search box above, shortlist cards on Results, or try one of these common comparisons:
          </p>
          <div className="mt-5 flex flex-wrap justify-center gap-2.5">
            {PRESET_COMPARISONS.map((preset) => (
              <button
                key={preset.label}
                type="button"
                onClick={() => {
                  setSelectedSlugs(preset.ids);
                  setWorkplace(preset.workplace);
                  syncUrl(preset.ids, bhk, preset.workplace, dataset);
                }}
                className="min-h-[42px] rounded-xl border border-slate-200 bg-slate-50 px-4 py-2 text-xs font-semibold text-slate-800 hover:border-blue-400 hover:bg-blue-50 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-100 dark:hover:bg-blue-950/50"
              >
                {preset.label}
              </button>
            ))}
          </div>
        </section>
      )}

      {/* Loading Skeleton */}
      {loading && selectedSlugs.length > 0 && (
        <div className="h-96 animate-pulse rounded-2xl border border-slate-200 bg-white dark:border-slate-800 dark:bg-slate-900" />
      )}

      {/* Side-by-Side Comparison Table */}
      {!loading && items.length > 0 && (
        <section className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
          {items.length === 1 && (
            <div className="border-b border-blue-200 bg-blue-50/80 px-4 py-2.5 text-xs text-blue-900 dark:border-blue-900 dark:bg-blue-950/50 dark:text-blue-200">
              Add at least one more locality above to highlight the better value in each row.
            </div>
          )}

          <div className="overflow-x-auto">
            <table className="w-full min-w-[640px] border-collapse text-left text-xs">
              <thead>
                <tr className="border-b border-slate-200 bg-slate-50 dark:border-slate-800 dark:bg-slate-800/70">
                  <th className="sticky left-0 z-10 w-52 bg-slate-50 p-4 text-xs font-bold uppercase tracking-wide text-slate-500 dark:bg-slate-800/95 dark:text-slate-300">
                    Metric ({bhk} BHK · {snapshotLabel})
                  </th>
                  {items.map((item) => (
                    <th key={item.slug} className="min-w-[180px] p-4 align-top">
                      <div className="flex items-start justify-between gap-2">
                        <div>
                          <Link
                            href={`/localities/${encodeURIComponent(
                              item.slug
                            )}?bhk=${bhk}&workplace=${encodeURIComponent(
                              workplace
                            )}&dataset=${encodeURIComponent(dataset)}`}
                            className="text-base font-bold text-slate-900 hover:text-blue-600 dark:text-white dark:hover:text-blue-400"
                          >
                            {item.name}
                          </Link>
                          <div className="text-[11px] font-normal text-slate-500 dark:text-slate-400">
                            {item.zone
                              ? `${item.zone} Bengaluru`
                              : "Bengaluru"}
                          </div>
                        </div>
                        <button
                          type="button"
                          aria-label={`Remove ${item.name}`}
                          onClick={() => handleRemoveSlug(item.slug)}
                          className="rounded-md p-1 text-slate-400 hover:bg-slate-200 hover:text-slate-700 dark:hover:bg-slate-700 dark:hover:text-white"
                        >
                          <X className="h-4 w-4" />
                        </button>
                      </div>
                    </th>
                  ))}
                </tr>
              </thead>

              <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                {/* Sample Confidence Row */}
                <tr>
                  <th className="sticky left-0 bg-white p-3.5 font-semibold text-slate-700 dark:bg-slate-900 dark:text-slate-200">
                    <span className="inline-flex items-center gap-1">
                      Sample &amp; Confidence
                      <InfoTooltip
                        label="About sample size confidence"
                        explanation="Asking listings behind these figures. Areas under 15 listings show Limited data."
                      />
                    </span>
                  </th>
                  {items.map((item) => (
                    <td key={item.slug} className="p-3.5">
                      {item.has_rent_data ? (
                        <ConfidenceBadge
                          confidence={item.confidence}
                          listingCount={item.listing_count}
                        />
                      ) : (
                        <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-medium text-amber-900 ring-1 ring-amber-500/30 dark:bg-amber-950/60 dark:text-amber-200">
                          <AlertTriangle className="h-3.5 w-3.5" />
                          Limited · {item.listing_count} listings
                        </span>
                      )}
                    </td>
                  ))}
                </tr>

                {/* Value Score Row */}
                <tr>
                  <th className="sticky left-0 bg-white p-3.5 font-semibold text-slate-700 dark:bg-slate-900 dark:text-slate-200">
                    Value Score (to {compareData?.workplace.name.split("(")[0].trim()})
                  </th>
                  {items.map((item) => {
                    const win = isWinner("value_score", item.slug);
                    return (
                      <td
                        key={item.slug}
                        className={`p-3.5 tabular-nums ${
                          win
                            ? "bg-sky-50/80 dark:bg-sky-950/35"
                            : ""
                        }`}
                      >
                        {item.value_score !== null ? (
                          <div className="flex items-center gap-2">
                            <span
                              className={`inline-flex items-center gap-1 rounded-lg px-2.5 py-1 text-xs font-bold ${
                                scoreTierMeta(item.value_score).classes
                              }`}
                            >
                              {scoreTierMeta(item.value_score).symbol}{" "}
                              {item.value_score.toFixed(1)}
                            </span>
                            {win && (
                              <span className="inline-flex items-center gap-0.5 text-[11px] font-bold text-blue-700 dark:text-blue-300">
                                <Star className="h-3 w-3 fill-current" /> Best
                              </span>
                            )}
                          </div>
                        ) : (
                          <span className="text-slate-500 dark:text-slate-400">
                            Not enough data
                          </span>
                        )}
                      </td>
                    );
                  })}
                </tr>

                {/* Median Asking Rent Row */}
                <tr>
                  <th className="sticky left-0 bg-white p-3.5 font-semibold text-slate-700 dark:bg-slate-900 dark:text-slate-200">
                    Median Asking Rent ({bhk} BHK)
                    <div className="text-[11px] font-normal text-slate-500 dark:text-slate-400">
                      Asking listings ({snapshotLabel})
                    </div>
                  </th>
                  {items.map((item) => {
                    const win = isWinner("median_rent", item.slug);
                    return (
                      <td
                        key={item.slug}
                        className={`p-3.5 tabular-nums ${
                          win ? "bg-sky-50/80 dark:bg-sky-950/35" : ""
                        }`}
                      >
                        {item.median_rent !== null ? (
                          <>
                            <div className="flex items-center gap-1.5 text-sm font-bold text-slate-900 dark:text-white">
                              <span>{formatInr(item.median_rent)}/mo</span>
                              {win && (
                                <span className="inline-flex items-center gap-0.5 rounded bg-blue-600 px-1.5 py-0.5 text-[10px] font-bold text-white">
                                  ★ Lowest
                                </span>
                              )}
                            </div>
                            {item.p25_rent !== null &&
                              item.p75_rent !== null && (
                                <div className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                                  Typical P25–P75: {formatInr(item.p25_rent)} –{" "}
                                  {formatInr(item.p75_rent)}
                                </div>
                              )}
                          </>
                        ) : (
                          <span className="text-slate-500 dark:text-slate-400">
                            Not enough data
                          </span>
                        )}
                      </td>
                    );
                  })}
                </tr>

                {/* Rent per sq ft Row */}
                <tr>
                  <th className="sticky left-0 bg-white p-3.5 font-semibold text-slate-700 dark:bg-slate-900 dark:text-slate-200">
                    <span className="inline-flex items-center gap-1">
                      Rent per sq ft
                      <InfoTooltip
                        label="Rent per sq ft explanation"
                        explanation="Asking monthly rent divided by listed sq ft — helps compare apartment size fairly."
                      />
                    </span>
                  </th>
                  {items.map((item) => {
                    const win = isWinner("median_rent_per_sqft", item.slug);
                    return (
                      <td
                        key={item.slug}
                        className={`p-3.5 tabular-nums ${
                          win ? "bg-sky-50/80 dark:bg-sky-950/35" : ""
                        }`}
                      >
                        {item.median_rent_per_sqft !== null ? (
                          <>
                            <div className="flex items-center gap-1.5 font-bold text-slate-900 dark:text-white">
                              <span>
                                ₹{item.median_rent_per_sqft.toFixed(1)}/sqft
                              </span>
                              {win && (
                                <span className="text-[11px] font-bold text-blue-700 dark:text-blue-300">
                                  ★ Best value
                                </span>
                              )}
                            </div>
                            {item.median_area_sqft !== null && (
                              <div className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                                Median flat: {Math.round(item.median_area_sqft)} sq ft
                              </div>
                            )}
                          </>
                        ) : (
                          <span className="text-slate-500 dark:text-slate-400">
                            Not enough data
                          </span>
                        )}
                      </td>
                    );
                  })}
                </tr>

                {/* Commute Time Row */}
                <tr>
                  <th className="sticky left-0 bg-white p-3.5 font-semibold text-slate-700 dark:bg-slate-900 dark:text-slate-200">
                    Road Commute to Office
                    <div className="text-[11px] font-normal text-slate-500 dark:text-slate-400">
                      Non-peak OSRM baseline
                    </div>
                  </th>
                  {items.map((item) => {
                    const win = isWinner("commute_min", item.slug);
                    return (
                      <td
                        key={item.slug}
                        className={`p-3.5 tabular-nums ${
                          win ? "bg-sky-50/80 dark:bg-sky-950/35" : ""
                        }`}
                      >
                        {item.commute_min !== null && item.commute_km !== null ? (
                          <div className="flex items-center gap-1.5">
                            <span className="font-bold text-slate-900 dark:text-white">
                              {Math.round(item.commute_min)} min
                            </span>
                            <span className="text-slate-500 dark:text-slate-400">
                              ({item.commute_km.toFixed(1)} km)
                            </span>
                            {win && (
                              <span className="text-[11px] font-bold text-blue-700 dark:text-blue-300">
                                ★ Shortest
                              </span>
                            )}
                          </div>
                        ) : (
                          <span className="text-slate-500 dark:text-slate-400">
                            Not enough data
                          </span>
                        )}
                      </td>
                    );
                  })}
                </tr>

                {/* Nearest Metro Row */}
                <tr>
                  <th className="sticky left-0 bg-white p-3.5 font-semibold text-slate-700 dark:bg-slate-900 dark:text-slate-200">
                    Nearest Operational Metro
                  </th>
                  {items.map((item) => {
                    const win = isWinner("metro_distance_km", item.slug);
                    return (
                      <td
                        key={item.slug}
                        className={`p-3.5 tabular-nums ${
                          win ? "bg-sky-50/80 dark:bg-sky-950/35" : ""
                        }`}
                      >
                        {item.metro.station_name &&
                        item.metro.distance_km !== null ? (
                          <>
                            <div className="flex items-center gap-1.5 font-bold text-slate-900 dark:text-white">
                              <span>{item.metro.distance_km.toFixed(2)} km</span>
                              {win && (
                                <span className="text-[11px] font-bold text-blue-700 dark:text-blue-300">
                                  ★ Closest
                                </span>
                              )}
                            </div>
                            <div className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                              {item.metro.station_name} (
                              {item.metro.line || "Namma Metro"})
                            </div>
                          </>
                        ) : (
                          <span className="text-slate-500 dark:text-slate-400">
                            Not enough data
                          </span>
                        )}
                      </td>
                    );
                  })}
                </tr>

                {/* Amenity Score Row */}
                <tr>
                  <th className="sticky left-0 bg-white p-3.5 font-semibold text-slate-700 dark:bg-slate-900 dark:text-slate-200">
                    OSM Amenity Score
                  </th>
                  {items.map((item) => {
                    const win = isWinner("amenity_score", item.slug);
                    return (
                      <td
                        key={item.slug}
                        className={`p-3.5 tabular-nums ${
                          win ? "bg-sky-50/80 dark:bg-sky-950/35" : ""
                        }`}
                      >
                        {item.amenity_score !== null ? (
                          <>
                            <div className="flex items-center gap-1.5 font-bold text-slate-900 dark:text-white">
                              <span>{item.amenity_score.toFixed(0)} / 100</span>
                              {win && (
                                <span className="text-[11px] font-bold text-blue-700 dark:text-blue-300">
                                  ★ Highest
                                </span>
                              )}
                            </div>
                            <div className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                              {item.total_pois_2km} POIs within 2 km
                              {item.is_sparse_osm ? " (sparse OSM)" : ""}
                            </div>
                          </>
                        ) : (
                          <span className="text-slate-500 dark:text-slate-400">
                            Not enough data
                          </span>
                        )}
                      </td>
                    );
                  })}
                </tr>

                {/* 1 km Amenity Layer Breakdown Rows */}
                {(items[0]?.layer_metrics ?? []).map((layerMeta) => {
                  const winKey = `${layerMeta.layer}_1km`;
                  return (
                    <tr key={layerMeta.layer}>
                      <th className="sticky left-0 bg-white p-3.5 font-medium text-slate-700 dark:bg-slate-900 dark:text-slate-300">
                        {layerMeta.label}
                        <div className="text-[11px] font-normal text-slate-500 dark:text-slate-400">
                          Count in 1 km · Nearest
                        </div>
                      </th>
                      {items.map((item) => {
                        const metric = item.layer_metrics.find(
                          (m) => m.layer === layerMeta.layer
                        );
                        const win = isWinner(winKey, item.slug);
                        return (
                          <td
                            key={item.slug}
                            className={`p-3.5 tabular-nums ${
                              win ? "bg-sky-50/80 dark:bg-sky-950/35" : ""
                            }`}
                          >
                            {metric ? (
                              <>
                                <div className="flex items-center gap-1.5 font-semibold text-slate-900 dark:text-white">
                                  <span>{metric.count_1km} within 1 km</span>
                                  {win && (
                                    <span className="text-[11px] font-bold text-blue-700 dark:text-blue-300">
                                      ★
                                    </span>
                                  )}
                                </div>
                                <div className="mt-0.5 text-[11px] text-slate-500 dark:text-slate-400">
                                  Nearest:{" "}
                                  {formatDistanceMeters(metric.nearest_m)}
                                </div>
                              </>
                            ) : (
                              <span className="text-slate-500 dark:text-slate-400">
                                Not enough data
                              </span>
                            )}
                          </td>
                        );
                      })}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          <div className="border-t border-slate-100 bg-slate-50/80 px-4 py-3 text-[11px] text-slate-600 dark:border-slate-800 dark:bg-slate-800/40 dark:text-slate-400">
            ★ Highlights indicate the better metric in each row using colorblind-safe blue tinting (never red vs. green alone). {compareData?.commute_notice}
          </div>
        </section>
      )}
    </div>
  );
}

export default function ComparePage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
          <div className="h-80 animate-pulse rounded-2xl bg-slate-200 dark:bg-slate-800" />
        </div>
      }
    >
      <CompareContent />
    </Suspense>
  );
}
