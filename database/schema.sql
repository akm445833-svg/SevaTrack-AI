-- SevaTrack AI - relational schema (PostgreSQL; also runs on SQLite).
-- Facility records carry explicit provenance: every row is labelled with a
-- data_origin and a verification_status. Seeded detection data is marked
-- synthetic_demo and remains unverified. A facility is only marked verified
-- after an explicit administrator review recorded in facility_verification_events.
-- Nothing here represents live government status.
--
-- The application can create these tables at startup; this file documents the
-- canonical schema and can be used for manual provisioning or review.
-- Timestamps are stored as UTC.

CREATE TABLE IF NOT EXISTS users (
    id              INTEGER PRIMARY KEY,
    name            VARCHAR(120) NOT NULL,
    email           VARCHAR(200) NOT NULL,
    hashed_password VARCHAR(200) NOT NULL,
    role            VARCHAR(20)  NOT NULL DEFAULT 'citizen',
    email_verified_at TIMESTAMP  NULL,
    last_login_at   TIMESTAMP    NULL,
    failed_login_attempts INTEGER NOT NULL DEFAULT 0,
    locked_until    TIMESTAMP    NULL,
    disabled_at     TIMESTAMP    NULL,
    token_version   INTEGER      NOT NULL DEFAULT 0,
    created_at      TIMESTAMP    NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS ix_users_email_unique ON users (email);

CREATE TABLE IF NOT EXISTS facilities (
    id              INTEGER PRIMARY KEY,
    facility_name   VARCHAR(200) NOT NULL,
    facility_type   VARCHAR(80)  NOT NULL,
    state           VARCHAR(80)  NOT NULL,
    district        VARCHAR(120) NOT NULL,
    city            VARCHAR(120) NOT NULL,
    address         VARCHAR(300) NOT NULL DEFAULT '',
    latitude        DOUBLE PRECISION NOT NULL,
    longitude       DOUBLE PRECISION NOT NULL,
    operating_hours VARCHAR(80)  NOT NULL DEFAULT '24x7',
    total_capacity  INTEGER      NOT NULL DEFAULT 0,
    source_name     VARCHAR(200) NULL,
    source_url      VARCHAR(500) NULL,
    verification_status VARCHAR(20) NOT NULL DEFAULT 'unverified',
    verified_by     INTEGER      NULL REFERENCES users (id) ON DELETE SET NULL,
    verified_at     TIMESTAMP    NULL,
    last_verified_at TIMESTAMP   NULL,
    data_origin     VARCHAR(24)  NOT NULL DEFAULT 'other',
    created_at      TIMESTAMP    NOT NULL,
    updated_at      TIMESTAMP    NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_facilities_state_district ON facilities (state, district);
CREATE INDEX IF NOT EXISTS ix_facilities_type ON facilities (facility_type);
CREATE INDEX IF NOT EXISTS ix_facilities_verification_status ON facilities (verification_status);
CREATE INDEX IF NOT EXISTS ix_facilities_data_origin ON facilities (data_origin);
CREATE INDEX IF NOT EXISTS ix_facilities_verified_by ON facilities (verified_by);

CREATE TABLE IF NOT EXISTS facility_verification_events (
    id              INTEGER PRIMARY KEY,
    facility_id     INTEGER NOT NULL REFERENCES facilities (id) ON DELETE CASCADE,
    admin_id        INTEGER NOT NULL REFERENCES users (id) ON DELETE RESTRICT,
    action          VARCHAR(20) NOT NULL,
    previous_status VARCHAR(20) NOT NULL,
    note            VARCHAR(1000) NULL,
    created_at      TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_facility_verification_events_facility_id
    ON facility_verification_events (facility_id);
CREATE INDEX IF NOT EXISTS ix_facility_verification_events_admin_id
    ON facility_verification_events (admin_id);
CREATE INDEX IF NOT EXISTS ix_facility_verification_facility_created
    ON facility_verification_events (facility_id, created_at);

CREATE TABLE IF NOT EXISTS operational_records (
    id                 INTEGER PRIMARY KEY,
    facility_id        INTEGER NOT NULL REFERENCES facilities (id) ON DELETE CASCADE,
    recorded_at        TIMESTAMP NOT NULL,
    operational_status VARCHAR(20) NOT NULL,
    uptime_hours       DOUBLE PRECISION NOT NULL,
    downtime_hours     DOUBLE PRECISION NOT NULL,
    utilization_rate   DOUBLE PRECISION NOT NULL,
    data_source        VARCHAR(80) NOT NULL DEFAULT 'demo-simulation',
    is_synthetic       BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE INDEX IF NOT EXISTS ix_operational_records_facility_id ON operational_records (facility_id);
CREATE INDEX IF NOT EXISTS ix_operational_records_recorded_at ON operational_records (recorded_at);
CREATE INDEX IF NOT EXISTS ix_operational_facility_recorded ON operational_records (facility_id, recorded_at);
-- One canonical operational record per facility per recorded date.
CREATE UNIQUE INDEX IF NOT EXISTS uq_operational_records_facility_recorded_at
    ON operational_records (facility_id, recorded_at);

CREATE TABLE IF NOT EXISTS maintenance_records (
    id                 INTEGER PRIMARY KEY,
    facility_id        INTEGER NOT NULL REFERENCES facilities (id) ON DELETE CASCADE,
    maintenance_date   DATE NOT NULL,
    maintenance_type   VARCHAR(40) NOT NULL,
    downtime_duration  DOUBLE PRECISION NOT NULL DEFAULT 0,
    maintenance_status VARCHAR(20) NOT NULL,
    is_synthetic       BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE INDEX IF NOT EXISTS ix_maintenance_records_facility_id ON maintenance_records (facility_id);
CREATE INDEX IF NOT EXISTS ix_maintenance_facility_date ON maintenance_records (facility_id, maintenance_date);

CREATE TABLE IF NOT EXISTS complaints (
    id                 INTEGER PRIMARY KEY,
    facility_id        INTEGER NOT NULL REFERENCES facilities (id) ON DELETE CASCADE,
    complaint_category VARCHAR(60) NOT NULL,
    complaint_date     DATE NOT NULL,
    resolution_status  VARCHAR(20) NOT NULL,
    resolution_time    DOUBLE PRECISION NULL,
    is_synthetic       BOOLEAN NOT NULL DEFAULT TRUE
);

CREATE INDEX IF NOT EXISTS ix_complaints_facility_id ON complaints (facility_id);
CREATE INDEX IF NOT EXISTS ix_complaints_facility_date ON complaints (facility_id, complaint_date);

CREATE TABLE IF NOT EXISTS predictions (
    id                       INTEGER PRIMARY KEY,
    facility_id              INTEGER NOT NULL REFERENCES facilities (id) ON DELETE CASCADE,
    prediction_timestamp     TIMESTAMP NOT NULL,
    target_date              DATE NULL,
    availability_probability DOUBLE PRECISION NULL,
    availability_class       VARCHAR(20) NULL,
    reliability_score        DOUBLE PRECISION NULL,
    failure_probability      DOUBLE PRECISION NULL,
    risk_category            VARCHAR(20) NULL,
    confidence_score         DOUBLE PRECISION NULL,
    data_quality_score       DOUBLE PRECISION NULL,
    data_freshness_days      DOUBLE PRECISION NULL,
    anomaly_score            DOUBLE PRECISION NULL,
    is_anomaly               BOOLEAN NULL,
    horizon_days             INTEGER NOT NULL DEFAULT 1,
    model_version            VARCHAR(40) NOT NULL,
    contributing_factors     JSON NULL,
    anomaly_factors          JSON NULL
);

CREATE INDEX IF NOT EXISTS ix_predictions_facility_id ON predictions (facility_id);
CREATE INDEX IF NOT EXISTS ix_predictions_prediction_timestamp ON predictions (prediction_timestamp);
CREATE INDEX IF NOT EXISTS ix_predictions_facility_timestamp ON predictions (facility_id, prediction_timestamp);

-- Phase 6: controlled model lifecycle. Empty until an operator registers a candidate;
-- activation is explicit and audited, and only one row may be active at a time.
CREATE TABLE IF NOT EXISTS model_registry (
    id             INTEGER PRIMARY KEY,
    version        VARCHAR(60) NOT NULL,
    status         VARCHAR(20) NOT NULL DEFAULT 'candidate',
    trained_at     TIMESTAMP NULL,
    dataset_version VARCHAR(60) NULL,
    dataset_sha256 VARCHAR(64) NULL,
    artifact_path  VARCHAR(255) NOT NULL,
    metrics        JSON NULL,
    notes          TEXT NULL,
    created_at     TIMESTAMP NOT NULL,
    approved_by_id INTEGER NULL REFERENCES users (id) ON DELETE SET NULL,
    approved_at    TIMESTAMP NULL,
    activated_at   TIMESTAMP NULL,
    is_active      BOOLEAN NOT NULL DEFAULT FALSE
);

CREATE UNIQUE INDEX IF NOT EXISTS ix_model_registry_version ON model_registry (version);
CREATE INDEX IF NOT EXISTS ix_model_registry_status ON model_registry (status);
CREATE INDEX IF NOT EXISTS ix_model_registry_is_active ON model_registry (is_active);

-- Phase 2: citizen-submitted complaints (seeded ML complaints above are unchanged).
CREATE TABLE IF NOT EXISTS citizen_complaints (
    id                 INTEGER PRIMARY KEY,
    reference_id       VARCHAR(32) NOT NULL,
    facility_id        INTEGER NOT NULL REFERENCES facilities (id) ON DELETE CASCADE,
    citizen_id         INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    category           VARCHAR(40) NOT NULL,
    description        TEXT NOT NULL,
    location_details   VARCHAR(300) NULL,
    status             VARCHAR(20) NOT NULL DEFAULT 'submitted',
    priority           VARCHAR(10) NULL,
    assigned_admin_id  INTEGER NULL REFERENCES users (id) ON DELETE SET NULL,
    decision_reason    VARCHAR(1000) NULL,
    resolution_details TEXT NULL,
    last_status_at     TIMESTAMP NOT NULL,
    created_at         TIMESTAMP NOT NULL,
    updated_at         TIMESTAMP NOT NULL
);

CREATE UNIQUE INDEX IF NOT EXISTS uq_citizen_complaints_reference_id
    ON citizen_complaints (reference_id);
CREATE INDEX IF NOT EXISTS ix_citizen_complaints_facility_id ON citizen_complaints (facility_id);
CREATE INDEX IF NOT EXISTS ix_citizen_complaints_citizen_id ON citizen_complaints (citizen_id);
CREATE INDEX IF NOT EXISTS ix_citizen_complaints_status ON citizen_complaints (status);
CREATE INDEX IF NOT EXISTS ix_citizen_complaints_assigned_admin_id
    ON citizen_complaints (assigned_admin_id);
CREATE INDEX IF NOT EXISTS ix_citizen_complaints_facility_created
    ON citizen_complaints (facility_id, created_at);
CREATE INDEX IF NOT EXISTS ix_citizen_complaints_citizen_created
    ON citizen_complaints (citizen_id, created_at);
CREATE INDEX IF NOT EXISTS ix_citizen_complaints_status_created
    ON citizen_complaints (status, created_at);

CREATE TABLE IF NOT EXISTS complaint_attachments (
    id                INTEGER PRIMARY KEY,
    complaint_id      INTEGER NOT NULL REFERENCES citizen_complaints (id) ON DELETE CASCADE,
    original_filename VARCHAR(255) NOT NULL,
    stored_filename   VARCHAR(120) NOT NULL,
    content_type      VARCHAR(40) NOT NULL,
    size_bytes        INTEGER NOT NULL,
    created_at        TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_complaint_attachments_complaint_id
    ON complaint_attachments (complaint_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_complaint_attachments_stored_filename
    ON complaint_attachments (stored_filename);

CREATE TABLE IF NOT EXISTS complaint_status_events (
    id              INTEGER PRIMARY KEY,
    complaint_id    INTEGER NOT NULL REFERENCES citizen_complaints (id) ON DELETE CASCADE,
    actor_id        INTEGER NULL REFERENCES users (id) ON DELETE SET NULL,
    actor_role      VARCHAR(20) NOT NULL,
    action          VARCHAR(30) NOT NULL,
    previous_status VARCHAR(20) NULL,
    new_status      VARCHAR(20) NULL,
    note            VARCHAR(1000) NULL,
    created_at      TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_complaint_status_events_complaint_id
    ON complaint_status_events (complaint_id);
CREATE INDEX IF NOT EXISTS ix_complaint_status_events_actor_id
    ON complaint_status_events (actor_id);
CREATE INDEX IF NOT EXISTS ix_complaint_status_events_complaint_created
    ON complaint_status_events (complaint_id, created_at);

CREATE TABLE IF NOT EXISTS facility_images (
    id                INTEGER PRIMARY KEY,
    facility_id       INTEGER NOT NULL REFERENCES facilities (id) ON DELETE CASCADE,
    uploaded_by_id    INTEGER NULL REFERENCES users (id) ON DELETE SET NULL,
    original_filename VARCHAR(255) NOT NULL,
    storage_key       VARCHAR(120) NOT NULL,
    content_type      VARCHAR(40) NOT NULL,
    size_bytes        INTEGER NOT NULL,
    caption           VARCHAR(300) NULL,
    created_at        TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_facility_images_facility_id ON facility_images (facility_id);
CREATE INDEX IF NOT EXISTS ix_facility_images_uploaded_by_id
    ON facility_images (uploaded_by_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_facility_images_storage_key
    ON facility_images (storage_key);
CREATE INDEX IF NOT EXISTS ix_facility_images_facility_created
    ON facility_images (facility_id, created_at);

-- Phase 4: authentication hardening. One-time tokens and refresh tokens are
-- stored as SHA-256 hashes; plaintext values are only returned when created.
CREATE TABLE IF NOT EXISTS auth_tokens (
    id         INTEGER PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    purpose    VARCHAR(30) NOT NULL,
    token_hash VARCHAR(64) NOT NULL,
    expires_at TIMESTAMP NOT NULL,
    used_at    TIMESTAMP NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_auth_tokens_user_id ON auth_tokens (user_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_auth_tokens_token_hash ON auth_tokens (token_hash);
CREATE INDEX IF NOT EXISTS ix_auth_tokens_user_purpose ON auth_tokens (user_id, purpose);

CREATE TABLE IF NOT EXISTS refresh_tokens (
    id             INTEGER PRIMARY KEY,
    user_id        INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    family_id      VARCHAR(64) NOT NULL,
    token_hash     VARCHAR(64) NOT NULL,
    expires_at     TIMESTAMP NOT NULL,
    revoked_at     TIMESTAMP NULL,
    replaced_by_id INTEGER NULL,
    user_agent     VARCHAR(200) NULL,
    ip_address     VARCHAR(64) NULL,
    created_at     TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_refresh_tokens_user_id ON refresh_tokens (user_id);
CREATE INDEX IF NOT EXISTS ix_refresh_tokens_family_id ON refresh_tokens (family_id);
CREATE UNIQUE INDEX IF NOT EXISTS uq_refresh_tokens_token_hash
    ON refresh_tokens (token_hash);

CREATE TABLE IF NOT EXISTS login_attempts (
    id         INTEGER PRIMARY KEY,
    email      VARCHAR(200) NOT NULL,
    user_id    INTEGER NULL REFERENCES users (id) ON DELETE SET NULL,
    success    BOOLEAN NOT NULL,
    ip_address VARCHAR(64) NULL,
    created_at TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_login_attempts_user_id ON login_attempts (user_id);
CREATE INDEX IF NOT EXISTS ix_login_attempts_email_created
    ON login_attempts (email, created_at);
CREATE INDEX IF NOT EXISTS ix_login_attempts_created_at ON login_attempts (created_at);

CREATE TABLE IF NOT EXISTS audit_logs (
    id          INTEGER PRIMARY KEY,
    actor_id    INTEGER NULL REFERENCES users (id) ON DELETE SET NULL,
    actor_email VARCHAR(200) NULL,
    actor_role  VARCHAR(20) NULL,
    action      VARCHAR(60) NOT NULL,
    target_type VARCHAR(40) NULL,
    target_id   VARCHAR(40) NULL,
    detail      VARCHAR(1000) NULL,
    ip_address  VARCHAR(64) NULL,
    created_at  TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_audit_logs_actor_id ON audit_logs (actor_id);
CREATE INDEX IF NOT EXISTS ix_audit_logs_action_created ON audit_logs (action, created_at);
CREATE INDEX IF NOT EXISTS ix_audit_logs_created_at ON audit_logs (created_at);

-- Phase 7: personal in-app notification feed. Rows are per recipient and are
-- written best effort after the source event commits, so delivery never rolls
-- back a complaint or model lifecycle change.
CREATE TABLE IF NOT EXISTS notifications (
    id         INTEGER PRIMARY KEY,
    user_id    INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    category   VARCHAR(30) NOT NULL,
    event      VARCHAR(50) NOT NULL,
    title      VARCHAR(140) NOT NULL,
    message    VARCHAR(500) NOT NULL,
    link       VARCHAR(255) NULL,
    payload    JSON NULL,
    is_read    BOOLEAN NOT NULL DEFAULT FALSE,
    created_at TIMESTAMP NOT NULL,
    read_at    TIMESTAMP NULL
);

CREATE INDEX IF NOT EXISTS ix_notifications_user_id ON notifications (user_id);
CREATE INDEX IF NOT EXISTS ix_notifications_is_read ON notifications (is_read);
CREATE INDEX IF NOT EXISTS ix_notifications_user_read_created
    ON notifications (user_id, is_read, created_at);

-- Per-user delivery preferences. Muted categories are skipped entirely; email
-- is only queued when a provider is configured and the address is verified.
CREATE TABLE IF NOT EXISTS notification_preferences (
    user_id         INTEGER PRIMARY KEY REFERENCES users (id) ON DELETE CASCADE,
    in_app_enabled  BOOLEAN NOT NULL DEFAULT TRUE,
    email_enabled   BOOLEAN NOT NULL DEFAULT FALSE,
    muted_categories JSON NOT NULL,
    created_at      TIMESTAMP NOT NULL,
    updated_at      TIMESTAMP NOT NULL
);

-- Durable email outbox with exponential backoff retry. No rows are created
-- when EMAIL_PROVIDER=none, so the application never claims unconfigured
-- delivery.
CREATE TABLE IF NOT EXISTS email_outbox (
    id               INTEGER PRIMARY KEY,
    notification_id  INTEGER NULL REFERENCES notifications (id) ON DELETE SET NULL,
    user_id          INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    recipient_email  VARCHAR(255) NOT NULL,
    subject          VARCHAR(255) NOT NULL,
    body             TEXT NOT NULL,
    status           VARCHAR(20) NOT NULL,
    attempts         INTEGER NOT NULL DEFAULT 0,
    max_attempts     INTEGER NOT NULL DEFAULT 3,
    last_error       VARCHAR(500) NULL,
    next_attempt_at  TIMESTAMP NULL,
    sent_at          TIMESTAMP NULL,
    created_at       TIMESTAMP NOT NULL,
    updated_at       TIMESTAMP NOT NULL
);

CREATE INDEX IF NOT EXISTS ix_email_outbox_status_next ON email_outbox (status, next_attempt_at);
CREATE INDEX IF NOT EXISTS ix_email_outbox_user_created ON email_outbox (user_id, created_at);

-- Facility subscriptions for update and verification-change alerts.
CREATE TABLE IF NOT EXISTS facility_watches (
    id          INTEGER PRIMARY KEY,
    user_id     INTEGER NOT NULL REFERENCES users (id) ON DELETE CASCADE,
    facility_id INTEGER NOT NULL REFERENCES facilities (id) ON DELETE CASCADE,
    created_at  TIMESTAMP NOT NULL,
    CONSTRAINT uq_facility_watch_user_facility UNIQUE (user_id, facility_id)
);

CREATE INDEX IF NOT EXISTS ix_facility_watches_user_id ON facility_watches (user_id);
CREATE INDEX IF NOT EXISTS ix_facility_watches_facility_id ON facility_watches (facility_id);
