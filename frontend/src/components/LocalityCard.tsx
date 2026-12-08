"use client";

import Link from "next/link";
import {
  ArrowRight,
  Car,
  Check,
  Crosshair,
  GitCompare,
  IndianRupee,
  TrainFront,
  Trees,
} from "lucide-react";
import { useCompare } from "./CompareContext";
import { ConfidenceBadge } from "./ConfidenceBadge";
import { InfoTooltip } from "./InfoTooltip";
import { formatInr, scoreTierMeta } from "@/lib/api";
import { RankedLocality } from "@/lib/types";

interface LocalityCardProps {
  locality: RankedLocality;
  bhk: number;
  workplaceSlug: string;
  datasetSlug: string;
  isSelected: boolean;
  onSelectOnMap: (slug: string) => void;
}

export function LocalityCard({
  locality,
  bhk,
  workplaceSlug,
  datasetSlug,
  isSelected,
  onSelectOnMap,
}: LocalityCardProps) {
  const { rent_stats, commute, amenities, metro, sub_scores } = locality;
  const { isSelected: inCompare, toggleItem } = useCompare();
  const compared = inCompare(locality.slug);
  const tier = scoreTierMeta(locality.value_score);

  const detailHref = `/localities/${encodeURIComponent(
    locality.slug
  )}?bhk=${bhk}&workplace=${encodeURIComponent(
    workplaceSlug
  )}&dataset=${encodeURIComponent(datasetSlug)}`;

  // Top 3 amenity highlights computed honestly from real 1.5km counts
  const amenityHighlights = amenities.available
    ? [
      { label: `${amenities.groceries} groceries`, count: amenities.groceries },
      { label: `${amenities.healthcare} healthcare`, count: amenities.healthcare },
      { label: `${amenities.parks_fitness} parks/gyms`, count: amenities.parks_fitness },
      { label: `${amenities.restaurants_cafes} eateries`, count: amenities.restaurants_cafes },
    ]
      .filter((a) => a.count > 0)
      .sort((a, b) => b.count - a.count)
      .slice(0, 3)
    : [];

  return (
    <article
      onClick={() => onSelectOnMap(locality.slug)}
      className={`group cursor-pointer rounded-xl border p-4 transition-all ${locality.is_sufficient_sample
          ? "bg-white dark:bg-slate-900"
          : "border-dashed bg-white/80 opacity-90 dark:bg-slate-900/70"
        } ${isSelected
          ? "border-blue-600 ring-2 ring-blue-600/20 shadow-md"
          : "border-slate-200 hover:border-slate-300 hover:shadow-sm dark:border-slate-800 dark:hover:border-slate-700"
        }`}
    >
      {/* Top row: Rank, Name, Confidence, Value Score */}
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
            <span className="inline-flex h-6 min-w-6 items-center justify-center rounded-md bg-slate-900 px-1.5 text-xs font-bold text-white tabular-nums dark:bg-slate-700">
              #{locality.rank}
            </span>
            <h3 className="truncate text-base font-semibold text-slate-900 dark:text-white">
              {locality.name}
            </h3>
            {locality.zone && (
              <span className="rounded bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                {locality.zone}
              </span>
            )}
          </div>
          <div className="mt-1.5 flex flex-wrap items-center gap-2">
            <ConfidenceBadge
              confidence={rent_stats.confidence}
              listingCount={rent_stats.listing_count}
            />
          </div>
        </div>

        <div
          className={`shrink-0 rounded-lg px-2.5 py-1 text-right ${tier.classes}`}
        >
          <div className="text-[10px] font-semibold uppercase tracking-wider opacity-85">
            {tier.symbol} {tier.label}
          </div>
          <div className="tabular-nums text-lg font-bold leading-tight">
            {locality.value_score.toFixed(1)}
            <span className="text-[11px] font-normal opacity-75">/100</span>
          </div>
        </div>
      </div>

      {/* 4 Key Metrics Grid */}
      <div className="mt-3.5 grid grid-cols-2 gap-2.5 rounded-lg bg-slate-50 p-2.5 text-xs dark:bg-slate-800/70 sm:grid-cols-4">
        <div>
          <div className="flex items-center gap-1 text-slate-500 dark:text-slate-400">
            <IndianRupee className="h-3.5 w-3.5" />
            <span>Asking {bhk}BHK</span>
          </div>
          <div className="mt-0.5 tabular-nums text-sm font-bold text-slate-900 dark:text-white">
            {formatInr(rent_stats.median_rent)}
            <span className="text-[11px] font-normal text-slate-500">/mo</span>
          </div>
          <div className="flex items-center gap-0.5 text-[11px] text-slate-600 tabular-nums dark:text-slate-300">
            <span>
              ₹{rent_stats.median_rent_per_sqft.toFixed(1)}/sq ft
            </span>
            <InfoTooltip
              label="What is rent per sq ft?"
              explanation="Monthly asking rent divided by apartment size in sq ft. Helps you compare spacious flats against cramped ones fairly."
            />
          </div>
        </div>

        <div>
          <div className="flex items-center gap-1 text-slate-500 dark:text-slate-400">
            <Car className="h-3.5 w-3.5" />
            <span>Commute</span>
          </div>
          <div className="mt-0.5 tabular-nums text-sm font-bold text-slate-900 dark:text-white">
            {Math.round(commute.duration_min)} min
          </div>
          <div className="text-[11px] text-slate-500 tabular-nums dark:text-slate-400">
            {commute.distance_km.toFixed(1)} km road
          </div>
        </div>

        <div>
          <div className="flex items-center gap-1 text-slate-500 dark:text-slate-400">
            <Trees className="h-3.5 w-3.5" />
            <span>Amenities (1.5km)</span>
          </div>
          <div className="mt-0.5 tabular-nums text-sm font-bold text-slate-900 dark:text-white">
            {amenities.available && amenities.total_pois_1_5km !== null
              ? `${amenities.total_pois_1_5km} places`
              : "Not enough data"}
          </div>
          <div className="text-[11px] text-slate-500 dark:text-slate-400">
            {amenities.available ? "OpenStreetMap" : "Missing"}
          </div>
        </div>

        <div>
          <div className="flex items-center gap-1 text-slate-500 dark:text-slate-400">
            <TrainFront className="h-3.5 w-3.5" />
            <span>Nearest Metro</span>
          </div>
          <div className="mt-0.5 tabular-nums text-sm font-bold text-slate-900 dark:text-white">
            {metro.distance_km !== null
              ? `${metro.distance_km.toFixed(1)} km`
              : "Not enough data"}
          </div>
          <div
            className="truncate text-[11px] text-slate-500 dark:text-slate-400"
            title={metro.station_name ?? undefined}
          >
            {metro.station_name ?? "Unmapped"}
          </div>
        </div>
      </div>

      {/* Top 3 Amenity Highlights */}
      {amenityHighlights.length > 0 && (
        <div className="mt-2.5 flex flex-wrap items-center gap-1.5 text-[11px]">
          <span className="font-medium text-slate-500 dark:text-slate-400">
            Highlights:
          </span>
          {amenityHighlights.map((hl) => (
            <span
              key={hl.label}
              className="rounded-md bg-slate-100 px-2 py-0.5 font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300"
            >
              {hl.label}
            </span>
          ))}
        </div>
      )}

      {/* Sub-score mini bars + Compare / Map / Details actions */}
      <div className="mt-3 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5 dark:border-slate-800">
        <div className="flex items-center gap-3 text-[11px] text-slate-600 dark:text-slate-400">
          {[
            { label: "Rent", val: sub_scores.rent, color: "bg-sky-600" },
            { label: "Commute", val: sub_scores.commute, color: "bg-blue-600" },
            { label: "Amenity", val: sub_scores.amenity, color: "bg-teal-600" },
            { label: "Metro", val: sub_scores.metro, color: "bg-amber-600" },
          ].map((bar) => (
            <div key={bar.label} className="flex items-center gap-1">
              <span>{bar.label}</span>
              <div className="h-1.5 w-8 overflow-hidden rounded-full bg-slate-200 dark:bg-slate-700">
                <div
                  className={`h-full ${bar.color}`}
                  style={{
                    width: `${bar.val !== null ? Math.round(bar.val * 100) : 0}%`,
                  }}
                />
              </div>
            </div>
          ))}
        </div>

        <div className="flex items-center gap-1.5">
          <button
            type="button"
            aria-pressed={compared}
            onClick={(e) => {
              e.stopPropagation();
              toggleItem({ slug: locality.slug, name: locality.name });
            }}
            className={`inline-flex min-h-[34px] items-center gap-1 rounded-lg px-2.5 text-xs font-semibold transition-colors ${compared
                ? "bg-blue-50 text-blue-800 ring-1 ring-blue-600/30 dark:bg-blue-950/70 dark:text-blue-200"
                : "border border-slate-200 text-slate-700 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
              }`}
          >
            {compared ? (
              <>
                <Check className="h-3.5 w-3.5" />
                <span>Added</span>
              </>
            ) : (
              <>
                <GitCompare className="h-3.5 w-3.5" />
                <span>Compare</span>
              </>
            )}
          </button>

          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              onSelectOnMap(locality.slug);
            }}
            className="inline-flex min-h-[34px] items-center gap-1 rounded-lg px-2.5 text-xs font-medium text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <Crosshair className="h-3.5 w-3.5" />
            <span>Map</span>
          </button>

          <Link
            href={detailHref}
            onClick={(e) => e.stopPropagation()}
            className="inline-flex min-h-[34px] items-center gap-1 rounded-lg bg-blue-600 px-3 text-xs font-semibold text-white hover:bg-blue-700 transition-colors"
          >
            <span>View area</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>
    </article>
  );
}
