"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AmenitySummary, HistogramBin } from "@/lib/types";

export function RentHistogramChart({
  bins,
  bhk,
}: {
  bins: HistogramBin[];
  bhk: number;
}) {
  if (!bins.length) {
    return (
      <p className="py-8 text-center text-xs text-slate-500 dark:text-slate-400">
        Not enough data: too few individual {bhk} BHK listings to render a histogram.
      </p>
    );
  }

  return (
    <div className="h-60 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart data={bins} margin={{ top: 10, right: 12, left: -12, bottom: 8 }}>
          <CartesianGrid
            strokeDasharray="3 3"
            stroke="var(--border-default)"
            vertical={false}
          />
          <XAxis
            dataKey="label"
            tick={{ fontSize: 11, fill: "var(--text-secondary)" }}
            axisLine={{ stroke: "var(--border-default)" }}
          />
          <YAxis
            allowDecimals={false}
            tick={{ fontSize: 11, fill: "var(--text-secondary)" }}
            axisLine={{ stroke: "var(--border-default)" }}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "var(--bg-surface)",
              color: "var(--text-primary)",
              borderRadius: "8px",
              border: "1px solid var(--border-default)",
              fontSize: "12px",
            }}
            formatter={(value: number) => [`${value} listings`, `${bhk} BHK Count`]}
          />
          <Bar dataKey="count" fill="#2563eb" radius={[6, 6, 0, 0]} />
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}

export function AmenityBreakdownChart({
  amenities,
}: {
  amenities: AmenitySummary;
}) {
  if (!amenities.available) {
    return (
      <p className="py-8 text-center text-xs text-slate-500 dark:text-slate-400">
        Not enough data: OpenStreetMap amenity counts are unavailable for this locality.
      </p>
    );
  }

  const data = [
    { name: "Groceries", count: amenities.groceries, color: "#0d9488" },
    { name: "Healthcare", count: amenities.healthcare, color: "#0284c7" },
    { name: "Food & Cafes", count: amenities.restaurants_cafes, color: "#d97706" },
    { name: "Parks & Gyms", count: amenities.parks_fitness, color: "#059669" },
    { name: "Banks & Bus", count: amenities.banks_transit, color: "#7c3aed" },
  ];

  return (
    <div className="h-56 w-full">
      <ResponsiveContainer width="100%" height="100%">
        <BarChart
          data={data}
          layout="vertical"
          margin={{ top: 6, right: 20, left: 24, bottom: 6 }}
        >
          <CartesianGrid
            strokeDasharray="3 3"
            stroke="var(--border-default)"
            horizontal={false}
          />
          <XAxis
            type="number"
            allowDecimals={false}
            tick={{ fontSize: 11, fill: "var(--text-secondary)" }}
          />
          <YAxis
            type="category"
            dataKey="name"
            width={95}
            tick={{ fontSize: 11, fill: "var(--text-secondary)", fontWeight: 500 }}
          />
          <Tooltip
            contentStyle={{
              backgroundColor: "var(--bg-surface)",
              color: "var(--text-primary)",
              borderRadius: "8px",
              border: "1px solid var(--border-default)",
              fontSize: "12px",
            }}
            formatter={(value: number) => [`${value} mapped POIs`, "Within 1.5 km"]}
          />
          <Bar dataKey="count" radius={[0, 6, 6, 0]}>
            {data.map((entry) => (
              <Cell key={entry.name} fill={entry.color} />
            ))}
          </Bar>
        </BarChart>
      </ResponsiveContainer>
    </div>
  );
}
