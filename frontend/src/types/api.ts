export interface User {
  id: number;
  name: string;
  email: string;
  role: "citizen" | "admin";
  created_at: string;
  email_verified?: boolean;
  email_verified_at?: string | null;
  is_locked?: boolean;
  is_disabled?: boolean;
  last_login_at?: string | null;
  failed_login_attempts?: number;
}

export interface TokenResponse {
  access_token: string;
  refresh_token?: string | null;
  token_type: string;
  expires_in?: number | null;
  user: User;
  email_verification_token?: string | null;
}

export interface MessageResponse {
  message: string;
  token?: string | null;
}

export interface UserListResponse {
  items: User[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface AuditLogEntry {
  id: number;
  actor_id: number | null;
  actor_email: string | null;
  actor_role: string | null;
  action: string;
  target_type: string | null;
  target_id: string | null;
  detail: string | null;
  ip_address: string | null;
  created_at: string;
}

export interface AuditLogListResponse {
  items: AuditLogEntry[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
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

export interface FacilityImage {
  id: number;
  facility_id: number;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  caption: string | null;
  uploaded_by_id: number | null;
  uploaded_by_name: string | null;
  created_at: string;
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
  anomaly_score?: number | null;
  is_anomaly?: boolean | null;
  anomaly_factors?: ContributingFactor[];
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
  log_loss?: number | null;
  ece?: number | null;
  mae?: number | null;
  rmse?: number | null;
}

export interface ModelPerformance {
  version: string;
  trained_at: string | null;
  selected: string;
  calibrated?: boolean;
  scores: ModelScore[];
  baselines?: ModelScore[];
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

export type ComplaintCategory =
  | "unavailable"
  | "damaged"
  | "cleanliness_issue"
  | "maintenance_required"
  | "safety_concern"
  | "other";

export type ComplaintStatus =
  | "submitted"
  | "under_review"
  | "approved"
  | "rejected"
  | "assigned"
  | "in_progress"
  | "resolved"
  | "closed";

export type ComplaintPriority = "low" | "medium" | "high" | "critical";

export interface ComplaintAttachment {
  id: number;
  original_filename: string;
  content_type: string;
  size_bytes: number;
  created_at: string;
}

export interface ComplaintFacilityBrief {
  id: number;
  facility_name: string;
  facility_type: string;
  state: string;
  district: string;
  city: string;
}

export interface ComplaintEvent {
  id: number;
  actor_id: number | null;
  actor_name: string | null;
  actor_role: string;
  action: string;
  previous_status: ComplaintStatus | null;
  new_status: ComplaintStatus | null;
  note: string | null;
  created_at: string;
}

export interface CitizenComplaintListItem {
  id: number;
  reference_id: string;
  facility_id: number;
  facility_name: string;
  category: ComplaintCategory;
  status: ComplaintStatus;
  priority: ComplaintPriority | null;
  assigned_admin_name: string | null;
  attachment_count: number;
  admin_response: string | null;
  last_status_at: string;
  created_at: string;
  updated_at: string;
}

export interface CitizenComplaintDetail extends CitizenComplaintListItem {
  description: string;
  location_details: string | null;
  citizen_id: number;
  citizen_name: string;
  facility: ComplaintFacilityBrief;
  decision_reason: string | null;
  resolution_details: string | null;
  attachments: ComplaintAttachment[];
  status_history: ComplaintEvent[];
  available_transitions: ComplaintStatus[];
}

export interface CitizenComplaintListResponse {
  items: CitizenComplaintListItem[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface AdminComplaintListItem extends CitizenComplaintListItem {
  citizen_id: number;
  citizen_name: string;
  citizen_email: string;
  assigned_admin_id: number | null;
}

export interface AdminComplaintDetail extends CitizenComplaintDetail {
  citizen_email: string;
  assigned_admin_id: number | null;
}

export interface AdminComplaintListResponse {
  items: AdminComplaintListItem[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface ComplaintMeta {
  categories: ComplaintCategory[];
  statuses: ComplaintStatus[];
  priorities: ComplaintPriority[];
  status_transitions: Record<ComplaintStatus, ComplaintStatus[]>;
  max_attachments: number;
  max_attachment_bytes: number;
  rate_limit_per_hour: number;
  rate_limit_per_day: number;
}

export interface AdminComplaintMeta {
  categories: ComplaintCategory[];
  statuses: ComplaintStatus[];
  priorities: ComplaintPriority[];
  status_transitions: Record<ComplaintStatus, ComplaintStatus[]>;
  administrators: { id: number; name: string; email: string }[];
  counts: Partial<Record<ComplaintStatus, number>>;
  total: number;
}

export interface ComplaintUpdatePayload {
  status?: ComplaintStatus;
  priority?: ComplaintPriority;
  assigned_admin_id?: number;
  decision_reason?: string;
  resolution_details?: string;
  note?: string;
}

export interface NearbyFacility extends Facility {
  distance_km: number;
}

export type AvailabilityFilter = "available" | "unavailable" | "unknown";

export interface PlaceSearchResult {
  display_name: string;
  name: string | null;
  latitude: number;
  longitude: number;
  category: string | null;
  place_type: string | null;
  city: string | null;
  district: string | null;
  state: string | null;
  importance: number | null;
}

export interface PlaceSearchResponse {
  query: string;
  results: PlaceSearchResult[];
  cached: boolean;
}

export interface DatasetSummary {
  dataset_version: string | null;
  sha256: string | null;
  generated_at: string | null;
  date_range: string[] | null;
  facilities: number | null;
  rows: Record<string, number> | null;
  synthetic_ratio: number | null;
}

export interface MLMetricsSummary {
  selected: string;
  roc_auc: number | null;
  brier_score: number | null;
  ece: number | null;
  mae: number | null;
  rmse: number | null;
  positive_rate: number | null;
}

export interface PredictionCoverage {
  total_predictions: number;
  facilities_covered: number;
  total_facilities: number;
  coverage_ratio: number;
  last_prediction_at: string | null;
  stale_predictions: number;
  stale_after_days: number;
}

export interface MLStatusResponse {
  model_version: string;
  registry_status: "active" | "unregistered" | "missing" | string;
  trained_at: string | null;
  age_days: number | null;
  staleness_days: number;
  is_stale: boolean;
  dataset: DatasetSummary | null;
  availability: MLMetricsSummary | null;
  failure: MLMetricsSummary | null;
  anomaly: Record<string, unknown> | null;
  monitoring: PredictionCoverage;
}

export interface ModelRegistryEntry {
  id: number;
  version: string;
  status: "candidate" | "approved" | "rejected" | "active" | string;
  trained_at: string | null;
  dataset_version: string | null;
  dataset_sha256: string | null;
  artifact_path: string;
  notes: string | null;
  created_at: string;
  approved_by_id: number | null;
  approved_at: string | null;
  activated_at: string | null;
  is_active: boolean;
}

export interface AppNotification {
  id: number;
  category: string;
  event: string;
  title: string;
  message: string;
  link: string | null;
  payload: Record<string, unknown> | null;
  is_read: boolean;
  created_at: string;
  read_at: string | null;
}

export interface NotificationListResponse {
  items: AppNotification[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
  unread: number;
}

export interface NotificationUnreadCount {
  unread: number;
}

export interface NotificationMarkAllResult {
  updated: number;
  unread: number;
}

export interface NotificationPreference {
  in_app_enabled: boolean;
  email_enabled: boolean;
  muted_categories: string[];
  categories: string[];
  email_available: boolean;
  email_verified: boolean;
  message: string;
}

export interface NotificationPreferenceUpdate {
  in_app_enabled?: boolean;
  email_enabled?: boolean;
  muted_categories?: string[];
}

export interface FacilityWatch {
  facility_id: number;
  facility_name: string;
  facility_type: string;
  city: string;
  state: string;
  verification_status: VerificationStatus;
  data_origin: DataOrigin;
  created_at: string;
}

export interface FacilityWatchResult {
  facility_id: number;
  watching: boolean;
  message: string;
}

export interface EmailOutboxItem {
  id: number;
  recipient_email: string;
  subject: string;
  status: string;
  attempts: number;
  max_attempts: number;
  last_error: string | null;
  next_attempt_at: string | null;
  sent_at: string | null;
  created_at: string;
}

export interface EmailOutboxSummary {
  email: {
    provider: string;
    configured: boolean;
    from_email: string | null;
    from_name: string | null;
    delivery: string;
    message: string;
  };
  counts: { pending: number; sent: number; failed: number; total: number };
  recent: EmailOutboxItem[];
}

export interface EmailDeliveryResult {
  configured: boolean;
  processed: number;
  sent: number;
  failed: number;
  retrying: number;
  requeued: number;
  message: string;
}

export interface OperationsSummary {
  generated_at: string;
  pending_complaints: {
    active: number;
    unassigned: number;
    older_than_7_days: number;
    oldest_created_at: string | null;
    by_status: Record<string, number>;
  };
  maintenance: {
    last_30_days: number;
    upcoming_scheduled: number;
    total_downtime_hours: number;
    by_status: Record<string, number>;
    by_type: Record<string, number>;
    recent: {
      facility_id: number;
      facility_name: string;
      maintenance_date: string;
      maintenance_type: string;
      maintenance_status: string;
      downtime_duration: number;
      is_synthetic: boolean;
    }[];
  };
  verification: {
    by_status: { unverified: number; verified: number; rejected: number };
    verified_last_30_days: number;
    synthetic_labelled: number;
  };
  freshness: {
    within_7_days: number;
    within_30_days: number;
    older_than_30_days: number;
    never: number;
  };
  predictions: {
    facilities_with_predictions: number;
    risk_distribution: { label: string; count: number }[];
    high_or_critical: number;
    stale: number;
    staleness_days: number;
  };
  disclaimer: string;
}
