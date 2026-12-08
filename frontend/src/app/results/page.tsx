"use client";

import { Suspense, useCallback, useEffect, useMemo, useState } from "react";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  AlertTriangle,
  ListFilter,
  Map as MapIcon,
  RefreshCw,
  SlidersHorizontal,
  X,
} from "lucide-react";
import { EmptyStateWithUnlocks } from "@/components/EmptyStateWithUnlocks";
import { FilterBar, ResultsFilterValues } from "@/components/FilterBar";
import { LocalityCard } from "@/components/LocalityCard";
import { PrioritySliders } from "@/components/PrioritySliders";
import { RentMap } from "@/components/RentMap";
import { SkeletonResults } from "@/components/SkeletonResults";
import { fetchSearchResults, fetchWorkplaces } from "@/lib/api";
import { DEFAULT_WEIGHTS, recalculateAndRankClient } from "@/lib/scoringClient";
import {
  PriorityWeights,
  SearchResponse,
  UnlockSuggestion,
  WorkplacesResponse,
} from "@/lib/types";

function parseInitialFilters(sp: URLSearchParams): ResultsFilterValues {
  const cLat = sp.get("custom_lat");
  const cLng = sp.get("custom_lng");
  const hasCustom = cLat !== null && cLng !== null && !Number.isNaN(Number(cLat)) && !Number.isNaN(Number(cLng));

  const bhkNum = Number(sp.get("bhk"));
  const bhk = [1, 2, 3].includes(bhkNum) ? bhkNum : 2;

  const minRent = Math.max(0, Number(sp.get("min_rent")) || 0);
  const maxRentRaw = Number(sp.get("max_rent"));
  const maxRent = !Number.isNaN(maxRentRaw) && maxRentRaw > 0 ? maxRentRaw : 50000;

  const maxCommRaw = sp.get("max_commute");
  const maxCommute =
    maxCommRaw && !Number.isNaN(Number(maxCommRaw)) && Number(maxCommRaw) < 90
      ? Number(maxCommRaw)
      : null;

  return {
    workplaceMode: hasCustom ? "custom" : "preset",
    workplaceSlug: sp.get("workplace") || "orr-bellandur",
    customLat: hasCustom ? Number(cLat) : null,
    customLng: hasCustom ? Number(cLng) : null,
    bhk,
    minRent,
    maxRent,
    furnishing: sp.get("furnishing") || "any",
    maxCommute,
    nearMetro: sp.get("near_metro") === "true",
    dataset: sp.get("dataset") || "magicbricks_2024",
  };
}

function parseInitialWeights(sp: URLSearchParams): PriorityWeights {
  const parseW = (k: string, fallback: number) => {
    const raw = sp.get(k);
    if (raw === null) return fallback;
    const n = Number(raw);
    return !Number.isNaN(n) && n >= 0 && n <= 100 ? n : fallback;
  };
  return {
    rent: parseW("w_rent", DEFAULT_WEIGHTS.rent),
    commute: parseW("w_commute", DEFAULT_WEIGHTS.commute),
    amenity: parseW("w_amenity", DEFAULT_WEIGHTS.amenity),
    metro: parseW("w_metro", DEFAULT_WEIGHTS.metro),
  };
}

