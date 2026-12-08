import type { MetadataRoute } from "next";

export const dynamic = "force-dynamic";

const SITE_URL = (
  process.env.NEXT_PUBLIC_SITE_URL || "http://localhost:3000"
).replace(/\/$/, "");

const API_BASE = (
  process.env.INTERNAL_API_URL ||
  process.env.NEXT_PUBLIC_API_URL ||
  "http://127.0.0.1:8000/api/v1"
).replace(/\/$/, "");

export default async function sitemap(): Promise<MetadataRoute.Sitemap> {
  const now = new Date();
  const staticRoutes: MetadataRoute.Sitemap = [
    { url: `${SITE_URL}/`, lastModified: now, changeFrequency: "weekly", priority: 1.0 },
    { url: `${SITE_URL}/results`, lastModified: now, changeFrequency: "weekly", priority: 0.9 },
    { url: `${SITE_URL}/map`, lastModified: now, changeFrequency: "weekly", priority: 0.9 },
    { url: `${SITE_URL}/compare`, lastModified: now, changeFrequency: "weekly", priority: 0.8 },
    { url: `${SITE_URL}/methodology`, lastModified: now, changeFrequency: "monthly", priority: 0.7 },
  ];

  try {
    const resp = await fetch(`${API_BASE}/workplaces`, {
      next: { revalidate: 3600 },
    });
    if (!resp.ok) return staticRoutes;
    const data = (await resp.json()) as {
      localities?: Array<{ slug: string }>;
    };
    const locEntries: MetadataRoute.Sitemap = (data.localities ?? []).map(
      (loc) => ({
        url: `${SITE_URL}/localities/${encodeURIComponent(loc.slug)}`,
        lastModified: now,
        changeFrequency: "monthly",
        priority: 0.75,
      })
    );
    return [...staticRoutes, ...locEntries];
  } catch {
    return staticRoutes;
  }
}

