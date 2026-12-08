"""
Value Score & Plain-Language Explanation Engine for BLR Rent Finder.

Formula Summary (documented in docs/spec.md Section 7 & /methodology):
----------------------------------------------------------------------
For each candidate locality `i` in a (dataset, bhk) cohort:
  1. Rent Efficiency Sub-score (lower median_rent_per_sqft is better):
       S_rent(i) = clamp_0_1(1 - (rps_i - P5_rps) / (P95_rps - P5_rps))
  2. Commute Sub-score (lower baseline road duration in minutes is better):
       S_commute(i) = clamp_0_1(1 - (commute_min_i - 5.0) / (90.0 - 5.0))
  3. Amenity Sub-score (higher log-damped 1.5km OSM POI index is better):
       S_amenity(i) = clamp_0_1((raw_amenity_i - P5_amenity) / (P95_amenity - P5_amenity))
  4. Operational Metro Proximity Sub-score (closer station in km is better):
       S_metro(i) = clamp_0_1(1 - (metro_km_i - 0.3) / (8.0 - 0.3))

User priority weights w = (w_rent, w_commute, w_amenity, w_metro) >= 0 are normalized
across available dimensions for locality `i` (redistributing weight proportionally if
amenity or metro enrichment is missing) and scaled to [0, 100]:
       ValueScore(i) = round(100 * sum_k (w_hat_k * S_k(i)), 1)

Confidence Guardrail:
  - Sufficient sample (`listing_count >= 15`, i.e. `high` or `medium` confidence)
    is strictly ranked in primary tier (`tier = 1`) above thin-sample (`3 <= n < 15`,
    `low` confidence, `tier = 2`) localities so thin data never outranks reliable cohorts.
"""

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np

COMMUTE_MIN_BOUND = 5.0
COMMUTE_MAX_BOUND = 90.0
METRO_MIN_KM_BOUND = 0.3
METRO_MAX_KM_BOUND = 8.0
SUFFICIENT_SAMPLE_THRESHOLD = 15


def clamp_0_1(value: float) -> float:
    """Clamp floating-point score strictly to [0.0, 1.0]."""
    if value <= 0.0:
        return 0.0
    if value >= 1.0:
        return 1.0
    return float(value)


@dataclass(frozen=True)
class PriorityWeights:
    """Raw user or default priority weights (non-negative, at least one > 0)."""

    rent: float = 0.35
    commute: float = 0.35
    amenity: float = 0.15
    metro: float = 0.15

    def __post_init__(self) -> None:
        for name, val in (
            ("rent", self.rent),
            ("commute", self.commute),
            ("amenity", self.amenity),
            ("metro", self.metro),
        ):
            if val < 0 or np.isnan(val) or np.isinf(val):
                raise ValueError(f"Weight '{name}' must be a finite non-negative number.")
        total = self.rent + self.commute + self.amenity + self.metro
        if total <= 0:
            raise ValueError("At least one priority weight must be greater than zero.")

    def normalized(self) -> dict[str, float]:
        total = self.rent + self.commute + self.amenity + self.metro
        return {
            "rent": round(self.rent / total, 4),
            "commute": round(self.commute / total, 4),
            "amenity": round(self.amenity / total, 4),
            "metro": round(self.metro / total, 4),
        }


@dataclass(frozen=True)
class NormalizationBounds:
    """City-wide P5..P95 cohort normalization bounds for stable cross-query scoring."""

    rps_p5: float
    rps_p95: float
    rps_median: float
    amenity_p5: float
    amenity_p95: float
    amenity_median: float
    commute_min_bound: float = COMMUTE_MIN_BOUND
    commute_max_bound: float = COMMUTE_MAX_BOUND
    metro_min_km: float = METRO_MIN_KM_BOUND
    metro_max_km: float = METRO_MAX_KM_BOUND


