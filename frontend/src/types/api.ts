export interface User {
  id: number;
  name: string;
  email: string;
  role: "citizen" | "admin";
  created_at: string;
}

export interface TokenResponse {
  access_token: string;
  token_type: string;
  user: User;
}

export interface PredictionSummary {
  availability_probability: number | null;
  availability_class: string | null;
  reliability_score: number | null;
  failure_probability: number | null;
  risk_category: string | null;
  confidence_score: number | null;
  data_quality_score: number | null;
  prediction_timestamp: string | null;
  model_version: string | null;
}

export type DataOrigin = "official" | "admin" | "citizen_report" | "synthetic_demo" | "other";
export type VerificationStatus = "unverified" | "verified" | "rejected";

export interface VerificationEvent {
  id: number;
  facility_id: number;
  admin_id: number;
  admin_name: string | null;
  action: "verified" | "rejected";
  previous_status: VerificationStatus;
  note: string | null;
  created_at: string;
}

export interface Facility {
  id: number;
  facility_name: string;
  facility_type: string;
  state: string;
  district: string;
  city: string;
  address: string;
  latitude: number;
  longitude: number;
  operating_hours: string;
  total_capacity: number;
  source_name: string | null;
  source_url: string | null;
  verification_status: VerificationStatus;
  data_origin: DataOrigin;
  verified_by: number | null;
  verifier_name?: string | null;
  verified_at: string | null;
  last_verified_at: string | null;
  created_at: string;
  updated_at: string;
  latest_prediction: PredictionSummary | null;
}

export interface FacilityDetail extends Facility {
  operational_records: number;
  maintenance_records: number;
  complaints: number;
  predictions: number;
  last_recorded_at: string | null;
  verification_history: VerificationEvent[];
}

