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

export type EmailDeliveryStatus = "sent" | "unavailable" | "failed" | "not_requested";

export interface TokenResponse {
  access_token: string | null;
  refresh_token?: string | null;
  token_type: string;
  expires_in?: number | null;
  user: User;
  email_verification_token?: string | null;
  verification_email_sent?: boolean;
  email_delivery?: EmailDeliveryStatus;
  email_message?: string | null;
  email_retry_after_seconds?: number | null;
}

export interface MessageResponse {
  message: string;
  token?: string | null;
  email_sent?: boolean;
  email_delivery?: EmailDeliveryStatus;
  email_message?: string | null;
  email_retry_after_seconds?: number | null;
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

export type DataOrigin =
  | "official"
  | "open_data"
  | "authorized_feed"
  | "admin"
  | "citizen_report"
  | "synthetic_demo"
  | "other";
export type VerificationStatus = "unverified" | "verified" | "rejected";

export type AssistantLanguage = "auto" | "en" | "hi";
export type AssistantState =
  | "answered"
  | "needs_location"
  | "needs_auth"
  | "needs_reference"
  | "needs_entity"
  | "no_results"
  | "unsupported";
export type AssistantCardType =
  | "facility"
  | "prediction"
  | "hospital"
  | "doctor"
  | "route"
  | "stop"
  | "station"
  | "train"
  | "complaint";

export interface AssistantLocation {
  latitude: number;
  longitude: number;
  label?: string | null;
  radius_km?: number;
}

export interface AssistantQuery {
  message: string;
  language?: AssistantLanguage;
  location?: AssistantLocation | null;
}

export interface AssistantFact {
  label: string;
  value: string;
}

export interface AssistantCard {
  type: AssistantCardType;
  id: string;
  title: string;
  subtitle?: string | null;
  href: string;
  facts: AssistantFact[];
  source_name?: string | null;
  source_url?: string | null;
  data_origin?: DataOrigin | null;
  verification_status?: VerificationStatus | null;
  distance_km?: number | null;
  disclaimer?: string | null;
}

export interface AssistantResponse {
  state: AssistantState;
  language: "en" | "hi";
  intent: string;
  answer: string;
  cards: AssistantCard[];
  suggestions: string[];
  disclaimer?: string | null;
}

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
  locality?: string | null;
  postal_code?: string | null;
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
  provenance_type?: string | null;
  source_url?: string | null;
  provider?: string | null;
  license_name?: string | null;
  license_url?: string | null;
  attribution?: string | null;
  sha256?: string | null;
  rights_confirmed_by?: number | null;
  rights_confirmed_by_name?: string | null;
  rights_confirmed_at?: string | null;
  approval_status?: string;
  verified_facility_match?: boolean;
  reviewed_by_id?: number | null;
  reviewed_by_name?: string | null;
  reviewed_at?: string | null;
  review_note?: string | null;
  facility_name?: string | null;
  created_at: string;
}

export interface FacilityImageReviewPayload {
  decision: "approved" | "rejected";
  verified_facility_match: boolean;
  note?: string | null;
}

