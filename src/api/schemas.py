"""Pydantic v2 response schemas for the BLR Rent Finder REST API."""

from datetime import date
from typing import Any

from pydantic import BaseModel, Field


class DatasetMetaOut(BaseModel):
    slug: str
    title: str
    source_url: str
    license: str
    snapshot_date: date
    data_age_days: int
    is_default: bool
    cleaned_row_count: int
    rent_type_notice: str = (
        "Asking rents from public property listings (excluding maintenance & deposit), "
        "not confirmed lease transactions."
    )


class WorkplaceOut(BaseModel):
    id: int
    slug: str
    name: str
    short_name: str
    corridor_description: str | None = None
    lat: float
    lng: float


class MetroStationPointOut(BaseModel):
    id: int
    name: str
    line: str | None = None
    lat: float
    lng: float


class LocalityIndexItemOut(BaseModel):
    slug: str
    name: str
    zone: str | None = None
    lat: float
    lng: float


class BoundingBoxOut(BaseModel):
    min_lat: float
    max_lat: float
    min_lng: float
    max_lng: float


class WorkplacesResponse(BaseModel):
    workplaces: list[WorkplaceOut]
    localities: list[LocalityIndexItemOut] = []
    custom_workplace_bounds: BoundingBoxOut
    datasets: list[DatasetMetaOut]
    metro_stations: list[MetroStationPointOut]


class SubScoresOut(BaseModel):
    rent: float | None
    commute: float | None
    amenity: float | None
    metro: float | None


class RentStatsSummaryOut(BaseModel):
    median_rent: float
    p25_rent: float
    p75_rent: float
    median_area_sqft: float
    median_rent_per_sqft: float
    listing_count: int
    listings_in_budget_count: int
    confidence: str


class CommuteOut(BaseModel):
    duration_min: float
    distance_km: float
    routing_source: str


class AmenitySummaryOut(BaseModel):
    available: bool
    total_pois_1_5km: int | None
    groceries: int
    healthcare: int
    restaurants_cafes: int
    parks_fitness: int
    banks_transit: int
    raw_amenity_score: float | None = None


class NearestMetroOut(BaseModel):
    station_name: str | None
    line: str | None
    distance_km: float | None


class RankedLocalityOut(BaseModel):
    id: int
    slug: str
    name: str
    zone: str | None
    lat: float
    lng: float
    rank: int
    ranking_tier: int = Field(
        description="1 = sufficient sample (n >= 15); 2 = low confidence (3 <= n < 15)"
    )
    is_sufficient_sample: bool
    value_score: float
    sub_scores: SubScoresOut
    effective_weights: dict[str, float]
    rent_stats: RentStatsSummaryOut
    commute: CommuteOut
    amenities: AmenitySummaryOut
    metro: NearestMetroOut
    warnings: list[str]


class UnlockSuggestionOut(BaseModel):
    action_key: str
    label: str
    unlocked_count: int
    new_max_rent: float | None = None
    new_max_commute: float | None = None
    new_near_metro: bool | None = None
    new_furnishing: str | None = None


class EmptyStateInfoOut(BaseModel):
    reason: str
    message: str
    available_min_median_rent: float | None = None
    available_max_median_rent: float | None = None
    suggestion: str
    unlock_suggestions: list[UnlockSuggestionOut] = []


class ResolvedWorkplaceOut(BaseModel):
    mode: str  # "preset" | "custom"
    slug: str | None = None
    name: str
    lat: float
    lng: float


class NormalizationBoundsOut(BaseModel):
    rps_p5: float
    rps_median: float
    rps_p95: float
    amenity_p5: float
    amenity_median: float
    amenity_p95: float
    commute_min_bound: float
    commute_max_bound: float
    metro_min_km: float
    metro_max_km: float


class SearchMetaOut(BaseModel):
    dataset: DatasetMetaOut
    workplace: ResolvedWorkplaceOut
    bhk: int
    min_rent: float
    max_rent: float
    furnishing: str
    max_commute: float | None = None
    near_metro: bool = False
    max_metro_km: float = 2.0
    requested_weights: dict[str, float]
    normalized_weights: dict[str, float]
    normalization_bounds: NormalizationBoundsOut
    total_matching: int
    sufficient_confidence_count: int
    low_confidence_count: int
    commute_notice: str = (
        "Baseline non-peak driving duration via OSRM/OpenRouteService; "
        "Bengaluru peak-hour traffic typically takes 1.5x–2.5x longer."
    )
    empty_state: EmptyStateInfoOut | None = None


class SearchResponse(BaseModel):
    meta: SearchMetaOut
    results: list[RankedLocalityOut]


# --- Locality Detail Schemas ---

class BhkDistributionOut(BaseModel):
    bhk: int
    listing_count: int
    confidence: str
    min_rent: float
    p10_rent: float
    p25_rent: float
    median_rent: float
    p75_rent: float
    p90_rent: float
    max_rent: float
    median_area_sqft: float
    p25_rent_per_sqft: float
    median_rent_per_sqft: float
    p75_rent_per_sqft: float