def compute_cohort_bounds(
    rps_values: Sequence[float],
    amenity_values: Sequence[float],
) -> NormalizationBounds:
    """Compute P5, Median, and P95 bounds over city-wide candidate values."""
    if rps_values:
        rps_arr = np.asarray(rps_values, dtype=float)
        rps_p5, rps_med, rps_p95 = np.percentile(rps_arr, [5, 50, 95])
    else:
        rps_p5, rps_med, rps_p95 = 12.0, 25.0, 45.0

    if amenity_values:
        am_arr = np.asarray(amenity_values, dtype=float)
        am_p5, am_med, am_p95 = np.percentile(am_arr, [5, 50, 95])
    else:
        am_p5, am_med, am_p95 = 0.5, 2.5, 4.5

    return NormalizationBounds(
        rps_p5=round(float(rps_p5), 4),
        rps_p95=round(float(rps_p95), 4),
        rps_median=round(float(rps_med), 4),
        amenity_p5=round(float(am_p5), 4),
        amenity_p95=round(float(am_p95), 4),
        amenity_median=round(float(am_med), 4),
    )


@dataclass(frozen=True)
class LocalityCandidate:
    """Input attributes required to score and rank a single locality."""

    locality_id: int
    slug: str
    name: str
    zone: str | None
    lat: float
    lng: float

    # Rent distribution metrics (untruncated cohort)
    listing_count: int
    listings_in_budget_count: int
    confidence: str
    median_rent: float
    p25_rent: float
    p75_rent: float
    median_area_sqft: float
    median_rent_per_sqft: float

    # Commute to target workplace
    commute_min: float
    commute_km: float
    routing_source: str

    # Optional enrichment (explicitly None if missing)
    raw_amenity_score: float | None = None
    total_pois_1_5km: int | None = None
    groceries_count: int = 0
    healthcare_count: int = 0
    restaurants_cafes_count: int = 0
    parks_fitness_count: int = 0
    banks_transit_count: int = 0

    nearest_metro_name: str | None = None
    nearest_metro_line: str | None = None
    nearest_metro_km: float | None = None


@dataclass(frozen=True)
class ScoredLocality:
    """Output of scoring and ranking a single locality."""

    candidate: LocalityCandidate
    rank: int
    ranking_tier: int  # 1 = sufficient sample (n >= 15), 2 = thin sample (3 <= n < 15)
    is_sufficient_sample: bool
    value_score: float
    sub_scores: dict[str, float | None]
    effective_weights: dict[str, float]
    warnings: list[str] = field(default_factory=list)


def _scale_lower_better(val: float, low: float, high: float) -> float:
    if high <= low:
        return 0.5
    return clamp_0_1(1.0 - ((val - low) / (high - low)))


def _scale_higher_better(val: float, low: float, high: float) -> float:
    if high <= low:
        return 0.5
    return clamp_0_1((val - low) / (high - low))


