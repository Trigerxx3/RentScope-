/** Shared TypeScript interfaces matching FastAPI Pydantic v2 OpenAPI schemas. */

export interface DatasetMeta {
  slug: string;
  title: string;
  source_url: string;
  license: string;
  snapshot_date: string;
  data_age_days: number;
  is_default: boolean;
  cleaned_row_count: number;
  rent_type_notice: string;
}

export interface Workplace {
  id: number;
  slug: string;
  name: string;
  short_name: string;
  corridor_description: string | null;
  lat: number;
  lng: number;
}

export interface LocalityIndexItem {
  slug: string;
  name: string;
  zone: string | null;
  lat: number;
  lng: number;
}

export interface MetroStationPoint {
  id: number;
  name: string;
  line: string | null;
  lat: number;
  lng: number;
}

export interface BoundingBox {
  min_lat: number;
  max_lat: number;
  min_lng: number;
  max_lng: number;
}

export interface WorkplacesResponse {
  workplaces: Workplace[];
  localities: LocalityIndexItem[];
  custom_workplace_bounds: BoundingBox;
  datasets: DatasetMeta[];
  metro_stations: MetroStationPoint[];
}

export interface SubScores {
  rent: number | null;
  commute: number | null;
  amenity: number | null;
  metro: number | null;
}

export interface RentStatsSummary {
  median_rent: number;
  p25_rent: number;
  p75_rent: number;
  median_area_sqft: number;
  median_rent_per_sqft: number;
  listing_count: number;
  listings_in_budget_count: number;
  confidence: "high" | "medium" | "low" | "insufficient";
}

export interface CommuteInfo {
  duration_min: number;
  distance_km: number;
  routing_source: string;
}

export interface AmenitySummary {
  available: boolean;
  total_pois_1_5km: number | null;
  groceries: number;
  healthcare: number;
  restaurants_cafes: number;
  parks_fitness: number;
  banks_transit: number;
  raw_amenity_score: number | null;
}

export interface NearestMetro {
  station_name: string | null;
  line: string | null;
  distance_km: number | null;
}

export interface RankedLocality {
  id: number;
  slug: string;
  name: string;
  zone: string | null;
  lat: number;
  lng: number;
  rank: number;
  ranking_tier: 1 | 2;
  is_sufficient_sample: boolean;
  value_score: number;
  sub_scores: SubScores;
  effective_weights: Record<string, number>;
  rent_stats: RentStatsSummary;
  commute: CommuteInfo;
  amenities: AmenitySummary;
  metro: NearestMetro;
  warnings: string[];
}

export interface UnlockSuggestion {
  action_key: string;
  label: string;
  unlocked_count: number;
  new_max_rent: number | null;
  new_max_commute: number | null;
  new_near_metro: boolean | null;
  new_furnishing: string | null;
}

export interface EmptyStateInfo {
  reason: string;
  message: string;
  available_min_median_rent: number | null;
  available_max_median_rent: number | null;
  suggestion: string;
  unlock_suggestions: UnlockSuggestion[];
}

export interface ResolvedWorkplace {
  mode: "preset" | "custom";
  slug: string | null;
  name: string;
  lat: number;
  lng: number;
}

export interface SearchMeta {
  dataset: DatasetMeta;
  workplace: ResolvedWorkplace;
  bhk: number;
  min_rent: number;
  max_rent: number;
  furnishing: string;
  max_commute: number | null;
  near_metro: boolean;
  max_metro_km: number;
  requested_weights: Record<string, number>;
  normalized_weights: Record<string, number>;
  total_matching: number;
  sufficient_confidence_count: number;
  low_confidence_count: number;
  commute_notice: string;
  empty_state: EmptyStateInfo | null;
}

export interface SearchResponse {
  meta: SearchMeta;
  results: RankedLocality[];
}

export interface PriorityWeights {
  rent: number;
  commute: number;
  amenity: number;
  metro: number;
}

export interface FeedbackPayload {
  page_url: string;
  locality_slug?: string | null;
  issue_type: string;
  note: string;
}

export interface FeedbackResponse {
  id: number;
  status: string;
  message: string;
}

// --- Locality Detail Types ---

export interface BhkDistribution {
  bhk: number;
  listing_count: number;
  confidence: string;
  min_rent: number;
  p10_rent: number;
  p25_rent: number;
  median_rent: number;
  p75_rent: number;
  p90_rent: number;
  max_rent: number;
  median_area_sqft: number;
  p25_rent_per_sqft: number;
  median_rent_per_sqft: number;
  p75_rent_per_sqft: number;
}

export interface HistogramBin {
  bin_start: number;
  bin_end: number;
  label: string;
  count: number;
}

export interface FurnishingSlice {
  furnishing: string;
  listing_count: number;
  median_rent: number;
  median_rent_per_sqft: number;
}

