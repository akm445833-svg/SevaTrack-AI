# SevaTrack AI — Release Report

**Release verification date:** 25 November 2026

**Scope:** Smart Citizen Assistant location flow, real OSM directory data, healthcare/transport,
source administration, Gmail signup verification, Google Street View, local verification and
deployment readiness.

## 1. Release status

| Item | Status |
| --- | --- |
| Local application | Implemented and exercised against a disposable eight-city SQLite database |
| Local OSM snapshot | 5,362 facilities and 2,340 transport projections in the disposable SQLite database; all facilities and transport stops remain unverified |
| Tests/build | 237 backend and 113 frontend tests passed; TypeScript/Vite build passed |
| Browser checks | Earlier 11-test Playwright run and 44-route audit passed before the final email/Street View changes; not rerun. A new 320px coverage spec is added but not executed |
| Migrations | Fresh SQLite `0001` → `0016` passed; existing-user verification backfill rehearsal passed |
| Presentation | Editable 18-slide PPTX generated; all 18 rendered slides visually reviewed |
| Git | Release work is prepared on the preserved working tree; see section 9 |
| This release | No production migration, seed, data modification or deployment was performed |
| Live URL | Render `/health` returned **200 healthy**; healthcare/transport metadata returned **404**, so the current live API does not verify this release |

Production remains blocked by the explicit migration gate and authenticated deployment access.
The general authorization for normal code push/deployment does not authorize production
migrations, destructive database operations, credential rotation or production data changes.

## 2. Issues found and fixed

| Issue | Root cause | Fix and verification |
| --- | --- | --- |
| Assistant manual location returned “No matching record” | Selection was implicitly tied to nearby facility existence | Manual city/locality/address results now carry geocoder coordinates independently of facilities; exercised for Lucknow, Gomti Nagar, Hazratganj and the eight-city set |
| Current-location failure had no useful fallback | Permission failure ended the location flow | Geolocation is permission-based; denial/unsupported states retain manual search and show explicit retry/error/empty states |
| Browser requests duplicated `/api/v1` | Configured base URL could already include the API prefix | Base URL normalization strips a trailing `/api/v1`; six API normalization regression tests pass |
| Imported facility details could return HTTP 500 | New OSM facility categories were missing from stable model category codes | Missing categories appended without changing existing indexes; imported Police Station and bus-route detail pages return/render successfully |
| Admin source totals double-counted transport | Projections were included alongside their parent facilities | Category counting excludes transport projections; verified totals are 5,362 facilities + 2,340 transport = 7,702 |
| Street View imagery was unavailable in the app | No interactive Street View integration existed | Added Google Maps JavaScript panorama loading, imagery availability checks, unavailable/error states and attribution; automated service/UI tests pass. Live imagery was not tested without a deployed restricted API key |
| Signup verification was not delivered | Verification tokens existed, but there was no production email path or mandatory production gate | Added Gmail SMTP verification, expiry/single-use handling, resend and attempt limits, pending/expired/invalid UX, and migration `0014` to preserve existing accounts |
| Authenticated desktop pages overflowed horizontally | Full navigation/actions appeared too early at the `md` breakpoint | Navigation/actions move to the drawer below `xl`; quick search appears at `2xl`; 27 desktop + 17 mobile routes now report zero overflow |
| OSM calls could fail through malformed proxy settings | HTTP client inherited unsuitable proxy environment | Importer clears proxy variables and uses a non-environment HTTP client; bounded map API retries/subdivision handle 429/5xx |
| Presentation showed a loading spinner as facility evidence | Screenshot waited for navigation, not rendered content | Capture now waits for the facility heading and hidden loading state; corrected slide 15 was re-rendered and visually reviewed |
| Repository documentation contained obsolete counts/deployment claims | README and deployment report predated this release | Current README/deployment guide/release report now separate synthetic ML data from real OSM records and state the migration gate |

## 3. Real data and licensing

Source: OpenStreetMap official map API, with Overpass import support.

Licence: Open Database License (ODbL) 1.0.

Attribution: **© OpenStreetMap contributors**.

Coverage is bounded central-city extraction, **not exhaustive city inventories**.

