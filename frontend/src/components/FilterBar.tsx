"use client";

import { useMemo } from "react";
import { Check, Database, Link2, MapPin, TrainFront, X } from "lucide-react";
import { ComboboxOption, FuzzyCombobox } from "./FuzzyCombobox";
import { formatInr, formatSnapshotMonthYear } from "@/lib/api";
import { DatasetMeta, LocalityIndexItem, Workplace } from "@/lib/types";

export interface ResultsFilterValues {
  workplaceMode: "preset" | "custom";
  workplaceSlug: string;
  customLat: number | null;
  customLng: number | null;
  bhk: number;
  minRent: number;
  maxRent: number;
  furnishing: string;
  maxCommute: number | null;
  nearMetro: boolean;
  dataset: string;
}

interface FilterBarProps {
  workplaces: Workplace[];
  localities: LocalityIndexItem[];
  datasets: DatasetMeta[];
  values: ResultsFilterValues;
  onChange: (next: ResultsFilterValues) => void;
  onCopyShareUrl: () => void;
  copiedShare: boolean;
}

export function FilterBar({
  workplaces,
  localities,
  datasets,
  values,
  onChange,
  onCopyShareUrl,
  copiedShare,
}: FilterBarProps) {
  const comboboxOptions: ComboboxOption[] = useMemo(() => {
    const wpOpts: ComboboxOption[] = workplaces.map((wp) => ({
      value: wp.slug,
      label: wp.name,
      subtitle: wp.corridor_description || "Major tech hub",
      group: "Tech Hubs",
    }));
    // Also allow fuzzy typing a Bengaluru neighborhood to center commute there
    const locOpts: ComboboxOption[] = localities.map((loc) => ({
      value: `loc:${loc.slug}`,
      label: `${loc.name} (Area)`,
      subtitle: loc.zone ? `${loc.zone} Bengaluru` : "Bengaluru locality",
      group: "Localities",
    }));
    return [...wpOpts, ...locOpts];
  }, [workplaces, localities]);

  const activeDataset = datasets.find((d) => d.slug === values.dataset);

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-12">
        {/* 1. Workplace fuzzy combobox */}
        <div className="lg:col-span-4">
          <FuzzyCombobox
            id="results-workplace-combo"
            label="Where do you work?"
            placeholder="Type Whitefield, ORR, Kormangala..."
            options={comboboxOptions}
            value={
              values.workplaceMode === "custom"
                ? "__custom__"
                : values.workplaceSlug
            }
            onSelect={(val) => {
              if (val.startsWith("loc:")) {
                const slug = val.slice(4);
                const loc = localities.find((l) => l.slug === slug);
                if (loc) {
                  onChange({
                    ...values,
                    workplaceMode: "custom",
                    customLat: loc.lat,
                    customLng: loc.lng,
                  });
                }
              } else {
                onChange({
                  ...values,
                  workplaceMode: "preset",
                  workplaceSlug: val,
                });
              }
            }}
            allowCustomPinOption
            onSelectCustomPin={() =>
              onChange({
                ...values,
                workplaceMode: "custom",
                customLat: values.customLat ?? 12.9716,
                customLng: values.customLng ?? 77.5946,
              })
            }
          />
          {values.workplaceMode === "custom" && (
            <p className="mt-1.5 flex items-center gap-1 text-xs font-medium text-blue-700 dark:text-blue-400">
              <MapPin className="h-3.5 w-3.5 shrink-0" />
              Click the map to move pin ({values.customLat?.toFixed(3)},{" "}
              {values.customLng?.toFixed(3)})
            </p>
          )}
        </div>

        {/* 2. BHK Chips */}
        <div className="lg:col-span-2">
          <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
            BHK Type
          </span>
          <div
            role="group"
            aria-label="BHK configuration"
            className="grid grid-cols-3 gap-1 rounded-lg bg-slate-100 p-1 dark:bg-slate-800"
          >
            {[1, 2, 3].map((b) => (
              <button
                key={b}
                type="button"
                aria-pressed={values.bhk === b}
                onClick={() => onChange({ ...values, bhk: b })}
                className={`min-h-[36px] rounded-md text-xs font-semibold transition-all ${
                  values.bhk === b
                    ? "bg-white text-slate-900 shadow-sm ring-1 ring-slate-200 dark:bg-blue-600 dark:text-white dark:ring-0"
                    : "text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
                }`}
              >
                {b} BHK
              </button>
            ))}
          </div>
        </div>

        {/* 3. Budget Slider */}
        <div className="lg:col-span-3">
          <div className="mb-1.5 flex items-center justify-between">
            <label
              htmlFor="results-max-budget"
              className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
            >
              Max Budget
            </label>
            <span className="tabular-nums text-xs font-bold text-blue-700 dark:text-blue-400">
              {values.maxRent >= 150000
                ? "Any budget"
                : `Up to ${formatInr(values.maxRent)}/mo`}
            </span>
          </div>
          <input
            id="results-max-budget"
            type="range"
            min={8000}
            max={150000}
            step={2000}
            value={Math.min(values.maxRent, 150000)}
            onChange={(e) =>
              onChange({
                ...values,
                minRent: 0,
                maxRent: Number(e.target.value),
              })
            }
            className="mt-2 h-2 w-full cursor-pointer rounded-lg bg-slate-200 accent-blue-600 dark:bg-slate-700"
          />
          <div className="mt-1 flex justify-between text-[11px] text-slate-400 tabular-nums">
            <span>₹8k</span>
            <span>₹50k</span>
            <span>₹1L</span>
            <span>₹1.5L+</span>
          </div>
        </div>

        {/* 4. Max Commute Slider */}
        <div className="lg:col-span-3">
          <div className="mb-1.5 flex items-center justify-between">
            <label
              htmlFor="results-max-commute"
              className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
            >
              Max Commute
            </label>
            <span className="tabular-nums text-xs font-bold text-blue-700 dark:text-blue-400">
              {values.maxCommute === null
                ? "Any time"
                : `≤ ${values.maxCommute} min`}
            </span>
          </div>
          <input
            id="results-max-commute"
            type="range"
            min={10}
            max={90}
            step={5}
            value={values.maxCommute ?? 90}
            onChange={(e) => {
              const v = Number(e.target.value);
              onChange({
                ...values,
                maxCommute: v >= 90 ? null : v,
              });
            }}
            className="mt-2 h-2 w-full cursor-pointer rounded-lg bg-slate-200 accent-blue-600 dark:bg-slate-700"
          />
          <div className="mt-1 flex justify-between text-[11px] text-slate-400 tabular-nums">
            <span>10m</span>
            <span>30m</span>
            <span>60m</span>
            <span>Any</span>
          </div>
        </div>
      </div>

      {/* Second row: Furnishing chips, Near Metro toggle, Cohort & Share */}
      <div className="mt-4 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-3 dark:border-slate-800">
        <div className="flex flex-wrap items-center gap-2">
          <div
            role="group"
            aria-label="Furnishing preference"
            className="flex flex-wrap items-center gap-1"
          >
            {[
              { value: "any", label: "Any furnishing" },
              { value: "Semi-Furnished", label: "Semi-furnished" },
              { value: "Furnished", label: "Furnished" },
              { value: "Unfurnished", label: "Unfurnished" },
            ].map((opt) => (
              <button
                key={opt.value}
                type="button"
                aria-pressed={values.furnishing === opt.value}
                onClick={() => onChange({ ...values, furnishing: opt.value })}
                className={`min-h-[34px] rounded-full px-3 text-xs font-medium transition-colors ${
                  values.furnishing === opt.value
                    ? "bg-blue-600 text-white"
                    : "bg-slate-100 text-slate-700 hover:bg-slate-200 dark:bg-slate-800 dark:text-slate-300 dark:hover:bg-slate-700"
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>

          <button
            type="button"
            aria-pressed={values.nearMetro}
            onClick={() =>
              onChange({ ...values, nearMetro: !values.nearMetro })
            }
            className={`inline-flex min-h-[34px] items-center gap-1.5 rounded-full px-3 text-xs font-semibold transition-colors ${
              values.nearMetro
                ? "bg-blue-600 text-white"
                : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
            }`}
          >
            <TrainFront className="h-3.5 w-3.5" />
            <span>Must be near Metro (≤ 2 km)</span>
          </button>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex items-center gap-1.5 text-xs">
            <Database className="h-3.5 w-3.5 text-blue-600 dark:text-blue-400" />
            <label htmlFor="cohort-select" className="sr-only">
              Dataset cohort
            </label>
            <select
              id="cohort-select"
              value={values.dataset}
              onChange={(e) => onChange({ ...values, dataset: e.target.value })}
              className="min-h-[34px] rounded-lg border border-slate-300 bg-white px-2.5 text-xs font-medium text-slate-800 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-100"
            >
              {datasets.map((ds) => (
                <option key={ds.slug} value={ds.slug}>
                  {ds.slug === "magicbricks_2024"
                    ? `Data: ${formatSnapshotMonthYear(ds.snapshot_date)} (1,748 listings)`
                    : `Data: ${formatSnapshotMonthYear(ds.snapshot_date)} Deep (13,400)`}
                </option>
              ))}
            </select>
          </div>

          <button
            type="button"
            onClick={onCopyShareUrl}
            className="inline-flex min-h-[34px] items-center gap-1.5 rounded-lg border border-slate-300 bg-white px-3 text-xs font-semibold text-slate-700 hover:bg-slate-50 dark:border-slate-600 dark:bg-slate-800 dark:text-slate-200 dark:hover:bg-slate-700"
          >
            {copiedShare ? (
              <>
                <Check className="h-3.5 w-3.5 text-teal-600 dark:text-teal-400" />
                <span>Link copied</span>
              </>
            ) : (
              <>
                <Link2 className="h-3.5 w-3.5" />
                <span>Share search</span>
              </>
            )}
          </button>
        </div>
      </div>

      {/* Active Filter Tags */}
      <ActiveFilterTags values={values} onChange={onChange} />

      {activeDataset && (
        <p className="mt-2 text-[11px] text-slate-500 dark:text-slate-400">
          Showing asking rents from listings (data from{" "}
          <strong>{formatSnapshotMonthYear(activeDataset.snapshot_date)}</strong> ·{" "}
          {activeDataset.license}).
        </p>
      )}
    </section>
  );
}

function ActiveFilterTags({
  values,
  onChange,
}: {
  values: ResultsFilterValues;
  onChange: (next: ResultsFilterValues) => void;
}) {
  const tags: Array<{ key: string; label: string; onRemove?: () => void }> = [
    { key: "bhk", label: `${values.bhk} BHK` },
  ];

  if (values.maxRent < 150000) {
    tags.push({
      key: "budget",
      label: `Max ${formatInr(values.maxRent)}/mo`,
      onRemove: () => onChange({ ...values, minRent: 0, maxRent: 150000 }),
    });
  }
  if (values.furnishing !== "any") {
    tags.push({
      key: "furnishing",
      label: values.furnishing,
      onRemove: () => onChange({ ...values, furnishing: "any" }),
    });
  }
  if (values.maxCommute !== null) {
    tags.push({
      key: "commute",
      label: `≤ ${values.maxCommute} min commute`,
      onRemove: () => onChange({ ...values, maxCommute: null }),
    });
  }
  if (values.nearMetro) {
    tags.push({
      key: "metro",
      label: "Near Metro (≤ 2 km)",
      onRemove: () => onChange({ ...values, nearMetro: false }),
    });
  }

  return (
    <div className="mt-3 flex flex-wrap items-center gap-1.5">
      <span className="text-[11px] font-medium text-slate-500 dark:text-slate-400">
        Active filters:
      </span>
      {tags.map((t) => (
        <span
          key={t.key}
          className="inline-flex items-center gap-1 rounded-full bg-slate-100 px-2.5 py-0.5 text-xs font-medium text-slate-800 dark:bg-slate-800 dark:text-slate-200"
        >
          <span>{t.label}</span>
          {t.onRemove && (
            <button
              type="button"
              aria-label={`Remove ${t.label} filter`}
              onClick={t.onRemove}
              className="rounded-full p-0.5 hover:bg-slate-200 dark:hover:bg-slate-700"
            >
              <X className="h-3 w-3" />
            </button>
          )}
        </span>
      ))}
    </div>
  );
}
