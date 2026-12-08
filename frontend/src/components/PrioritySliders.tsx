"use client";

import { RotateCcw, SlidersHorizontal } from "lucide-react";
import { DEFAULT_WEIGHTS, normalizeWeights } from "@/lib/scoringClient";
import { PriorityWeights } from "@/lib/types";

interface PrioritySlidersProps {
  weights: PriorityWeights;
  onChange: (next: PriorityWeights) => void;
  includeLowConfidence: boolean;
  onToggleLowConfidence: (include: boolean) => void;
}

const PERSONA_PRESETS: Array<{ label: string; weights: PriorityWeights }> = [
  { label: "Balanced", weights: { rent: 35, commute: 35, amenity: 15, metro: 15 } },
  { label: "Save money", weights: { rent: 65, commute: 20, amenity: 5, metro: 10 } },
  { label: "Short commute", weights: { rent: 20, commute: 60, amenity: 10, metro: 10 } },
  { label: "Lively area", weights: { rent: 20, commute: 20, amenity: 35, metro: 25 } },
];

export function PrioritySliders({
  weights,
  onChange,
  includeLowConfidence,
  onToggleLowConfidence,
}: PrioritySlidersProps) {
  const norm = normalizeWeights(weights);
  const allZero =
    weights.rent + weights.commute + weights.amenity + weights.metro === 0;

  const sliders: Array<{
    key: keyof PriorityWeights;
    label: string;
    hint: string;
  }> = [
      {
        key: "rent",
        label: "Low rent per sq ft",
        hint: "More space for your budget",
      },
      {
        key: "commute",
        label: "Short commute",
        hint: "Faster road time to work",
      },
      {
        key: "amenity",
        label: "Walkable amenities",
        hint: "Groceries, clinics, parks nearby",
      },
      {
        key: "metro",
        label: "Metro access",
        hint: "Closer operational Namma Metro",
      },
    ];

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3 dark:border-slate-800">
        <div className="flex items-center gap-2">
          <SlidersHorizontal className="h-4 w-4 text-blue-600 dark:text-blue-400" />
          <h2 className="text-sm font-semibold text-slate-900 dark:text-white">
            What matters most?
          </h2>
          <span className="rounded-full bg-blue-50 px-2 py-0.5 text-[11px] font-medium text-blue-800 dark:bg-blue-950/70 dark:text-blue-300">
            Instant re-ranking
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-1.5">
          {PERSONA_PRESETS.map((p) => {
            const isMatch =
              p.weights.rent === weights.rent &&
              p.weights.commute === weights.commute &&
              p.weights.amenity === weights.amenity &&
              p.weights.metro === weights.metro;
            return (
              <button
                key={p.label}
                type="button"
                aria-pressed={isMatch}
                onClick={() => onChange(p.weights)}
                className={`min-h-[32px] rounded-lg px-2.5 py-1 text-xs font-medium transition-colors ${isMatch
                    ? "bg-blue-600 text-white"
                    : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                  }`}
              >
                {p.label}
              </button>
            );
          })}
          <button
            type="button"
            onClick={() => onChange(DEFAULT_WEIGHTS)}
            title="Reset weights to default"
            className="inline-flex min-h-[32px] items-center gap-1 rounded-lg border border-slate-200 px-2.5 py-1 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-700 dark:text-slate-300 dark:hover:bg-slate-800"
          >
            <RotateCcw className="h-3 w-3" />
            Reset
          </button>
        </div>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {sliders.map((s) => (
          <div key={s.key} className="space-y-1">
            <div className="flex items-center justify-between text-xs">
              <label
                htmlFor={`slider-${s.key}`}
                className="font-medium text-slate-800 dark:text-slate-200"
              >
                {s.label}
              </label>
              <span className="tabular-nums font-mono font-semibold text-slate-700 dark:text-slate-300">
                {Math.round(norm[s.key] * 100)}%
              </span>
            </div>
            <input
              id={`slider-${s.key}`}
              type="range"
              min={0}
              max={100}
              step={5}
              value={weights[s.key]}
              onChange={(e) =>
                onChange({ ...weights, [s.key]: Number(e.target.value) })
              }
              className="h-2 w-full cursor-pointer rounded-lg bg-slate-200 accent-blue-600 dark:bg-slate-700"
            />
            <p className="text-[11px] text-slate-500 dark:text-slate-400">
              {s.hint}
            </p>
          </div>
        ))}
      </div>

      {allZero && (
        <p className="mt-3 rounded-lg border border-amber-300 bg-amber-50 px-3 py-2 text-xs font-medium text-amber-900 dark:border-amber-700 dark:bg-amber-950/60 dark:text-amber-200">
          Move at least one slider above 0% to calculate scores.
        </p>
      )}

      <div className="mt-3 flex items-center justify-between border-t border-slate-100 pt-2.5 dark:border-slate-800">
        <label className="inline-flex cursor-pointer items-center gap-2 text-xs text-slate-700 dark:text-slate-300">
          <input
            type="checkbox"
            checked={includeLowConfidence}
            onChange={(e) => onToggleLowConfidence(e.target.checked)}
            className="h-4 w-4 rounded border-slate-300 text-blue-600 focus:ring-blue-500"
          />
          <span>
            Include areas with <strong>Limited data (&lt; 15 listings)</strong> below reliable matches
          </span>
        </label>
      </div>
    </section>
  );
}