| City | Facilities (unverified) | Bus/metro stops (unverified) | Route relations | Railway stations (unverified) |
| --- | ---: | ---: | ---: | ---: |
| Bengaluru | 1,683 | 533 | 396 | 3 |
| Chennai | 887 | 332 | 27 | 10 |
| Delhi | 291 | 156 | 12 | 1 |
| Hyderabad | 640 | 178 | 1 | 7 |
| Kolkata | 338 | 110 | 37 | 9 |
| Lucknow | 201 | 37 | 1 | 6 |
| Mumbai | 503 | 201 | 3 | 10 |
| Pune | 819 | 253 | 15 | 2 |
| **Total** | **5,362** | **1,800** | **492** | **48** |

Imported type counts (all OSM/unverified): Hospital 1,034; Clinic 470; School 547; College 255; University 86;
Police Station 137; Fire Station 17; Government Office 295; Public Toilet 24; Drinking Water
Facility 9; Public Parking 48; Community Centre 96; Public Shelter 4; Railway Station 48;
Metro Station 677; Bus Stop 1,123; Bus Route 492.

The local database has 5,362 unverified facilities, 1,800 unverified transit stops, 48
unverified railway stations and zero admin-verified OSM facilities/stops/stations. The 492
route rows are OSM route relations, not official schedules. Every facility has an external OSM
ID and source URL and is labelled `open_data`. There are 1,950 route-stop links.
The local projection contains 1,034 hospital rows and zero doctor rows; no doctor identities,
official schedules or facility photos were fabricated.

Import behavior verified: preview, city validation, coordinate validation, source/external-ID
deduplication, idempotent reruns, pagination, retries/timeouts, bounded extracts, import history,
quality counts and failure reporting. The final Lucknow idempotency run recorded 265 total,
0 accepted, 201 duplicates and 64 rejected. Admin history showed 10 `partial` runs and zero
failed runs; partial status reflects OSM elements that could not be projected, not hidden errors.

No record was fabricated. OSM route relations provide route identity and member stops, not
timetables. No live vehicle positions, official bed availability or authorised real-time feed
is claimed. GTFS/railway schedule imports require an explicitly authorised source.

Authoritative evidence: `backend/scripts/osm-verification.json`.

## 4. Assistant and application verification

The assistant is deterministic Hindi/English retrieval over existing services. It uses no
external LLM and exposes no private credentials or other citizens' complaints.

Verified behavior:

- Manual place search, browser geolocation after permission, denied-permission fallback and
  coordinates independent of facility records.
- Geocoding and nearby-hospital retrieval for Bengaluru, Chennai, Delhi, Hyderabad, Kolkata,
  Lucknow, Mumbai and Pune.
- Lucknow nearby query returned 20 facilities; an ocean query at `(0, 0)` returned `no_results`.
- Empty facility results are distinct from invalid/network geocoding failures.
- Complaint answers are owner-scoped unless an administrator is authenticated.
- Prediction answers use stored snapshots only. Imported facilities without operational
  history return HTTP 422 rather than a fabricated forecast.
- Public explorer, unified search, facility detail, map, analytics, dashboard, complaints,
  notifications, authentication, admin operations, users, imports, verification, sources,
  healthcare and transport routes were exercised.
- Earlier authenticated route audit: 27 desktop and 17 mobile routes, no UI errors, error
  boundaries, 5xx responses or horizontal overflow. It was not repeated after the final changes.
- Mobile drawer and notification center remain usable.

## 5. ML verification

| Item | Verified value |
| --- | --- |
| Served version | `sevatrack-20261122-164332` |
| Trained at | `2026-11-22T16:43:32.841283+00:00` |
| Dataset version | `synthetic-529a7c7a342e` |
| SHA-256 | `529a7c7a342e808c80dcb1db58c986fba2138b86c94faacf89248f113c185023` |
| Synthetic facilities | 520 across 25 states, 77 districts and 10 categories |
| Operational / maintenance / complaints | 92,448 / 1,942 / 6,081 |
| Date range | 2026-05-25 → 2026-11-20 |
| Synthetic ratio | 100% |
| Feature rows / split | 81,650; 61,637 train / 16,416 test; 7-day purge |
| Availability ROC-AUC / ECE | 0.69435 / 0.03208 |
| Failure-risk ROC-AUC / ECE | 0.86255 / 0.05578 |

