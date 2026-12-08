"use client";

import { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import Link from "next/link";
import { useRouter, useSearchParams } from "next/navigation";
import {
  AlertCircle,
  ArrowRight,
  Info,
  Layers,
  ListFilter,
  Map as MapIcon,
  RefreshCw,
  TrainFront,
} from "lucide-react";
import { AmenitiesMap } from "@/components/AmenitiesMap";
import { ComboboxOption, FuzzyCombobox } from "@/components/FuzzyCombobox";
import { ReportIssueModal } from "@/components/ReportIssueModal";
import {
  fetchAmenitiesLocalities,
  fetchAmenityPois,
  fetchWorkplaces,
  formatDistanceMeters,
  scoreTierMeta,
} from "@/lib/api";
import {
  AmenitiesLocalitiesResponse,
  AmenityPoiGeoJson,
  ExplorerLayerKey,
  MetroStationPoint,
} from "@/lib/types";

const DEFAULT_ACTIVE_LAYERS: Record<ExplorerLayerKey, boolean> = {
  hospitals: true,
  supermarkets: true,
  restaurants_cafes: false,
  gyms: false,
  parks: true,
  schools: false,
};

function ExploreMapContent() {
  const router = useRouter();
  const searchParams = useSearchParams();

  const [bootLocalities, setBootLocalities] =
    useState<AmenitiesLocalitiesResponse | null>(null);
  const [metroStations, setMetroStations] = useState<MetroStationPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [poiLoading, setPoiLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const [selectedSlug, setSelectedSlug] = useState<string | null>(
    () => searchParams.get("locality") || "indiranagar"
  );
  const [activeLayers, setActiveLayers] = useState<
    Record<ExplorerLayerKey, boolean>
  >(DEFAULT_ACTIVE_LAYERS);
  const [showMetro, setShowMetro] = useState(true);
  const [mobileTab, setMobileTab] = useState<"map" | "details">("map");

  // Client-side per-layer cache so toggling layers never re-fetches already loaded layers
  const poiCacheRef = useRef<
    Partial<Record<ExplorerLayerKey, AmenityPoiGeoJson>>
  >({});
  const [poiCollections, setPoiCollections] = useState<
    Partial<Record<ExplorerLayerKey, AmenityPoiGeoJson>>
  >({});

  const loadBootstrap = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [amResp, wpResp] = await Promise.all([
        fetchAmenitiesLocalities(),
        fetchWorkplaces(),
      ]);
      setBootLocalities(amResp);
      setMetroStations(wpResp.metro_stations);

      const urlLoc = searchParams.get("locality");
      if (
        urlLoc &&
        amResp.localities.some((l) => l.slug === urlLoc)
      ) {
        setSelectedSlug(urlLoc);
      } else if (!selectedSlug && amResp.localities.length > 0) {
        const fallback =
          amResp.localities.find((l) => l.slug === "indiranagar") ||
          amResp.localities[0];
        setSelectedSlug(fallback.slug);
      }
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Could not load OpenStreetMap amenity data."
      );
    } finally {
      setLoading(false);
    }
  }, [searchParams, selectedSlug]);

  useEffect(() => {
    loadBootstrap();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  // Fetch only newly toggled-ON POI layers that aren't cached yet
  useEffect(() => {
    const enabledKeys = (Object.keys(activeLayers) as ExplorerLayerKey[]).filter(
      (k) => activeLayers[k]
    );
    const missingKeys = enabledKeys.filter((k) => !poiCacheRef.current[k]);
    if (missingKeys.length === 0) return;

    let cancelled = false;
    setPoiLoading(true);
    fetchAmenityPois(missingKeys)
      .then((fc) => {
        if (cancelled) return;
        const grouped: Partial<Record<ExplorerLayerKey, AmenityPoiGeoJson>> = {};
        missingKeys.forEach((k) => {
          grouped[k] = {
            type: "FeatureCollection",
            layers: [k],
            count: 0,
            features: [],
          };
        });
        fc.features.forEach((feat) => {
          const k = feat.properties.l;
          if (!grouped[k]) {
            grouped[k] = {
              type: "FeatureCollection",
              layers: [k],
              count: 0,
              features: [],
            };
          }
          grouped[k]!.features.push(feat);
          grouped[k]!.count += 1;
        });
        poiCacheRef.current = { ...poiCacheRef.current, ...grouped };
        setPoiCollections({ ...poiCacheRef.current });
      })
      .catch(() => {
        // Non-fatal: locality 1km/2km metrics still remain interactive
      })
      .finally(() => {
        if (!cancelled) setPoiLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [activeLayers]);

  const handleSelectLocality = useCallback(
    (slug: string) => {
      setSelectedSlug(slug);
      const next = new URLSearchParams(searchParams.toString());
      next.set("locality", slug);
      router.replace(`/map?${next.toString()}`, { scroll: false });
    },
    [router, searchParams]
  );

  const localityOptions: ComboboxOption[] = useMemo(() => {
    return (bootLocalities?.localities ?? []).map((l) => ({
      value: l.slug,
      label: l.name,
      subtitle: `${l.zone ? `${l.zone} Bengaluru · ` : ""}${l.total_pois_2km} POIs within 2 km`,
    }));
  }, [bootLocalities]);

  const selectedLocality = useMemo(() => {
    if (!bootLocalities || !selectedSlug) return null;
    return bootLocalities.localities.find((l) => l.slug === selectedSlug) ?? null;
  }, [bootLocalities, selectedSlug]);

  const toggleLayer = (key: ExplorerLayerKey) => {
    setActiveLayers((prev) => ({ ...prev, [key]: !prev[key] }));
  };

  return (
    <div className="mx-auto max-w-7xl px-4 py-4 sm:px-6 sm:py-5">
      {/* Page Title & Mobile Map/Details Switcher */}
      <div className="mb-4 flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="text-xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-2xl">
            Amenities Explorer Map
          </h1>
          <p className="mt-0.5 text-xs text-slate-600 dark:text-slate-300 sm:text-sm">
            Pick a neighborhood and toggle cached OpenStreetMap layers to inspect 1 km walkability, 2 km counts, and nearest clinics, groceries, parks, gyms, and schools.
          </p>
        </div>

        {/* Mobile Segmented Switcher */}
        <div className="flex rounded-xl border border-slate-200 bg-white p-1 shadow-sm dark:border-slate-800 dark:bg-slate-900 lg:hidden">
          <button
            type="button"
            onClick={() => setMobileTab("map")}
            className={`flex min-h-[40px] flex-1 items-center justify-center gap-1.5 rounded-lg px-3 text-xs font-semibold transition-colors ${
              mobileTab === "map"
                ? "bg-blue-600 text-white"
                : "text-slate-600 dark:text-slate-300"
            }`}
          >
            <MapIcon className="h-4 w-4" />
            <span>Map &amp; Layers</span>
          </button>
          <button
            type="button"
            onClick={() => setMobileTab("details")}
            className={`flex min-h-[40px] flex-1 items-center justify-center gap-1.5 rounded-lg px-3 text-xs font-semibold transition-colors ${
              mobileTab === "details"
                ? "bg-blue-600 text-white"
                : "text-slate-600 dark:text-slate-300"
            }`}
          >
            <ListFilter className="h-4 w-4" />
            <span>{selectedLocality ? selectedLocality.name : "Area Stats"}</span>
          </button>
        </div>
      </div>

      {error && (
        <div className="mb-4 flex flex-col items-start justify-between gap-3 rounded-xl border border-amber-300 bg-amber-50 p-4 dark:border-amber-800 dark:bg-amber-950/60 sm:flex-row sm:items-center">
          <div className="flex items-start gap-2 text-sm text-amber-950 dark:text-amber-100">
            <AlertCircle className="mt-0.5 h-5 w-5 shrink-0 text-amber-600" />
            <span>{error}</span>
          </div>
          <button
            type="button"
            onClick={loadBootstrap}
            className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
          >
            <RefreshCw className="h-3.5 w-3.5" />
            Retry
          </button>
        </div>
      )}

      <div className="grid grid-cols-1 gap-5 lg:grid-cols-12">
        {/* Left Control & 1km / 2km Breakdown Column */}
        <aside className="space-y-4 lg:col-span-5">
          {/* Locality Autocomplete + Layer Toggles */}
          <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
            <FuzzyCombobox
              id="explorer-locality-combobox"
              label="Jump to a neighborhood"
              placeholder="Type locality (e.g. Kormangala, Indranagar, Whitefield)..."
              options={localityOptions}
              value={selectedSlug || ""}
              onSelect={handleSelectLocality}
            />

            <div className="mt-4">
              <div className="mb-2 flex items-center justify-between">
                <span className="inline-flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wide text-slate-600 dark:text-slate-300">
                  <Layers className="h-3.5 w-3.5" />
                  Amenity Map Layers
                </span>
                {poiLoading && (
                  <span className="text-[11px] font-medium text-blue-600 dark:text-blue-400">
                    Loading pins…
                  </span>
                )}
              </div>

              <div className="grid grid-cols-1 gap-1.5 sm:grid-cols-2">
                {(bootLocalities?.layer_catalog ?? []).map((layer) => {
                  const checked = activeLayers[layer.key];
                  const loadedCount = poiCollections[layer.key]?.count;
                  return (
                    <label
                      key={layer.key}
                      className={`flex min-h-[40px] cursor-pointer items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors ${
                        checked
                          ? "border-blue-500/50 bg-blue-50/70 text-slate-900 dark:border-blue-500/40 dark:bg-blue-950/40 dark:text-slate-100"
                          : "border-slate-200 bg-slate-50/70 text-slate-600 hover:bg-slate-100 dark:border-slate-800 dark:bg-slate-800/60 dark:text-slate-300"
                      }`}
                    >
                      <span className="flex items-center gap-2 min-w-0">
                        <input
                          type="checkbox"
                          checked={checked}
                          onChange={() => toggleLayer(layer.key)}
                          className="h-4 w-4 rounded border-slate-300 text-blue-600"
                        />
                        <span
                          className="h-2.5 w-2.5 shrink-0 rounded-full"
                          style={{ backgroundColor: layer.color }}
                        />
                        <span className="truncate">{layer.label}</span>
                      </span>
                      {loadedCount !== undefined && checked && (
                        <span className="shrink-0 text-[10px] tabular-nums text-slate-500 dark:text-slate-400">
                          {loadedCount.toLocaleString("en-IN")}
                        </span>
                      )}
                    </label>
                  );
                })}

                <label
                  className={`flex min-h-[40px] cursor-pointer items-center justify-between gap-2 rounded-lg border px-2.5 py-1.5 text-xs font-medium transition-colors sm:col-span-2 ${
                    showMetro
                      ? "border-purple-500/40 bg-purple-50/70 text-slate-900 dark:border-purple-500/40 dark:bg-purple-950/40 dark:text-slate-100"
                      : "border-slate-200 bg-slate-50/70 text-slate-600 dark:border-slate-800 dark:bg-slate-800/60 dark:text-slate-300"
                  }`}
                >
                  <span className="flex items-center gap-2">
                    <input
                      type="checkbox"
                      checked={showMetro}
                      onChange={(e) => setShowMetro(e.target.checked)}
                      className="h-4 w-4 rounded border-slate-300 text-blue-600"
                    />
                    <TrainFront className="h-3.5 w-3.5 text-purple-700 dark:text-purple-400" />
                    <span>Operational Namma Metro Stations</span>
                  </span>
                  <span className="text-[10px] tabular-nums text-slate-500 dark:text-slate-400">
                    {metroStations.length}
                  </span>
                </label>
              </div>
            </div>
          </div>

          {/* 1km / 2km / Nearest Table for Selected Locality */}
          <div
            className={`rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900 ${
              mobileTab === "map" ? "hidden lg:block" : "block"
            }`}
          >
            {loading && (
              <div className="space-y-3 animate-pulse">
                <div className="h-6 w-2/3 rounded bg-slate-200 dark:bg-slate-800" />
                <div className="h-4 w-1/2 rounded bg-slate-200 dark:bg-slate-800" />
                <div className="h-40 rounded bg-slate-100 dark:bg-slate-800/70" />
              </div>
            )}

            {!loading && selectedLocality && (
              <>
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <h2 className="text-lg font-bold text-slate-900 dark:text-white">
                      {selectedLocality.name}
                    </h2>
                    <p className="text-xs text-slate-500 dark:text-slate-400">
                      {selectedLocality.zone
                        ? `${selectedLocality.zone} Bengaluru`
                        : "Bengaluru"}{" "}
                      · {selectedLocality.total_pois_2km} mapped POIs within 2 km
                    </p>
                  </div>

                  {selectedLocality.amenity_score !== null ? (
                    (() => {
                      const tier = scoreTierMeta(selectedLocality.amenity_score);
                      return (
                        <div
                          className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-bold tabular-nums ${tier.classes}`}
                          title="Log-damped amenity index scaled P5–P95 across Bengaluru"
                        >
                          <span>{tier.symbol}</span>
                          <span>Amenity {selectedLocality.amenity_score}/100</span>
                        </div>
                      );
                    })()
                  ) : (
                    <span className="rounded-lg bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                      Not enough data
                    </span>
                  )}
                </div>

                {/* Nearest Metro Strip */}
                <div className="mt-3 flex items-center gap-2 rounded-lg bg-slate-50 px-3 py-2 text-xs text-slate-700 dark:bg-slate-800/80 dark:text-slate-200">
                  <TrainFront className="h-4 w-4 shrink-0 text-purple-700 dark:text-purple-400" />
                  {selectedLocality.metro.station_name &&
                  selectedLocality.metro.distance_km !== null ? (
                    <span>
                      Nearest Metro:{" "}
                      <strong>{selectedLocality.metro.station_name}</strong>{" "}
                      <span className="tabular-nums text-slate-500 dark:text-slate-400">
                        ({selectedLocality.metro.distance_km.toFixed(1)} km ·{" "}
                        {selectedLocality.metro.line || "Namma Metro"})
                      </span>
                    </span>
                  ) : (
                    <span>Nearest Metro: Not enough data</span>
                  )}
                </div>

                {/* Honest OSM Coverage Note */}
                {selectedLocality.osm_coverage_note && (
                  <div className="mt-3 flex items-start gap-2 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs text-amber-950 dark:border-amber-800 dark:bg-amber-950/60 dark:text-amber-100">
                    <Info className="mt-0.5 h-4 w-4 shrink-0 text-amber-600 dark:text-amber-400" />
                    <span>{selectedLocality.osm_coverage_note}</span>
                  </div>
                )}

                {/* 1km / 2km / Nearest Distance Breakdown Table */}
                <div className="mt-3 overflow-x-auto">
                  <table className="w-full text-left text-xs">
                    <thead>
                      <tr className="border-b border-slate-200 text-[11px] uppercase tracking-wide text-slate-500 dark:border-slate-800 dark:text-slate-400">
                        <th className="py-2 pr-2 font-semibold">Amenity</th>
                        <th className="px-2 py-2 text-right font-semibold">1 km</th>
                        <th className="px-2 py-2 text-right font-semibold">2 km</th>
                        <th className="py-2 pl-2 text-right font-semibold">Nearest</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                      {selectedLocality.layers.map((m) => {
                        const color =
                          bootLocalities?.layer_catalog.find(
                            (c) => c.key === m.layer
                          )?.color || "#475569";
                        return (
                          <tr key={m.layer}>
                            <td className="py-2 pr-2">
                              <div className="flex items-center gap-1.5 font-medium text-slate-800 dark:text-slate-100">
                                <span
                                  className="h-2 w-2 shrink-0 rounded-full"
                                  style={{ backgroundColor: color }}
                                />
                                <span>{m.label}</span>
                              </div>
                              {m.nearest_name && (
                                <div className="pl-3.5 text-[11px] text-slate-500 dark:text-slate-400 truncate max-w-[180px]">
                                  {m.nearest_name}
                                </div>
                              )}
                            </td>
                            <td className="px-2 py-2 text-right font-semibold tabular-nums text-slate-900 dark:text-white">
                              {m.count_1km}
                            </td>
                            <td className="px-2 py-2 text-right tabular-nums text-slate-600 dark:text-slate-300">
                              {m.count_2km}
                            </td>
                            <td className="py-2 pl-2 text-right font-medium tabular-nums text-slate-800 dark:text-slate-200">
                              {formatDistanceMeters(m.nearest_m)}
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>

                {/* Footer & Data Honesty Actions */}
                <div className="mt-4 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-3 dark:border-slate-800">
                  <ReportIssueModal
                    localitySlug={selectedLocality.slug}
                    localityName={selectedLocality.name}
                    triggerClassName="inline-flex items-center gap-1 text-xs font-medium text-slate-500 hover:text-blue-600 dark:text-slate-400 dark:hover:text-blue-400"
                  />

                  <Link
                    href={`/localities/${encodeURIComponent(selectedLocality.slug)}`}
                    className="inline-flex min-h-[38px] items-center gap-1.5 rounded-lg bg-blue-600 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-blue-700"
                  >
                    <span>Rent &amp; Commute Details</span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Link>
                </div>
              </>
            )}
          </div>
        </aside>

        {/* Right Full-Height Clustered MapLibre Canvas */}
        <section
          className={`lg:col-span-7 ${
            mobileTab === "details" ? "hidden lg:block" : "block"
          }`}
        >
          <div className="h-[500px] lg:sticky lg:top-20 lg:h-[calc(100vh-7.5rem)]">
            <AmenitiesMap
              localities={bootLocalities?.localities ?? []}
              metroStations={metroStations}
              layerCatalog={bootLocalities?.layer_catalog ?? []}
              activeLayers={activeLayers}
              showMetro={showMetro}
              poiCollections={poiCollections}
              selectedSlug={selectedSlug}
              onSelectLocality={handleSelectLocality}
            />
          </div>
          <p className="mt-2 text-[11px] text-slate-500 dark:text-slate-400">
            Map points come from cached OpenStreetMap (ODbL) snapshots — not live Overpass requests. OSM coverage varies between central corridors and outer wards.{" "}
            <Link href="/methodology" className="underline hover:text-blue-600">
              See Amenity Score formula
            </Link>
            .
          </p>
        </section>
      </div>
    </div>
  );
}

export default function ExploreMapPage() {
  return (
    <Suspense
      fallback={
        <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6">
          <div className="h-[520px] animate-pulse rounded-xl bg-slate-200 dark:bg-slate-800" />
        </div>
      }
    >
      <ExploreMapContent />
    </Suspense>
  );
}
