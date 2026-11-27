# SevaTrack AI

**AI-based public facility availability and reliability prediction system** — a B.Tech AIML
full-stack prototype with a grounded Hindi/English assistant, real OpenStreetMap directory
imports, healthcare/transport discovery and a measured ML demonstration.

> **Data disclaimer — read first.** The two data layers are deliberately separate. The 520
> facilities and 92,448 operational records used to train and demonstrate ML are **synthetic**;
> they are not real facility status or official statistics. The current local release also
> contains 5,362 real OpenStreetMap directory facilities plus 2,340 linked transport
> projections across eight Indian cities. OSM records retain source, licence and attribution,
> remain **unverified**, and never receive a forecast without operational history. No live
> vehicle tracking or government data feed is claimed.

## Current release status

The release is verified locally; this workspace was **not deployed**. Render `/health` returned
HTTP 200, but the healthcare and transport metadata endpoints returned 404, so the current live
API does not verify the new release. See [RELEASE_REPORT.md](RELEASE_REPORT.md) for evidence and
[docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) for the deployment gate.
Render's start command is plain Uvicorn and the blueprint disables auto-deploy, so a push
cannot apply a production migration. Migrations `0009`–`0016` require explicit production
approval, a verified backup and an isolated PostgreSQL rehearsal before deployment.

Highlights added in this release:

- Manual city/locality/address selection and permission-based browser geolocation for the
  Smart Citizen Assistant, with denied-permission fallback and coordinates independent of
  facility records.
- Interactive Google Street View from a selected facility or searched place, with availability
  checks, explicit no-imagery feedback and Google attribution.
- Gmail SMTP signup verification with one-time hashed links, expiry, resend/attempt throttles
  and a migration that preserves existing account access.
- Idempotent city-wise OSM imports with source registry, licences, import history, validation,
  pagination, retries/timeouts and eight-city coverage administration.
- Healthcare and transport directories with real OSM records, schedules only when imported
  from an authorised source, and an explicit live-feed-unavailable state.
- Unified search, grounded Hindi/English retrieval, owner-scoped complaint assistance and
  stored-ML-only answers without an external LLM.
- 41 application tables, Alembic revisions `0001`–`0016`, 237 backend tests and 113 frontend
  tests passed in the latest local run. The Playwright suite (including a new 320px coverage
  spec) was not run in this environment.

## What it does

- Browse and filter a register of 520 facilities (25 states, 77 districts, 10 categories).
- Predict **availability probability** for a target date by comparing Logistic Regression,
  Random Forest and XGBoost (best test ROC-AUC is served).
- Compute a configurable **reliability score** that blends uptime (40%), service continuity
  (25%), maintenance performance (20%) and complaint resolution (15%).
- Estimate **7-day failure risk** with contributing factors and a confidence score that is
  separate from the probability itself.
- Flag operational anomalies with Isolation Forest and report **data quality / freshness**.
- Citizen dashboard, facility explorer, facility detail with interactive map, AI analytics,
  and an administrator console for facility CRUD, operational records and data quality.
- **Phase 1 provenance and trust:** every facility carries a data-origin label and a
  verification status; administrators can bulk-import CSV/JSON facilities with row-level
  validation, preview and duplicate detection, then verify or reject them with an audited
  history. Imported records are never auto-verified, and synthetic demo facilities can never
  be marked verified.
- Refuse to fabricate predictions when a facility has insufficient history; the API returns a
  clear `422` message instead of a made-up number.
- **Phase 2 citizen reporting:** authenticated citizens submit condition reports against
  existing facilities with an optional private photo, receive a unique reference ID, and track
  their own reports and status timelines. Administrators manage the whole lifecycle from a
  complaint desk with validated transitions, priority, assignment, decision reasons,
  resolution details and append-only history.
- **Phase 3 private file storage:** complaint photos and administrator-uploaded facility photos
  share one validated upload pipeline (declared MIME, extension and magic bytes), are renamed
  to server-generated keys, and are served only through the API — never from a static mount.
  A storage abstraction supports local disk (development) and any S3-compatible bucket
  (production), with admin-only orphan reporting and a dry-run-by-default cleanup action.
- **Phase 4 authentication and security:** email verification and password reset with one-time
  hashed tokens, rotating refresh tokens with replay detection, immediate session invalidation
  on logout or password change, brute-force lockout, rate limiting, strong-password policy,
  role-based access control, an administrator user directory and an append-only audit log.
  Startup configuration validation refuses unsafe production settings.
- **Phase 5 geolocation and smart map:** optional browser geolocation, nearby facility search
  with straight-line distances and availability filters, marker clustering, verified versus
  unverified marker styling, synchronized list/map selection, and cached, rate-limited place
  search through a configurable geocoding provider.
- **Phase 7 notifications and delivery:** a personal feed alerts administrators to new reports,
  model activations and stored disruption records, and alerts citizens when their report
  changes status or a watched facility is updated or re-verified. A notification center adds
  pagination, per-user in-app/email preferences, muted categories and facility watches. Email
  uses an optional SMTP provider through a durable outbox with rate limits, exponential-backoff
  retries and admin processing; with no provider configured the API reports email unavailable
  and queues nothing. The admin overview adds complaint, maintenance, verification, freshness
  and prediction-staleness analytics.

## Tech stack

| Layer | Technology |
| --- | --- |
| Frontend | React 18.3, TypeScript 5.6, Vite 6.4, Tailwind CSS 3.4, React Router 7.18, Axios, Recharts, Leaflet / OpenStreetMap, Lucide |
| Backend | FastAPI 0.115, SQLAlchemy 2.0, Pydantic v2, Uvicorn, PyJWT, bcrypt |
| Database | PostgreSQL / Neon (production) with SQLite local fallback; Alembic `0001`–`0014`, 41 application tables |
| Machine learning | Pandas, NumPy, scikit-learn 1.7, XGBoost 2.1, Joblib |
| Real data | OpenStreetMap / Overpass, ODbL 1.0 attribution, Nominatim-compatible geocoding |
| Tests | Pytest (backend), Vitest + React Testing Library (frontend), Playwright desktop/mobile |

## Repository layout

```
Sevatrack Ai/
├── backend/
│   ├── app/
│   │   ├── api/routes/       # auth, facilities, predictions, dashboard, admin, admin_users, data, complaints
│   │   ├── core/             # settings, security, validation, rate limiting, constants, logging
│   │   ├── database/         # engine, session, init
│   │   ├── ml/               # feature builder, model store, served model bundle
│   │   ├── models/           # SQLAlchemy models
│   │   ├── schemas/          # Pydantic request/response models
│   │   ├── services/         # seeding, reliability, prediction, dashboard, data quality, storage, auth
│   │   ├── utils/
│   │   └── main.py
│   ├── alembic/              # revisions 0001–0014
│   ├── alembic.ini
│   ├── scripts/seed_database.py
│   ├── scripts/import_osm_cities.py
│   ├── scripts/bootstrap_admin.py
│   ├── tests/
│   ├── uploads/              # private complaint photos + facility photos (git-ignored)
│   └── requirements.txt
├── frontend/
│   ├── src/{components,pages,layouts,services,hooks,context,charts,types,utils}
│   ├── src/__tests__/
│   ├── vercel.json
│   └── package.json
├── ml/
│   ├── generate_dataset.py   # synthetic India-wide dataset generator (seed 42)
│   ├── train.py              # trains, compares models, writes bundle + metrics
│   ├── evaluate.py
│   ├── data/raw/             # committed synthetic CSVs used for seeding
│   └── evaluation/           # measured metrics and training log
├── database/schema.sql
├── docs/
├── presentation/           # editable 18-slide deck, screenshots and generators
├── RELEASE_REPORT.md
├── render.yaml
├── .env.example
└── README.md
```

## Dataset and model (measured, not estimated)

Generated by `ml/generate_dataset.py` with a fixed seed. Date range **2026-05-25 → 2026-11-20**.

| Item | Value |
| --- | --- |
| Facilities | 520 |
| States / districts / categories | 25 / 77 / 10 |
| Operational records | 92,448 |
| Maintenance records | 1,942 |
| Complaints | 6,081 |
| Bundled dataset synthetic ratio | 100% (`is_synthetic = true`, source `demo-simulation`) |
| Dataset fingerprint | `synthetic-529a7c7a342e` (SHA-256 `529a7c7a342e808c80dcb1db58c986fba2138b86c94faacf89248f113c185023`) |
| Feature rows after leak-free rolling features | 81,650 |
| Chronological split | 61,637 train / 16,416 test, 7-day purge |
| Model selection + calibration | Last 15% of the training window (9,246 rows), time-ordered |
| Model version (served) | `sevatrack-20261122-164332` |