The bundle loads successfully, reports its version/timestamp/fingerprint, and exposes candidate
and served metrics. Confidence combines model agreement and data quality; it is not presented
as accuracy. Missing values, sparse vectors, insufficient history and refusal paths are tested.
Direct sparse-vector inference can be finite but extreme; it is not treated as a reliable
real-world forecast. Synthetic training data and real OSM directory data remain separate.

## 6. Executed test and build evidence

| Check | Result | Notes |
| --- | --- | --- |
| Backend `pytest` | **237 passed, 1 expected warning** | Auth/RBAC, verification, delivery truthfulness/cooldowns, complaints, uploads, geocoding, read-only geo coverage, resumable OSM tiles, imports, OSM projections, assistant, search, healthcare, transport, predictions, ML lifecycle, notifications and DB safety |
| Frontend `npm test` | **113 passed / 25 files** | Includes signup-verification UX, delivery-unavailable/failed/cooldown states, Street View availability, unavailable and cleanup cases, coverage UI and URL sanitisation |
| TypeScript + Vite | **Passed** | 2,186 modules transformed; production build completed with the existing >500 kB chunk warning |
| Playwright | **Not rerun** | The earlier 11-test run (10 desktop Chromium + 1 mobile profile) predates the final email/Street View changes; a new 320px coverage overflow spec is added but not executed here |
| Route audit | **Not rerun** | Earlier 44-route audit (27 desktop + 17 mobile) predates the final email/Street View changes |
| Fresh SQLite migration | **Passed** | Head `0016_auth_token_delivery`; 41 application tables + `alembic_version`; `alembic heads` reports a single head |
| Existing-user backfill rehearsal | **Passed** | A pre-existing unverified user at `0013` was marked verified with its original `created_at`; database was disposable |
| Simulated schema drift | **Passed** | At `0008`, an ORM-shaped empty `data_sources` table was created, then `0009` → `0013` completed with required columns/index/head |
| `npm audit` | **0 vulnerabilities** in the earlier release run | Dependency lockfile unchanged by documentation/presentation work |

Known non-blocking warnings: existing React `act(...)` warnings in `LandingPage.test.tsx`, one
expected scikit-learn single-class ROC-AUC warning in an ML edge-case test, and Vite's 518 kB
main-chunk warning. None is hidden or converted into a passing claim for an unexecuted check.

## 7. Presentation

Deliverable: `presentation/SevaTrack_AI_Final_Presentation.pptx` — 18 editable 16:9 slides with
native text, shapes, tables, diagram elements, model-comparison chart and speaker notes.

Evidence: 13 screenshots captured from the running local real-data application; all 18 slides
exported through PowerPoint COM and visually inspected. Slide 15's facility image was corrected
and re-reviewed. A current contact sheet is at `presentation/render_check/contact_sheet.png`.
The deck explicitly distinguishes synthetic ML training from real OSM directory data and does
not claim live deployment.

## 8. Production migration plan — approval required

### Current known production state

The last read-only audit recorded `alembic_version = 0008_notification_delivery` and observed
an empty `data_sources` table. No production connection or migration was made during this
release. That drift must be rechecked immediately before any approved migration.

### Revision review

| Revision | Change | Production risk / required check |
| --- | --- | --- |
| `0009_data_sources` | Creates source registry/import history when absent; adds nullable facility source fields, indexes and PostgreSQL FKs | The pre-existing empty table must have the expected columns and `uq_data_sources_name`; otherwise stop and prepare a reviewed reconciliation migration |
| `0010_photo_provenance` | Adds photo provenance/review columns; backfills existing images as `admin_upload` / `approved` / `verified_facility_match=false`; alters two columns non-null | Rewrites existing `facility_images` rows and takes locks; review/approve this data change and measure table size |
| `0011_healthcare` | Creates seven healthcare tables and indexes | Additive, but PostgreSQL DDL and FK behavior require rehearsal |
| `0012_transport` | Creates twelve transport/schedule/realtime tables and indexes | Additive; no live feed is enabled by the schema |
| `0013_transport_provenance` | Adds eight transport city/mode/verification/sync columns with defaults | Adds non-null defaults to existing transport rows if any; rehearse and count affected rows |
| `0014_legacy_email_verification` | Backfills each existing user's missing `email_verified_at` with its existing `created_at` | Intentional user-data change; review affected-row counts and timestamp values on a restorable PostgreSQL clone |
| `0015_facility_locality` | Adds optional `locality` and `postal_code` facility columns | Additive and nullable; no backfill or inferred values |
| `0016_auth_token_delivery` | Adds nullable `auth_tokens.delivered_at` | Additive; enables delivery cooldowns without rewriting tokens |

