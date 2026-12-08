"use client";

import { Building2, Database, IndianRupee, MapPin, Sofa } from "lucide-react";
import { DatasetMeta, Workplace } from "@/lib/types";

export interface SearchFormValues {
  workplaceMode: "preset" | "custom";
  workplaceSlug: string;
  customLat: number | null;
  customLng: number | null;
  bhk: number;
  minRent: number;
  maxRent: number;
  furnishing: string;
  dataset: string;
}

interface SearchFormProps {
  workplaces: Workplace[];
  datasets: DatasetMeta[];
  values: SearchFormValues;
  onChange: (next: SearchFormValues) => void;
  validationError: string | null;
}

const BUDGET_PRESETS = [
  { label: "Under ₹20k", min: 0, max: 20000 },
  { label: "₹20k–₹35k", min: 20000, max: 35000 },
  { label: "₹35k–₹55k", min: 35000, max: 55000 },
  { label: "Any Budget", min: 0, max: 200000 },
];

export function SearchForm({
  workplaces,
  datasets,
  values,
  onChange,
  validationError,
}: SearchFormProps) {
  const activeDataset = datasets.find((d) => d.slug === values.dataset);

  return (
    <section className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm sm:p-5">
      <div className="grid grid-cols-1 gap-4 md:grid-cols-2 lg:grid-cols-12">
        {/* 1. Workplace selector */}
        <div className="lg:col-span-4">
          <label className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-600">
            <Building2 className="h-3.5 w-3.5 text-indigo-600" />
            Workplace Hub
          </label>
          <select
            aria-label="Workplace Hub"
            value={values.workplaceMode === "custom" ? "__custom__" : values.workplaceSlug}
            onChange={(e) => {
              const val = e.target.value;
              if (val === "__custom__") {
                onChange({
                  ...values,
                  workplaceMode: "custom",
                  customLat: values.customLat ?? 12.9716,
                  customLng: values.customLng ?? 77.5946,
                });
              } else {
                onChange({
                  ...values,
                  workplaceMode: "preset",
                  workplaceSlug: val,
                });
              }
            }}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          >
            {workplaces.map((wp) => (
              <option key={wp.slug} value={wp.slug}>
                {wp.name}
              </option>
            ))}
            <option value="__custom__">
              📍 Custom Workplace Pin (Click on Map)
            </option>
          </select>
          {values.workplaceMode === "custom" && (
            <p className="mt-1.5 flex items-center gap-1 text-xs text-indigo-700 font-medium">
              <MapPin className="h-3.5 w-3.5 shrink-0" />
              Click anywhere on the map to move your office pin (
              {values.customLat?.toFixed(4)}, {values.customLng?.toFixed(4)})
            </p>
          )}
        </div>

        {/* 2. BHK selector */}
        <div className="lg:col-span-2">
          <label className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600">
            Apartment Size
          </label>
          <div className="grid grid-cols-3 gap-1 rounded-lg bg-slate-100 p-1">
            {[1, 2, 3].map((bhkOpt) => (
              <button
                key={bhkOpt}
                type="button"
                onClick={() => onChange({ ...values, bhk: bhkOpt })}
                className={`rounded-md py-1.5 text-xs font-semibold transition-all ${
                  values.bhk === bhkOpt
                    ? "bg-white text-slate-900 shadow-sm ring-1 ring-slate-200"
                    : "text-slate-600 hover:text-slate-900"
                }`}
              >
                {bhkOpt} BHK
              </button>
            ))}
          </div>
        </div>

        {/* 3. Budget range */}
        <div className="lg:col-span-4">
          <div className="mb-1.5 flex items-center justify-between">
            <label className="flex items-center gap-1 text-xs font-semibold uppercase tracking-wider text-slate-600">
              <IndianRupee className="h-3.5 w-3.5 text-indigo-600" />
              Monthly Budget (INR)
            </label>
            <div className="flex flex-wrap gap-1">
              {BUDGET_PRESETS.map((preset) => {
                const active =
                  values.minRent === preset.min && values.maxRent === preset.max;
                return (
                  <button
                    key={preset.label}
                    type="button"
                    onClick={() =>
                      onChange({
                        ...values,
                        minRent: preset.min,
                        maxRent: preset.max,
                      })
                    }
                    className={`rounded px-1.5 py-0.5 text-[11px] font-medium transition-colors ${
                      active
                        ? "bg-indigo-600 text-white"
                        : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                    }`}
                  >
                    {preset.label}
                  </button>
                );
              })}
            </div>
          </div>

          <div className="grid grid-cols-2 gap-2">
            <div className="relative">
              <span className="pointer-events-none absolute left-2.5 top-2 text-xs text-slate-400">
                Min ₹
              </span>
              <input
                type="number"
                min={0}
                step={1000}
                aria-label="Minimum monthly rent"
                value={values.minRent}
                onChange={(e) =>
                  onChange({
                    ...values,
                    minRent: Math.max(0, Number(e.target.value) || 0),
                  })
                }
                className="w-full rounded-lg border border-slate-300 py-1.5 pl-12 pr-2.5 text-sm font-medium text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>
            <div className="relative">
              <span className="pointer-events-none absolute left-2.5 top-2 text-xs text-slate-400">
                Max ₹
              </span>
              <input
                type="number"
                min={1000}
                step={1000}
                aria-label="Maximum monthly rent"
                value={values.maxRent}
                onChange={(e) =>
                  onChange({
                    ...values,
                    maxRent: Math.max(0, Number(e.target.value) || 0),
                  })
                }
                className="w-full rounded-lg border border-slate-300 py-1.5 pl-12 pr-2.5 text-sm font-medium text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
              />
            </div>
          </div>
        </div>

        {/* 4. Furnishing preference */}
        <div className="lg:col-span-2">
          <label className="mb-1.5 flex items-center gap-1.5 text-xs font-semibold uppercase tracking-wider text-slate-600">
            <Sofa className="h-3.5 w-3.5 text-indigo-600" />
            Furnishing
          </label>
          <select
            aria-label="Furnishing Preference"
            value={values.furnishing}
            onChange={(e) => onChange({ ...values, furnishing: e.target.value })}
            className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm font-medium text-slate-900 focus:border-indigo-500 focus:outline-none focus:ring-2 focus:ring-indigo-500/20"
          >
            <option value="any">Any Furnishing</option>
            <option value="Semi-Furnished">Semi-Furnished</option>
            <option value="Furnished">Furnished</option>
            <option value="Unfurnished">Unfurnished</option>
          </select>
        </div>
      </div>

      {/* Dataset Cohort Selector & Provenance Bar */}
      <div className="mt-4 flex flex-col justify-between gap-2 border-t border-slate-100 pt-3 sm:flex-row sm:items-center">
        <div className="flex flex-wrap items-center gap-2 text-xs text-slate-600">
          <span className="inline-flex items-center gap-1 font-semibold text-slate-700">
            <Database className="h-3.5 w-3.5 text-indigo-600" />
            Data Cohort:
          </span>
          {datasets.map((ds) => {
            const selected = ds.slug === values.dataset;
            const shortLabel =
              ds.slug === "magicbricks_2024"
                ? "Oct 2024 Snapshot (1,748 listings · Current ₹ levels)"
                : "Jun 2021 Deep Coverage (13,400 listings · High sample size)";
            return (
              <button
                key={ds.slug}
                type="button"
                onClick={() => onChange({ ...values, dataset: ds.slug })}
                className={`rounded-full px-3 py-1 text-xs font-medium transition-all ${
                  selected
                    ? "bg-slate-900 text-white shadow-sm"
                    : "bg-slate-100 text-slate-600 hover:bg-slate-200"
                }`}
              >
                {shortLabel}
              </button>
            );
          })}
        </div>

        {activeDataset && (
          <div className="text-[11px] text-slate-500">
            Snapshot: <strong>{activeDataset.snapshot_date}</strong> ({activeDataset.license})
          </div>
        )}
      </div>

      {validationError && (
        <div className="mt-3 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs font-medium text-rose-800">
          {validationError}
        </div>
      )}
    </section>
  );
}