export interface FacilityListResponse {
  items: Facility[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface FacilityFiltersMeta {
  states: string[];
  districts: { state: string; district: string }[];
  facility_types: { facility_type: string; count: number }[];
  verification_statuses: { status: VerificationStatus; count: number }[];
  data_origins: { origin: DataOrigin; count: number }[];
  total: number;
}

export interface OperationalRecord {
  id?: number;
  facility_id?: number;
  recorded_at: string;
  operational_status: string;
  uptime_hours: number;
  downtime_hours: number;
  utilization_rate: number;
  data_source?: string;
  is_synthetic?: boolean;
}

export interface MaintenanceRecord {
  maintenance_date: string;
  maintenance_type: string;
  downtime_duration: number;
  maintenance_status: string;
}

export interface ComplaintRecord {
  complaint_date: string;
  complaint_category: string;
  resolution_status: string;
  resolution_time: number | null;
}

export interface PredictionRecord {
  prediction_timestamp: string;
  target_date: string | null;
  availability_probability: number | null;
  reliability_score: number | null;
  failure_probability: number | null;
  risk_category: string | null;
  confidence_score: number | null;
  data_quality_score: number | null;
  model_version: string;
}

export interface FacilityHistory {
  facility_id: number;
  facility_name: string;
  operational_records: OperationalRecord[];
  maintenance_records: MaintenanceRecord[];
  complaints: ComplaintRecord[];
  predictions: PredictionRecord[];
}

export interface AvailabilityResponse {
  facility_id: number;
  facility_name: string;
  target_date: string;
  availability_probability: number;
  availability_class: string;
  confidence_score: number;
  data_quality_score: number;
  data_freshness_days: number;
  model_probabilities: Record<string, number>;
  model_version: string;
  prediction_timestamp: string;
  notes: string[];
}

export interface ReliabilityResponse {
  facility_id: number;
  facility_name: string;
  reliability_score: number;
  components: Record<string, number | null>;
  weights: Record<string, number>;
  data_sufficiency: string;
  prediction_timestamp: string;
  notes: string[];
}

export interface ContributingFactor {
  feature: string;
  label: string;
  value: number;
  average: number;
  direction: "above_average" | "below_average";
  influence: number;
}

export interface FailureRiskResponse {
  facility_id: number;
  facility_name: string;
  failure_probability: number;
  risk_category: string;
  horizon_days: number;
  contributing_factors: ContributingFactor[];
  confidence_score: number;
  data_quality_score: number;
  model_probabilities: Record<string, number>;
  model_version: string;
  prediction_timestamp: string;
  notes: string[];
}

export interface PredictionHistoryItem {
  id: number;
  facility_id: number;
  prediction_timestamp: string;
  target_date: string | null;
  availability_probability: number | null;
  availability_class: string | null;
  reliability_score: number | null;
  failure_probability: number | null;
  risk_category: string | null;
  confidence_score: number | null;
  data_quality_score: number | null;
  data_freshness_days: number | null;
  anomaly_score: number | null;
  is_anomaly: boolean | null;
  horizon_days: number;
  model_version: string;
  contributing_factors: ContributingFactor[] | null;
}

export interface PredictionHistory {
  facility_id: number;
  latest: PredictionHistoryItem | null;
  history: PredictionHistoryItem[];
}

export interface CategoryCount {
  facility_type: string;
  count: number;
}

export interface RecentPrediction {
  facility_id: number;
  facility_name: string;
  facility_type: string;
  state: string;
  availability_probability: number | null;
  reliability_score: number | null;
  failure_probability: number | null;
  risk_category: string | null;
  prediction_timestamp: string;
}

export interface DashboardSummary {
  total_facilities: number;
  predicted_available: number;
  high_risk_facilities: number;
  average_reliability: number | null;
  average_availability: number | null;
  predictions_count: number;
  facilities_with_predictions: number;
  category_distribution: CategoryCount[];
  recent_predictions: RecentPrediction[];
  last_updated: string | null;
  disclaimer: string;
}

export interface DistributionBucket {
  label: string;
  count: number;
}

export interface CategoryComparison {
  facility_type: string;
  facilities: number;
  avg_availability: number | null;
  avg_reliability: number | null;
  avg_failure: number | null;
  high_risk: number;
}

export interface StateSummary {
  state: string;
  facilities: number;
  avg_reliability: number | null;
  high_risk: number;
}

export interface ModelScore {
  model: string;
  roc_auc: number;
  accuracy: number;
  precision: number;
  recall: number;
  f1: number;
  brier_score: number;
}

export interface ModelPerformance {
  version: string;
  trained_at: string | null;
  selected: string;
  scores: ModelScore[];
  top_features: { feature: string; importance: number }[];
  training: Record<string, string | number>;
}

export interface TrendPoint {
  date: string;
  avg_availability: number | null;
  avg_reliability: number | null;
  avg_failure: number | null;
  predictions: number;
}

export interface AnalyticsResponse {
  availability_distribution: DistributionBucket[];
  reliability_distribution: DistributionBucket[];
  risk_distribution: DistributionBucket[];
  confidence_distribution: DistributionBucket[];
  category_comparison: CategoryComparison[];
  state_summary: StateSummary[];
  availability_model: ModelPerformance | null;
  failure_model: ModelPerformance | null;
  prediction_trend: TrendPoint[];
  disclaimer: string;
}

export interface RiskItem {
  facility_id: number;
  facility_name: string;
  facility_type: string;
  state: string;
  district: string;
  failure_probability: number | null;
  risk_category: string | null;
  availability_probability: number | null;
  reliability_score: number | null;
  confidence_score: number | null;
  data_quality_score: number | null;
  anomaly_score: number | null;
  is_anomaly: boolean | null;
  prediction_timestamp: string;
}

export interface FacilityQuality {
  facility_id: number;
  facility_name: string;
  facility_type: string;
  state: string;
  data_origin: DataOrigin;
  verification_status: VerificationStatus;
  completeness: number;
  freshness: number;
  volume: number;
  data_quality_score: number;
  records_last_30d: number;
  total_records: number;
  last_record_date: string | null;
  days_since_last_record: number | null;
  data_status: string;
}

export interface DataQualityResponse {
  average_quality: number;
  facilities: FacilityQuality[];
  counts: Record<string, number>;
  disclaimer: string;
}

export interface DataStatistics {
  facilities: number;
  states: number;
  districts: number;
  facility_types: number;
  operational_records: number;
  maintenance_records: number;
  complaints: number;
  synthetic_records: number;
  total_records: number;
  synthetic_ratio: number;
  synthetic_facilities: number;
  verified_facilities: number;
  verification_counts: Record<VerificationStatus, number>;
  data_origin_counts: Record<DataOrigin, number>;
  coverage_start: string | null;
  coverage_end: string | null;
  facilities_by_state: { state: string; facilities: number }[];
  records_by_type: { facility_type: string; records: number }[];
  disclaimer: string;
}

export interface FacilityImportValues {
  facility_name: string;
  facility_type: string;
  state: string;
  district: string;
  city: string;
  address: string;
  latitude: number;
  longitude: number;
  operating_hours: string;
  total_capacity: number;
  source_name: string;
  source_url: string | null;
}

export interface FacilityImportRow {
  row_number: number;
  status: "valid" | "duplicate" | "error";
  errors: string[];
  duplicate_of: number | null;
  duplicate_of_name: string | null;
  duplicate_reason: string | null;
  values: FacilityImportValues | null;
}

export interface ImportSummary {
  total: number;
  accepted: number;
  rejected: number;
  duplicates: number;
}

export interface FacilityImportPreview {
  filename: string;
  format: "csv" | "json";
  source_name: string | null;
  source_url: string | null;
  data_origin: DataOrigin;
  summary: ImportSummary;
  rows: FacilityImportRow[];
}

export interface FacilityImportIssue {
  row_number: number;
  status: "duplicate" | "rejected";
  errors: string[];
  duplicate_of: number | null;
  duplicate_of_name: string | null;
  duplicate_reason: string | null;
  facility_name: string | null;
}

export interface FacilityImportResult {
  filename: string;
  format: "csv" | "json";
  source_name: string | null;
  source_url: string | null;
  data_origin: DataOrigin;
  summary: ImportSummary;
  created_ids: number[];
  issues: FacilityImportIssue[];
}

export interface VerificationResult {
  facility_id: number;
  facility_name: string;
  verification_status: VerificationStatus;
  data_origin: DataOrigin;
  verified_by: number | null;
  verifier_name: string | null;
  verified_at: string | null;
  last_verified_at: string | null;
  event: VerificationEvent;
}

export interface FacilityFormValues {
  facility_name: string;
  facility_type: string;
  state: string;
  district: string;
  city: string;
  address: string;
  latitude: number;
  longitude: number;
  operating_hours: string;
  total_capacity: number;
}
