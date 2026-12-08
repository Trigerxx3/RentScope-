import type { Metadata } from "next";
import { LocalityDetailClient } from "@/components/LocalityDetailClient";
import { formatInr, formatSnapshotMonthYear } from "@/lib/api";
import { LocalityDetailResponse } from "@/lib/types";

const API_BASE = (
  process.env.INTERNAL_API_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  "http://127.0.0.1:8000/api/v1"
).replace(/\/$/, "");

function formatSlugTitle(slug: string): string {
  return decodeURIComponent(slug)
    .split("-")
    .map((w) => (w ? w[0].toUpperCase() + w.slice(1) : ""))
    .join(" ");
}

export async function generateMetadata({
  params,
}: {
  params: Promise<{ slug: string }>;
}): Promise<Metadata> {
  const { slug } = await params;
  const fallbackName = formatSlugTitle(slug);

  try {
    const resp = await fetch(
      `${API_BASE}/localities/${encodeURIComponent(slug)}?bhk=2&workplace=orr-bellandur`,
      { next: { revalidate: 3600 } }
    );
    if (!resp.ok) {
      return {
        title: `${fallbackName} Rents, Amenities & Metro Guide`,
        description: `Explore asking rents per sq ft, OpenStreetMap amenities within 1 km and 2 km, nearest Namma Metro station, and tech-hub commutes in ${fallbackName}, Bengaluru.`,
      };
    }
    const data = (await resp.json()) as LocalityDetailResponse;
    const dist2 = data.distributions_by_bhk.find((d) => d.bhk === 2);
    const snap = formatSnapshotMonthYear(data.dataset.snapshot_date);
    const rentSnippet = dist2
      ? `2 BHK median asking rent ${formatInr(dist2.median_rent)}/mo (₹${dist2.median_rent_per_sqft.toFixed(1)}/sq ft across ${dist2.listing_count} listings, ${snap})`
      : `Rent & neighborhood data (${snap})`;
    const metroSnippet =
      data.metro.station_name && data.metro.distance_km !== null
        ? `Nearest metro: ${data.metro.station_name} (${data.metro.distance_km.toFixed(1)} km).`
        : "";
    const total2km = (data.layer_metrics ?? []).reduce(
      (acc, m) => acc + m.count_2km,
      0
    );
    const amSnippet =
      total2km > 0
        ? `${total2km} OpenStreetMap amenities within 2 km.`
        : "";

    return {
      title: `${data.name} Rents, Metro & Amenities`,
      description: `${data.name}, Bengaluru: ${rentSnippet}. ${metroSnippet} ${amSnippet}`.trim(),
    };
  } catch {
    return {
      title: `${fallbackName} Rents, Amenities & Metro Guide`,
      description: `Asking rents per sq ft, 1 km and 2 km OpenStreetMap amenities, metro access, and commute times in ${fallbackName}, Bengaluru.`,
    };
  }
}

export default function LocalityDetailPage() {
  return <LocalityDetailClient />;
}