def score_single_locality(
    candidate: LocalityCandidate,
    weights: PriorityWeights,
    bounds: NormalizationBounds,
) -> tuple[float, dict[str, float | None], dict[str, float], list[str]]:
    """
    Compute Value Score (0..100), normalized sub-scores (0..1), effective weights,
    and transparency warnings for one locality.
    """
    warnings: list[str] = []

    s_rent = round(
        _scale_lower_better(
            candidate.median_rent_per_sqft, bounds.rps_p5, bounds.rps_p95
        ),
        4,
    )
    s_commute = round(
        _scale_lower_better(
            candidate.commute_min, bounds.commute_min_bound, bounds.commute_max_bound
        ),
        4,
    )

    s_amenity: float | None
    if candidate.raw_amenity_score is None:
        s_amenity = None
        warnings.append(
            "OpenStreetMap amenity data is missing for this locality; amenity weight redistributed."
        )
    else:
        s_amenity = round(
            _scale_higher_better(
                candidate.raw_amenity_score, bounds.amenity_p5, bounds.amenity_p95
            ),
            4,
        )

    s_metro: float | None
    if candidate.nearest_metro_km is None:
        s_metro = None
        warnings.append(
            "Nearest metro distance is unavailable; metro weight redistributed."
        )
    else:
        s_metro = round(
            _scale_lower_better(
                candidate.nearest_metro_km, bounds.metro_min_km, bounds.metro_max_km
            ),
            4,
        )

    if candidate.listing_count < SUFFICIENT_SAMPLE_THRESHOLD:
        warnings.append(
            f"Low confidence: based on {candidate.listing_count} asking listings "
            f"(< {SUFFICIENT_SAMPLE_THRESHOLD} listing threshold). Ranked below sufficient-sample localities."
        )

    if candidate.routing_source == "estimated_fallback":
        warnings.append(
            "Commute estimated via road-circuity fallback because live routing API was unreachable."
        )

    raw_w = {
        "rent": weights.rent,
        "commute": weights.commute,
        "amenity": weights.amenity if s_amenity is not None else 0.0,
        "metro": weights.metro if s_metro is not None else 0.0,
    }
    sub_scores: dict[str, float | None] = {
        "rent": s_rent,
        "commute": s_commute,
        "amenity": s_amenity,
        "metro": s_metro,
    }

    active_sum = sum(raw_w.values())
    if active_sum <= 0.0:
        # Edge case: user put 100% weight on a missing dimension (e.g., w_amenity=1, others=0, and amenity is None)
        eff_w = {"rent": 0.0, "commute": 0.0, "amenity": 0.0, "metro": 0.0}
        warnings.append(
            "Selected priority dimension has no data for this locality; score defaulted to 0."
        )
        return 0.0, sub_scores, eff_w, warnings

    eff_w = {k: round(v / active_sum, 4) for k, v in raw_w.items()}
    composite = 0.0
    for dim, weight_val in eff_w.items():
        sc = sub_scores[dim]
        if sc is not None and weight_val > 0:
            composite += (raw_w[dim] / active_sum) * sc

    value_score = round(clamp_0_1(composite) * 100.0, 1)
    return value_score, sub_scores, eff_w, warnings


def score_and_rank_localities(
    candidates: Sequence[LocalityCandidate],
    weights: PriorityWeights,
    bounds: NormalizationBounds,
) -> list[ScoredLocality]:
    """
    Score all candidate localities and rank them deterministically.

    Primary sort tier guarantees `listing_count >= 15` (`tier = 1`) always ranks
    above thin-sample `< 15` (`tier = 2`) localities.
    """
    unranked: list[tuple[int, float, int, str, ScoredLocality]] = []

    for cand in candidates:
        if cand.listing_count < 3:
            # Insufficient sample (<3 listings) never shown in ranked recommendations
            continue
        is_sufficient = cand.listing_count >= SUFFICIENT_SAMPLE_THRESHOLD
        tier = 1 if is_sufficient else 2
        v_score, sub_scores, eff_w, warnings = score_single_locality(
            cand, weights, bounds
        )
        placeholder = ScoredLocality(
            candidate=cand,
            rank=0,
            ranking_tier=tier,
            is_sufficient_sample=is_sufficient,
            value_score=v_score,
            sub_scores=sub_scores,
            effective_weights=eff_w,
            warnings=warnings,
        )
        unranked.append(
            (tier, -v_score, -cand.listing_count, cand.slug, placeholder)
        )

    unranked.sort(key=lambda item: (item[0], item[1], item[2], item[3]))

    ranked: list[ScoredLocality] = []
    for idx, (_, _, _, _, item) in enumerate(unranked, start=1):
        ranked.append(
            ScoredLocality(
                candidate=item.candidate,
                rank=idx,
                ranking_tier=item.ranking_tier,
                is_sufficient_sample=item.is_sufficient_sample,
                value_score=item.value_score,
                sub_scores=item.sub_scores,
                effective_weights=item.effective_weights,
                warnings=item.warnings,
            )
        )
    return ranked


