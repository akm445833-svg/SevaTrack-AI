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
    contributing_factors     JSON NULL
);

CREATE INDEX IF NOT EXISTS ix_predictions_facility_id ON predictions (facility_id);
CREATE INDEX IF NOT EXISTS ix_predictions_prediction_timestamp ON predictions (prediction_timestamp);
CREATE INDEX IF NOT EXISTS ix_predictions_facility_timestamp ON predictions (facility_id, prediction_timestamp);