function ResultsContent() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [bootData, setBootData] = useState<WorkplacesResponse | null>(null);
  const [searchData, setSearchData] = useState<SearchResponse | null>(null);

  const [filters, setFilters] = useState<ResultsFilterValues>(() =>
    parseInitialFilters(searchParams)
  );
  const [weights, setWeights] = useState<PriorityWeights>(() =>
    parseInitialWeights(searchParams)
  );
  const [includeLowConfidence, setIncludeLowConfidence] = useState(true);
  const [selectedSlug, setSelectedSlug] = useState<string | null>(null);
  const [mobileTab, setMobileTab] = useState<"list" | "map">("list");
  const [mobilePanel, setMobilePanel] = useState<"none" | "filters" | "priorities">("none");
  const [copiedShare, setCopiedShare] = useState(false);

  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let active = true;
    fetchWorkplaces()
      .then((res) => {
        if (active) setBootData(res);
      })
      .catch((err: unknown) => {
        if (active) {
          setError(
            err instanceof Error ? err.message : "Failed to load metadata."
          );
        }
      });
    return () => {
      active = false;
    };
  }, []);

  // Keep shareable URL query string synced with filters + weights
  useEffect(() => {
    const qs = new URLSearchParams();
    if (
      filters.workplaceMode === "custom" &&
      filters.customLat !== null &&
      filters.customLng !== null
    ) {
      qs.set("custom_lat", String(filters.customLat));
      qs.set("custom_lng", String(filters.customLng));
    } else {
      qs.set("workplace", filters.workplaceSlug);
    }
    qs.set("bhk", String(filters.bhk));
    if (filters.minRent > 0) qs.set("min_rent", String(filters.minRent));
    qs.set("max_rent", String(filters.maxRent));
    if (filters.furnishing !== "any") qs.set("furnishing", filters.furnishing);
    if (filters.maxCommute !== null)
      qs.set("max_commute", String(filters.maxCommute));
    if (filters.nearMetro) qs.set("near_metro", "true");
    if (filters.dataset !== "magicbricks_2024")
      qs.set("dataset", filters.dataset);

    if (
      weights.rent !== DEFAULT_WEIGHTS.rent ||
      weights.commute !== DEFAULT_WEIGHTS.commute ||
      weights.amenity !== DEFAULT_WEIGHTS.amenity ||
      weights.metro !== DEFAULT_WEIGHTS.metro
    ) {
      qs.set("w_rent", String(weights.rent));
      qs.set("w_commute", String(weights.commute));
      qs.set("w_amenity", String(weights.amenity));
      qs.set("w_metro", String(weights.metro));
    }

    router.replace(`/results?${qs.toString()}`, { scroll: false });
  }, [filters, weights, router]);

  const executeSearch = useCallback(async (current: ResultsFilterValues) => {
    setLoading(true);
    setError(null);
    try {
      const resp = await fetchSearchResults({
        workplace:
          current.workplaceMode === "preset" ? current.workplaceSlug : undefined,
        customLat:
          current.workplaceMode === "custom" && current.customLat !== null
            ? current.customLat
            : undefined,
        customLng:
          current.workplaceMode === "custom" && current.customLng !== null
            ? current.customLng
            : undefined,
        customLabel:
          current.workplaceMode === "custom" ? "Custom Office Pin" : undefined,
        bhk: current.bhk,
        minRent: current.minRent,
        maxRent: current.maxRent,
        furnishing: current.furnishing,
        maxCommute: current.maxCommute,
        nearMetro: current.nearMetro,
        dataset: current.dataset,
      });
      setSearchData(resp);
      setSelectedSlug((prev) =>
        resp.results.some((r) => r.slug === prev) ? prev : null
      );
    } catch (err: unknown) {
      setError(
        err instanceof Error ? err.message : "Failed to fetch locality rankings."
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const t = setTimeout(() => executeSearch(filters), 180);
    return () => clearTimeout(t);
  }, [filters, executeSearch]);

  const liveRanked = useMemo(() => {
    if (!searchData) return [];
    return recalculateAndRankClient(
      searchData.results,
      weights,
      includeLowConfidence
    );
  }, [searchData, weights, includeLowConfidence]);

  const tier1Results = useMemo(
    () => liveRanked.filter((r) => r.ranking_tier === 1),
    [liveRanked]
  );
  const tier2Results = useMemo(
    () => liveRanked.filter((r) => r.ranking_tier === 2),
    [liveRanked]
  );

  const handleCopyShareUrl = async () => {
    try {
      await navigator.clipboard.writeText(window.location.href);
      setCopiedShare(true);
      setTimeout(() => setCopiedShare(false), 2000);
    } catch {
      // Ignore clipboard permission errors
    }
  };

  const handleApplyUnlock = (sug: UnlockSuggestion) => {
    setFilters((prev) => ({
      ...prev,
      maxRent: sug.new_max_rent ?? prev.maxRent,
      maxCommute:
        sug.new_max_commute !== null
          ? sug.new_max_commute >= 90
            ? null
            : sug.new_max_commute
          : prev.maxCommute,
      nearMetro:
        sug.new_near_metro !== null ? sug.new_near_metro : prev.nearMetro,
      furnishing: sug.new_furnishing ?? prev.furnishing,
    }));
  };

  const handleCustomPinClick = useCallback((lat: number, lng: number) => {
    setFilters((prev) => ({
      ...prev,
      workplaceMode: "custom",
      customLat: lat,
      customLng: lng,
    }));
  }, []);

  const workplaceForLinks =
    filters.workplaceMode === "preset" ? filters.workplaceSlug : "orr-bellandur";

  return (
    <div className="mx-auto max-w-7xl space-y-4 px-4 py-4 sm:px-6 sm:py-5">
      {/* Desktop Filters + Priorities */}
      <div className="hidden space-y-4 lg:block">
        <FilterBar
          workplaces={bootData?.workplaces ?? []}
          localities={bootData?.localities ?? []}
          datasets={bootData?.datasets ?? []}
          values={filters}
          onChange={setFilters}
          onCopyShareUrl={handleCopyShareUrl}
          copiedShare={copiedShare}
        />
        <PrioritySliders
          weights={weights}
          onChange={setWeights}
          includeLowConfidence={includeLowConfidence}
          onToggleLowConfidence={setIncludeLowConfidence}
        />
      </div>

      {/* Mobile Compact Action Bar + List/Map Toggle */}
      <div className="space-y-2 lg:hidden">
        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() =>
              setMobilePanel((p) => (p === "filters" ? "none" : "filters"))
            }
            className="inline-flex min-h-[42px] flex-1 items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-800 shadow-sm dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          >
            <ListFilter className="h-4 w-4 text-blue-600" />
            <span>Filters</span>
          </button>
          <button
            type="button"
            onClick={() =>
              setMobilePanel((p) => (p === "priorities" ? "none" : "priorities"))
            }
            className="inline-flex min-h-[42px] flex-1 items-center justify-center gap-1.5 rounded-xl border border-slate-200 bg-white px-3 text-xs font-semibold text-slate-800 shadow-sm dark:border-slate-700 dark:bg-slate-900 dark:text-slate-100"
          >
            <SlidersHorizontal className="h-4 w-4 text-blue-600" />
            <span>Priorities</span>
          </button>
        </div>

        {mobilePanel === "filters" && (
          <div className="relative">
            <button
              type="button"
              aria-label="Close filters"
              onClick={() => setMobilePanel("none")}
              className="mb-1 ml-auto flex items-center gap-1 text-xs font-semibold text-slate-500"
            >
              <X className="h-3.5 w-3.5" /> Close filters
            </button>
            <FilterBar
              workplaces={bootData?.workplaces ?? []}
              localities={bootData?.localities ?? []}
              datasets={bootData?.datasets ?? []}
              values={filters}
              onChange={setFilters}
              onCopyShareUrl={handleCopyShareUrl}
              copiedShare={copiedShare}
            />
          </div>
        )}

        {mobilePanel === "priorities" && (
          <div className="relative">
            <button
              type="button"
              aria-label="Close priorities"
              onClick={() => setMobilePanel("none")}
              className="mb-1 ml-auto flex items-center gap-1 text-xs font-semibold text-slate-500"
            >
              <X className="h-3.5 w-3.5" /> Close priorities
            </button>
            <PrioritySliders
              weights={weights}
              onChange={setWeights}
              includeLowConfidence={includeLowConfidence}
              onToggleLowConfidence={setIncludeLowConfidence}
            />
          </div>
        )}

        <div className="flex rounded-xl border border-slate-200 bg-white p-1 shadow-sm dark:border-slate-800 dark:bg-slate-900">
          <button
            type="button"
            onClick={() => setMobileTab("list")}
            className={`flex min-h-[40px] flex-1 items-center justify-center gap-1.5 rounded-lg text-xs font-semibold transition-colors ${
              mobileTab === "list"
                ? "bg-blue-600 text-white"
                : "text-slate-600 dark:text-slate-300"
            }`}
          >
            <ListFilter className="h-4 w-4" />
            <span>Ranked List ({liveRanked.length})</span>
          </button>
          <button
            type="button"
            onClick={() => setMobileTab("map")}
            className={`flex min-h-[40px] flex-1 items-center justify-center gap-1.5 rounded-lg text-xs font-semibold transition-colors ${
              mobileTab === "map"
                ? "bg-blue-600 text-white"
                : "text-slate-600 dark:text-slate-300"
            }`}
          >
            <MapIcon className="h-4 w-4" />
            <span>Map View</span>
          </button>
        </div>
      </div>

      {/* Error State */}
      {error && (
        <div className="flex flex-col items-start justify-between gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 dark:border-amber-800 dark:bg-amber-950/60 sm:flex-row sm:items-center">
          <div className="flex items-start gap-2.5 text-sm text-amber-950 dark:text-amber-100">
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
            <div>
              <p className="font-semibold">Unable to load rankings</p>
              <p className="mt-0.5 text-xs opacity-90">{error}</p>
            </div>
          </div>
          <button
            type="button"
            onClick={() => executeSearch(filters)}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        </div>
      )}

      {/* Split Results Grid */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Left: Ranked Cards */}
        <div
          className={`space-y-3 lg:col-span-7 ${
            mobileTab === "map" ? "hidden lg:block" : "block"
          }`}
        >
          {!loading && searchData && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-3.5 py-2.5 text-xs text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300">
              <span>
                <strong>{liveRanked.length}</strong> localities match{" "}
                <strong>{filters.bhk} BHK</strong> near{" "}
                <strong>{searchData.meta.workplace.name}</strong>
              </span>
              <span className="tabular-nums">
                <strong>{tier1Results.length}</strong> reliable (15+ listings)
                {includeLowConfidence && tier2Results.length > 0 && (
                  <> · <strong>{tier2Results.length}</strong> limited data</>
                )}
              </span>
            </div>
          )}

          {loading && <SkeletonResults />}

          {!loading && !error && liveRanked.length === 0 && (
            <EmptyStateWithUnlocks
              emptyState={searchData?.meta.empty_state ?? null}
              includeLowConfidence={includeLowConfidence}
              rawCount={searchData?.results.length ?? 0}
              onEnableLowConfidence={() => setIncludeLowConfidence(true)}
              onApplyUnlock={handleApplyUnlock}
            />
          )}

          {!loading &&
            tier1Results.map((loc) => (
              <LocalityCard
                key={loc.slug}
                locality={loc}
                bhk={filters.bhk}
                workplaceSlug={workplaceForLinks}
                datasetSlug={filters.dataset}
                isSelected={selectedSlug === loc.slug}
                onSelectOnMap={setSelectedSlug}
              />
            ))}

          {!loading && tier2Results.length > 0 && (
            <>
              <div className="flex items-start gap-2.5 rounded-xl border border-amber-300 bg-amber-50/90 px-4 py-3 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-100">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
                <div>
                  <span className="font-semibold">
                    Limited Data Tier ({tier2Results.length} areas with 3–14 asking listings):
                  </span>{" "}
                  Shown below reliable areas so thin samples never outrank established data. Want larger sample sizes?{" "}
                  <button
                    type="button"
                    onClick={() =>
                      setFilters((prev) => ({ ...prev, dataset: "makaan_2021" }))
                    }
                    className="font-semibold underline hover:opacity-80"
                  >
                    Cross-check with the 13,400-listing Jun 2021 snapshot
                  </button>
                  .
                </div>
              </div>

              {tier2Results.map((loc) => (
                <LocalityCard
                  key={loc.slug}
                  locality={loc}
                  bhk={filters.bhk}
                  workplaceSlug={workplaceForLinks}
                  datasetSlug={filters.dataset}
                  isSelected={selectedSlug === loc.slug}
                  onSelectOnMap={setSelectedSlug}
                />
              ))}
            </>
          )}
        </div>

        {/* Right: Sticky Map */}
        <div
          className={`lg:col-span-5 ${
            mobileTab === "list" ? "hidden lg:block" : "block"
          }`}
        >
          <div className="sticky top-28 h-[560px] lg:h-[calc(100vh-8.5rem)]">
            <RentMap
              localities={liveRanked}
              workplace={searchData?.meta.workplace ?? null}
              metroStations={bootData?.metro_stations ?? []}
              selectedSlug={selectedSlug}
              onSelectLocality={setSelectedSlug}
              bhk={filters.bhk}
              workplaceQuerySlug={workplaceForLinks}
              datasetSlug={filters.dataset}
              customMode={filters.workplaceMode === "custom"}
              bounds={bootData?.custom_workplace_bounds ?? null}
              onCustomPinClick={handleCustomPinClick}
            />
          </div>
        </div>
      </div>
    </div>
  );
}

export default function ResultsPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
          <SkeletonResults />
        </div>
      }
    >
      <ResultsContent />
    </Suspense>
  );
}
