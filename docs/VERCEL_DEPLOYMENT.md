# SevaTrack AI — Vercel full-stack deployment

One Vercel project serves both the React/Vite frontend and the FastAPI backend.
No other hosting provider is required.

## Architecture

```text
https://<project>.vercel.app
├── /health, /api/*, /docs, /redoc, /openapi.json  →  backend  (FastAPI, Python 3.12)
└── /*                                              →  frontend (Vite SPA)
```

`vercel.json` at the repository root declares two
[Vercel Services](https://vercel.com/docs/services):

| Service | Root | Framework | Entrypoint |
| --- | --- | --- | --- |
| `frontend` | `frontend/` | `vite` | — (`frontend/vercel.json` adds SPA fallback) |
| `backend` | `backend/` | `fastapi` | `index.py` (exports the existing `app.main:app`) |

Python is pinned to **3.12.11** by the existing `backend/.python-version`.
Vercel supports the 3.12, 3.13 and 3.14 lines and uses the latest available
3.12 patch, so the runtime may be a newer 3.12.x than the local 3.12.11. All
pinned dependencies have cp312 manylinux wheels, so no source build is
required.

A service receives the **original request path**, so the existing `/api/v1/...`
routes, JWT auth, refresh-token rotation, role checks and middleware are
unchanged. Because the frontend calls the same origin, no CORS preflight or
`VITE_API_BASE_URL` is needed.

## Required environment variables (Vercel → Settings → Environment Variables)

Set these for **Production** (and Preview if you use it). Secrets must be entered
in the dashboard, never committed.

| Variable | Required | Notes |
| --- | --- | --- |
| `ENVIRONMENT` | yes | `production` |
| `DATABASE_URL` | yes | Existing Neon PostgreSQL URL, `sslmode=require`. Prefer the `-pooler` host. **Secret.** |
| `SECRET_KEY` | yes | ≥ 32 random characters. **Secret.** |
| `ADMIN_EMAIL` | yes | Existing administrator email |
| `ADMIN_PASSWORD` | yes | ≥ 12 characters, not a known default. **Secret.** |
| `APP_PUBLIC_URL` | yes | `https://<project>.vercel.app` |
| `CORS_ORIGINS` | yes | `https://<project>.vercel.app` (no wildcard) |
| `REQUIRE_EMAIL_VERIFICATION` | yes | `true` |
| `EMAIL_PROVIDER` | yes | `none` until SMTP exists (safe unavailable mode) |
| `RATE_LIMIT_ENABLED` | yes | `true` |
| `STORAGE_BACKEND` | yes | `local` for a demo, `s3` for durable uploads |
| `GEOCODING_USER_AGENT` | yes | Must identify the deployment; no `example` |
| `DB_POOL_MODE` | recommended | Defaults to `null` on Vercel (one connection per request); set `queue` to override. |
| `DB_POOL_SIZE` / `DB_POOL_MAX_OVERFLOW` | optional | Defaults `5` / `5`; use `2` / `0` if not using `null` |
| `TRUST_PROXY_HEADERS` | recommended | `true` (Vercel terminates TLS) |
| `ENABLE_API_DOCS` | recommended | `false` in production |
| `VITE_GOOGLE_MAPS_API_KEY` | for maps | Browser key restricted to the deployment referrer; embedded in the bundle at build time. **Not** a server secret. |

Serverless filesystem defaults (only `/tmp` is writable). When `VERCEL=1` the
application already defaults these paths to `/tmp/sevatrack/...`, so setting
them is optional and only needed to override that layout:

| Variable | Default on Vercel |
| --- | --- |
| `STORAGE_LOCAL_DIR` | `/tmp/sevatrack/uploads` |
| `COMPLAINTS_UPLOAD_DIR` | `/tmp/sevatrack/uploads/complaints` |
| `OSM_CHECKPOINT_DIR` | `/tmp/sevatrack/import_checkpoints` |

Do **not** set `VITE_API_BASE_URL`. The production bundle uses relative URLs on
purpose. If it already exists in the project, delete it.

## Deploy

1. Push this branch to GitHub.
2. In Vercel: **Add New → Project → Import** `akm445833-svg/SevaTrack-AI`.
3. Leave **Root Directory** empty (the repository root). Do **not** set it to
   `frontend/` or `backend/`; `vercel.json` defines both services.
4. Framework Preset: **Other** (auto-detected per service).
5. Add the environment variables above.
6. Deploy. The first build installs the Python dependencies and the frontend.
7. Record the deployment URL and set `APP_PUBLIC_URL` / `CORS_ORIGINS` to it,
   then redeploy if they were placeholders.

## Database safety

- No migration runs during the Vercel build or at startup. `init_db()` skips
  `create_all` outside development.
- Verify the live schema read-only:

  ```bash
  curl -s https://<project>.vercel.app/health
  ```

  `database.schema.status` must be `current` and `database.schema.revision` must
  be `0016_auth_token_delivery`.
- If the schema is behind, **stop**. Take a verified Neon backup/branch and get
  explicit approval before `python -m alembic upgrade head`. Never stamp,
  downgrade, reset or delete Neon data.

## Hobby-plan limits and known incompatibilities

| Limit | Value | Impact |
| --- | --- | --- |
| Function memory | 2 GB / 1 vCPU | The ML stack (~363 MB working set) fits. |
| Function duration | 300 s default and maximum | Tiled OSM imports must stay within one request. |
| Python bundle | 500 MB uncompressed | Measured on Python 3.12 manylinux wheels: runtime dependencies 424 MB (including 108 MB of bytecode) + 38 MB model + 1 MB application code ≈ **463 MB**. Dev-only packages were moved to `requirements-dev.txt`. If a build reports > 500 MB, enable `VERCEL_SUPPORT_LARGE_FUNCTIONS=1` (Large Functions beta, up to 5 GB). |
| Request body | 4.5 MB | Facility images (5 MB), complaint attachments (5 MB) and GTFS archives (25 MB) above 4.5 MB are rejected at the edge with `413`. The 20 MiB beta needs Pro/Enterprise 4 GB memory, so it is not available on Hobby. |
| Response body | 4.5 MB unless streamed | File downloads use `StreamingResponse`, so facility images and complaint attachments are not truncated. |

Other serverless differences, reported rather than hidden:

- **Uploads are ephemeral.** `/tmp` is per-instance and discarded. Durable
  facility images and complaint attachments require `STORAGE_BACKEND=s3` plus
  the `STORAGE_S3_*` variables. Without S3, uploads work only until the instance
  is recycled.
- **OSM import checkpoints** live in `/tmp` and do not survive across instances,
  so a tiled import cannot resume after a cold start.
- **Model registry writes** (admin model upload/rollback) target
  `backend/app/ml/models`, which is read-only in the function. Those admin
  actions are unavailable on Vercel.
- **Rate limiting is in-process.** Each function instance keeps its own counters,
  so limits are approximate across concurrent instances. Move counters to Redis
  for strict global limits.
- **Email outbox** is processed by the admin endpoint
  `POST /api/v1/admin/notifications/email/process`; there is no background
  worker. Schedule that call externally if automatic delivery is required.
- **Cold starts** load XGBoost and a 38 MB bundle (a few seconds). Fluid compute
  keeps instances warm under traffic.

## Verification

```bash
curl -s https://<project>.vercel.app/health
curl -s -o /dev/null -w "%{http_code}\n" https://<project>.vercel.app/
curl -s -o /dev/null -w "%{http_code}\n" https://<project>.vercel.app/api/v1/healthcare/meta
```

Expected `/health`: HTTP 200 with `status: healthy`, `database.status: connected`,
`database.schema.status: current`, `models.status: loaded`, and
`email.delivery: unavailable` when `EMAIL_PROVIDER=none`.

## Rollback

Redeploy the previous Vercel deployment from the dashboard. The schema is
forward-compatible; never roll back the database to fix an application deploy.
