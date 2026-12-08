"use client";

import { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  ArrowRight,
  Compass,
  Database,
  MapPin,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import { ComboboxOption, FuzzyCombobox } from "@/components/FuzzyCombobox";
import { fetchWorkplaces, formatInr } from "@/lib/api";
import { WorkplacesResponse } from "@/lib/types";

const POPULAR_SEARCHES = [
  {
    label: "Near Whitefield under ₹25,000",
    href: "/results?workplace=whitefield&bhk=2&max_rent=25000",
  },
  {
    label: "ORR / Bellandur 2 BHK",
    href: "/results?workplace=orr-bellandur&bhk=2&max_rent=45000",
  },
  {
    label: "Near Metro · 1 BHK under ₹22,000",
    href: "/results?workplace=koramangala&bhk=1&max_rent=22000&near_metro=true",
  },
  {
    label: "Manyata Tech Park · 2 BHK",
    href: "/results?workplace=manyata-tech-park&bhk=2&max_rent=35000",
  },
];

export default function HomePage() {
  const router = useRouter();
  const [boot, setBoot] = useState<WorkplacesResponse | null>(null);

  const [workplaceMode, setWorkplaceMode] = useState<"preset" | "custom">("preset");
  const [workplaceSlug, setWorkplaceSlug] = useState("orr-bellandur");
  const [customLat, setCustomLat] = useState<number | null>(null);
  const [customLng, setCustomLng] = useState<number | null>(null);
  const [bhk, setBhk] = useState(2);
  const [maxRent, setMaxRent] = useState(40000);

  useEffect(() => {
    fetchWorkplaces()
      .then(setBoot)
      .catch(() => {
        // Non-fatal fallback: user can still submit default preset slug
      });
  }, []);

  const options: ComboboxOption[] = useMemo(() => {
    const wps = (boot?.workplaces ?? []).map((w) => ({
      value: w.slug,
      label: w.name,
      subtitle: w.corridor_description || "Tech corridor hub",
    }));
    const locs = (boot?.localities ?? []).map((l) => ({
      value: `loc:${l.slug}`,
      label: `${l.name} (Area)`,
      subtitle: l.zone ? `${l.zone} Bengaluru` : "Bengaluru locality",
    }));
    return [...wps, ...locs];
  }, [boot]);

  const handleSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    const qs = new URLSearchParams({
      bhk: String(bhk),
      max_rent: String(maxRent),
    });
    if (workplaceMode === "custom" && customLat !== null && customLng !== null) {
      qs.set("custom_lat", String(customLat));
      qs.set("custom_lng", String(customLng));
    } else {
      qs.set("workplace", workplaceSlug);
    }
    router.push(`/results?${qs.toString()}`);
  };

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:px-6 sm:py-14">
      {/* Calm Hero */}
      <section className="text-center">
        <span className="inline-flex items-center gap-1.5 rounded-full bg-blue-50 px-3 py-1 text-xs font-semibold text-blue-800 ring-1 ring-inset ring-blue-600/20 dark:bg-blue-950/60 dark:text-blue-200 dark:ring-blue-400/30">
          <Sparkles className="h-3.5 w-3.5" />
          Explainable Bangalore Rental Guide
        </span>
        <h1 className="mt-4 text-3xl font-bold tracking-tight text-slate-900 dark:text-white sm:text-5xl">
          Find a Bangalore neighborhood that&apos;s actually worth the rent.
        </h1>
        <p className="mx-auto mt-3 max-w-2xl text-sm leading-relaxed text-slate-600 dark:text-slate-300 sm:text-base">
          Compare localities by asking rent per sq ft, road commute to your office, nearby hospitals &amp; groceries, and Namma Metro access — with sample sizes shown upfront.
        </p>
      </section>

      {/* Main 3-input Search Box */}
      <form
        onSubmit={handleSubmit}
        className="mx-auto mt-8 max-w-3xl rounded-2xl border border-slate-200 bg-white p-5 shadow-lg dark:border-slate-800 dark:bg-slate-900 sm:p-6"
      >
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2">
          <div className="sm:col-span-2">
            <FuzzyCombobox
              id="home-workplace-combo"
              label="Where do you work?"
              placeholder="Search tech park or area (e.g. Whitefield, ORR, Kormangala)..."
              options={options}
              value={workplaceMode === "custom" ? "__custom__" : workplaceSlug}
              onSelect={(val) => {
                if (val.startsWith("loc:")) {
                  const slug = val.slice(4);
                  const loc = boot?.localities.find((l) => l.slug === slug);
                  if (loc) {
                    setWorkplaceMode("custom");
                    setCustomLat(loc.lat);
                    setCustomLng(loc.lng);
                  }
                } else {
                  setWorkplaceMode("preset");
                  setWorkplaceSlug(val);
                }
              }}
              allowCustomPinOption
              onSelectCustomPin={() => {
                router.push(`/results?custom_lat=12.9716&custom_lng=77.5946&bhk=${bhk}&max_rent=${maxRent}`);
              }}
            />
          </div>

          {/* BHK Chips */}
          <div>
            <span className="mb-1.5 block text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300">
              How many bedrooms?
            </span>
            <div
              role="group"
              aria-label="Select BHK type"
              className="grid grid-cols-3 gap-1.5 rounded-lg bg-slate-100 p-1 dark:bg-slate-800"
            >
              {[1, 2, 3].map((b) => (
                <button
                  key={b}
                  type="button"
                  aria-pressed={bhk === b}
                  onClick={() => setBhk(b)}
                  className={`min-h-[40px] rounded-md text-sm font-semibold transition-all ${
                    bhk === b
                      ? "bg-white text-slate-900 shadow-sm ring-1 ring-slate-200 dark:bg-blue-600 dark:text-white dark:ring-0"
                      : "text-slate-600 hover:text-slate-900 dark:text-slate-300 dark:hover:text-white"
                  }`}
                >
                  {b} BHK
                </button>
              ))}
            </div>
          </div>

          {/* Budget Slider */}
          <div>
            <div className="mb-1.5 flex items-center justify-between">
              <label
                htmlFor="home-budget-slider"
                className="text-xs font-semibold uppercase tracking-wider text-slate-600 dark:text-slate-300"
              >
                Monthly Budget
              </label>
              <span className="tabular-nums text-sm font-bold text-blue-600 dark:text-blue-400">
                {maxRent >= 150000 ? "Any budget" : `Up to ${formatInr(maxRent)}`}
              </span>
            </div>
            <input
              id="home-budget-slider"
              type="range"
              min={10000}
              max={150000}
              step={2500}
              value={maxRent}
              onChange={(e) => setMaxRent(Number(e.target.value))}
              className="mt-3 h-2 w-full cursor-pointer rounded-lg bg-slate-200 accent-blue-600 dark:bg-slate-700"
            />
            <div className="mt-1 flex justify-between text-[11px] text-slate-400 tabular-nums">
              <span>₹10k</span>
              <span>₹40k</span>
              <span>₹80k</span>
              <span>₹1.5L+</span>
            </div>
          </div>
        </div>

        <button
          type="submit"
          className="mt-6 flex min-h-[48px] w-full items-center justify-center gap-2 rounded-xl bg-blue-600 px-6 py-3 text-sm font-semibold text-white shadow-sm hover:bg-blue-700 transition-colors"
        >
          <span>Find Best Localities</span>
          <ArrowRight className="h-4 w-4" />
        </button>

        {/* Popular 1-click searches */}
        <div className="mt-5 border-t border-slate-100 pt-4 dark:border-slate-800">
          <div className="text-xs font-semibold text-slate-500 dark:text-slate-400">
            Popular searches:
          </div>
          <div className="mt-2 flex flex-wrap gap-2">
            {POPULAR_SEARCHES.map((ps) => (
              <Link
                key={ps.label}
                href={ps.href}
                className="inline-flex min-h-[34px] items-center rounded-full border border-slate-200 bg-slate-50 px-3 py-1 text-xs font-medium text-slate-700 hover:border-blue-300 hover:bg-blue-50 hover:text-blue-800 dark:border-slate-700 dark:bg-slate-800 dark:text-slate-300 dark:hover:border-blue-500 dark:hover:text-blue-300"
              >
                {ps.label}
              </Link>
            ))}
          </div>
        </div>
      </form>

      {/* How it works (3 calm cards) */}
      <section className="mt-12 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <Database className="h-5 w-5 text-blue-600 dark:text-blue-400" />
          <h2 className="mt-3 text-sm font-bold text-slate-900 dark:text-white">
            1. Cleaned asking-rent data
          </h2>
          <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            Built from 15,148 deduplicated Bengaluru listings (Oct 2024 &amp; Jun 2021 snapshots) with outlier checks and sample-size confidence labels.
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <MapPin className="h-5 w-5 text-blue-600 dark:text-blue-400" />
          <h2 className="mt-3 text-sm font-bold text-slate-900 dark:text-white">
            2. Real commute &amp; OpenStreetMap layers
          </h2>
          <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            Every area includes baseline road commute times, operational Namma Metro distances, and mapped groceries, healthcare, parks, and eateries.
          </p>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 dark:border-slate-800 dark:bg-slate-900">
          <ShieldCheck className="h-5 w-5 text-blue-600 dark:text-blue-400" />
          <h2 className="mt-3 text-sm font-bold text-slate-900 dark:text-white">
            3. Adjustable, explainable score
          </h2>
          <p className="mt-1.5 text-xs leading-relaxed text-slate-600 dark:text-slate-400">
            Tell us whether low rent, a short commute, or Metro access matters most — scores recalculate live and explain every ranking in plain English.
          </p>
        </div>
      </section>

      <div className="mt-8 text-center">
        <Link
          href="/map"
          className="inline-flex items-center gap-1.5 text-xs font-semibold text-blue-600 hover:underline dark:text-blue-400"
        >
          <Compass className="h-4 w-4" />
          <span>Or jump straight to the full-screen Amenities Map Explorer →</span>
        </Link>
      </div>
    </div>
  );
}
