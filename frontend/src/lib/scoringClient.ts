/**
 * Client-side mirror of `src/scoring/value_score.py`.
 *
 * Uses the exact `[0, 1]` sub-scores returned by `/api/v1/search` to recalculate
 * Value Scores and re-rank instantaneously (0 ms) as the user drags priority sliders,
 * preserving the strict two-tier sample-size confidence guardrail (`n >= 15` above `n < 15`).
 */

import { PriorityWeights, RankedLocality } from "./types";

export const DEFAULT_WEIGHTS: PriorityWeights = {
  rent: 35,
  commute: 35,
  amenity: 15,
  metro: 15,
};

function clamp01(val: number): number {
  if (val <= 0) return 0;
  if (val >= 1) return 1;
  return val;
}

export function normalizeWeights(w: PriorityWeights): Record<keyof PriorityWeights, number> {
  const sum = w.rent + w.commute + w.amenity + w.metro;
  if (sum <= 0) {
    return { rent: 0, commute: 0, amenity: 0, metro: 0 };
  }
  return {
    rent: Math.round((w.rent / sum) * 1000) / 1000,
    commute: Math.round((w.commute / sum) * 1000) / 1000,
    amenity: Math.round((w.amenity / sum) * 1000) / 1000,
    metro: Math.round((w.metro / sum) * 1000) / 1000,
  };
}

export function recalculateAndRankClient(
  localities: RankedLocality[],
  weights: PriorityWeights,
  includeLowConfidence: boolean
): RankedLocality[] {
  const totalWeight = weights.rent + weights.commute + weights.amenity + weights.metro;
  if (totalWeight <= 0) {
    return [];
  }

  const filtered = includeLowConfidence
    ? localities
    : localities.filter((loc) => loc.is_sufficient_sample);

  const rescored = filtered.map((loc) => {
    const s = loc.sub_scores;
    const rawW = {
      rent: s.rent !== null ? weights.rent : 0,
      commute: s.commute !== null ? weights.commute : 0,
      amenity: s.amenity !== null ? weights.amenity : 0,
      metro: s.metro !== null ? weights.metro : 0,
    };

    const activeSum = rawW.rent + rawW.commute + rawW.amenity + rawW.metro;
    let valueScore = 0;
    const effectiveWeights: Record<string, number> = {
      rent: 0,
      commute: 0,
      amenity: 0,
      metro: 0,
    };

    if (activeSum > 0) {
      effectiveWeights.rent = Math.round((rawW.rent / activeSum) * 10000) / 10000;
      effectiveWeights.commute = Math.round((rawW.commute / activeSum) * 10000) / 10000;
      effectiveWeights.amenity = Math.round((rawW.amenity / activeSum) * 10000) / 10000;
      effectiveWeights.metro = Math.round((rawW.metro / activeSum) * 10000) / 10000;

      const composite =
        (s.rent !== null ? (rawW.rent / activeSum) * s.rent : 0) +
        (s.commute !== null ? (rawW.commute / activeSum) * s.commute : 0) +
        (s.amenity !== null ? (rawW.amenity / activeSum) * s.amenity : 0) +
        (s.metro !== null ? (rawW.metro / activeSum) * s.metro : 0);

      valueScore = Math.round(clamp01(composite) * 1000) / 10;
    }

    return {
      ...loc,
      value_score: valueScore,
      effective_weights: effectiveWeights,
    };
  });

  // Deterministic two-tier sort matching `score_and_rank_localities` in Python:
  // (ranking_tier ASC [1 before 2], value_score DESC, listing_count DESC, slug ASC)
  rescored.sort((a, b) => {
    if (a.ranking_tier !== b.ranking_tier) {
      return a.ranking_tier - b.ranking_tier;
    }
    if (b.value_score !== a.value_score) {
      return b.value_score - a.value_score;
    }
    if (b.rent_stats.listing_count !== a.rent_stats.listing_count) {
      return b.rent_stats.listing_count - a.rent_stats.listing_count;
    }
    return a.slug.localeCompare(b.slug);
  });

  return rescored.map((item, idx) => ({
    ...item,
    rank: idx + 1,
  }));
}
