"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import maplibregl from "maplibre-gl";
import { scoreColorHex } from "@/lib/api";
import {
  AmenityLayerCatalogItem,
  AmenityPoiGeoJson,
  ExplorerLayerKey,
  LocalityExplorerSummary,
  MetroStationPoint,
} from "@/lib/types";

interface AmenitiesMapProps {
  localities: LocalityExplorerSummary[];
  metroStations: MetroStationPoint[];
  layerCatalog: AmenityLayerCatalogItem[];
  activeLayers: Record<ExplorerLayerKey, boolean>;
  showMetro: boolean;
  poiCollections: Partial<Record<ExplorerLayerKey, AmenityPoiGeoJson>>;
  selectedSlug: string | null;
  onSelectLocality: (slug: string) => void;
}

const POSITRON_STYLE =
  "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json";

const STATIC_LAYER_SPECS: AmenityLayerCatalogItem[] = [
  { key: "hospitals", label: "Hospitals & Clinics", color: "#0284c7" },
  { key: "supermarkets", label: "Supermarkets & Groceries", color: "#0d9488" },
  { key: "restaurants_cafes", label: "Restaurants & Cafes", color: "#d97706" },
  { key: "gyms", label: "Gyms & Fitness", color: "#7c3aed" },
  { key: "parks", label: "Parks & Gardens", color: "#059669" },
  { key: "schools", label: "Schools", color: "#2563eb" },
];

const EMPTY_FC: GeoJSON.FeatureCollection = {
  type: "FeatureCollection",
  features: [],
};

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

/** Build approximate geodesic polygon circle coordinates in [lng, lat] order. */
function buildCircleFeature(
  lng: number,
  lat: number,
  radiusMeters: number,
  ringType: "1km" | "2km",
  steps = 64
): GeoJSON.Feature<GeoJSON.Polygon> {
  const earthR = 6371000;
  const latRad = (lat * Math.PI) / 180;
  const coords: [number, number][] = [];
  for (let i = 0; i <= steps; i++) {
    const angle = (i / steps) * 2 * Math.PI;
    const dLat = (radiusMeters * Math.cos(angle)) / earthR;
    const dLng = (radiusMeters * Math.sin(angle)) / (earthR * Math.cos(latRad));
    coords.push([
      lng + (dLng * 180) / Math.PI,
      lat + (dLat * 180) / Math.PI,
    ]);
  }
  return {
    type: "Feature",
    properties: { ring: ringType },
    geometry: {
      type: "Polygon",
      coordinates: [coords],
    },
  };
}

function metroLineHex(line: string | null): string {
  const low = (line || "").toLowerCase();
  if (low.includes("purple")) return "#7e22ce";
  if (low.includes("green")) return "#15803d";
  if (low.includes("yellow")) return "#ca8a04";
  if (low.includes("pink")) return "#db2777";
  return "#475569";
}

