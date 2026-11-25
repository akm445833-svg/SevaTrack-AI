-- SevaTrack AI canonical relational schema (PostgreSQL; compatible with SQLite).
-- Generated from the SQLAlchemy models at Alembic head 0013_transport_provenance.
-- Use Alembic migrations for upgrades; this file is for review/manual provisioning.
-- All timestamps are UTC. Imported records remain unverified until reviewed.

CREATE TABLE medical_specializations (
	id SERIAL NOT NULL,
	name VARCHAR(120) NOT NULL,
	description VARCHAR(500),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX uq_medical_specializations_name ON medical_specializations (name);

CREATE TABLE realtime_observations (
	id SERIAL NOT NULL,
	entity_type VARCHAR(40) NOT NULL,
	entity_id INTEGER NOT NULL,
	observed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	latitude FLOAT,
	longitude FLOAT,
	delay_seconds INTEGER,
	source VARCHAR(160) NOT NULL,
	source_url VARCHAR(500),
	is_authorized BOOLEAN DEFAULT '0' NOT NULL,
	raw_payload TEXT,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);

CREATE INDEX ix_realtime_entity_observed ON realtime_observations (entity_type, entity_id, observed_at);

CREATE TABLE users (
	id SERIAL NOT NULL,
	name VARCHAR(120) NOT NULL,
	email VARCHAR(200) NOT NULL,
	hashed_password VARCHAR(200) NOT NULL,
	role VARCHAR(20) NOT NULL,
	email_verified_at TIMESTAMP WITHOUT TIME ZONE,
	last_login_at TIMESTAMP WITHOUT TIME ZONE,
	failed_login_attempts INTEGER DEFAULT '0' NOT NULL,
	locked_until TIMESTAMP WITHOUT TIME ZONE,
	disabled_at TIMESTAMP WITHOUT TIME ZONE,
	token_version INTEGER DEFAULT '0' NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id)
);

CREATE UNIQUE INDEX ix_users_email_unique ON users (email);