export interface NearbyLandmark {
  name: string;
  category: string;
  subcategory: string;
  distance_m: number;
}

export interface WorkplaceCommuteItem {
  workplace_slug: string;
  workplace_name: string;
  short_name: string;
  distance_km: number;
  duration_min: number;
  routing_source: string;
}

export interface RankingContext {
  bhk: number;
  workplace: ResolvedWorkplace;
  rank: number | null;
  total_ranked: number;
  ranking_tier: number | null;
  is_sufficient_sample: boolean;
  value_score: number | null;
  sub_scores: SubScores | null;
  warnings: string[];
  explanation: {
    summary: string;
    highlights: string[];
    good_for?: string[];
    watch_out_for?: string[];
  };
}

export interface LocalityDetailResponse {
  id: number;
  slug: string;
  name: string;
  zone: string | null;
  lat: number | null;
  lng: number | null;
  dataset: DatasetMeta;
  distributions_by_bhk: BhkDistribution[];
  selected_bhk_histogram: HistogramBin[];
  furnishing_breakdown: FurnishingSlice[];
  secondary_cohort_check: {
    dataset: DatasetMeta;
    distributions_by_bhk: BhkDistribution[];
  } | null;
  amenities: AmenitySummary;
  amenity_score?: number | null;
  layer_metrics?: AmenityLayerMetric[];
  osm_coverage_note?: string | null;
  nearby_landmarks: NearbyLandmark[];
  metro: NearestMetro;
  workplace_commutes: WorkplaceCommuteItem[];
  ranking_context: RankingContext | null;
}

// --- Methodology Types ---

export interface MethodologyDatasetAudit {
  slug: string;
  title: string;
  source_url: string;
  license: string;
  snapshot_date: string;
  data_age_days: number;
  is_default: boolean;
  raw_row_count: number;
  cleaned_row_count: number;
  dropped_breakdown: Record<string, number>;
}

export interface MethodologyResponse {
  datasets: MethodologyDatasetAudit[];
  enrichment_coverage: Record<string, number>;
  formula: {
    overview: string;
    default_weights: Record<string, number>;
    sub_scores: Record<string, string>;
    budget_filter_rule: string;
  };
  confidence_tiers: Array<{
    tier: string;
    min_listings: number;
    max_listings: number | null;
    ranking_behavior: string;
  }>;
  limitations: string[];
}

// --- Amenities Explorer Types (M5c) ---

export type ExplorerLayerKey =
  | "hospitals"
  | "supermarkets"
  | "restaurants_cafes"
  | "gyms"
  | "parks"
  | "schools";

export interface AmenityLayerCatalogItem {
  key: ExplorerLayerKey;
  label: string;
  color: string;
}

export interface AmenityLayerMetric {
  layer: ExplorerLayerKey;
  label: string;
  count_1km: number;
  count_2km: number;
  nearest_m: number | null;
  nearest_name: string | null;
}

export interface LocalityExplorerSummary {
  id: number;
  slug: string;
  name: string;
  zone: string | null;
  lat: number;
  lng: number;
  amenity_score: number | null;
  raw_amenity_score: number | null;
  total_pois_2km: number;
  is_sparse_osm: boolean;
  osm_coverage_note: string | null;
  metro: NearestMetro;
  layers: AmenityLayerMetric[];
}

export interface AmenitiesLocalitiesResponse {
  total_localities: number;
  layer_catalog: AmenityLayerCatalogItem[];
  localities: LocalityExplorerSummary[];
}

export interface AmenityPoiFeature {
  type: "Feature";
  geometry: {
    type: "Point";
    coordinates: [number, number];
  };
  properties: {
    l: ExplorerLayerKey;
    s: string;
    n: string;
  };
}

export interface AmenityPoiGeoJson {
  type: "FeatureCollection";
  layers: ExplorerLayerKey[];
  count: number;
  features: AmenityPoiFeature[];
}

// --- Compare Localities Types (M5d) ---

export interface CompareLocalityItem {
  id: number;
  slug: string;
  name: string;
  zone: string | null;
  lat: number | null;
  lng: number | null;
  has_rent_data: boolean;
  listing_count: number;
  confidence: string;
  is_sufficient_sample: boolean;
  median_rent: number | null;
  p25_rent: number | null;
  p75_rent: number | null;
  median_area_sqft: number | null;
  median_rent_per_sqft: number | null;
  value_score: number | null;
  commute_min: number | null;
  commute_km: number | null;
  routing_source: string | null;
  metro: NearestMetro;
  amenity_score: number | null;
  total_pois_2km: number;
  is_sparse_osm: boolean;
  osm_coverage_note: string | null;
  layer_metrics: AmenityLayerMetric[];
}

export interface CompareResponse {
  dataset: DatasetMeta;
  bhk: number;
  workplace: ResolvedWorkplace;
  commute_notice: string;
  items: CompareLocalityItem[];
  winners: Record<string, string[]>;
}