### Required backup and rehearsal

1. Record the production branch identity, current revision, table/column/index/FK inventory and
   row counts without printing credentials.
2. Create a verified Neon backup or point-in-time recovery point. Restore/clone it to a separate
   PostgreSQL branch and prove the restore before migration.
3. Separately back up private uploads or verify S3 versioning/lifecycle protection. A database
   backup does not protect local/ephemeral media.
4. On the isolated branch, reproduce the exact `0008` + empty-`data_sources` state and apply
   `0009` → `0016`. Verify 41 application tables, columns, indexes, FKs and unchanged critical
   row counts/checksums for users, facilities, operational records, complaints and attachments.
5. Record migration duration, lock behavior, database size growth and application compatibility.
   SQLite success is not a substitute for this PostgreSQL rehearsal.

### Controlled execution after explicit approval

1. Disable Render auto-deploy and keep the previous application serving.
2. Reconfirm production identity and `alembic current = 0008_notification_delivery` read-only.
3. Confirm the verified backup/restore evidence and exact migration approval.
4. Run `alembic upgrade head` as a controlled job; never use `alembic stamp` to bypass drift.
5. Verify `alembic current = 0016_auth_token_delivery`, expected schema and unchanged critical
   counts; run health/API/admin smoke checks before shifting traffic.
6. Deploy the reviewed application revision, configure exact CORS/frontend origins, then verify
   the live URLs and post-deploy checklist. Re-enable auto-deploy only after success.

Preferred rollback is a forward fix or redeploy of the previous app against the forward-compatible
schema. Downgrading to `0008` drops new tables/columns and can discard imported data; it requires
separate explicit approval and an export. Never drop/reset/truncate production tables.

## 9. Git and deployment readiness

Baseline: `main` at `7386d70`. The work is on branch `deployment-safety-fixes`, whose local
commit `934aec1` contains the backend, frontend, migrations, OSM reports, documentation and
presentation changes. That commit also contains three temporary artefacts
(`.review_report_tmp.txt`, `backend/.tmp_cleanup_phase7.py`, `backend/pytest-final.xml`); they
have been deleted from the working tree and must be included in the follow-up commit before
pushing. No `.env`, database, `.venv`, `node_modules`, build output or secret is tracked.

Safe release path:

1. Commit the working-tree removal of the three temporary artefacts (or amend the local commit)
   and rescan the staged file list for secrets.
2. Push `deployment-safety-fixes` (not `main`) and run GitHub CI, including the PostgreSQL 16
   migration job.
3. Open/review a PR. **Do not push the configured production branch or enable Render
   auto-deploy.**
4. Production deployment waits for section 8 approval and a verified backup.

Remaining blockers: deployed API lacks the healthcare/transport metadata routes; production
migration approval; verified PostgreSQL backup/rehearsal; authenticated Render/Vercel access; Gmail App Password and restricted
Google Maps browser key configuration; final API/frontend origins for CORS; and measured live URL
verification. Real Gmail delivery, live Street View imagery and the GitHub-hosted PostgreSQL job
have not been exercised here. No production seeder, synthetic production seed or paid resource
is required or authorised. No live deployment is claimed until real URLs pass the checklist.

## 10. Final limitations

- Availability ROC-AUC is modest (0.694); metrics describe synthetic data only.
- OSM coverage is bounded and unverified; it is not an official registry.
- No automated external photo ingestion or image feed is configured. The existing facility-image
  flow supports licensed, attributed uploads and review; no facility photos were fabricated or
  imported in this release.
- Render local media is ephemeral; durable uploads require S3-compatible storage.
- Rate limits/sessions are in-process; multi-instance scale needs shared state.
- Production signup verification and password-reset email require Gmail SMTP and a Google App
  Password. Both paths now report provider acceptance truthfully and enforce per-address
  cooldowns, but real Gmail delivery has only been tested with a mocked SMTP transport, not a
  live mailbox.
- Live transport and real-time healthcare data require authorised provider feeds.
- Production rollout is intentionally stopped at the migration approval gate.