class HistogramBinOut(BaseModel):
    bin_start: float
    bin_end: float
    label: str
    count: int


class FurnishingSliceOut(BaseModel):
    furnishing: str
    listing_count: int
    median_rent: float
    median_rent_per_sqft: float


class NearbyLandmarkOut(BaseModel):
    name: str
    category: str
    subcategory: str
    distance_m: int


class WorkplaceCommuteItemOut(BaseModel):
    workplace_slug: str
    workplace_name: str
    short_name: str
    distance_km: float
    duration_min: float
    routing_source: str


class ExplanationOut(BaseModel):
    summary: str
    highlights: list[str]
    good_for: list[str] = Field(default_factory=list)
    watch_out_for: list[str] = Field(default_factory=list)


class RankingContextOut(BaseModel):
    bhk: int
    workplace: ResolvedWorkplaceOut
    rank: int | None
    total_ranked: int
    ranking_tier: int | None
    is_sufficient_sample: bool
    value_score: float | None
    sub_scores: SubScoresOut | None
    warnings: list[str]
    explanation: ExplanationOut


class SecondaryCohortCheckOut(BaseModel):
    dataset: DatasetMetaOut
    distributions_by_bhk: list[BhkDistributionOut]


class LocalityDetailResponse(BaseModel):
    id: int
    slug: str
    name: str
    zone: str | None
    lat: float | None
    lng: float | None
    dataset: DatasetMetaOut
    distributions_by_bhk: list[BhkDistributionOut]
    selected_bhk_histogram: list[HistogramBinOut]
    furnishing_breakdown: list[FurnishingSliceOut]
    secondary_cohort_check: SecondaryCohortCheckOut | None = None
    amenities: AmenitySummaryOut
    amenity_score: float | None = None
    layer_metrics: list["AmenityLayerMetricOut"] = Field(default_factory=list)
    osm_coverage_note: str | None = None
    nearby_landmarks: list[NearbyLandmarkOut]
    metro: NearestMetroOut
    workplace_commutes: list[WorkplaceCommuteItemOut]
    ranking_context: RankingContextOut | None = None


class MethodologyDatasetAuditOut(BaseModel):
    slug: str
    title: str
    source_url: str
    license: str
    snapshot_date: date
    data_age_days: int
    is_default: bool
    raw_row_count: int
    cleaned_row_count: int
    dropped_breakdown: dict[str, Any]


class MethodologyResponse(BaseModel):
    datasets: list[MethodologyDatasetAuditOut]
    enrichment_coverage: dict[str, int]
    formula: dict[str, Any]
    confidence_tiers: list[dict[str, Any]]
    limitations: list[str]


class FeedbackRequest(BaseModel):
    page_url: str = Field(min_length=1, max_length=300)
    locality_slug: str | None = Field(default=None, max_length=100)
    issue_type: str = Field(min_length=2, max_length=50)
    note: str = Field(min_length=5, max_length=1000)


class FeedbackResponse(BaseModel):
    id: int
    status: str
    message: str


class AmenityLayerMetricOut(BaseModel):
    layer: str
    label: str
    count_1km: int
    count_2km: int
    nearest_m: int | None
    nearest_name: str | None


class LocalityExplorerSummaryOut(BaseModel):
    id: int
    slug: str
    name: str
    zone: str | None
    lat: float
    lng: float
    amenity_score: float | None
    raw_amenity_score: float | None
    total_pois_2km: int
    is_sparse_osm: bool
    osm_coverage_note: str | None
    metro: NearestMetroOut
    layers: list[AmenityLayerMetricOut]


class AmenitiesLocalitiesResponse(BaseModel):
    total_localities: int
    layer_catalog: list[dict[str, str]]
    localities: list[LocalityExplorerSummaryOut]


class CompareLocalityItemOut(BaseModel):
    id: int
    slug: str
    name: str
    zone: str | None
    lat: float | None
    lng: float | None
    has_rent_data: bool
    listing_count: int
    confidence: str
    is_sufficient_sample: bool
    median_rent: float | None
    p25_rent: float | None
    p75_rent: float | None
    median_area_sqft: float | None
    median_rent_per_sqft: float | None
    value_score: float | None
    commute_min: float | None
    commute_km: float | None
    routing_source: str | None
    metro: NearestMetroOut
    amenity_score: float | None
    total_pois_2km: int
    is_sparse_osm: bool
    osm_coverage_note: str | None
    layer_metrics: list[AmenityLayerMetricOut]


class CompareResponse(BaseModel):
    dataset: DatasetMetaOut
    bhk: int
    workplace: ResolvedWorkplaceOut
    commute_notice: str
    items: list[CompareLocalityItemOut]
    winners: dict[str, list[str]]