Seeded facilities are labelled `data_origin = synthetic_demo` and `verification_status =
unverified`. The provenance migration backfills this for the bundled dataset and sets the
source name to `SevaTrack synthetic demonstration dataset (seed 42)`.

**Repository artifacts.** Two binary/large files are intentionally tracked so a fresh clone
can run without retraining or regenerating data:

| Path | Size | Why it is committed |
| --- | --- | --- |
| `backend/app/ml/models/model_bundle.joblib` | ~38 MB | Served availability/failure models; the API loads it at startup |
| `ml/data/raw/operational_records.csv` | ~5.7 MB | Raw synthetic records used for the documented seed |

Regenerate them with `python ml/generate_dataset.py` and `python ml/train.py`; the outputs
(`ml/data/processed/`, `ml/saved_models/`, candidate bundles) stay git-ignored. If these two
files grow substantially in future, move them to Git LFS (`.gitattributes`) rather than
committing larger blobs.

## Data provenance and trust

Every facility carries independent origin and verification labels:

| Field | Values | Meaning |
| --- | --- | --- |
| `data_origin` | `official`, `open_data`, `admin`, `citizen_report`, `synthetic_demo`, `other` | Where the record came from |
| `verification_status` | `unverified`, `verified`, `rejected` | Whether an administrator has reviewed it |

OSM imports additionally retain source registry ID, external OSM type/ID, source URL,
Open Database License 1.0, attribution, coordinates, city and import timestamp. The source
registry tracks licence, attribution, coverage, sync/import state and failure history. Import
runs preserve accepted, duplicate and rejected counts. OSM deduplication is idempotent on
`(data_source_id, external_id)`; imported rows are never silently overwritten or auto-verified.
Every verify/reject action writes a `facility_verification_events` row with the acting
administrator, previous status, note and timestamp. Public pages show provenance and
verification separately; unverified and synthetic records are never styled as verified.

Rules enforced by the backend:

- Imported and newly created facilities start **unverified**; the import endpoint cannot set
  a verification status.
- Duplicate detection matches normalised `(name, district, state, city)` and, when supplied
  per row, the source URL. Duplicates are skipped — existing or verified facilities are never
  overwritten.
- Synthetic demo facilities cannot be verified or rejected (`409`) and are excluded from the
  verification review queue.
- Verification endpoints are admin-only; missing or citizen tokens receive `401`/`403`.

**Availability models** (chronological test set, 2026-11-22 run; the served model is selected
by validation ROC-AUC and then calibrated):

| Model | ROC-AUC | Accuracy | Precision | Recall | F1 | Brier | ECE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Logistic Regression (raw candidate) | 0.6944 | 0.6930 | 0.7385 | 0.8405 | 0.7862 | 0.2037 | 0.0731 |
| Random Forest | 0.6895 | 0.6697 | 0.7629 | 0.7373 | 0.7499 | 0.2143 | 0.1231 |
| XGBoost | 0.6833 | 0.6548 | 0.7678 | 0.6967 | 0.7305 | 0.2197 | 0.1364 |
| **Logistic Regression (served, Platt-calibrated)** | **0.6944** | **0.6979** | **0.7119** | **0.9242** | **0.8042** | **0.1991** | **0.0321** |

**Failure-risk models** (7-day horizon, same run):

| Model | ROC-AUC | Accuracy | Precision | Recall | F1 | Brier | ECE |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Logistic Regression (raw candidate) | 0.8626 | 0.6332 | 0.9651 | 0.5564 | 0.7059 | 0.2384 | 0.2975 |
| Random Forest | 0.8503 | 0.8219 | 0.8934 | 0.8798 | 0.8865 | 0.1273 | 0.0816 |
| XGBoost | 0.8429 | 0.7753 | 0.9184 | 0.7858 | 0.8469 | 0.1494 | 0.1376 |
| **Logistic Regression (served, Platt-calibrated)** | **0.8626** | **0.8292** | **0.9055** | **0.8755** | **0.8902** | **0.1182** | **0.0558** |

**Naive baselines on the same test split** (reported in the analytics API, not served):

| Target | Baseline | ROC-AUC | Brier | ECE |
| --- | --- | --- | --- | --- |
| Availability | Training prevalence | 0.5000 | 0.2231 | 0.0504 |
| Availability | 7-day uptime ≥ 20 h rule | 0.6133 | 0.3384 | 0.3384 |
| Failure risk | Training prevalence | 0.5000 | 0.1695 | 0.0650 |
| Failure risk | 7-day downtime > 2 h rule | 0.6744 | 0.2125 | 0.2125 |

No leakage: features for a prediction date use only records strictly before that date, the
test window starts after a 7-day purge, and model selection plus Platt calibration use only a
time-ordered tail of the training window. The availability task is genuinely difficult
(ROC-AUC ≈ 0.69) and is reported as measured.
Model selection used ROC-AUC, which is why Logistic Regression is served even though Random
Forest has better calibration/F1 on the failure task. Full details:
`ml/evaluation/report.md`, `ml/evaluation/model_metrics.json`, `ml/evaluation/train_log.txt`.

## Citizen reporting and complaint workflow (Phase 2)

Citizen reports are a separate domain from the seeded historical `complaints` table used by
the ML features; the Phase 1 schema and the synthetic complaint records are untouched.

| Item | Behaviour |
| --- | --- |
| Categories | `unavailable`, `damaged`, `cleanliness_issue`, `maintenance_required`, `safety_concern`, `other` |
| Statuses | `submitted`, `under_review`, `approved`, `rejected`, `assigned`, `in_progress`, `resolved`, `closed` |
| Transitions | `submitted → under_review / rejected`; `under_review → approved / rejected`; `approved → assigned / in_progress`; `assigned → in_progress`; `in_progress → resolved`; `resolved → closed`; `rejected` and `closed` are terminal |
| Priority | `low`, `medium`, `high`, `critical` (set by an administrator) |
| Attachments | Up to 3 per report; JPEG/PNG/WebP up to 5 MB each, validated by declared MIME, extension **and** magic bytes |
| Rate limits | 5 reports per hour and 10 per day per citizen (database-backed) |
| Reference ID | Server-generated `ST-YYYYMMDD-XXXXXX` with a database unique constraint |

Every workflow change is a single transaction: the status/priority/assignment update, the
append-only `complaint_status_events` row(s) and any decision/resolution text are committed
together or rolled back. Rejection requires a decision reason, resolution requires resolution
details, and moving to `assigned` requires an assignee. Once `rejected` or `closed`, the
complaint is read-only and further workflow calls return `409`.

Attachments are written under `backend/uploads/complaints` (git-ignored, never a static
mount) with UUID filenames and streamed only through authenticated endpoints. Citizens can
access only their own complaints and files (other IDs return `404`); administrators can view
all complaints from the complaint desk. The citizen UI never offers a status control.

## Private file storage (Phase 3)

All uploads pass one shared validator: the declared MIME type must be JPEG, PNG or WebP, the
file extension must match that type, the stored bytes must match the declared type's magic
bytes, and the configured size limit applies. Files are renamed to UUID keys and written
atomically; client filenames are never used as paths.

| Item | Behaviour |
| --- | --- |
| Complaint photos | Up to 3 per report, 5 MB each, private; only the owner or an admin can stream them |
| Facility photos | Up to 8 per facility, 5 MB each, uploaded by administrators, visible on the public facility page |
| Deletion | Citizens may remove their own complaint photos only while `submitted` / `under_review`; admins may always remove them until the report is terminal. Facility photos are admin-only. Deletions are recorded as `attachment_removed` events. |
| Storage backends | `STORAGE_BACKEND=local` writes under `STORAGE_LOCAL_DIR` (complaint photos keep using `COMPLAINTS_UPLOAD_DIR`); `STORAGE_BACKEND=s3` uses any S3-compatible bucket via boto3 |
| Orphan cleanup | `GET /admin/storage/orphans` reports stale files with no database row plus missing-file drift; `POST /admin/storage/cleanup` deletes only files past `ORPHAN_GRACE_HOURS`, and is a dry run unless `dry_run=false` |

Facility photos are stored as metadata in `facility_images` (the bytes stay in the storage
backend) and served from `GET /facilities/{id}/images/{image_id}/content` with
`X-Content-Type-Options: nosniff`, a private no-store cache policy and an inline
`Content-Disposition`. No upload directory is mounted as static content, and every key is
re-validated against traversal (`..`, absolute paths, NUL bytes) before it touches disk or the
bucket.

For production object storage set, at minimum:

```bash
STORAGE_BACKEND=s3
STORAGE_S3_BUCKET=your-bucket
STORAGE_S3_REGION=auto            # depends on the provider
STORAGE_S3_ENDPOINT_URL=...       # R2/MinIO/B2; omit for AWS S3
STORAGE_S3_ACCESS_KEY_ID=...
STORAGE_S3_SECRET_ACCESS_KEY=...
STORAGE_S3_PREFIX=sevatrack
```

Leaving `STORAGE_BACKEND=local` on an ephemeral host (Render free/starter plans) loses
uploaded files on redeploy. Use S3-compatible storage or an attached persistent disk for a
real deployment.

## Authentication and production security (Phase 4)

Authentication is bearer-token based and never relies on cookies, so CSRF tokens are not
required: the browser holds no ambient credential, and every authenticated request must carry
`Authorization: Bearer <access token>` explicitly. CORS remains an explicit origin allowlist.

| Control | Implementation |
| --- | --- |
| Passwords | bcrypt hashes only; configurable minimum length (`PASSWORD_MIN_LENGTH`, default 10) with an upper/lowercase/digit requirement; new-password checks on register, reset and change |
| Access tokens | HS256 JWT, 60 minute default, carrying `sub`, `role`, `ver`, `typ`, `jti`, `iat`, `exp` |
| Refresh tokens | Opaque `rt_…` values stored as SHA-256 hashes, rotated on every refresh, grouped in families; replaying a rotated token revokes the whole family |
| Session invalidation | Logout revokes the refresh family and bumps `users.token_version`, so existing access tokens are rejected immediately |
| Password reset | One-time `st_…` token, SHA-256 hashed, single use, 30 minute expiry; confirming a reset revokes all refresh tokens and bumps `token_version` |
| Email verification | One-time hashed token (24 h); required for new production accounts; bounded resends and verification attempts |
| Brute force | Failed-login window counter with temporary lockout (`LOGIN_MAX_ATTEMPTS`, `LOGIN_WINDOW_MINUTES`, `LOGIN_LOCKOUT_MINUTES`); an administrator can unlock immediately |
| Rate limiting | In-process sliding window: a general API budget plus a stricter `/auth/*` budget, returning `429` with `Retry-After` and `X-RateLimit-*` headers |
| RBAC | Role checks on every administrator router; role changes bump the target's `token_version`; administrators cannot change their own role or lock/disable themselves |
| Audit log | Append-only `audit_logs` for authentication, account and verification events, readable only by administrators through `/admin/audit-logs` |
| Startup validation | `validate_environment()` rejects unsafe production settings (default/short `SECRET_KEY`, weak admin password, wildcard CORS, SQLite in production, disabled rate limiting, incomplete S3 config) and warns about risky ones |
| Dev/prod separation | Interactive docs can be disabled (`ENABLE_API_DOCS`); one-time tokens are returned in API responses only when `ENVIRONMENT` is development **and** `EXPOSE_AUTH_TOKENS=true` |

Signup verification links are sent through the configured SMTP provider. Production refuses
to start unless `REQUIRE_EMAIL_VERIFICATION=true` and SMTP is configured. Tokens are hashed,
single-use and expire; per-account resend and per-IP verification limits apply. Existing users
are marked verified by migration `0014_legacy_email_verification` so the change does not lock
out accounts already in the database. In development only, tokens may be returned when SMTP is
not configured. Password reset remains a separate development-token flow and must not be
advertised as email-delivered until a reset-email delivery flow is configured.
Password-reset requests always return the same message whether or not the address exists.

Administrators manage accounts and review the audit trail at `/admin/users`: search and filter
by role/status, promote or demote, enable or disable accounts, and inspect audit events with
action filtering. Login lockouts can be cleared from the same screen.

## Geolocation and smart map (Phase 5)

The map keeps its existing risk-coloured markers and adds location-aware browsing:

| Capability | Behaviour |
| --- | --- |
| Browser location | Requested only when the user presses "Use my location"; a distinct blue marker shows the approximate position for that page session and is never sent to the API or stored |
| Nearby search | `GET /facilities/nearby` returns facilities within a 5–500 km radius, nearest first, with `distance_km` computed by the haversine formula from stored coordinates |
| Filters | Nearby results honour category and predicted-availability filters (≥ 50% is `available`, < 50% is `unavailable`, and records without a prediction are `unknown`); the main map/list filters add the same availability options |
| Geocoding | `GET /geo/search` proxies a configurable Nominatim-compatible provider. Results are cached in memory for `GEOCODING_CACHE_TTL_SECONDS`, outbound calls are serialised to at least one per second, per-client searches are limited to `GEOCODING_RATE_LIMIT_PER_MINUTE`, and the `User-Agent` is configurable and validated at startup |
| Markers | Verified records carry a solid teal ring; unverified/rejected records carry a dashed ring. Low zoom levels group nearby markers into count clusters; zooming in or choosing a facility in the cluster popup selects it |
| Selection sync | Choosing a list item or nearby result flies the map to the facility and highlights both views; clicking a map marker highlights and scrolls to its list entry; the selected card shows distance, availability and reliability |
| Missing coordinates | Facilities without valid coordinates stay in the list but are omitted from the map, with a visible count |
| Privacy/accuracy | Distances are straight-line estimates, not travel routes; the map shows predictions, never live operational status, and facility locations are never inferred from names |

Map tiles default to OpenStreetMap and can be pointed at another documented provider with
`VITE_MAP_TILE_URL`, `VITE_MAP_TILE_ATTRIBUTION` and `VITE_MAP_PROVIDER_LABEL`. Browser
permission denial, unsupported geolocation and provider failures all render explicit messages
instead of silently failing.

Selecting a facility or searched place also offers Google Street View. The app checks Google
Street View imagery availability before constructing its interactive panorama; unavailable
locations show an explicit message. Coverage is provider-dependent and is not guaranteed in
every Indian city. Configure `VITE_GOOGLE_MAPS_API_KEY` in the frontend build environment,
enable the Maps JavaScript API and billing in Google Cloud, and restrict the browser key to the
deployed HTTP referrers and API. Google Maps supplies its attribution inside the panorama.
Mapillary was reviewed as a possible alternative; its current API requires an access token and
has separate usage/licensing terms, so the app does not silently substitute Mapillary imagery.

## Smart Citizen Assistant and real public data

The assistant is deterministic Hindi/English retrieval over the existing database and stored ML
snapshots. It does not call an external LLM, invent coordinates, expose another citizen's
complaints, or turn sparse imported records into forecasts.

| Capability | Behaviour |
| --- | --- |
| Place selection | Manual city, locality or address search through the same Nominatim-compatible geocoder used by the map; results may be selected without a matching facility |
| Browser location | Requested only after the user presses “Use my location”; denied/unsupported permission leaves manual search available |
| Nearby answers | Coordinates, radius and transport mode are sent explicitly; empty facility results are distinct from geocoding failure |
| Grounding | Healthcare, transport, complaint and prediction answers come from scoped service queries and include source links/disclaimers |
| Complaint privacy | Complaint answers require the owner unless an administrator is authenticated |
| Honest ML | Only stored model snapshots are described; no operational history means an explicit refusal, not a number |

### Verified OSM coverage

The local eight-city database contains 5,362 OSM directory facilities and 2,340 transport
projections. All are `open_data` / `unverified`.

| City | Facilities | City | Facilities |
| --- | ---: | --- | ---: |
| Bengaluru | 1,683 | Kolkata | 338 |
| Chennai | 887 | Lucknow | 201 |
| Delhi | 291 | Mumbai | 503 |
| Hyderabad | 640 | Pune | 819 |

Categories include hospitals, clinics, schools, colleges, universities, police and fire stations,
government offices, public toilets, drinking water, shelters, community centres, parking,
railway stations, metro stations, bus stops and bus routes. Transport tables additionally hold
492 bus routes, 1,950 route-stop links and 48 railway stations. OSM route relations provide
route identity and member stops, **not fabricated timetables**. GTFS and railway schedule/live
imports require an explicitly authorised source; without one the UI reports live tracking as
unavailable.

