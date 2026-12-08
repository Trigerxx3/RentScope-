/** Typed API fetch client, formatting helpers, and colorblind-safe score tokens. */

import {
  AmenitiesLocalitiesResponse,
  AmenityPoiGeoJson,
  CompareResponse,
  ExplorerLayerKey,
  FeedbackPayload,
  FeedbackResponse,
  LocalityDetailResponse,
  MethodologyResponse,
  SearchResponse,
  WorkplacesResponse,
} from "./types";

const API_BASE =
  process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "") ||
  "http://127.0.0.1:8000/api/v1";

export class ApiClientError extends Error {
  code: string;
  status: number;

  constructor(message: string, code = "API_ERROR", status = 500) {
    super(message);
    this.name = "ApiClientError";
    this.code = code;
    this.status = status;
  }
}

async function fetchJson<T>(path: string, init?: RequestInit): Promise<T> {
  let resp: Response;
  try {
    resp = await fetch(`${API_BASE}${path}`, {
      ...init,
      headers: {
        Accept: "application/json",
        ...(init?.headers || {}),
      },
      cache: "no-store",
    });
  } catch {
    throw new ApiClientError(
      "Could not reach the BLR Rent Finder backend API on port 8000. Ensure FastAPI is running.",
      "NETWORK_ERROR",
      0
    );
  }

  const body = await resp.json().catch(() => null);
  if (!resp.ok) {
    const errObj = body?.error;
    throw new ApiClientError(
      errObj?.message || `API request failed with HTTP ${resp.status}`,
      errObj?.code || "HTTP_ERROR",
      resp.status
    );
  }
  return body as T;
}

export async function fetchWorkplaces(): Promise<WorkplacesResponse> {
  return fetchJson<WorkplacesResponse>("/workplaces");
}

export interface SearchQueryParams {
  workplace?: string;
  customLat?: number;
  customLng?: number;
  customLabel?: string;
  bhk: number;
  minRent: number;
  maxRent: number;
  furnishing: string;
  maxCommute?: number | null;
  nearMetro?: boolean;
  dataset?: string;
}

export async function fetchSearchResults(
  params: SearchQueryParams
): Promise<SearchResponse> {
  const qs = new URLSearchParams();
  if (params.customLat !== undefined && params.customLng !== undefined) {
    qs.set("custom_lat", String(params.customLat));
    qs.set("custom_lng", String(params.customLng));
    if (params.customLabel) {
      qs.set("custom_label", params.customLabel);
    }
  } else if (params.workplace) {
    qs.set("workplace", params.workplace);
  }
  qs.set("bhk", String(params.bhk));
  qs.set("min_rent", String(params.minRent));
  qs.set("max_rent", String(params.maxRent));
  qs.set("furnishing", params.furnishing);
  qs.set("include_low_confidence", "true");
  if (params.maxCommute !== undefined && params.maxCommute !== null) {
    qs.set("max_commute", String(params.maxCommute));
  }
  if (params.nearMetro) {
    qs.set("near_metro", "true");
    qs.set("max_metro_km", "2.0");
  }
  if (params.dataset) {
    qs.set("dataset", params.dataset);
  }
  return fetchJson<SearchResponse>(`/search?${qs.toString()}`);
}

export async function fetchLocalityDetail(
  slugOrId: string,
  bhk = 2,
  workplace = "orr-bellandur",
  dataset?: string
): Promise<LocalityDetailResponse> {
  const qs = new URLSearchParams({
    bhk: String(bhk),
    workplace,
  });
  if (dataset) {
    qs.set("dataset", dataset);
  }
  return fetchJson<LocalityDetailResponse>(
    `/localities/${encodeURIComponent(slugOrId)}?${qs.toString()}`
  );
}

export async function fetchMethodology(): Promise<MethodologyResponse> {
  return fetchJson<MethodologyResponse>("/methodology");
}

export async function submitDataFeedback(
  payload: FeedbackPayload
): Promise<FeedbackResponse> {
  return fetchJson<FeedbackResponse>("/feedback", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
}

export async function fetchAmenitiesLocalities(): Promise<AmenitiesLocalitiesResponse> {
  return fetchJson<AmenitiesLocalitiesResponse>("/amenities/localities");
}

export async function fetchAmenityPois(
  layers: ExplorerLayerKey[]
): Promise<AmenityPoiGeoJson> {
  const param = layers.join(",");
  return fetchJson<AmenityPoiGeoJson>(
    `/amenities/pois?layers=${encodeURIComponent(param)}`
  );
}

export async function fetchCompare(
  ids: string[],
  bhk = 2,
  workplace = "orr-bellandur",
  dataset?: string
): Promise<CompareResponse> {
  const qs = new URLSearchParams({
    ids: ids.join(","),
    bhk: String(bhk),
    workplace,
  });
  if (dataset) {
    qs.set("dataset", dataset);
  }
  return fetchJson<CompareResponse>(`/compare?${qs.toString()}`);
}

export function formatDistanceMeters(meters: number | null | undefined): string {
  if (meters === null || meters === undefined || Number.isNaN(meters)) {
    return "Not enough data";
  }
  if (meters < 1000) {
    return `${Math.round(meters)} m`;
  }
  return `${(meters / 1000).toFixed(1)} km`;
}

export function formatInr(amount: number): string {
  return `₹${Math.round(amount).toLocaleString("en-IN")}`;
}

export function formatSnapshotMonthYear(isoDate: string): string {
  const d = new Date(`${isoDate}T00:00:00Z`);
  if (Number.isNaN(d.getTime())) return isoDate;
  return d.toLocaleDateString("en-US", {
    month: "short",
    year: "numeric",
    timeZone: "UTC",
  });
}

/**
 * Colorblind-safe Okabe-Ito-inspired score palette (Blue / Teal / Amber / Slate).
 * Never pairs red vs. green alone.
 */
export function scoreColorHex(score: number): string {
  if (score >= 75) return "#0284c7"; // sky-600 (Strong)
  if (score >= 60) return "#0d9488"; // teal-600 (Good)
  if (score >= 45) return "#d97706"; // amber-600 (Trade-off)
  return "#64748b"; // slate-500 (Lower)
}

export function scoreTierMeta(score: number): {
  symbol: string;
  label: string;
  classes: string;
} {
  if (score >= 75) {
    return {
      symbol: "★",
      label: "Great value",
      classes:
        "bg-sky-50 text-sky-900 ring-1 ring-sky-600/30 dark:bg-sky-950/60 dark:text-sky-200 dark:ring-sky-400/30",
    };
  }
  if (score >= 60) {
    return {
      symbol: "●",
      label: "Good value",
      classes:
        "bg-teal-50 text-teal-900 ring-1 ring-teal-600/30 dark:bg-teal-950/60 dark:text-teal-200 dark:ring-teal-400/30",
    };
  }
  if (score >= 45) {
    return {
      symbol: "◆",
      label: "Balanced",
      classes:
        "bg-amber-50 text-amber-900 ring-1 ring-amber-600/30 dark:bg-amber-950/60 dark:text-amber-200 dark:ring-amber-400/30",
    };
  }
  return {
    symbol: "▽",
    label: "Trade-off",
    classes:
      "bg-slate-100 text-slate-800 ring-1 ring-slate-500/25 dark:bg-slate-800 dark:text-slate-200 dark:ring-slate-600",
  };
}

/** Backwards-compatible wrapper for pages not yet migrated to scoreTierMeta. */
export function scoreBadgeClasses(score: number): string {
  return scoreTierMeta(score).classes;
}