export interface MissingPhotoCount {
  facilities_without_photo: number;
  message: string;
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

export interface GeoCoverageCity {
  state: string;
  district: string;
  city: string;
  facility_count: number;
  locality_count: number;
  postal_code_count: number;
  verified_count: number;
  unverified_count: number;
}

export interface GeoCoverageResponse {
  total_facilities: number;
  total_states: number;
  total_districts: number;
  total_cities: number;
  with_locality: number;
  with_postal_code: number;
  cities: GeoCoverageCity[];
  generated_at: string;
  cached: boolean;
  note: string;
}

export type GeoHierarchyLevel = "state" | "district" | "city";

export interface GeoHierarchyNode {
  name: string;
  level: GeoHierarchyLevel;
  facility_count: number;
}

export interface GeoHierarchyResponse {
  level: GeoHierarchyLevel;
  parent: string | null;
  nodes: GeoHierarchyNode[];
  generated_at: string;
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

export interface GlobalSearchItem {
  kind: string;
  id: number;
  title: string;
  subtitle: string | null;
  city: string | null;
  state: string | null;
  data_origin?: DataOrigin | null;
  verification_status?: VerificationStatus | null;
  service_domain: string | null;
  match_reason: string;
  href: string;
}

export interface GlobalSearchGroup {
  kind: string;
  label: string;
  items: GlobalSearchItem[];
}

export interface GlobalSearchResponse {
  query: string;
  total: number;
  groups: GlobalSearchGroup[];
}

export type DataSourceType =
  | "openstreetmap"
  | "gtfs"
  | "open_government"
  | "authorized_api"
  | "manual_entry"
  | "citizen_reports";

export interface DataSourcePayload {
  name: string;
  kind: "open_data" | "authorized_feed";
  provider: string;
  source_type: DataSourceType | null;
  homepage_url: string | null;
  api_endpoint: string | null;
  terms_url: string | null;
  terms_notes: string | null;
  license_name: string | null;
  license_url: string | null;
  attribution: string | null;
  is_authorized: boolean;
  authorization_notes: string | null;
}

export interface DataSource extends DataSourcePayload {
  id: number;
  last_sync_at: string | null;
  last_sync_status: string | null;
  last_sync_message: string | null;
  last_sync_count: number | null;
  created_by_id: number | null;
  created_by_name: string | null;
  updated_by_id: number | null;
  updated_by_name: string | null;
  facility_count: number;
  transport_count: number;
  record_count: number;
  city_coverage: string[];
  category_counts: Record<string, number>;
  verified_count: number;
  unverified_count: number;
  created_at: string;
  updated_at: string;
}

export interface DataSourceDeleteResult {
  message: string;
  data_source_id: number;
  detached_facilities: number;
}

export interface ImportRun {
  id: number;
  data_source_id: number | null;
  source_name: string | null;
  kind: string;
  status: "succeeded" | "partial" | "failed";
  filename: string | null;
  total_rows: number;
  accepted: number;
  duplicates: number;
  rejected: number;
  message: string | null;
  issues: {
    row_number?: number;
    status?: string;
    errors?: string[];
    duplicate_of?: number | null;
    [key: string]: unknown;
  }[];
  created_by_id: number | null;
  created_by_name: string | null;
  started_at: string;
  finished_at: string | null;
  created_at: string;
}

export interface ImportHistory {
  summary: {
    total: number;
    by_status: Record<string, number>;
    failures: number;
    partial: number;
    last_run_at: string | null;
    last_run_status: string | null;
  };
  items: ImportRun[];
}

export type OsmInclude =
  | "hospital"
  | "clinic"
  | "bus_stop"
  | "railway_station"
  | "bus_stop_highway"
  | "school"
  | "college"
  | "university"
  | "public_toilet"
  | "drinking_water"
  | "parking"
  | "shelter"
  | "community_centre"
  | "government_office"
  | "police"
  | "fire_station"
  | "metro_station"
  | "bus_route"
  | "metro_route";

export interface OsmBbox {
  south: number;
  west: number;
  north: number;
  east: number;
}

export interface OsmImportRequest {
  bbox: OsmBbox;
  include: OsmInclude[];
  city?: string | null;
  district?: string | null;
  state?: string | null;
}

export interface OsmImportRow {
  external_id: string;
  status: "valid" | "duplicate" | "error";
  errors: string[];
  duplicate_of: number | null;
  duplicate_of_name: string | null;
  values: FacilityImportValues | null;
}

export interface OsmImportSummary {
  total: number;
  accepted: number;
  rejected: number;
  duplicates: number;
}

export interface OsmImportPreview {
  source_id: number;
  source_name: string;
  query: string;
  fetched_at: string;
  license_name: string | null;
  license_url: string | null;
  attribution: string | null;
  summary: OsmImportSummary;
  rows: OsmImportRow[];
}

export interface OsmImportResult {
  source_id: number;
  source_name: string;
  data_origin: DataOrigin;
  summary: OsmImportSummary;
  created_ids: number[];
  created_transport_records: number;
  created_hospital_profiles: number;
  rows: OsmImportRow[];
}

export interface Specialization {
  id: number;
  name: string;
  description: string | null;
  doctor_count: number;
}

export interface HospitalDepartment {
  id: number;
  name: string;
  description: string | null;
  source_url: string | null;
}

export interface OPDSchedule {
  id: number;
  doctor_id: number;
  doctor_name: string | null;
  hospital_id: number;
  day_of_week: number;
  day_name: string;
  start_time: string;
  end_time: string;
  room: string | null;
  notes: string | null;
  effective_from: string | null;
  source_url: string | null;
  last_verified_at: string | null;
}

export interface DoctorAffiliation {
  id: number;
  hospital_id: number;
  hospital_name: string | null;
  doctor_name: string | null;
  facility_id: number | null;
  city: string | null;
  state: string | null;
  department_id: number | null;
  department_name: string | null;
  role: string | null;
  is_primary: boolean;
  verified: boolean;
  source_url: string | null;
}

export interface Doctor {
  id: number;
  full_name: string;
  specialization_id: number | null;
  specialization: string | null;
  registration_number: string | null;
  registration_council: string | null;
  qualifications: string | null;
  experience_years: number | null;
  bio: string | null;
  languages: string | null;
  contact_phone: string | null;
  contact_email: string | null;
  source_url: string | null;
  data_source_id: number | null;
  data_source_name: string | null;
  external_id: string | null;
  data_origin: DataOrigin;
  verification_status: VerificationStatus;
  last_verified_at: string | null;
  affiliations: DoctorAffiliation[];
  opd_schedules: OPDSchedule[];
  created_at: string;
  updated_at: string;
}

export interface Hospital {
  id: number;
  facility_id: number;
  facility_name: string;
  facility_type: string;
  state: string;
  district: string;
  city: string;
  address: string;
  latitude: number;
  longitude: number;
  operating_hours: string;
  contact_phone: string | null;
  contact_email: string | null;
  contact_website: string | null;
  hospital_type: string;
  description: string | null;
  beds_total: number | null;
  beds_available: number | null;
  beds_reported_at: string | null;
  emergency_services: boolean | null;
  blood_bank: boolean | null;
  accreditation: string | null;
  source_url: string | null;
  data_source_id: number | null;
  data_source_name: string | null;
  verification_status: VerificationStatus;
  data_origin: DataOrigin;
  last_verified_at: string | null;
  departments: HospitalDepartment[];
  doctors: DoctorAffiliation[];
  opd_schedules: OPDSchedule[];
  doctor_count: number;
  distance_km: number | null;
  created_at: string;
  updated_at: string;
}

export interface HospitalListResponse {
  items: Hospital[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface DoctorListResponse {
  items: Doctor[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface HealthcareMeta {
  specializations: Specialization[];
  hospital_types: string[];
  opd_disclaimer: string;
  live_availability_message: string;
  total_hospitals: number;
  total_doctors: number;
  verified_doctors: number;
}

export interface HospitalProfilePayload {
  facility_id: number;
  hospital_type?: string;
  description?: string | null;
  beds_total?: number | null;
  beds_available?: number | null;
  emergency_services?: boolean | null;
  blood_bank?: boolean | null;
  accreditation?: string | null;
  source_url?: string | null;
  data_source_id?: number | null;
  external_id?: string | null;
}

export interface DoctorPayload {
  full_name: string;
  specialization_id?: number | null;
  registration_number?: string | null;
  registration_council?: string | null;
  qualifications?: string | null;
  experience_years?: number | null;
  bio?: string | null;
  languages?: string | null;
  contact_phone?: string | null;
  contact_email?: string | null;
  source_url?: string | null;
  data_source_id?: number | null;
  external_id?: string | null;
}

export interface DoctorAffiliationPayload {
  hospital_id: number;
  department_id?: number | null;
  role?: string | null;
  is_primary?: boolean;
  verified?: boolean;
  source_url?: string | null;
}

export interface OPDSchedulePayload {
  doctor_id: number;
  hospital_id: number;
  day_of_week: number;
  start_time: string;
  end_time: string;
  room?: string | null;
  notes?: string | null;
  effective_from?: string | null;
  source_url?: string | null;
}

export interface DoctorImportPreview {
  filename: string;
  summary: Record<string, number>;
  issues: { row_number: number; status: string; errors: string[]; values: Record<string, unknown> | null; duplicate_of: number | null }[];
}

export interface DoctorImportResult {
  filename: string;
  summary: Record<string, number>;
  created_ids: number[];
  issues: { row_number: number; status: string; errors: string[]; values?: Record<string, unknown> | null; duplicate_of?: number | null }[];
}

export interface LiveStatus {
  available: boolean;
  message: string;
  source: string | null;
  last_observed_at: string | null;
}

export interface TransportMeta {
  modes: string[];
  schedule_disclaimer: string;
  live: LiveStatus;
  railway_live: LiveStatus;
  bus_routes: number;
  bus_stops: number;
  metro_stations: number;
  trains: number;
  railway_stations: number;
  data_sources: string[];
}

export interface BusStop {
  id: number;
  facility_id: number | null;
  name: string;
  code: string | null;
  latitude: number;
  longitude: number;
  city: string;
  mode: "bus" | "metro";
  description: string | null;
  source_url: string | null;
  data_source_id: number | null;
  data_source_name: string | null;
  external_id: string | null;
  verification_status: VerificationStatus;
  last_synced_at: string | null;
  distance_km: number | null;
}

export interface RouteStop {
  stop_id: number;
  stop_name: string;
  stop_code: string | null;
  latitude: number;
  longitude: number;
  direction: string;
  stop_sequence: number;
  distance_km: number | null;
}

export interface ServiceCalendar {
  id: number;
  service_id: string;
  monday: boolean;
  tuesday: boolean;
  wednesday: boolean;
  thursday: boolean;
  friday: boolean;
  saturday: boolean;
  sunday: boolean;
  start_date: string | null;
  end_date: string | null;
}

export interface StopTime {
  stop_id: number;
  stop_name: string;
  stop_sequence: number;
  arrival_time: string | null;
  departure_time: string | null;
  pickup_type: string | null;
  drop_off_type: string | null;
}

export interface Trip {
  id: number;
  external_id: string;
  headsign: string | null;
  direction: string;
  stop_times: StopTime[];
}

export interface BusRoute {
  id: number;
  short_name: string;
  long_name: string | null;
  description: string | null;
  city: string;
  route_type: string;
  color: string | null;
  operator_name: string | null;
  source_url: string | null;
  data_source_id: number | null;
  data_source_name: string | null;
  external_id: string | null;
  is_active: boolean;
  last_synced_at: string | null;
  stops: RouteStop[];
  calendars: ServiceCalendar[];
  trips: Trip[];
  schedule_note: string;
}

export interface BusRouteListResponse {
  items: BusRoute[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface UpcomingDeparture {
  route_id: number;
  route_short_name: string;
  headsign: string | null;
  scheduled_time: string;
  day_name: string;
  source_url: string | null;
  note: string;
}

export interface BusStopDetail {
  stop: BusStop;
  routes: BusRoute[];
  upcoming_departures: UpcomingDeparture[];
  schedule_note: string;
}

export interface RailwayStation {
  id: number;
  facility_id: number | null;
  name: string;
  code: string | null;
  latitude: number;
  longitude: number;
  city: string;
  address: string | null;
  source_url: string | null;
  data_source_id: number | null;
  data_source_name: string | null;
  external_id: string | null;
  verification_status: VerificationStatus;
  last_synced_at: string | null;
  distance_km: number | null;
}

export interface TrainStop {
  station_id: number;
  station_name: string;
  station_code: string | null;
  stop_sequence: number;
  arrival_time: string | null;
  departure_time: string | null;
  day_offset: number;
  platform: string | null;
  distance_km: number | null;
}

export interface TrainDelay {
  id: number;
  station_id: number | null;
  station_name: string | null;
  recorded_at: string;
  delay_minutes: number;
  status_note: string | null;
  source: string;
  source_url: string | null;
}

export interface Train {
  id: number;
  train_number: string;
  train_name: string;
  description: string | null;
  operator_name: string | null;
  source_url: string | null;
  data_source_id: number | null;
  data_source_name: string | null;
  is_active: boolean;
  stops: TrainStop[];
  delays: TrainDelay[];
  live: LiveStatus;
  schedule_note: string;
}

export interface TrainListResponse {
  items: Train[];
  total: number;
  page: number;
  page_size: number;
  pages: number;
}

export interface GTFSImportRow {
  row_number: number;
  status: string;
  errors: string[];
  external_id: string | null;
  name: string | null;
}

export interface GTFSImportPreview {
  filename: string;
  summary: Record<string, number>;
  issues: GTFSImportRow[];
  files: string[];
}

export interface GTFSImportResult {
  filename: string;
  summary: Record<string, number>;
  created_routes: number;
  created_stops: number;
  created_trips: number;
  created_stop_times: number;
  issues: GTFSImportRow[];
}

export interface RailwayImportPreview {
  filename: string;
  summary: Record<string, number>;
  issues: GTFSImportRow[];
}

export interface RailwayImportResult {
  filename: string;
  summary: Record<string, number>;
  created_trains: number;
  created_stations: number;
  created_stops: number;
  issues: GTFSImportRow[];
}