def generate_locality_explanation(
    scored: ScoredLocality,
    total_ranked: int,
    workplace_name: str,
    bhk: int,
    bounds: NormalizationBounds,
) -> dict[str, object]:
    """
    Produce a deterministic, plain-language explanation of why a locality ranks where it does.
    """
    c = scored.candidate
    subs = scored.sub_scores

    # Compare rent per sqft to city-wide BHK median
    if bounds.rps_median > 0:
        rps_diff_pct = round(
            ((c.median_rent_per_sqft - bounds.rps_median) / bounds.rps_median) * 100.0
        )
    else:
        rps_diff_pct = 0

    if rps_diff_pct <= -10:
        rent_phrase = (
            f"its median asking rate of ₹{c.median_rent_per_sqft:.1f}/sq ft "
            f"(₹{c.median_rent:,.0f}/month) is {abs(rps_diff_pct)}% more affordable than "
            f"the Bengaluru {bhk} BHK median (₹{bounds.rps_median:.1f}/sq ft)"
        )
    elif rps_diff_pct >= 10:
        rent_phrase = (
            f"its median asking rate of ₹{c.median_rent_per_sqft:.1f}/sq ft "
            f"(₹{c.median_rent:,.0f}/month) carries a {rps_diff_pct}% premium over "
            f"the Bengaluru {bhk} BHK median (₹{bounds.rps_median:.1f}/sq ft)"
        )
    else:
        rent_phrase = (
            f"its median asking rate of ₹{c.median_rent_per_sqft:.1f}/sq ft "
            f"(₹{c.median_rent:,.0f}/month) sits right near the city-wide {bhk} BHK median"
        )

    commute_phrase = (
        f"an estimated baseline road commute of {c.commute_min:.0f} min "
        f"({c.commute_km:.1f} km) to {workplace_name}"
    )

    if c.nearest_metro_name and c.nearest_metro_km is not None:
        if c.nearest_metro_km <= 1.2:
            metro_phrase = (
                f"walkable/short-hop metro access ({c.nearest_metro_km:.1f} km to "
                f"{c.nearest_metro_name})"
            )
        elif c.nearest_metro_km <= 3.5:
            metro_phrase = (
                f"feeder-distance metro access ({c.nearest_metro_km:.1f} km to "
                f"{c.nearest_metro_name})"
            )
        else:
            metro_phrase = (
                f"limited direct metro proximity ({c.nearest_metro_km:.1f} km to "
                f"{c.nearest_metro_name})"
            )
    else:
        metro_phrase = "unmapped metro proximity"

    tier_note = (
        f"Backed by {c.listing_count} asking listings ({c.confidence} confidence)."
        if scored.is_sufficient_sample
        else (
            f"Note: Ranked in the low-confidence tier because only {c.listing_count} "
            f"asking listings (< {SUFFICIENT_SAMPLE_THRESHOLD}) were available; "
            f"localities with 15+ listings are prioritized above it."
        )
    )

    summary = (
        f"{c.name} ranks #{scored.rank} of {total_ranked} evaluated Bengaluru localities "
        f"for {bhk} BHKs near {workplace_name} (Value Score {scored.value_score}/100): "
        f"{rent_phrase}, paired with {commute_phrase} and {metro_phrase}. {tier_note}"
    )

    highlights: list[str] = []
    if (subs.get("rent") or 0.0) >= 0.70:
        highlights.append(
            f"Strong space-for-money: ₹{c.median_rent_per_sqft:.1f}/sq ft across ~{c.median_area_sqft:.0f} sq ft median size."
        )
    elif (subs.get("rent") or 1.0) <= 0.35:
        highlights.append(
            f"Pricier per sq ft (₹{c.median_rent_per_sqft:.1f}/sq ft) than most Bengaluru options."
        )

    if c.commute_min <= 20.0:
        highlights.append(
            f"Short baseline drive ({c.commute_min:.0f} min / {c.commute_km:.1f} km) to {workplace_name}."
        )
    elif c.commute_min >= 40.0:
        highlights.append(
            f"Longer cross-city commute ({c.commute_min:.0f} min baseline; expect significantly longer in peak traffic)."
        )

    if c.total_pois_1_5km is not None:
        highlights.append(
            f"{c.total_pois_1_5km} OpenStreetMap amenities within 1.5 km "
            f"({c.groceries_count} groceries, {c.healthcare_count} healthcare, {c.parks_fitness_count} parks/fitness)."
        )

    if c.nearest_metro_name and c.nearest_metro_km is not None:
        highlights.append(
            f"Nearest operational metro: {c.nearest_metro_name} ({c.nearest_metro_line or 'Namma Metro'}) at {c.nearest_metro_km:.1f} km."
        )

    good_for: list[str] = []
    watch_out_for: list[str] = []

    if rps_diff_pct <= -10:
        good_for.append(
            f"Value on space: ₹{c.median_rent_per_sqft:.1f}/sq ft is {abs(rps_diff_pct)}% below the Bengaluru {bhk} BHK median (₹{bounds.rps_median:.1f}/sq ft)."
        )
    elif rps_diff_pct >= 12:
        watch_out_for.append(
            f"Premium per sq ft: ₹{c.median_rent_per_sqft:.1f}/sq ft is {rps_diff_pct}% above the Bengaluru {bhk} BHK median."
        )

    if c.median_area_sqft >= 1150:
        good_for.append(
            f"Roomier {bhk} BHK layouts: median size is {c.median_area_sqft:.0f} sq ft."
        )

    if c.commute_min <= 22.0:
        good_for.append(
            f"Short off-peak drive to {workplace_name}: ~{c.commute_min:.0f} min ({c.commute_km:.1f} km)."
        )
    elif c.commute_min >= 35.0:
        watch_out_for.append(
            f"Longer commute to {workplace_name}: {c.commute_min:.0f} min off-peak baseline (expect ~1.5x–2.5x longer in peak Bengaluru traffic)."
        )

    if c.nearest_metro_name and c.nearest_metro_km is not None:
        if c.nearest_metro_km <= 1.2:
            good_for.append(
                f"Walkable Namma Metro access: {c.nearest_metro_name} station is {c.nearest_metro_km:.1f} km away."
            )
        elif c.nearest_metro_km > 2.5:
            watch_out_for.append(
                f"Not walkable to Metro: nearest station ({c.nearest_metro_name}) is {c.nearest_metro_km:.1f} km away."
            )
    else:
        watch_out_for.append("Operational Namma Metro proximity could not be mapped here.")

    am_sub = subs.get("amenity")
    if am_sub is not None and am_sub >= 0.68 and c.total_pois_1_5km is not None:
        good_for.append(
            f"Dense daily conveniences: {c.total_pois_1_5km} OpenStreetMap essentials within 1.5 km."
        )
    elif (am_sub is not None and am_sub <= 0.30) or (c.total_pois_1_5km is not None and c.total_pois_1_5km < 15):
        mapped_cnt = c.total_pois_1_5km if c.total_pois_1_5km is not None else 0
        watch_out_for.append(
            f"Sparse OpenStreetMap coverage nearby ({mapped_cnt} POIs within 1.5 km; local shops may exist unmapped)."
        )

    if not scored.is_sufficient_sample:
        watch_out_for.append(
            f"Limited listing sample: only {c.listing_count} {bhk} BHK asking listings (< {SUFFICIENT_SAMPLE_THRESHOLD}), so medians can shift."
        )
    elif c.listing_count >= 25:
        good_for.append(
            f"Strong price reliability: backed by {c.listing_count} asking listings."
        )

    if not good_for:
        good_for.append(
            f"Balanced middle ground across asking rent (₹{c.median_rent_per_sqft:.1f}/sq ft) and {c.commute_min:.0f} min commute to {workplace_name}."
        )
    if not watch_out_for:
        watch_out_for.append(
            "Verify exact society maintenance, deposit terms, and 9 AM commute times directly before signing."
        )

    return {
        "summary": summary,
        "highlights": highlights,
        "good_for": good_for[:4],
        "watch_out_for": watch_out_for[:4],
    }