export function AmenitiesMap({
  localities,
  metroStations,
  layerCatalog,
  activeLayers,
  showMetro,
  poiCollections,
  selectedSlug,
  onSelectLocality,
}: AmenitiesMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const popupRef = useRef<maplibregl.Popup | null>(null);
  const onSelectRef = useRef(onSelectLocality);
  const lastFlownSlugRef = useRef<string | null>(null);
  const [styleLoaded, setStyleLoaded] = useState(false);

  onSelectRef.current = onSelectLocality;

  const selectedLocality = useMemo(
    () => localities.find((l) => l.slug === selectedSlug) ?? null,
    [localities, selectedSlug]
  );

  // Initialize MapLibre instance + static clustered sources once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: POSITRON_STYLE,
      center: [77.61, 12.96],
      zoom: 11.1,
      attributionControl: false,
    });

    map.addControl(new maplibregl.NavigationControl(), "top-right");
    map.addControl(
      new maplibregl.AttributionControl({ compact: true }),
      "bottom-right"
    );

    const observer = new ResizeObserver(() => {
      map.resize();
    });
    observer.observe(containerRef.current);

    map.on("load", () => {
      // 1. Geodesic 1km & 2km rings source
      map.addSource("explorer-rings", {
        type: "geojson",
        data: EMPTY_FC,
      });
      map.addLayer({
        id: "explorer-rings-fill-2km",
        type: "fill",
        source: "explorer-rings",
        filter: ["==", ["get", "ring"], "2km"],
        paint: {
          "fill-color": "#64748b",
          "fill-opacity": 0.05,
        },
      });
      map.addLayer({
        id: "explorer-rings-line-2km",
        type: "line",
        source: "explorer-rings",
        filter: ["==", ["get", "ring"], "2km"],
        paint: {
          "line-color": "#475569",
          "line-width": 1.5,
          "line-dasharray": [4, 3],
        },
      });
      map.addLayer({
        id: "explorer-rings-fill-1km",
        type: "fill",
        source: "explorer-rings",
        filter: ["==", ["get", "ring"], "1km"],
        paint: {
          "fill-color": "#2563eb",
          "fill-opacity": 0.07,
        },
      });
      map.addLayer({
        id: "explorer-rings-line-1km",
        type: "line",
        source: "explorer-rings",
        filter: ["==", ["get", "ring"], "1km"],
        paint: {
          "line-color": "#2563eb",
          "line-width": 2,
          "line-dasharray": [3, 2],
        },
      });

      // 2. Clustered GeoJSON source + layers per amenity layer
      STATIC_LAYER_SPECS.forEach((item) => {
        const sourceId = `poi-src-${item.key}`;
        const clusterLayerId = `poi-clusters-${item.key}`;
        const countLayerId = `poi-cluster-count-${item.key}`;
        const unclusteredId = `poi-point-${item.key}`;

        map.addSource(sourceId, {
          type: "geojson",
          data: EMPTY_FC,
          cluster: true,
          clusterMaxZoom: 14,
          clusterRadius: 45,
        });

        map.addLayer({
          id: clusterLayerId,
          type: "circle",
          source: sourceId,
          filter: ["has", "point_count"],
          paint: {
            "circle-color": item.color,
            "circle-opacity": 0.85,
            "circle-stroke-width": 2,
            "circle-stroke-color": "#ffffff",
            "circle-radius": [
              "step",
              ["get", "point_count"],
              14,
              15,
              18,
              50,
              22,
              150,
              27,
            ],
          },
        });

        map.addLayer({
          id: countLayerId,
          type: "symbol",
          source: sourceId,
          filter: ["has", "point_count"],
          layout: {
            "text-field": "{point_count_abbreviated}",
            "text-font": ["Open Sans Bold", "Noto Sans Regular"],
            "text-size": 11,
          },
          paint: {
            "text-color": "#ffffff",
          },
        });

        map.addLayer({
          id: unclusteredId,
          type: "circle",
          source: sourceId,
          filter: ["!", ["has", "point_count"]],
          paint: {
            "circle-color": item.color,
            "circle-radius": 5,
            "circle-stroke-width": 1.5,
            "circle-stroke-color": "#ffffff",
          },
        });

        // Click cluster -> smooth zoom expansion
        map.on("click", clusterLayerId, async (ev) => {
          const features = map.queryRenderedFeatures(ev.point, {
            layers: [clusterLayerId],
          });
          const f = features[0];
          if (!f) return;
          const clusterId = f.properties?.cluster_id;
          const src = map.getSource(sourceId) as maplibregl.GeoJSONSource | undefined;
          if (!src || clusterId === undefined) return;
          try {
            const zoom = await src.getClusterExpansionZoom(Number(clusterId));
            const coords = (f.geometry as GeoJSON.Point).coordinates as [number, number];
            map.easeTo({ center: coords, zoom: zoom + 0.5, duration: 400 });
          } catch {
            // Ignore transient cluster zoom lookup errors
          }
        });

        // Click single POI -> popup with OSM name & subcategory
        map.on("click", unclusteredId, (ev) => {
          const f = ev.features?.[0];
          if (!f) return;
          const coords = (f.geometry as GeoJSON.Point).coordinates as [number, number];
          const poiName = String(f.properties?.n || "").trim() || "Unnamed OpenStreetMap POI";
          const subcat = String(f.properties?.s || "").replace(/_/g, " ");

          if (popupRef.current) popupRef.current.remove();
          popupRef.current = new maplibregl.Popup({ offset: 10 })
            .setLngLat(coords)
            .setHTML(
              `<div style="padding:8px 10px;font-family:Inter,system-ui,sans-serif;max-width:220px;">
                <div style="font-size:10px;font-weight:700;text-transform:uppercase;color:${item.color};">${escapeHtml(
                  item.label
                )}</div>
                <div style="margin-top:2px;font-size:12px;font-weight:700;color:#0f172a;">${escapeHtml(
                  poiName
                )}</div>
                ${
                  subcat
                    ? `<div style="margin-top:2px;font-size:11px;color:#475569;text-transform:capitalize;">${escapeHtml(
                        subcat
                      )} · OpenStreetMap</div>`
                    : ""
                }
              </div>`
            )
            .addTo(map);
        });

        map.on("mouseenter", clusterLayerId, () => {
          map.getCanvas().style.cursor = "pointer";
        });
        map.on("mouseleave", clusterLayerId, () => {
          map.getCanvas().style.cursor = "";
        });
        map.on("mouseenter", unclusteredId, () => {
          map.getCanvas().style.cursor = "pointer";
        });
        map.on("mouseleave", unclusteredId, () => {
          map.getCanvas().style.cursor = "";
        });
      });

      // 3. Operational Metro Stations source + layer
      map.addSource("explorer-metro", {
        type: "geojson",
        data: EMPTY_FC,
      });
      map.addLayer({
        id: "explorer-metro-circles",
        type: "circle",
        source: "explorer-metro",
        paint: {
          "circle-color": ["get", "color"],
          "circle-radius": 6,
          "circle-stroke-width": 2,
          "circle-stroke-color": "#ffffff",
        },
      });
      map.on("click", "explorer-metro-circles", (ev) => {
        const f = ev.features?.[0];
        if (!f) return;
        const coords = (f.geometry as GeoJSON.Point).coordinates as [number, number];
        const stName = String(f.properties?.name || "Namma Metro");
        const stLine = String(f.properties?.line || "Namma Metro");
        if (popupRef.current) popupRef.current.remove();
        popupRef.current = new maplibregl.Popup({ offset: 10 })
          .setLngLat(coords)
          .setHTML(
            `<div style="padding:8px 10px;font-family:Inter,system-ui,sans-serif;">
              <div style="font-size:10px;font-weight:700;text-transform:uppercase;color:${escapeHtml(
                String(f.properties?.color || "#475569")
              )};">Namma Metro (${escapeHtml(stLine)})</div>
              <div style="margin-top:2px;font-size:12px;font-weight:700;color:#0f172a;">${escapeHtml(
                stName
              )}</div>
            </div>`
          )
          .addTo(map);
      });
      map.on("mouseenter", "explorer-metro-circles", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "explorer-metro-circles", () => {
        map.getCanvas().style.cursor = "";
      });

      // 4. Localities GeoJSON pins (top overlay so users can click any area directly)
      map.addSource("explorer-localities", {
        type: "geojson",
        data: EMPTY_FC,
      });
      map.addLayer({
        id: "explorer-localities-dots",
        type: "circle",
        source: "explorer-localities",
        paint: {
          "circle-color": ["get", "color"],
          "circle-radius": [
            "case",
            ["==", ["get", "selected"], 1],
            10,
            6.5,
          ],
          "circle-stroke-width": [
            "case",
            ["==", ["get", "selected"], 1],
            3,
            1.5,
          ],
          "circle-stroke-color": [
            "case",
            ["==", ["get", "selected"], 1],
            "#0f172a",
            "#ffffff",
          ],
        },
      });
      map.addLayer({
        id: "explorer-localities-labels",
        type: "symbol",
        source: "explorer-localities",
        minzoom: 12,
        layout: {
          "text-field": ["get", "name"],
          "text-font": ["Open Sans Bold", "Noto Sans Regular"],
          "text-size": 11,
          "text-offset": [0, 1.35],
          "text-anchor": "top",
        },
        paint: {
          "text-color": "#0f172a",
          "text-halo-color": "#ffffff",
          "text-halo-width": 1.5,
        },
      });
      map.on("click", "explorer-localities-dots", (ev) => {
        const f = ev.features?.[0];
        const slug = f?.properties?.slug;
        if (typeof slug === "string" && slug) {
          onSelectRef.current(slug);
        }
      });
      map.on("mouseenter", "explorer-localities-dots", () => {
        map.getCanvas().style.cursor = "pointer";
      });
      map.on("mouseleave", "explorer-localities-dots", () => {
        map.getCanvas().style.cursor = "";
      });

      setStyleLoaded(true);
    });

    mapRef.current = map;

    return () => {
      observer.disconnect();
      map.remove();
      mapRef.current = null;
      setStyleLoaded(false);
    };
  }, []);

  // Sync locality dots & 1km / 2km radius rings
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleLoaded) return;

    const locSrc = map.getSource("explorer-localities") as maplibregl.GeoJSONSource | undefined;
    if (locSrc) {
      locSrc.setData({
        type: "FeatureCollection",
        features: localities.map((l) => ({
          type: "Feature",
          geometry: { type: "Point", coordinates: [l.lng, l.lat] },
          properties: {
            slug: l.slug,
            name: l.name,
            color:
              l.amenity_score !== null ? scoreColorHex(l.amenity_score) : "#64748b",
            selected: l.slug === selectedSlug ? 1 : 0,
          },
        })),
      });
    }

    const ringSrc = map.getSource("explorer-rings") as maplibregl.GeoJSONSource | undefined;
    if (ringSrc) {
      ringSrc.setData(
        selectedLocality
          ? {
              type: "FeatureCollection",
              features: [
                buildCircleFeature(selectedLocality.lng, selectedLocality.lat, 2000, "2km"),
                buildCircleFeature(selectedLocality.lng, selectedLocality.lat, 1000, "1km"),
              ],
            }
          : EMPTY_FC
      );
    }

    if (selectedLocality && lastFlownSlugRef.current !== selectedLocality.slug) {
      lastFlownSlugRef.current = selectedLocality.slug;
      map.flyTo({
        center: [selectedLocality.lng, selectedLocality.lat],
        zoom: Math.max(map.getZoom(), 13.4),
        duration: 650,
      });
    }
  }, [localities, selectedLocality, selectedSlug, styleLoaded]);

  // Sync metro stations layer visibility & data
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleLoaded) return;

    const metroSrc = map.getSource("explorer-metro") as maplibregl.GeoJSONSource | undefined;
    if (metroSrc) {
      metroSrc.setData({
        type: "FeatureCollection",
        features: metroStations.map((st) => ({
          type: "Feature",
          geometry: { type: "Point", coordinates: [st.lng, st.lat] },
          properties: {
            name: st.name,
            line: st.line || "Namma Metro",
            color: metroLineHex(st.line),
          },
        })),
      });
    }
    if (map.getLayer("explorer-metro-circles")) {
      map.setLayoutProperty(
        "explorer-metro-circles",
        "visibility",
        showMetro ? "visible" : "none"
      );
    }
  }, [metroStations, showMetro, styleLoaded]);

  // Sync clustered POI data & visibility per layer
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !styleLoaded) return;

    const specs = layerCatalog.length > 0 ? layerCatalog : STATIC_LAYER_SPECS;
    specs.forEach((item) => {
      const isOn = Boolean(activeLayers[item.key]);
      const sourceId = `poi-src-${item.key}`;
      const src = map.getSource(sourceId) as maplibregl.GeoJSONSource | undefined;
      const collection = poiCollections[item.key];

      if (src) {
        if (isOn && collection) {
          src.setData(collection as unknown as GeoJSON.FeatureCollection);
        } else if (!isOn) {
          src.setData(EMPTY_FC);
        }
      }

      const vis = isOn ? "visible" : "none";
      [
        `poi-clusters-${item.key}`,
        `poi-cluster-count-${item.key}`,
        `poi-point-${item.key}`,
      ].forEach((lid) => {
        if (map.getLayer(lid)) {
          map.setLayoutProperty(lid, "visibility", vis);
        }
      });
    });
  }, [layerCatalog, activeLayers, poiCollections, styleLoaded]);

  return (
    <div className="relative h-full min-h-[440px] w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-100 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div ref={containerRef} className="h-full w-full min-h-[440px]" />

      {/* Compact Radius + Interaction Legend */}
      <div className="pointer-events-auto absolute bottom-3 left-3 z-10 max-w-xs rounded-lg border border-slate-200 bg-white/95 px-3 py-2 text-[11px] text-slate-700 shadow-md backdrop-blur dark:border-slate-700 dark:bg-slate-900/95 dark:text-slate-200">
        <div className="font-semibold text-slate-900 dark:text-white">
          {selectedLocality
            ? `${selectedLocality.name} · 1 km & 2 km rings`
            : "Click any locality dot or search to zoom in"}
        </div>
        <div className="mt-1 flex flex-wrap items-center gap-x-3 gap-y-1 text-[11px] text-slate-600 dark:text-slate-300">
          <span className="inline-flex items-center gap-1">
            <span className="inline-block h-2.5 w-2.5 rounded-full border-2 border-dashed border-blue-600" />{" "}
            1 km walk
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="inline-block h-2.5 w-2.5 rounded-full border-2 border-dashed border-slate-500" />{" "}
            2 km radius
          </span>
          <span>Click clusters to expand</span>
        </div>
      </div>
    </div>
  );
}