OSM data is licensed under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/)
and attributed to © OpenStreetMap contributors. Use a descriptive User-Agent and follow the
[OSM copyright and API usage policies](https://www.openstreetmap.org/copyright). The importer
supports bounded city extracts, preview, validation, retries/timeouts and idempotent commits.
The release CLI refuses non-SQLite targets and only writes a disposable local database:

```bash
python backend/scripts/import_osm_cities.py \
  --database backend/scripts/disposable-osm.sqlite \
  --cities Lucknow Delhi Mumbai Pune Bengaluru Hyderabad Chennai Kolkata \
  --commit
```

Admin screens at `/admin/sources`, `/admin/healthcare` and `/admin/transport` expose source
licensing, city coverage, category counts, failures, import history and verification state.

## AI/ML lifecycle (Phase 6)

**Data audit and versions.** Before training, `app/ml/dataset.py` validates every raw CSV:
required columns, unique facility ids, coordinate ranges, references to unknown facilities,
parseable dates, 0–24 hour uptime/downtime, 0–1 utilisation, duplicate facility-day records,
non-negative maintenance/resolution durations and non-null statuses. Validation errors abort
training with row-level messages; warnings are recorded. The raw files are fingerprinted with
SHA-256 in a fixed order and summarised as `synthetic-<12hex>`; the same fingerprint, row
counts, date range and synthetic ratio are embedded in both the candidate bundle and its
metrics JSON. Training reads only `ml/data/raw`; live citizen complaints and imported
facilities are never mixed into the training set, and the separation note is stored with each
model version.

**Leakage-safe splits.** Rolling features only look backwards from each `as_of_date` and
labels are forward-shifted. The outer split is chronological 80/20 with a 7-day purge. Within
the training window, the last 15% (time-ordered) is used to choose the candidate by ROC-AUC
and to fit Platt scaling; the test window is used once for the reported metrics. No test label
influences selection or calibration.

**Evaluation.** `app/ml/evaluation.py` computes ROC-AUC, accuracy, precision, recall, F1,
Brier score, log loss, MAE, RMSE, positive rate and expected calibration error (10-bin ECE),
plus a calibration table. Metrics also include the two naive baselines shown above. The
analytics API returns candidate scores, the calibrated served metrics and baselines; the UI
marks the selected engine and baseline rows and shows ECE.

**Controlled retraining and registry.** `python ml/train.py` writes a candidate to
`backend/app/ml/models/candidates/<version>/` and never overwrites the served bundle. An
administrator then registers, approves and activates it through the registry:

```bash
python ml/train.py                                  # validate data, train, write candidate
# POST /api/v1/admin/ml/candidates/register         # default: newest candidate
# POST /api/v1/admin/ml/registry/{id}/approve
# POST /api/v1/admin/ml/registry/{id}/activate      # atomic copy + hot reload
```

`model_registry` stores version, status (`candidate` → `approved` → `active`, or `rejected`),
dataset version/fingerprint, trained time, artifact path, full metrics, approver and
timestamps. Only one entry is active. Activation validates that the artifact is a readable
SevaTrack bundle, copies it atomically, marks other entries inactive and reloads the model;
on failure the previous bundle, metrics and registry state are restored. Unapproved,
rejected, duplicate and missing-artifact transitions return `409`/`404`. All registry actions
are admin-only and recorded through the audit middleware; a rejected candidate cannot be
approved. `python ml/train.py --promote` remains available for offline recovery, but the
API workflow is the documented path.

**Monitoring and staleness.** `GET /api/v1/ml/status` (public) reports the served version,
registry status, model age against `MODEL_STALENESS_DAYS` (default 30), dataset fingerprint,
calibrated metrics per target, anomaly flag rates, prediction coverage (distinct facilities
with snapshots vs total facilities), the latest snapshot time and how many facilities have
snapshots older than `PREDICTION_STALENESS_DAYS` (default 7). Coverage uses one latest
prediction per facility, not raw snapshot counts.

**Explanations and fallbacks.** Failure-risk responses now include `anomaly_score`,
`is_anomaly` and up to four `anomaly_factors` ranked by standardised deviation from the
training baseline, alongside the existing model-specific contributing factors.
`predictions.anomaly_factors` persists the explanation with each snapshot. If an artifact or
feature vector is unusable the existing `503`/`422` behaviour is preserved; probability
outputs remain on the stored 0–100 scale and response fields are additive only. A calibration
split that is too small is skipped with a warning rather than producing an untrustworthy
calibrator.

**Limitations.** Metrics describe the synthetic demonstration dataset; they are not claims
about real facilities. Platt scaling improves probability reliability but cannot fix weak
discrimination (availability ROC-AUC ≈ 0.69). The registry does not manage object-storage
replication, and a multi-instance deployment must call activation on each instance (or restart
with the promoted bundle) because reload is in-process.

## Notifications and email delivery (Phase 7)

Notifications are personal and persisted. Each recipient gets their own row (`notifications`)
with category, event, title, message, optional deep link, JSON payload and read state. The feed
is written after the source transaction commits, so a notification failure is logged but never
rolls back a complaint, facility or model change.

- **Citizens** are notified when an administrator moves their report to a new status or adds a
  workflow note, when a facility they watch is updated, and when an administrator changes its
  verification status.
- **Administrators** are notified when a citizen submits a report, when another administrator
  activates a model version, and when an administrator stores an operational record with a
  partial/down status or at least four hours of downtime. The acting administrator is excluded
  from self-notifications. Disruption alerts are based on stored records, not a live status
  check.
- `GET /notifications` returns the caller's paginated feed (optionally unread only),
  `GET /notifications/unread-count` the badge value, `POST /notifications/{id}/read` marks one
  item and `POST /notifications/read-all` clears the unread state. All endpoints require
  authentication and are scoped to the current user.
- The notification center (`/notifications`) shows the feed with filters and pagination,
  preferences, and the watched-facility list. The header bell polls the unread count every 45
  seconds and links into the center.
- **Preferences** (`GET`/`PATCH /notifications/preferences`): in-app toggle, email opt-in and
  muted categories (`complaint`, `facility`, `service`, `model`, `system`).
- **Watches** (`GET/POST/DELETE /facilities/{id}/watch`, `GET /notifications/watches`) subscribe
  a user to facility update and verification-change alerts. Watch rows cascade with the user
  and facility.
- **Rate limits** prevent notification abuse: `NOTIFICATION_RATE_LIMIT_PER_HOUR` (all in-app
  notifications), `NOTIFICATION_CATEGORY_RATE_LIMIT_PER_HOUR` (per category) and
  `NOTIFICATION_EMAIL_RATE_LIMIT_PER_HOUR` (queued emails). Limits are enforced against the
  persisted notification/outbox history.
- **Email delivery** uses an SMTP provider configured through environment variables. Email is
  queued only when `EMAIL_PROVIDER=smtp` with valid host/from settings, the user opted in, and
  their email address is verified. With `EMAIL_PROVIDER=none` no outbox rows are created and the
  preferences API reports `email_available: false`; the application never claims delivery.
- The `email_outbox` table stores pending/sent/failed messages with attempts, the last error and
  a next-attempt time. Processing applies exponential backoff
  (`EMAIL_RETRY_BASE_SECONDS * 2^(attempts-1)`) up to `EMAIL_OUTBOX_MAX_ATTEMPTS`, then marks
  the message failed. Administrators can inspect the queue and process or retry it from the
  console or through `GET /admin/notifications/email/status`,
  `POST /admin/notifications/email/process` and `POST /admin/notifications/email/retry`.
- Delivery is best effort: a failed email never fails the originating request. SMS and push are
  not implemented.
- Administrator analytics at `GET /admin/operations-summary` (shown on the admin overview)
  summarise pending complaints, 30-day maintenance activity and downtime, verification status,
  data freshness buckets and prediction risk/staleness.

## Local setup

Prerequisites: Python 3.11+ (tested on 3.12), Node.js 18+ (tested on 24), npm.

```bash
# 1. Python environment (from the repository root)
python -m venv .venv
# Windows: .venv\Scripts\activate     macOS/Linux: source .venv/bin/activate
pip install -r backend/requirements.txt

# 2. Configuration
cp .env.example .env                 # optional locally; SQLite is the default
cp frontend/.env.example frontend/.env

# 3. Dataset + models (already committed, regenerate only if needed)
python ml/generate_dataset.py
python ml/train.py                   # writes a versioned candidate, does not overwrite the served bundle
python ml/train.py --promote         # offline shortcut: copy the candidate into service without registry approval
# Preferred: register → approve → activate through /api/v1/admin/ml (see Phase 6)

# 4. Database (create schema, seed synthetic data, generate initial predictions)
python backend/scripts/seed_database.py --generate

# 5. Backend
cd backend
uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
# Swagger UI: http://127.0.0.1:8000/docs

# 6. Frontend (new terminal)
cd frontend
npm install
npm run dev                          # http://127.0.0.1:5173
```

Set `ADMIN_EMAIL` and a strong runtime-only `ADMIN_PASSWORD` before creating the local
administrator. Do not commit or share the password. Citizen accounts can be created on
`/register`.

Development email configuration (production requires SMTP and verification):

```bash
EMAIL_PROVIDER=none                    # none | smtp
REQUIRE_EMAIL_VERIFICATION=false       # production must set true
APP_PUBLIC_URL=http://localhost:5173   # base for absolute links in emails
SMTP_HOST=smtp.gmail.com               # Gmail submission service
SMTP_PORT=587
SMTP_USERNAME=you@gmail.com
SMTP_PASSWORD=                         # Google App Password; never your account password
SMTP_FROM_EMAIL=you@gmail.com
SMTP_FROM_NAME=SevaTrack AI
SMTP_USE_TLS=true                      # STARTTLS (implicit TLS with SMTP_USE_SSL is not implemented)
SMTP_TIMEOUT_SECONDS=10
EMAIL_VERIFICATION_MAX_REQUESTS_PER_HOUR=5
EMAIL_VERIFICATION_RATE_LIMIT_PER_MINUTE=6
EMAIL_OUTBOX_MAX_ATTEMPTS=3
EMAIL_OUTBOX_BATCH_SIZE=20
EMAIL_RETRY_BASE_SECONDS=300
NOTIFICATION_RATE_LIMIT_PER_HOUR=60
NOTIFICATION_CATEGORY_RATE_LIMIT_PER_HOUR=20
NOTIFICATION_EMAIL_RATE_LIMIT_PER_HOUR=10
```

With `EMAIL_PROVIDER=none` no email rows are queued, and the preferences API reports email as
unavailable. Gmail requires two-step verification and a Google App Password. Store the App
Password as `SMTP_PASSWORD` in the deployment secret manager; never use the normal Google
account password or commit SMTP credentials.

### Database migrations

```bash
cd backend
alembic upgrade head                 # apply schema to DATABASE_URL
alembic revision --autogenerate -m "change description"
```

`init_db()` also creates missing tables at startup for convenience; migrations remain the
authoritative path for production databases.

The current migration chain is `0001_initial_schema` through `0016_auth_token_delivery`.
The real-data release adds `0009_data_sources`, `0010_photo_provenance`, `0011_healthcare`,
`0012_transport`, `0013_transport_provenance`, `0014_legacy_email_verification`,
`0015_facility_locality` and `0016_auth_token_delivery`; the schema has 41 application tables.
A fresh disposable SQLite upgrade to head has been executed successfully.

**Never use `alembic stamp` to bypass an unknown or partial schema.** If `alembic current`
does not match the verified schema, stop and inspect it. Production migrations `0009`–`0016`
are not authorised yet: take and verify a backup, rehearse on an isolated PostgreSQL branch,
review every revision and obtain explicit approval before running `alembic upgrade head`.
Render's start command does not apply migrations. See `RELEASE_REPORT.md` for the exact
migration plan and the previously observed empty production `data_sources` table.

The original provenance migration adds the facility provenance columns,
`facility_verification_events` and the unique operational-record index. It aborts without
deleting anything if existing operational records contain duplicate `(facility_id, recorded_at)`
pairs. On SQLite the `verified_by` foreign key is enforced by the application rather than
`ALTER TABLE`; PostgreSQL receives the full foreign key.

Phase 2 is revision `0003_citizen_complaints`. It creates `citizen_complaints`,
`complaint_attachments` and `complaint_status_events` with indexes and foreign keys. The
migration is idempotent because `init_db()` may already have created the tables on a local
SQLite database, so running `alembic upgrade head` is safe in both cases.

Phase 3 is revision `0004_facility_images`. It adds the `facility_images` metadata table
(unique storage key, facility cascade delete, uploader set-null) and is likewise skipped when
the table already exists.

Phase 4 is revision `0005_auth_security`. It adds the user security columns
(`email_verified_at`, `last_login_at`, `failed_login_attempts`, `locked_until`, `disabled_at`,
`token_version`) and creates `auth_tokens`, `refresh_tokens`, `login_attempts` and
`audit_logs` with their indexes. Existing rows default to zero failed attempts and token
version 0, so current sessions keep working until the user acts. The migration checks for
existing columns/tables before adding them, so it is safe on databases that were created with
`init_db()`.

Phase 6 is revision `0006_ml_lifecycle`. It adds `predictions.anomaly_factors` (JSON, nullable)
and creates `model_registry` with a unique `version`, status/active indexes and an
`approved_by_id` foreign key to `users` (`SET NULL` on delete). Both additions are guarded by
existence checks, and the downgrade only drops the new column/table, so existing prediction
snapshots and users are preserved.

Phase 7 is revisions `0007_notifications` and `0008_notification_delivery`. The first creates
`notifications` with a user cascade delete, read-state and feed indexes. The second adds
`notification_preferences`, `email_outbox` (with status/next-attempt and user/created indexes)
and `facility_watches` (unique per user and facility). Both are skipped when their tables
already exist (for example after `init_db()`), and the downgrades drop only the new tables.

## API overview

Base path `/api/v1`. Interactive docs at `/docs` (can be disabled with `ENABLE_API_DOCS=false`),
health at `/health` (outside the prefix).

| Method | Path | Purpose |
| --- | --- | --- |
| POST | `/auth/register` | Register a citizen and return access/refresh tokens |
| POST | `/auth/login` | Email + password sign-in (lockout aware) |
| POST | `/auth/refresh` | Rotate a refresh token and issue a new access token |
| POST | `/auth/logout` | Revoke the refresh family and invalidate access tokens |
| POST | `/auth/verify-email/request` | Request a verification link (authenticated) |
| POST | `/auth/verify-email/confirm` | Confirm an email verification token |
| POST | `/auth/password-reset/request` | Request a reset link (non-enumerating) |
| POST | `/auth/password-reset/confirm` | Consume a reset token and set a new password |
| POST | `/auth/change-password` | Change the password and rotate the session |
| GET | `/auth/me` | Current user profile |
| GET | `/facilities/nearby` | Facilities within a radius of a point, nearest first with `distance_km` |
| GET | `/geo/search` | Cached, rate-limited forward geocoding through the configured provider |
| POST | `/assistant/query` | Grounded Hindi/English answer using optional coordinates, radius, mode and authentication |
| GET | `/search` | Unified paginated facilities, doctors, routes and trains search with provenance |
| GET | `/healthcare/meta` | Directory counts, disclaimers and data state |
| GET | `/healthcare/hospitals` | Paginated hospital directory |
| GET | `/healthcare/doctors` | Paginated doctor directory |
| GET | `/transport/meta` | Schedule/live-feed availability and disclaimers |
| GET | `/transport/routes` | Bus/metro routes and source links |
| GET | `/transport/stops` | Stops filtered by `mode=bus|metro` |
| GET | `/transport/stations` | Railway station directory |
| GET | `/admin/data-sources` | Source licensing, coverage and synchronization state (admin) |
| GET | `/admin/import-runs` | Paginated import history with counts/failures (admin) |
| GET | `/facilities` | Paginated list; search, state, district, type, verification status, data origin, sort filters |
| GET | `/facilities/meta/filters` | Available filter values, including verification and origin counts |
| GET | `/facilities/{id}` | Detail with latest snapshot and verification history |
| GET | `/facilities/{id}/history` | Operational, maintenance, complaint and prediction history |
| POST | `/facilities` | Create (admin) — starts unverified |
| PUT | `/facilities/{id}` | Update (admin) |
| DELETE | `/facilities/{id}` | Delete with cascading records (admin) |
| POST | `/facilities/{id}/records` | Add an administrator-entered daily record (admin, duplicate-date guarded) |
| GET | `/facilities/{id}/records` | Recent operational records |
| GET | `/facilities/{id}/images` | Public list of facility photo metadata |
| POST | `/facilities/{id}/images` | Upload a facility photo (admin, multipart, max 8) |
| GET | `/facilities/{id}/images/{image_id}/content` | Stream a facility photo |
| DELETE | `/facilities/{id}/images/{image_id}` | Delete a facility photo (admin) |
| GET | `/facilities/{id}/watch` | Whether the caller watches this facility |
| POST | `/facilities/{id}/watch` | Watch a facility for update/verification alerts |
| DELETE | `/facilities/{id}/watch` | Stop watching a facility |
| POST | `/admin/facilities/import/preview` | Validate a CSV/JSON upload and return row-level preview (admin) |
| POST | `/admin/facilities/import` | Commit accepted import rows as unverified facilities (admin) |
| GET | `/admin/facilities/review` | Verification queue; excludes synthetic demo facilities (admin) |
| POST | `/admin/facilities/{id}/verification` | Verify or reject a facility with an optional/required note (admin) |
| GET | `/admin/facilities/{id}/verification-history` | Administrator decisions, newest first (admin) |
| GET | `/admin/provenance/options` | Allowed `data_origin` and `verification_status` values (admin) |
| GET | `/complaints/meta` | Categories, statuses, priorities, attachment limits and rate limits |
| POST | `/complaints` | Submit a citizen report (multipart form + optional photos) |
| GET | `/complaints/mine` | Paginated list of the caller's own reports |
| GET | `/complaints/mine/{id}` | Own report detail with timeline and administrator response |
| GET | `/complaints/mine/{id}/attachments/{attachment_id}` | Stream an own attachment privately |
| DELETE | `/complaints/mine/{id}/attachments/{attachment_id}` | Remove an own attachment before review |
| GET | `/admin/complaints/meta` | Queue counts, workflow transitions and administrator list (admin) |
| GET | `/admin/complaints` | Filter all reports by search, status, category and priority (admin) |
| GET | `/admin/complaints/{id}` | Full report detail, attachments and append-only history (admin) |
| PATCH | `/admin/complaints/{id}` | Transactional status/priority/assignment/decision/resolution update (admin) |
| GET | `/admin/complaints/{id}/attachments/{attachment_id}` | Stream any attachment privately (admin) |
| DELETE | `/admin/complaints/{id}/attachments/{attachment_id}` | Remove any attachment on a non-terminal report (admin) |
| GET | `/admin/storage/orphans` | Report orphaned uploads and missing files (admin) |
| POST | `/admin/storage/cleanup` | Delete orphaned uploads past the grace period; dry run by default (admin) |
| GET | `/admin/users` | Paginated accounts with search, role and status filters (admin) |
| PATCH | `/admin/users/{id}` | Change role or enable/disable an account; administrators cannot modify themselves (admin) |
| GET | `/admin/users/meta/options` | Allowed roles and account statuses (admin) |
| GET | `/admin/audit-logs` | Paginated audit trail with search, action and actor filters (admin) |
| GET | `/admin/audit-logs/meta/actions` | Distinct audit actions with counts (admin) |
| POST | `/predictions/availability` | On-demand availability prediction |
| POST | `/predictions/reliability` | On-demand reliability score |
| POST | `/predictions/failure-risk` | On-demand failure risk with factors |
| GET | `/predictions/{facility_id}` | Stored snapshot history |
| GET | `/dashboard/summary` | Citizen dashboard aggregates |
| GET | `/dashboard/analytics` | Distributions, categories, model metrics, trend |
| GET | `/admin/risks` | High-risk facilities (admin) |
| POST | `/admin/predictions/refresh` | Regenerate snapshots (admin) |
| GET | `/data/quality` | Per-facility data quality and freshness |
| GET | `/data/statistics` | Dataset statistics |
| GET | `/ml/status` | Served model version, dataset fingerprint, calibrated metrics, staleness and prediction coverage |
| GET | `/admin/ml/registry` | Model registry entries and statuses (admin) |
| POST | `/admin/ml/candidates/register` | Register the newest trained candidate; no activation (admin) |
| POST | `/admin/ml/registry/{id}/approve` | Approve a candidate for activation, with notes (admin) |
| POST | `/admin/ml/registry/{id}/reject` | Reject a non-active candidate (admin) |
| POST | `/admin/ml/registry/{id}/activate` | Atomically serve an approved candidate and hot reload models (admin) |
| GET | `/notifications` | Caller's notification feed; paginated, optional `unread_only` |
| GET | `/notifications/unread-count` | Unread count for the header badge |
| POST | `/notifications/{id}/read` | Mark one of the caller's notifications read |
| POST | `/notifications/read-all` | Mark all of the caller's notifications read |
| GET | `/notifications/preferences` | Delivery preferences and email availability for the caller |
| PATCH | `/notifications/preferences` | Update in-app/email opt-in and muted categories |
| GET | `/notifications/watches` | Facilities the caller watches |
| GET | `/admin/operations-summary` | Complaints, maintenance, verification, freshness and prediction analytics (admin) |
| GET | `/admin/notifications/email/status` | SMTP configuration, outbox counts and recent messages (admin) |
| POST | `/admin/notifications/email/process` | Deliver due pending emails (admin) |
| POST | `/admin/notifications/email/retry` | Requeue failed emails and optionally process them (admin) |

Errors use FastAPI's `detail` shape (validation errors also include an `errors` array).
JWT is sent as `Authorization: Bearer <token>`; admin-only routes require the `admin` role.

## Tests (locally executed)

```bash
cd backend && pytest                 # latest: 237 passed
cd frontend && npm test              # latest: 113 passed
cd frontend && npm run build         # tsc + vite production build

# Browser E2E: start the backend on :8000 with a seeded DB and the frontend on :5173,
# then run against that pair (or override E2E_BASE_URL / E2E_API_URL).
# The administrator password is supplied at run time; nothing is committed to the repo.
cd frontend && npx playwright install chromium
cd frontend && E2E_ADMIN_PASSWORD='<seeded admin password>' npm run test:e2e
```

Latest unit/build results on 2026-11-25:

- Backend: **237 passed** (auth/RBAC, facilities CRUD + duplicate record guard, predictions,
  dashboard, admin risks, data quality/statistics, health/OpenAPI; Phase 1: CSV/JSON
  validation, duplicate detection, import permissions, provenance preservation, verification
  workflow/history, synthetic verify guard, unauthorized verification attempts,
  operational-record unique constraint; Phase 2: submission, ownership restrictions, admin
  permissions, transition rules, terminal read-only states, attachment validation and private
  access, invalid input, rate limits and database persistence; Phase 3: facility photo upload,
  validation, size/count limits, public streaming, admin-only mutation, attachment deletion
  rules, storage key traversal rejection, orphan dry-run/cleanup and missing-file reporting;
  Phase 4: weak-password rejection, lockout and administrator unlock, refresh rotation with
  replay detection, logout invalidation, single-use password reset and session revocation,
  non-enumerating reset responses, email verification gating, stale-token-version and bad
  signature rejection, administrator user management with self-protection, audit log access
  control, auth rate limiting and environment validation; Phase 5: haversine distance
  correctness, nearby radius/ordering/category/availability filters (percent-scale threshold),
  coordinate validation, provider result parsing, geocode cache hits, provider failure mapping,
  disabled-search handling, geocode rate limiting and geocoding environment validation;
  Phase 6: dataset schema/range/reference/duplicate validation and stable fingerprinting,
  hand-computed precision/recall/MAE/RMSE/ECE checks, single-class AUC fallback, anomaly
  deviation ranking, registry RBAC and audit trail, register → approve → activate with atomic
  artifact copy and model reload, duplicate registration and unapproved/rejected activation
  conflicts, stale-model flagging, missing-candidate handling, and anomaly fields persisted on
  failure-risk snapshots; Phase 7: authentication required for the feed, complaint submission
  notifies administrators only, status changes and note-only updates notify the reporting
  citizen with deep links, and per-user scoping, unread counts, idempotent mark-read and
  mark-all-read; Phase 7 delivery adds preference defaults/validation/muting, in-app rate
  limiting, facility watch endpoints and listing, facility-update and verification-change
  alerts with actor exclusion, stored disruption alerts, no-email-without-provider semantics,
  outbox queue/send/failure/exponential-backoff/retry, and the admin operations summary with
  citizen access denied).
- Frontend: **113 passed** across 25 test files (includes Gmail-verification flows, Street View
  imagery availability/unavailable states and panorama cleanup; Phase 4 adds forgot-password, reset and verify
  flows, administrator user management with self-protection, audit tab and refresh-token
  storage behaviour; Phase 5 adds availability filtering, denied-permission handling, nearby
  distances, place search and focus, marker/list selection sync, missing-coordinate handling
  and distance/availability utilities; Phase 7 adds the notification bell, unread badge,
  mark-read on selection, mark-all and the empty state, plus the notification center with
  pagination, preference saving, email-unavailable messaging, watched-facility unwatching,
  facility watch subscription from the detail page, and the admin operations/email panels
  including honest unconfigured-provider state and outbox processing).
- Browser E2E: the earlier **11-test** Playwright run and **44-route** audit passed before the
  final email/Street View changes; they were not rerun. A 320px coverage-page overflow test was
  added to `frontend/e2e/responsive.spec.ts` but has not been executed here.
- Production build: succeeded (`tsc -b` + Vite); 2,186 modules transformed. The existing
  >500 kB chunk-size warning remains.
- Browser smoke test: landing, login → admin console, facility detail + on-demand prediction,
  analytics, map (520 markers), citizen dashboard, admin create/edit/delete + operational
  record entry.
- Phase 1 browser smoke test on 2026-11-22: uploaded a 4-row CSV on `/admin/import`
  (2 accepted, 1 in-file duplicate, 1 rejected for invalid latitude), committed the 2 accepted
  rows, confirmed both were stored as `official` / `unverified` with the source preserved,
  verified one in `/admin/verify` (admin name, timestamp and note recorded in history),
  confirmed the public provenance section and the verified/official explorer filter, and
  confirmed a synthetic facility remains labelled `Synthetic demo` / `Unverified` with the
  "cannot be marked verified" notice. The embedded browser had no pointer surface, so form
  entry and button activation were driven through the page's DOM rather than mouse clicks.
- Phase 2 browser smoke test on 2026-11-22: submitted a "Maintenance required" report for a
  seeded facility with a PNG attachment, received reference `ST-20261122-89K3HB`, confirmed
  the private photo rendered from a blob URL on both the citizen tracking page and the admin
  complaint desk, then drove the full lifecycle — under review (with priority, assignee and a
  history note), approved, assigned, in progress, resolved (with resolution details) and
  closed. The citizen page showed the administrator response and every timeline event; the
  closed report rendered as read-only. As in Phase 1, the embedded browser had no pointer
  surface, so clicks and select changes were dispatched through the DOM.
- Phase 3 API smoke test on 2026-11-22: started the backend from the project virtualenv,
  logged in as the seeded administrator, uploaded a PNG to facility 454, listed it, downloaded
  it (`200 image/png`, byte-identical), confirmed a newly registered citizen receives `403`
  for upload and for the storage reports, deleted the photo (`204`) and confirmed the content
  endpoint then returns `404`, and ran the cleanup endpoint as an administrator (`200`,
  dry run, 0 orphans). The temporary smoke-test citizen was removed afterwards.
- Phase 3 browser smoke test on 2026-11-22: signed in through the UI, opened facility 454,
  confirmed the "Facility photos" panel and admin-only upload controls rendered, uploaded a
  PNG with a caption, saw the stored image load from the content endpoint
  (`naturalWidth > 0`) with a delete action, then deleted it and confirmed the empty state and
  `0 photos` badge returned.
- Phase 4 API smoke test on 2026-11-22: registered a citizen (access + refresh returned),
  refreshed the session, replayed the rotated refresh token (`401`) and confirmed the family
  was then revoked, requested and consumed a password reset, confirmed the old password was
  rejected and the new one accepted, listed users and audit events as an administrator, got
  `403` for the same endpoints as a citizen, logged out, and confirmed `/auth/me` and
  `/auth/refresh` were both rejected afterwards. The temporary smoke user was removed.
- Phase 4 browser smoke test on 2026-11-22: registered through the UI, followed the
  development verification link to see "Email verified", requested a password reset from the
  sign-in page, followed the development link, set a new password, signed in with it and
  landed on the citizen dashboard. The administrator screen rendered the user list with the
  self-protection note and an audit tab listing the recorded events. The temporary UI smoke
  user was removed afterwards.
- Phase 5 API smoke test on 2026-11-22: `GET /health` returned `200`;
  `GET /api/v1/facilities/nearby` at Pune coordinates returned distance-sorted results
  (3.8 km first); `GET /api/v1/geo/search?q=Pune` returned real Nominatim place records
  (one transient provider `502` was retried successfully); nearby `availability=available`
  and `availability=unavailable` partitioned the facilities at the 50% threshold.
- Phase 5 browser smoke test on 2026-11-22: `/map` rendered 522 facilities with grid clusters
  and the verified/unverified legend; granting a stubbed geolocation (Pune, ±35 m) showed
  "Using your approximate location", a 25 km radius and nearby facilities sorted by
  straight-line distance (3.8 km, 5.2 km, …); typing "Pune" in the place search returned real
  OpenStreetMap results and selecting one centred the map ("Centred on: Pune, …"); clicking a
  facility selected the matching marker and list row; the availability filter showed 408
  available / 112 unavailable / 2 without prediction, matching the stored snapshots; denying
  permission showed the guidance message without querying nearby facilities. This smoke test
  caught a scale regression in the availability bucket (0–1 versus the stored 0–100 scale),
  which was fixed in both the API and the map UI and covered by new tests.
- Phase 6 API smoke test on 2026-11-22: retrained from the validated dataset
  (`synthetic-529a7c7a342e`), registered the candidate
  `sevatrack-20261122-164332` through `/api/v1/admin/ml/candidates/register`, approved it with
  a note, and activated it; `GET /api/v1/ml/status` then reported `registry_status=active`,
  the dataset fingerprint, calibrated ECE (0.0321 availability, 0.0558 failure), anomaly flag
  rates and 99.6% prediction coverage. `POST /api/v1/admin/predictions/refresh` regenerated
  520 snapshots, `POST /api/v1/predictions/failure-risk` returned `anomaly_score`,
  `is_anomaly` and four anomaly factor explanations, and `/api/v1/dashboard/analytics`
  returned calibrated selected metrics plus prevalence/rule baselines for both targets.
  Unauthenticated and citizen calls to the registry routes returned `401`/`403`, and repeated
  registration of the same version returned `409`.
- Phase 7 API smoke test on 2026-11-22: registered a temporary citizen, submitted a report for
  facility 454, and confirmed the administrator feed received one unread
  `complaint_submitted` notification with the complaint id and `/admin/complaints` link;
  moving the report to `under_review` produced a `complaint_status_changed` notification for
  the citizen with the previous/new status and `/complaints/{id}` link. Unauthenticated feed
  calls returned `401`; the temporary complaint, user and notifications were removed after the
  check.
- Phase 7 browser smoke test on 2026-11-22: the administrator header showed a bell with one
  unread item, the dropdown listed the citizen report, and selecting it marked the row read
  and cleared the badge; signing in as the reporting citizen showed their status-change
  notification, which navigated to the complaint detail page and cleared the badge.

## Continuous integration

`.github/workflows/ci.yml` defines four jobs that run on pushes and pull requests to `main`:

| Job | Steps |
| --- | --- |
| `backend` | Python 3.11, `pip install -r requirements.txt`, `alembic upgrade head` on a fresh SQLite database, `pytest` |
| `postgres-migrations` | PostgreSQL 16 service container, `alembic upgrade head` on a fresh database, then asserts `alembic current` is at a single head |
| `frontend` | Node 20, `npm ci`, `npm test`, `npm run build` |
| `e2e` | seeds a SQLite database through `SEED_ON_STARTUP`, starts the API on `:8000`, installs Chromium, runs `npm run test:e2e` against the Vite dev server, uploads the Playwright report on failure |

CI credentials are ephemeral values defined in the workflow and are not used by any deployment.
The workflow has **not been executed on GitHub yet** — no push was made from this workspace.
It runs the same commands that were executed locally (see above).

Repository hygiene checked in Phase 9:

- `.env` and every `.env.*` file except `.env.example` are git-ignored; no `.env` exists in
  git history.
- Tracked files were scanned for private-key blocks, cloud access keys, GitHub/Slack tokens
  and assigned credential values — none found.
- The browser E2E helper reads the administrator password from `E2E_ADMIN_PASSWORD`; no
  password is committed.
- Large files are limited to the two intentional artifacts listed under
  [Dataset and model](#dataset-and-model-measured-not-estimated); generated data, trained
  candidates, databases, uploads and Playwright output are ignored.

## Deployment (prepared, not executed)

External steps require the owner's explicit authorization and their own accounts. No public
URLs are claimed in this repository because nothing has been deployed from this workspace.

1. **GitHub** — `git init`, review the staged file list, commit, create a repository and push
   only after explicit approval. `.gitignore` excludes `.env`, databases, caches and the
   duplicate model copy. The served model bundle and synthetic CSVs are committed so the API
   can run without retraining.
2. **Neon PostgreSQL** — create a database, copy the pooled connection string and append
   `?sslmode=require`. Apply migrations as an explicit approved job
   (`alembic upgrade head`); Render's start command does not run them. `SEED_ON_STARTUP=true`
   then loads the synthetic data once. This older quickstart is for a new empty demo database
   only. For the existing production database and controlled migration/import procedure,
   follow [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md); do not point `DATABASE_URL` at unrelated
   data.
3. **Render (legacy alternative)** — the current deployment target is Vercel in step 4. The
   `render.yaml` blueprint remains for rollback only: deploy it with root `backend`, health
   check `/health`, plain Uvicorn start command and `autoDeploy: false`. Set `DATABASE_URL`,
   `CORS_ORIGINS` (the exact Vercel origin), `ADMIN_EMAIL` (at least 12-character
   `ADMIN_PASSWORD`) and an HTTPS `APP_PUBLIC_URL`; `SECRET_KEY` is generated by Render. The
   blueprint disables `/docs` and
   enables `TRUST_PROXY_HEADERS` because Render terminates TLS. Attachments use local disk by
   default, which Render discards on redeploy: set `STORAGE_BACKEND=s3` plus the
   `STORAGE_S3_*` variables for durable storage (a persistent Render disk requires a paid
   plan). The application validates its configuration at startup and refuses to boot in
   production with a default/short `SECRET_KEY`, a weak admin password, wildcard CORS, SQLite,
   disabled rate limiting, a non-HTTPS `APP_PUBLIC_URL` or incomplete storage/email settings.
4. **Vercel (single project, frontend + API)** — the repository root contains `vercel.json`
   with two [Vercel Services](https://vercel.com/docs/services): `frontend/` (Vite) and
   `backend/` (FastAPI, entrypoint `backend/index.py`). `/api/*` and `/health` are rewritten to
   the FastAPI service and every other path to the SPA, so the frontend calls the API
   same-origin and needs no CORS or `VITE_API_BASE_URL`. See
   [docs/VERCEL_DEPLOYMENT.md](docs/VERCEL_DEPLOYMENT.md) for the full checklist.
5. **Production verification** — check `/health`, login, the refresh/logout cycle, facility
   list, predictions, CORS preflight from the deployed frontend origin, and confirm the UI
   labels synthetic data. `/docs` is only reachable when `ENABLE_API_DOCS=true`.
6. **Email delivery** — configure Gmail SMTP (`EMAIL_PROVIDER=smtp`, `REQUIRE_EMAIL_VERIFICATION=true`,
   `SMTP_HOST=smtp.gmail.com`, port 587, username, App Password, sender and `APP_PUBLIC_URL`).
   Store the App Password as a Render secret. Notification outbox processing is available via the admin console or
   `POST /api/v1/admin/notifications/email/process`, so schedule that call if delivery must be
   automatic. Verification links are emailed; password-reset links are not yet emailed.
   Production API responses never include verification tokens.
7. **Maps** — set `VITE_GOOGLE_MAPS_API_KEY` in Vercel after enabling Maps JavaScript API and
   billing. Restrict the key to deployed frontend HTTP referrers and Maps JavaScript API.
   The key is visible in the frontend bundle; it is not a server secret.
8. **Geocoding and tiles** — set a valid `GEOCODING_USER_AGENT` (identifying the deployment),
   keep `GEOCODING_MIN_INTERVAL_SECONDS` at or above 1.0 for the public Nominatim endpoint, or
   point `GEOCODING_BASE_URL` at a provider you control. To change map tiles, rebuild the
   frontend with `VITE_MAP_TILE_URL`, `VITE_MAP_TILE_ATTRIBUTION` and
   `VITE_MAP_PROVIDER_LABEL`; keep the attribution accurate.

## Security and limitations

- Passwords are stored as bcrypt hashes with a configurable minimum length and character
  policy; short or malformed passwords are rejected before hashing. Access JWTs expire after
  60 minutes by default and are rejected when the user's `token_version` changes.
- Refresh tokens are opaque random values stored only as SHA-256 hashes; rotation happens on
  every use and replaying a rotated token revokes the entire family. Logout and password
  changes revoke refresh tokens and invalidate outstanding access tokens.
- Password reset and email verification use single-use hashed tokens with expiries. Reset
  responses do not reveal whether an address exists, and reset confirmation revokes existing
  sessions.
- Sign-in is protected by a failed-attempt window and temporary lockout, and API and auth
  routes have per-client sliding-window rate limits with `429`/`Retry-After` responses.
- Production startup fails closed on unsafe configuration (see `ENABLE_API_DOCS`,
  `RATE_LIMIT_ENABLED`, storage and secret checks). Development keeps permissive defaults but
  still applies password, lockout and rate-limit policy.
- Secrets (`SECRET_KEY`, S3 keys, database URL) are read only from environment variables; JWT
  secrets are never returned by the API or logged. `.env` files remain git-ignored.
- Role checks on every administrator route; facility management, prediction refresh, bulk
  import, verification and the citizen complaint desk are admin-only.
- CORS uses an explicit origin allowlist (plus a localhost/127.0.0.1 regex for development).
- Pagination limits keep list endpoints bounded; a unique index on
  `(facility_id, recorded_at)` rejects duplicate operational records per date with `409`.
- Imports accept only UTF-8 CSV/JSON up to 5 MB and 5,000 rows; filenames are reduced to their
  base name, values are length/type/coordinate/category validated, and source URL fields must
  be `http(s)`. JSON `total_capacity` defaults to 0 when omitted.
- Import and verification never overwrite existing facilities; duplicates are reported and
  skipped. A failed commit transaction is rolled back by the database session.
- Verification records the reviewing admin and timestamp and is append-only through the API;
  there is no endpoint to edit or delete verification history.
- Citizen reports enforce ownership at query level: other citizens' complaint and attachment
  IDs return `404`. Only administrators can change status, priority or assignment, and the
  citizen UI has no status control.
- Complaint photos are validated by MIME type, extension and magic bytes, capped at 3 files
  per report and 5 MB each, stored outside any static directory under UUID filenames, and
  streamed with `X-Content-Type-Options: nosniff` only to the owner or an administrator.
  Submission is rate-limited per citizen and the request body/filename are never trusted.
- Facility photos use the same validation and limits (8 per facility), are uploaded and
  deleted by administrators only, and are served read-only to visitors. Storage keys are
  re-validated against traversal before use, local writes are atomic, and no upload directory
  is exposed as static content.
- Object storage credentials and bucket settings are read from environment variables only.
  The S3 client is created lazily, so a local install without boto3 still runs with
  `STORAGE_BACKEND=local`.
- Orphan cleanup never trusts the filesystem alone: a file is deleted only when it has no
  database row, is older than `ORPHAN_GRACE_HOURS`, and an administrator confirms a non-dry
  run. Files referenced by the database are reported as missing instead of being recreated.
- Complaint workflow updates are transactional; invalid transitions, disallowed terminal
  updates, missing rejection reasons, missing resolution details and unassigned assignment
  attempts are rejected without partial writes.
- Deployment secrets must come from environment variables; the `.env` file is git-ignored and
  no database URL is committed.
- This is an academic demonstration on synthetic data. Verification confirms provenance
  review, not live facility availability, and predictions remain model estimates with measured
  error — not verified ground truth for real service decisions.
- Known limitations: import validation is structural (it does not geocode or confirm that an
  address exists); there is no bulk approval action; verification history is readable only by
  administrators; and the bundled demo dataset remains 100% synthetic until non-synthetic data
  is imported and reviewed.
- Complaint limitations: status updates reach citizens through the in-app feed; email requires
  `EMAIL_PROVIDER=smtp`, a verified address and an opt-in, and SMS is not implemented; uploaded
  images are structurally validated but not virus-scanned; and the local SQLite
  smoke-test database may contain demonstration complaints, including one closed report
  `ST-20261122-89K3HB` created during verification, until the owner chooses to remove it.
- Storage limitations: orphan cleanup is an administrator-triggered action, not a scheduled
  job; local disk storage is not shared between multiple backend instances; and a file bytes
  are not virus-scanned before storage.
- Notification limitations: only SMTP is implemented (no API providers) and only STARTTLS
  delivery is supported; email is queued solely when the provider is configured, the user opted
  in and the address is verified, and processing is administrator-triggered because there is no
  background worker or scheduler; retries use exponential backoff and messages stop at the
  configured attempt ceiling; delivery is best effort and is never guaranteed; and notification
  rate limits are database-backed per user but per-process for the general API limiter.
- Authentication limitations: signup verification and password-reset links are delivered through
  configured Gmail SMTP in production, and existing accounts are grandfathered by migration
  `0014`. Delivery is reported as sent only after the provider accepts it; real Gmail delivery
  has been exercised only with a mocked SMTP transport, not a live mailbox. The rate limiter and lockout counters are in-process and therefore per instance —
  a multi-instance deployment should move them to a shared store such as Redis; there is no
  multi-factor authentication or refresh-token device list; and audit logs are append-only in
  the database but not yet exported to an external SIEM.
- Location limitations: place search needs an internet-reachable provider (the public
  Nominatim endpoint has strict usage limits and may be unavailable); the geocode cache and
  throttle are in-process, so multiple backend instances each maintain their own; distances are
  straight-line haversine values, not road distances; clustering is client-side and covers the
  facilities loaded for the map; and browser geolocation requires HTTPS in production except on
  localhost. No user coordinates are stored by the backend.

## License

MIT (academic demonstration project).
