"use client";

import { useEffect, useRef, useState } from "react";
import Link from "next/link";
import maplibregl from "maplibre-gl";
import { formatInr, scoreColorHex } from "@/lib/api";
import {
  BoundingBox,
  MetroStationPoint,
  RankedLocality,
  ResolvedWorkplace,
} from "@/lib/types";

interface RentMapProps {
  localities: RankedLocality[];
  workplace: ResolvedWorkplace | null;
  metroStations: MetroStationPoint[];
  selectedSlug: string | null;
  onSelectLocality: (slug: string) => void;
  bhk: number;
  workplaceQuerySlug: string;
  datasetSlug: string;
  customMode: boolean;
  bounds: BoundingBox | null;
  onCustomPinClick?: (lat: number, lng: number) => void;
}

// Open, key-free vector basemap with crisp Bengaluru neighborhood & road labels
const POSITRON_STYLE =
  "https://basemaps.cartocdn.com/gl/positron-gl-style/style.json";

function escapeHtml(text: string): string {
  return text
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

export function RentMap({
  localities,
  workplace,
  metroStations,
  selectedSlug,
  onSelectLocality,
  bhk,
  workplaceQuerySlug,
  datasetSlug,
  customMode,
  bounds,
  onCustomPinClick,
}: RentMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<maplibregl.Map | null>(null);
  const markersRef = useRef<maplibregl.Marker[]>([]);
  const workplaceMarkerRef = useRef<maplibregl.Marker | null>(null);
  const metroMarkersRef = useRef<maplibregl.Marker[]>([]);
  const popupRef = useRef<maplibregl.Popup | null>(null);

  const [showMetro, setShowMetro] = useState(true);

  // Initialize MapLibre instance once
  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = new maplibregl.Map({
      container: containerRef.current,
      style: POSITRON_STYLE,
      center: [77.6412, 12.9516],
      zoom: 10.8,
      attributionControl: false,
    });

    map.addControl(new maplibregl.NavigationControl(), "top-right");
    map.addControl(
      new maplibregl.AttributionControl({ compact: true }),
      "bottom-right"
    );

    mapRef.current = map;

    // Ensure MapLibre redraws properly when revealed via the mobile List/Map toggle
    const observer = new ResizeObserver(() => {
      map.resize();
    });
    observer.observe(containerRef.current);

    return () => {
      observer.disconnect();
      map.remove();
      mapRef.current = null;
    };
  }, []);

  // Handle custom workplace pin clicks on map
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    const handleClick = (e: maplibregl.MapMouseEvent) => {
      if (!customMode || !onCustomPinClick) return;
      const { lat, lng } = e.lngLat;
      if (
        bounds &&
        (lat < bounds.min_lat ||
          lat > bounds.max_lat ||
          lng < bounds.min_lng ||
          lng > bounds.max_lng)
      ) {
        return;
      }
      onCustomPinClick(
        Math.round(lat * 10000) / 10000,
        Math.round(lng * 10000) / 10000
      );
    };

    map.on("click", handleClick);
    map.getCanvas().style.cursor = customMode ? "crosshair" : "";
    return () => {
      map.off("click", handleClick);
    };
  }, [customMode, bounds, onCustomPinClick]);

  // Render workplace marker
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (workplaceMarkerRef.current) {
      workplaceMarkerRef.current.remove();
      workplaceMarkerRef.current = null;
    }

    if (!workplace) return;

    const el = document.createElement("div");
    el.className = "relative flex items-center justify-center";
    el.innerHTML = `
      <div style="
        background:#312e81;
        color:#ffffff;
        border:2.5px solid #ffffff;
        border-radius:9999px;
        padding:4px 10px;
        font-size:11px;
        font-weight:700;
        box-shadow:0 4px 14px rgba(49,46,129,0.45);
        white-space:nowrap;
      ">🏢 ${workplace.name.split("(")[0].trim()}</div>
    `;

    const marker = new maplibregl.Marker({ element: el, anchor: "center" })
      .setLngLat([workplace.lng, workplace.lat])
      .addTo(map);

    workplaceMarkerRef.current = marker;
  }, [workplace]);

  // Render operational Namma Metro station dots
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    metroMarkersRef.current.forEach((m) => m.remove());
    metroMarkersRef.current = [];

    if (!showMetro) return;

    metroStations.forEach((st) => {
      const lineLow = (st.line || "").toLowerCase();
      let dotColor = "#64748b";
      if (lineLow.includes("purple")) dotColor = "#7e22ce";
      else if (lineLow.includes("green")) dotColor = "#15803d";
      else if (lineLow.includes("yellow")) dotColor = "#ca8a04";
      else if (lineLow.includes("pink")) dotColor = "#db2777";

      const dot = document.createElement("div");
      dot.title = `Metro: ${st.name} (${st.line || "Namma Metro"})`;
      dot.style.width = "8px";
      dot.style.height = "8px";
      dot.style.borderRadius = "9999px";
      dot.style.backgroundColor = dotColor;
      dot.style.border = "1.5px solid #ffffff";
      dot.style.opacity = "0.8";

      const marker = new maplibregl.Marker({ element: dot })
        .setLngLat([st.lng, st.lat])
        .addTo(map);
      metroMarkersRef.current.push(marker);
    });
  }, [metroStations, showMetro]);

  // Render locality Value Score markers
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    markersRef.current.forEach((m) => m.remove());
    markersRef.current = [];

    localities.forEach((loc) => {
      const color = scoreColorHex(loc.value_score);
      const isSelected = loc.slug === selectedSlug;
      const size = isSelected ? 34 : loc.is_sufficient_sample ? 28 : 24;

      const el = document.createElement("button");
      el.type = "button";
      el.setAttribute("aria-label", `${loc.name}: Value Score ${loc.value_score}`);
      el.style.width = `${size}px`;
      el.style.height = `${size}px`;
      el.style.borderRadius = "9999px";
      el.style.backgroundColor = color;
      el.style.color = "#ffffff";
      el.style.fontSize = isSelected ? "11px" : "10px";
      el.style.fontWeight = "700";
      el.style.display = "flex";
      el.style.alignItems = "center";
      el.style.justifyContent = "center";
      el.style.cursor = "pointer";
      el.style.boxShadow = isSelected
        ? "0 0 0 4px rgba(79, 70, 229, 0.35), 0 4px 10px rgba(0,0,0,0.25)"
        : "0 2px 6px rgba(15, 23, 42, 0.25)";
      el.style.border = loc.is_sufficient_sample
        ? "2px solid #ffffff"
        : "2px dashed #fef3c7";
      el.style.zIndex = isSelected ? "30" : loc.is_sufficient_sample ? "20" : "10";
      el.textContent = String(Math.round(loc.value_score));

      el.addEventListener("click", (ev) => {
        ev.stopPropagation();
        onSelectLocality(loc.slug);
      });

      const marker = new maplibregl.Marker({ element: el })
        .setLngLat([loc.lng, loc.lat])
        .addTo(map);
      markersRef.current.push(marker);
    });
  }, [localities, selectedSlug, onSelectLocality]);

  // Fly to selected locality and open clean detail popup
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;

    if (popupRef.current) {
      popupRef.current.remove();
      popupRef.current = null;
    }

    if (!selectedSlug) return;
    const loc = localities.find((l) => l.slug === selectedSlug);
    if (!loc) return;

    map.flyTo({
      center: [loc.lng, loc.lat],
      zoom: Math.max(map.getZoom(), 12.2),
      duration: 650,
    });

    const detailUrl = `/localities/${encodeURIComponent(
      loc.slug
    )}?bhk=${bhk}&workplace=${encodeURIComponent(
      workplaceQuerySlug
    )}&dataset=${encodeURIComponent(datasetSlug)}`;

    const html = `
      <div style="padding:12px 14px;min-width:220px;font-family:Inter,system-ui,sans-serif;">
        <div style="display:flex;align-items:center;justify-content:space-between;gap:8px;">
          <span style="font-weight:700;font-size:14px;color:#0f172a;">#${loc.rank} ${escapeHtml(loc.name)}</span>
          <span style="background:${scoreColorHex(
            loc.value_score
          )};color:#fff;font-weight:700;font-size:11px;padding:2px 7px;border-radius:6px;">
            ${loc.value_score.toFixed(1)}
          </span>
        </div>
        <div style="margin-top:6px;font-size:12px;color:#334155;line-height:1.5;">
          <div>Median ${bhk}BHK: <strong>${formatInr(
            loc.rent_stats.median_rent
          )}/mo</strong> (₹${loc.rent_stats.median_rent_per_sqft.toFixed(1)}/sqft)</div>
          <div>Commute: <strong>${Math.round(
            loc.commute.duration_min
          )} min</strong> (${loc.commute.distance_km.toFixed(1)} km)</div>
          <div>Confidence: <strong>${loc.rent_stats.confidence}</strong> (${
            loc.rent_stats.listing_count
          } listings)</div>
        </div>
        <a href="${detailUrl}" style="
          margin-top:9px;
          display:inline-block;
          width:100%;
          text-align:center;
          background:#0f172a;
          color:#ffffff;
          font-size:12px;
          font-weight:600;
          padding:6px 10px;
          border-radius:6px;
          text-decoration:none;
        ">Open Locality Breakdown →</a>
      </div>
    `;

    const popup = new maplibregl.Popup({ offset: 18, closeOnClick: false })
      .setLngLat([loc.lng, loc.lat])
      .setHTML(html)
      .addTo(map);
    popupRef.current = popup;
  }, [selectedSlug, localities, bhk, workplaceQuerySlug, datasetSlug]);

  return (
    <div className="relative h-full min-h-[460px] w-full overflow-hidden rounded-xl border border-slate-200 bg-slate-100 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div ref={containerRef} className="h-full w-full min-h-[460px]" />

      {/* Colorblind-safe Map Legend & Metro Toggle Overlay */}
      <div className="absolute bottom-3 left-3 z-10 rounded-lg border border-slate-200 bg-white/95 p-2.5 text-[11px] shadow-md backdrop-blur dark:border-slate-700 dark:bg-slate-900/95 dark:text-slate-200">
        <div className="mb-1.5 font-semibold text-slate-800 dark:text-slate-100">
          Value Score (Colorblind-safe)
        </div>
        <div className="flex items-center gap-2.5 text-slate-600 dark:text-slate-300">
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-sky-600" /> 75+
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-teal-600" /> 60–74
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-amber-600" /> 45–59
          </span>
          <span className="inline-flex items-center gap-1">
            <span className="h-2.5 w-2.5 rounded-full bg-slate-500" /> &lt;45
          </span>
        </div>
        <div className="mt-1.5 flex items-center justify-between gap-3 border-t border-slate-100 pt-1.5 text-slate-600 dark:border-slate-800 dark:text-slate-300">
          <span>Dashed ring = &lt;15 listings</span>
          <label className="inline-flex cursor-pointer items-center gap-1 font-medium text-slate-700 dark:text-slate-200">
            <input
              type="checkbox"
              checked={showMetro}
              onChange={(e) => setShowMetro(e.target.checked)}
              className="h-3 w-3 rounded border-slate-300 text-blue-600"
            />
            Metro ({metroStations.length})
          </label>
        </div>
        <Link
          href={
            selectedSlug
              ? `/map?locality=${encodeURIComponent(selectedSlug)}`
              : "/map"
          }
          className="mt-2 flex min-h-[30px] items-center justify-center rounded-md bg-blue-600 px-2.5 py-1 text-[11px] font-semibold text-white hover:bg-blue-700"
        >
          Open Amenities Explorer Map →
        </Link>
      </div>
    </div>
  );
}