CREATE TABLE audit_logs (
	id SERIAL NOT NULL,
	actor_id INTEGER,
	actor_email VARCHAR(200),
	actor_role VARCHAR(20),
	action VARCHAR(60) NOT NULL,
	target_type VARCHAR(40),
	target_id VARCHAR(40),
	detail VARCHAR(1000),
	ip_address VARCHAR(64),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(actor_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_audit_logs_action_created ON audit_logs (action, created_at);
CREATE INDEX ix_audit_logs_actor_id ON audit_logs (actor_id);
CREATE INDEX ix_audit_logs_created_at ON audit_logs (created_at);

CREATE TABLE auth_tokens (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	purpose VARCHAR(30) NOT NULL,
	token_hash VARCHAR(64) NOT NULL,
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	used_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_auth_tokens_user_id ON auth_tokens (user_id);
CREATE INDEX ix_auth_tokens_user_purpose ON auth_tokens (user_id, purpose);
CREATE UNIQUE INDEX uq_auth_tokens_token_hash ON auth_tokens (token_hash);

CREATE TABLE data_sources (
	id SERIAL NOT NULL,
	name VARCHAR(150) NOT NULL,
	kind VARCHAR(24) DEFAULT 'open_data' NOT NULL,
	provider VARCHAR(120) NOT NULL,
	source_type VARCHAR(40),
	homepage_url VARCHAR(500),
	api_endpoint VARCHAR(500),
	terms_url VARCHAR(500),
	terms_notes VARCHAR(500),
	license_name VARCHAR(120),
	license_url VARCHAR(500),
	attribution VARCHAR(300),
	is_authorized BOOLEAN DEFAULT '0' NOT NULL,
	authorization_notes VARCHAR(500),
	last_sync_at TIMESTAMP WITHOUT TIME ZONE,
	last_sync_status VARCHAR(20),
	last_sync_message VARCHAR(500),
	last_sync_count INTEGER,
	created_by_id INTEGER,
	updated_by_id INTEGER,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(created_by_id) REFERENCES users (id) ON DELETE SET NULL,
	FOREIGN KEY(updated_by_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_data_sources_created_by_id ON data_sources (created_by_id);
CREATE INDEX ix_data_sources_kind ON data_sources (kind);
CREATE INDEX ix_data_sources_updated_by_id ON data_sources (updated_by_id);
CREATE UNIQUE INDEX uq_data_sources_name ON data_sources (name);

CREATE TABLE login_attempts (
	id SERIAL NOT NULL,
	email VARCHAR(200) NOT NULL,
	user_id INTEGER,
	success BOOLEAN NOT NULL,
	ip_address VARCHAR(64),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_login_attempts_created_at ON login_attempts (created_at);
CREATE INDEX ix_login_attempts_email_created ON login_attempts (email, created_at);
CREATE INDEX ix_login_attempts_user_id ON login_attempts (user_id);

CREATE TABLE model_registry (
	id SERIAL NOT NULL,
	version VARCHAR(60) NOT NULL,
	status VARCHAR(20) NOT NULL,
	trained_at TIMESTAMP WITHOUT TIME ZONE,
	dataset_version VARCHAR(60),
	dataset_sha256 VARCHAR(64),
	artifact_path VARCHAR(255) NOT NULL,
	metrics JSON,
	notes TEXT,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	approved_by_id INTEGER,
	approved_at TIMESTAMP WITHOUT TIME ZONE,
	activated_at TIMESTAMP WITHOUT TIME ZONE,
	is_active BOOLEAN NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(approved_by_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_model_registry_is_active ON model_registry (is_active);
CREATE INDEX ix_model_registry_status ON model_registry (status);
CREATE UNIQUE INDEX ix_model_registry_version ON model_registry (version);

CREATE TABLE notification_preferences (
	user_id INTEGER NOT NULL,
	in_app_enabled BOOLEAN DEFAULT '1' NOT NULL,
	email_enabled BOOLEAN DEFAULT '0' NOT NULL,
	muted_categories JSON,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (user_id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);


CREATE TABLE notifications (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	category VARCHAR(30) NOT NULL,
	event VARCHAR(50) NOT NULL,
	title VARCHAR(140) NOT NULL,
	message VARCHAR(500) NOT NULL,
	link VARCHAR(255),
	payload JSON,
	is_read BOOLEAN DEFAULT '0' NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	read_at TIMESTAMP WITHOUT TIME ZONE,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_notifications_is_read ON notifications (is_read);
CREATE INDEX ix_notifications_user_id ON notifications (user_id);
CREATE INDEX ix_notifications_user_read_created ON notifications (user_id, is_read, created_at);

CREATE TABLE refresh_tokens (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	family_id VARCHAR(64) NOT NULL,
	token_hash VARCHAR(64) NOT NULL,
	expires_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	revoked_at TIMESTAMP WITHOUT TIME ZONE,
	replaced_by_id INTEGER,
	user_agent VARCHAR(200),
	ip_address VARCHAR(64),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_refresh_tokens_family_id ON refresh_tokens (family_id);
CREATE INDEX ix_refresh_tokens_user_id ON refresh_tokens (user_id);
CREATE UNIQUE INDEX uq_refresh_tokens_token_hash ON refresh_tokens (token_hash);

CREATE TABLE doctors (
	id SERIAL NOT NULL,
	full_name VARCHAR(160) NOT NULL,
	specialization_id INTEGER,
	registration_number VARCHAR(80),
	registration_council VARCHAR(160),
	qualifications VARCHAR(300),
	experience_years INTEGER,
	bio TEXT,
	languages VARCHAR(200),
	contact_phone VARCHAR(40),
	contact_email VARCHAR(200),
	source_url VARCHAR(500),
	data_source_id INTEGER,
	external_id VARCHAR(120),
	data_origin VARCHAR(24) DEFAULT 'admin' NOT NULL,
	verification_status VARCHAR(20) DEFAULT 'unverified' NOT NULL,
	last_verified_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(specialization_id) REFERENCES medical_specializations (id) ON DELETE SET NULL,
	FOREIGN KEY(data_source_id) REFERENCES data_sources (id) ON DELETE SET NULL
);

CREATE INDEX ix_doctors_data_source_id ON doctors (data_source_id);
CREATE INDEX ix_doctors_full_name ON doctors (full_name);
CREATE INDEX ix_doctors_specialization ON doctors (specialization_id);
CREATE INDEX ix_doctors_verification ON doctors (verification_status);
CREATE UNIQUE INDEX uq_doctors_source_external ON doctors (data_source_id, external_id);

CREATE TABLE email_outbox (
	id SERIAL NOT NULL,
	notification_id INTEGER,
	user_id INTEGER NOT NULL,
	recipient_email VARCHAR(255) NOT NULL,
	subject VARCHAR(255) NOT NULL,
	body TEXT NOT NULL,
	status VARCHAR(20) DEFAULT 'pending' NOT NULL,
	attempts INTEGER DEFAULT '0' NOT NULL,
	max_attempts INTEGER DEFAULT '3' NOT NULL,
	last_error TEXT,
	next_attempt_at TIMESTAMP WITHOUT TIME ZONE,
	sent_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(notification_id) REFERENCES notifications (id) ON DELETE SET NULL,
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE
);

CREATE INDEX ix_email_outbox_notification_id ON email_outbox (notification_id);
CREATE INDEX ix_email_outbox_status ON email_outbox (status);
CREATE INDEX ix_email_outbox_status_next ON email_outbox (status, next_attempt_at);
CREATE INDEX ix_email_outbox_user_created ON email_outbox (user_id, created_at);

CREATE TABLE facilities (
	id SERIAL NOT NULL,
	facility_name VARCHAR(200) NOT NULL,
	facility_type VARCHAR(80) NOT NULL,
	state VARCHAR(80) NOT NULL,
	district VARCHAR(120) NOT NULL,
	city VARCHAR(120) NOT NULL,
	address VARCHAR(300) NOT NULL,
	latitude FLOAT NOT NULL,
	longitude FLOAT NOT NULL,
	operating_hours VARCHAR(80) NOT NULL,
	total_capacity INTEGER NOT NULL,
	source_name VARCHAR(200),
	source_url VARCHAR(500),
	verification_status VARCHAR(20) DEFAULT 'unverified' NOT NULL,
	verified_by INTEGER,
	verified_at TIMESTAMP WITHOUT TIME ZONE,
	last_verified_at TIMESTAMP WITHOUT TIME ZONE,
	data_origin VARCHAR(24) DEFAULT 'other' NOT NULL,
	data_source_id INTEGER,
	external_id VARCHAR(120),
	last_synced_at TIMESTAMP WITHOUT TIME ZONE,
	service_domain VARCHAR(40),
	contact_phone VARCHAR(40),
	contact_email VARCHAR(200),
	contact_website VARCHAR(500),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(verified_by) REFERENCES users (id) ON DELETE SET NULL,
	FOREIGN KEY(data_source_id) REFERENCES data_sources (id) ON DELETE SET NULL
);

CREATE INDEX ix_facilities_data_origin ON facilities (data_origin);
CREATE INDEX ix_facilities_data_source_id ON facilities (data_source_id);
CREATE INDEX ix_facilities_state_district ON facilities (state, district);
CREATE INDEX ix_facilities_type ON facilities (facility_type);
CREATE INDEX ix_facilities_verification_status ON facilities (verification_status);
CREATE INDEX ix_facilities_verified_by ON facilities (verified_by);
CREATE UNIQUE INDEX uq_facilities_source_external ON facilities (data_source_id, external_id);

CREATE TABLE import_runs (
	id SERIAL NOT NULL,
	data_source_id INTEGER,
	kind VARCHAR(40) NOT NULL,
	status VARCHAR(20) NOT NULL,
	filename VARCHAR(255),
	total_rows INTEGER NOT NULL,
	accepted INTEGER NOT NULL,
	duplicates INTEGER NOT NULL,
	rejected INTEGER NOT NULL,
	message VARCHAR(500),
	issues TEXT,
	created_by_id INTEGER,
	started_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	finished_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(data_source_id) REFERENCES data_sources (id) ON DELETE SET NULL,
	FOREIGN KEY(created_by_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_import_runs_created_by_id ON import_runs (created_by_id);
CREATE INDEX ix_import_runs_data_source_id ON import_runs (data_source_id);
CREATE INDEX ix_import_runs_source_created ON import_runs (data_source_id, created_at);
CREATE INDEX ix_import_runs_status ON import_runs (status);

CREATE TABLE transport_operators (
	id SERIAL NOT NULL,
	name VARCHAR(160) NOT NULL,
	mode VARCHAR(16) NOT NULL,
	homepage_url VARCHAR(500),
	data_source_id INTEGER,
	external_id VARCHAR(120),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(data_source_id) REFERENCES data_sources (id) ON DELETE SET NULL
);

CREATE INDEX ix_transport_operators_data_source_id ON transport_operators (data_source_id);
CREATE UNIQUE INDEX uq_transport_operators_name_mode ON transport_operators (name, mode);

CREATE TABLE bus_routes (
	id SERIAL NOT NULL,
	operator_id INTEGER,
	short_name VARCHAR(40) NOT NULL,
	long_name VARCHAR(240),
	city VARCHAR(120) DEFAULT '' NOT NULL,
	description TEXT,
	route_type VARCHAR(24) DEFAULT 'bus' NOT NULL,
	color VARCHAR(16),
	source_url VARCHAR(500),
	data_source_id INTEGER,
	external_id VARCHAR(120),
	is_active BOOLEAN DEFAULT '1' NOT NULL,
	last_synced_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(operator_id) REFERENCES transport_operators (id) ON DELETE SET NULL,
	FOREIGN KEY(data_source_id) REFERENCES data_sources (id) ON DELETE SET NULL
);

CREATE INDEX ix_bus_routes_data_source_id ON bus_routes (data_source_id);
CREATE INDEX ix_bus_routes_operator_id ON bus_routes (operator_id);
CREATE INDEX ix_bus_routes_short_name ON bus_routes (short_name);
CREATE UNIQUE INDEX uq_bus_routes_source_external ON bus_routes (data_source_id, external_id);

CREATE TABLE bus_stops (
	id SERIAL NOT NULL,
	facility_id INTEGER,
	name VARCHAR(200) NOT NULL,
	code VARCHAR(80),
	latitude FLOAT NOT NULL,
	longitude FLOAT NOT NULL,
	city VARCHAR(120) DEFAULT '' NOT NULL,
	mode VARCHAR(16) DEFAULT 'bus' NOT NULL,
	description VARCHAR(500),
	source_url VARCHAR(500),
	data_source_id INTEGER,
	external_id VARCHAR(120),
	verification_status VARCHAR(20) DEFAULT 'unverified' NOT NULL,
	last_synced_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(facility_id) REFERENCES facilities (id) ON DELETE SET NULL,
	FOREIGN KEY(data_source_id) REFERENCES data_sources (id) ON DELETE SET NULL
);

CREATE INDEX ix_bus_stops_coordinates ON bus_stops (latitude, longitude);
CREATE INDEX ix_bus_stops_data_source_id ON bus_stops (data_source_id);
CREATE INDEX ix_bus_stops_facility_id ON bus_stops (facility_id);
CREATE INDEX ix_bus_stops_name ON bus_stops (name);
CREATE UNIQUE INDEX uq_bus_stops_code ON bus_stops (code);
CREATE UNIQUE INDEX uq_bus_stops_source_external ON bus_stops (data_source_id, external_id);

CREATE TABLE citizen_complaints (
	id SERIAL NOT NULL,
	reference_id VARCHAR(32) NOT NULL,
	facility_id INTEGER NOT NULL,
	citizen_id INTEGER NOT NULL,
	category VARCHAR(40) NOT NULL,
	description TEXT NOT NULL,
	location_details VARCHAR(300),
	status VARCHAR(20) DEFAULT 'submitted' NOT NULL,
	priority VARCHAR(10),
	assigned_admin_id INTEGER,
	decision_reason VARCHAR(1000),
	resolution_details TEXT,
	last_status_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(facility_id) REFERENCES facilities (id) ON DELETE CASCADE,
	FOREIGN KEY(citizen_id) REFERENCES users (id) ON DELETE CASCADE,
	FOREIGN KEY(assigned_admin_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_citizen_complaints_assigned_admin_id ON citizen_complaints (assigned_admin_id);
CREATE INDEX ix_citizen_complaints_citizen_created ON citizen_complaints (citizen_id, created_at);
CREATE INDEX ix_citizen_complaints_citizen_id ON citizen_complaints (citizen_id);
CREATE INDEX ix_citizen_complaints_facility_created ON citizen_complaints (facility_id, created_at);
CREATE INDEX ix_citizen_complaints_facility_id ON citizen_complaints (facility_id);
CREATE INDEX ix_citizen_complaints_status ON citizen_complaints (status);
CREATE INDEX ix_citizen_complaints_status_created ON citizen_complaints (status, created_at);
CREATE UNIQUE INDEX uq_citizen_complaints_reference_id ON citizen_complaints (reference_id);

CREATE TABLE complaints (
	id SERIAL NOT NULL,
	facility_id INTEGER NOT NULL,
	complaint_category VARCHAR(60) NOT NULL,
	complaint_date DATE NOT NULL,
	resolution_status VARCHAR(20) NOT NULL,
	resolution_time FLOAT,
	is_synthetic BOOLEAN NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(facility_id) REFERENCES facilities (id) ON DELETE CASCADE
);

CREATE INDEX ix_complaints_facility_date ON complaints (facility_id, complaint_date);
CREATE INDEX ix_complaints_facility_id ON complaints (facility_id);

CREATE TABLE facility_images (
	id SERIAL NOT NULL,
	facility_id INTEGER NOT NULL,
	uploaded_by_id INTEGER,
	original_filename VARCHAR(255) NOT NULL,
	storage_key VARCHAR(120) NOT NULL,
	content_type VARCHAR(40) NOT NULL,
	size_bytes INTEGER NOT NULL,
	caption VARCHAR(300),
	provenance_type VARCHAR(24) DEFAULT 'admin_upload',
	source_url VARCHAR(500),
	provider VARCHAR(160),
	license_name VARCHAR(120),
	license_url VARCHAR(500),
	attribution VARCHAR(300),
	sha256 VARCHAR(64),
	rights_confirmed_by INTEGER,
	rights_confirmed_at TIMESTAMP WITHOUT TIME ZONE,
	approval_status VARCHAR(20) DEFAULT 'approved' NOT NULL,
	verified_facility_match BOOLEAN DEFAULT '0' NOT NULL,
	reviewed_by_id INTEGER,
	reviewed_at TIMESTAMP WITHOUT TIME ZONE,
	review_note VARCHAR(500),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(facility_id) REFERENCES facilities (id) ON DELETE CASCADE,
	FOREIGN KEY(uploaded_by_id) REFERENCES users (id) ON DELETE SET NULL,
	FOREIGN KEY(rights_confirmed_by) REFERENCES users (id) ON DELETE SET NULL,
	FOREIGN KEY(reviewed_by_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_facility_images_approval_status ON facility_images (approval_status);
CREATE INDEX ix_facility_images_facility_created ON facility_images (facility_id, created_at);
CREATE INDEX ix_facility_images_facility_id ON facility_images (facility_id);
CREATE INDEX ix_facility_images_reviewed_by_id ON facility_images (reviewed_by_id);
CREATE INDEX ix_facility_images_rights_confirmed_by ON facility_images (rights_confirmed_by);
CREATE INDEX ix_facility_images_uploaded_by_id ON facility_images (uploaded_by_id);
CREATE UNIQUE INDEX uq_facility_images_storage_key ON facility_images (storage_key);

CREATE TABLE facility_verification_events (
	id SERIAL NOT NULL,
	facility_id INTEGER NOT NULL,
	admin_id INTEGER NOT NULL,
	action VARCHAR(20) NOT NULL,
	previous_status VARCHAR(20) NOT NULL,
	note VARCHAR(1000),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(facility_id) REFERENCES facilities (id) ON DELETE CASCADE,
	FOREIGN KEY(admin_id) REFERENCES users (id) ON DELETE RESTRICT
);

CREATE INDEX ix_facility_verification_events_admin_id ON facility_verification_events (admin_id);
CREATE INDEX ix_facility_verification_events_facility_id ON facility_verification_events (facility_id);
CREATE INDEX ix_facility_verification_facility_created ON facility_verification_events (facility_id, created_at);

CREATE TABLE facility_watches (
	id SERIAL NOT NULL,
	user_id INTEGER NOT NULL,
	facility_id INTEGER NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	CONSTRAINT uq_facility_watches_user_facility UNIQUE (user_id, facility_id),
	FOREIGN KEY(user_id) REFERENCES users (id) ON DELETE CASCADE,
	FOREIGN KEY(facility_id) REFERENCES facilities (id) ON DELETE CASCADE
);

CREATE INDEX ix_facility_watches_facility_id ON facility_watches (facility_id);
CREATE INDEX ix_facility_watches_user_id ON facility_watches (user_id);

CREATE TABLE healthcare_availability_observations (
	id SERIAL NOT NULL,
	facility_id INTEGER NOT NULL,
	doctor_id INTEGER,
	observed_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	availability_status VARCHAR(20) NOT NULL,
	beds_available INTEGER,
	source VARCHAR(160) NOT NULL,
	source_url VARCHAR(500),
	notes VARCHAR(500),
	is_live BOOLEAN DEFAULT '0' NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(facility_id) REFERENCES facilities (id) ON DELETE CASCADE,
	FOREIGN KEY(doctor_id) REFERENCES doctors (id) ON DELETE SET NULL
);

CREATE INDEX ix_health_obs_facility_observed ON healthcare_availability_observations (facility_id, observed_at);
CREATE INDEX ix_healthcare_availability_observations_doctor_id ON healthcare_availability_observations (doctor_id);
CREATE INDEX ix_healthcare_availability_observations_facility_id ON healthcare_availability_observations (facility_id);

CREATE TABLE hospitals (
	id SERIAL NOT NULL,
	facility_id INTEGER NOT NULL,
	hospital_type VARCHAR(40) DEFAULT 'unknown' NOT NULL,
	description TEXT,
	beds_total INTEGER,
	beds_available INTEGER,
	beds_reported_at TIMESTAMP WITHOUT TIME ZONE,
	emergency_services BOOLEAN,
	blood_bank BOOLEAN,
	accreditation VARCHAR(200),
	source_url VARCHAR(500),
	data_source_id INTEGER,
	external_id VARCHAR(120),
	verification_status VARCHAR(20) DEFAULT 'unverified' NOT NULL,
	last_verified_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(facility_id) REFERENCES facilities (id) ON DELETE CASCADE,
	FOREIGN KEY(data_source_id) REFERENCES data_sources (id) ON DELETE SET NULL
);

CREATE INDEX ix_hospitals_data_source_id ON hospitals (data_source_id);
CREATE INDEX ix_hospitals_facility_id ON hospitals (facility_id);
CREATE INDEX ix_hospitals_verification ON hospitals (verification_status);
CREATE UNIQUE INDEX uq_hospitals_facility ON hospitals (facility_id);
CREATE UNIQUE INDEX uq_hospitals_source_external ON hospitals (data_source_id, external_id);

CREATE TABLE maintenance_records (
	id SERIAL NOT NULL,
	facility_id INTEGER NOT NULL,
	maintenance_date DATE NOT NULL,
	maintenance_type VARCHAR(40) NOT NULL,
	downtime_duration FLOAT NOT NULL,
	maintenance_status VARCHAR(20) NOT NULL,
	is_synthetic BOOLEAN NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(facility_id) REFERENCES facilities (id) ON DELETE CASCADE
);

CREATE INDEX ix_maintenance_facility_date ON maintenance_records (facility_id, maintenance_date);
CREATE INDEX ix_maintenance_records_facility_id ON maintenance_records (facility_id);

CREATE TABLE operational_records (
	id SERIAL NOT NULL,
	facility_id INTEGER NOT NULL,
	recorded_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	operational_status VARCHAR(20) NOT NULL,
	uptime_hours FLOAT NOT NULL,
	downtime_hours FLOAT NOT NULL,
	utilization_rate FLOAT NOT NULL,
	data_source VARCHAR(80) NOT NULL,
	is_synthetic BOOLEAN NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(facility_id) REFERENCES facilities (id) ON DELETE CASCADE
);

CREATE INDEX ix_operational_facility_recorded ON operational_records (facility_id, recorded_at);
CREATE INDEX ix_operational_records_facility_id ON operational_records (facility_id);
CREATE INDEX ix_operational_records_recorded_at ON operational_records (recorded_at);
CREATE UNIQUE INDEX uq_operational_records_facility_recorded_at ON operational_records (facility_id, recorded_at);

CREATE TABLE predictions (
	id SERIAL NOT NULL,
	facility_id INTEGER NOT NULL,
	prediction_timestamp TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	target_date DATE,
	availability_probability FLOAT,
	availability_class VARCHAR(20),
	reliability_score FLOAT,
	failure_probability FLOAT,
	risk_category VARCHAR(20),
	confidence_score FLOAT,
	data_quality_score FLOAT,
	data_freshness_days FLOAT,
	anomaly_score FLOAT,
	is_anomaly BOOLEAN,
	horizon_days INTEGER NOT NULL,
	model_version VARCHAR(40) NOT NULL,
	contributing_factors JSON,
	anomaly_factors JSON,
	PRIMARY KEY (id),
	FOREIGN KEY(facility_id) REFERENCES facilities (id) ON DELETE CASCADE
);

CREATE INDEX ix_predictions_facility_id ON predictions (facility_id);
CREATE INDEX ix_predictions_facility_timestamp ON predictions (facility_id, prediction_timestamp);
CREATE INDEX ix_predictions_prediction_timestamp ON predictions (prediction_timestamp);

CREATE TABLE railway_stations (
	id SERIAL NOT NULL,
	facility_id INTEGER,
	name VARCHAR(200) NOT NULL,
	code VARCHAR(40),
	latitude FLOAT NOT NULL,
	longitude FLOAT NOT NULL,
	city VARCHAR(120) DEFAULT '' NOT NULL,
	address VARCHAR(300),
	source_url VARCHAR(500),
	data_source_id INTEGER,
	external_id VARCHAR(120),
	verification_status VARCHAR(20) DEFAULT 'unverified' NOT NULL,
	last_synced_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(facility_id) REFERENCES facilities (id) ON DELETE SET NULL,
	FOREIGN KEY(data_source_id) REFERENCES data_sources (id) ON DELETE SET NULL
);

CREATE INDEX ix_railway_stations_data_source_id ON railway_stations (data_source_id);
CREATE INDEX ix_railway_stations_facility_id ON railway_stations (facility_id);
CREATE INDEX ix_railway_stations_name ON railway_stations (name);
CREATE UNIQUE INDEX uq_railway_stations_code ON railway_stations (code);
CREATE UNIQUE INDEX uq_railway_stations_source_external ON railway_stations (data_source_id, external_id);

CREATE TABLE trains (
	id SERIAL NOT NULL,
	operator_id INTEGER,
	train_number VARCHAR(20) NOT NULL,
	train_name VARCHAR(200) NOT NULL,
	description TEXT,
	source_url VARCHAR(500),
	data_source_id INTEGER,
	external_id VARCHAR(120),
	is_active BOOLEAN DEFAULT '1' NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(operator_id) REFERENCES transport_operators (id) ON DELETE SET NULL,
	FOREIGN KEY(data_source_id) REFERENCES data_sources (id) ON DELETE SET NULL
);

CREATE INDEX ix_trains_data_source_id ON trains (data_source_id);
CREATE INDEX ix_trains_number ON trains (train_number);
CREATE INDEX ix_trains_operator_id ON trains (operator_id);
CREATE UNIQUE INDEX uq_trains_source_external ON trains (data_source_id, external_id);

CREATE TABLE complaint_attachments (
	id SERIAL NOT NULL,
	complaint_id INTEGER NOT NULL,
	original_filename VARCHAR(255) NOT NULL,
	stored_filename VARCHAR(120) NOT NULL,
	content_type VARCHAR(40) NOT NULL,
	size_bytes INTEGER NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(complaint_id) REFERENCES citizen_complaints (id) ON DELETE CASCADE
);

CREATE INDEX ix_complaint_attachments_complaint_id ON complaint_attachments (complaint_id);
CREATE UNIQUE INDEX uq_complaint_attachments_stored_filename ON complaint_attachments (stored_filename);

CREATE TABLE complaint_status_events (
	id SERIAL NOT NULL,
	complaint_id INTEGER NOT NULL,
	actor_id INTEGER,
	actor_role VARCHAR(20) NOT NULL,
	action VARCHAR(30) NOT NULL,
	previous_status VARCHAR(20),
	new_status VARCHAR(20),
	note VARCHAR(1000),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(complaint_id) REFERENCES citizen_complaints (id) ON DELETE CASCADE,
	FOREIGN KEY(actor_id) REFERENCES users (id) ON DELETE SET NULL
);

CREATE INDEX ix_complaint_status_events_actor_id ON complaint_status_events (actor_id);
CREATE INDEX ix_complaint_status_events_complaint_created ON complaint_status_events (complaint_id, created_at);
CREATE INDEX ix_complaint_status_events_complaint_id ON complaint_status_events (complaint_id);

CREATE TABLE hospital_departments (
	id SERIAL NOT NULL,
	hospital_id INTEGER NOT NULL,
	name VARCHAR(120) NOT NULL,
	description VARCHAR(500),
	source_url VARCHAR(500),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(hospital_id) REFERENCES hospitals (id) ON DELETE CASCADE
);

CREATE INDEX ix_hospital_departments_hospital_id ON hospital_departments (hospital_id);
CREATE UNIQUE INDEX uq_hospital_departments_name ON hospital_departments (hospital_id, name);

CREATE TABLE opd_schedules (
	id SERIAL NOT NULL,
	doctor_id INTEGER NOT NULL,
	hospital_id INTEGER NOT NULL,
	day_of_week INTEGER NOT NULL,
	start_time VARCHAR(5) NOT NULL,
	end_time VARCHAR(5) NOT NULL,
	room VARCHAR(80),
	notes VARCHAR(300),
	effective_from DATE,
	source_url VARCHAR(500),
	last_verified_at TIMESTAMP WITHOUT TIME ZONE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(doctor_id) REFERENCES doctors (id) ON DELETE CASCADE,
	FOREIGN KEY(hospital_id) REFERENCES hospitals (id) ON DELETE CASCADE
);

CREATE INDEX ix_opd_schedules_doctor_day ON opd_schedules (doctor_id, day_of_week);
CREATE INDEX ix_opd_schedules_doctor_id ON opd_schedules (doctor_id);
CREATE INDEX ix_opd_schedules_hospital_day ON opd_schedules (hospital_id, day_of_week);
CREATE INDEX ix_opd_schedules_hospital_id ON opd_schedules (hospital_id);

CREATE TABLE route_stops (
	id SERIAL NOT NULL,
	route_id INTEGER NOT NULL,
	stop_id INTEGER NOT NULL,
	direction VARCHAR(16) DEFAULT 'outbound' NOT NULL,
	stop_sequence INTEGER NOT NULL,
	distance_km FLOAT,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(route_id) REFERENCES bus_routes (id) ON DELETE CASCADE,
	FOREIGN KEY(stop_id) REFERENCES bus_stops (id) ON DELETE CASCADE
);

CREATE INDEX ix_route_stops_route_id ON route_stops (route_id);
CREATE INDEX ix_route_stops_stop ON route_stops (stop_id);
CREATE INDEX ix_route_stops_stop_id ON route_stops (stop_id);
CREATE UNIQUE INDEX uq_route_stops_sequence ON route_stops (route_id, direction, stop_sequence);

CREATE TABLE service_calendars (
	id SERIAL NOT NULL,
	route_id INTEGER NOT NULL,
	service_id VARCHAR(80) NOT NULL,
	monday BOOLEAN NOT NULL,
	tuesday BOOLEAN NOT NULL,
	wednesday BOOLEAN NOT NULL,
	thursday BOOLEAN NOT NULL,
	friday BOOLEAN NOT NULL,
	saturday BOOLEAN NOT NULL,
	sunday BOOLEAN NOT NULL,
	start_date DATE,
	end_date DATE,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(route_id) REFERENCES bus_routes (id) ON DELETE CASCADE
);

CREATE INDEX ix_service_calendars_route_id ON service_calendars (route_id);
CREATE UNIQUE INDEX uq_service_calendars_route_service ON service_calendars (route_id, service_id);

CREATE TABLE train_delay_records (
	id SERIAL NOT NULL,
	train_id INTEGER NOT NULL,
	station_id INTEGER,
	recorded_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	delay_minutes INTEGER NOT NULL,
	status_note VARCHAR(300),
	source VARCHAR(160) NOT NULL,
	source_url VARCHAR(500),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(train_id) REFERENCES trains (id) ON DELETE CASCADE,
	FOREIGN KEY(station_id) REFERENCES railway_stations (id) ON DELETE SET NULL
);

CREATE INDEX ix_train_delay_records_station_id ON train_delay_records (station_id);
CREATE INDEX ix_train_delay_records_train_id ON train_delay_records (train_id);
CREATE INDEX ix_train_delays_train_recorded ON train_delay_records (train_id, recorded_at);

CREATE TABLE train_stops (
	id SERIAL NOT NULL,
	train_id INTEGER NOT NULL,
	station_id INTEGER NOT NULL,
	stop_sequence INTEGER NOT NULL,
	arrival_time VARCHAR(8),
	departure_time VARCHAR(8),
	day_offset INTEGER NOT NULL,
	platform VARCHAR(20),
	distance_km FLOAT,
	source_url VARCHAR(500),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(train_id) REFERENCES trains (id) ON DELETE CASCADE,
	FOREIGN KEY(station_id) REFERENCES railway_stations (id) ON DELETE CASCADE
);

CREATE INDEX ix_train_stops_station ON train_stops (station_id);
CREATE INDEX ix_train_stops_station_id ON train_stops (station_id);
CREATE INDEX ix_train_stops_train_id ON train_stops (train_id);
CREATE UNIQUE INDEX uq_train_stops_sequence ON train_stops (train_id, stop_sequence);

CREATE TABLE bus_trips (
	id SERIAL NOT NULL,
	route_id INTEGER NOT NULL,
	calendar_id INTEGER,
	external_id VARCHAR(120) NOT NULL,
	headsign VARCHAR(200),
	direction VARCHAR(16) DEFAULT 'outbound' NOT NULL,
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(route_id) REFERENCES bus_routes (id) ON DELETE CASCADE,
	FOREIGN KEY(calendar_id) REFERENCES service_calendars (id) ON DELETE SET NULL
);

CREATE INDEX ix_bus_trips_calendar_id ON bus_trips (calendar_id);
CREATE INDEX ix_bus_trips_route_id ON bus_trips (route_id);
CREATE UNIQUE INDEX uq_bus_trips_route_external ON bus_trips (route_id, external_id);

CREATE TABLE doctor_affiliations (
	id SERIAL NOT NULL,
	doctor_id INTEGER NOT NULL,
	hospital_id INTEGER NOT NULL,
	department_id INTEGER,
	role VARCHAR(120),
	is_primary BOOLEAN DEFAULT '0' NOT NULL,
	verified BOOLEAN DEFAULT '0' NOT NULL,
	source_url VARCHAR(500),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(doctor_id) REFERENCES doctors (id) ON DELETE CASCADE,
	FOREIGN KEY(hospital_id) REFERENCES hospitals (id) ON DELETE CASCADE,
	FOREIGN KEY(department_id) REFERENCES hospital_departments (id) ON DELETE SET NULL
);

CREATE INDEX ix_doctor_affiliations_doctor_id ON doctor_affiliations (doctor_id);
CREATE INDEX ix_doctor_affiliations_hospital_id ON doctor_affiliations (hospital_id);
CREATE UNIQUE INDEX uq_doctor_affiliations_doctor_hospital ON doctor_affiliations (doctor_id, hospital_id);

CREATE TABLE stop_times (
	id SERIAL NOT NULL,
	trip_id INTEGER NOT NULL,
	stop_id INTEGER NOT NULL,
	stop_sequence INTEGER NOT NULL,
	arrival_time VARCHAR(8),
	departure_time VARCHAR(8),
	pickup_type VARCHAR(24),
	drop_off_type VARCHAR(24),
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL,
	PRIMARY KEY (id),
	FOREIGN KEY(trip_id) REFERENCES bus_trips (id) ON DELETE CASCADE,
	FOREIGN KEY(stop_id) REFERENCES bus_stops (id) ON DELETE CASCADE
);

CREATE INDEX ix_stop_times_stop ON stop_times (stop_id);
CREATE INDEX ix_stop_times_stop_id ON stop_times (stop_id);
CREATE INDEX ix_stop_times_trip_id ON stop_times (trip_id);
CREATE UNIQUE INDEX uq_stop_times_trip_sequence ON stop_times (trip_id, stop_sequence);
