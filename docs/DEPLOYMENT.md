# GramBiz AI — Production Deployment & Operations Runbook

> **Scope**: Reproducible deployment preparation for **GramBiz AI** with **Vercel** (`apps/web`), **Google Cloud Run** (`apps/api`), and **Supabase** (PostgreSQL 17 + PostGIS + Auth). Never place real passwords, tokens, or certificates in this document or in Git.

---

## 1. Frontend Setup — Vercel (`apps/web`)

- **Monorepo Root Directory**: `apps/web`
- **Framework Preset**: `Next.js` (Next.js `16.5.1`, App Router, `package-lock.json`)
- **Node.js Runtime**: `22.x` or `24.x` (tested locally on Node `25.9.0`)
- **Install Command**: `npm ci`
- **Build Command**: `npm run build` (`prebuild` copies same-origin MapLibre GL worker assets into `public/maplibre/`)
- **Cross-Origin Compatibility**:
  - Browser-side API requests (`lib/discovery-api.ts`, `lib/market-api.ts`, `lib/feasibility-api.ts`, `lib/reports-api-core.ts`) call `NEXT_PUBLIC_API_URL` directly and attach `Authorization: Bearer <access_token>` for protected report routes.
  - Supabase Auth PKCE callback (`/auth/callback`) runs on the Vercel frontend origin and exchanges the auth code via `supabase.auth.exchangeCodeForSession(code)`.

---

## 2. Backend Container Packaging — Google Cloud Run (`apps/api`)

- **Source Directory**: `apps/api`
- **Dockerfile**: `apps/api/Dockerfile` (`python:3.13-slim` + locked `uv sync --frozen --no-dev --no-install-project`)
- **Ignore Rules**: `apps/api/.dockerignore` excludes `.env`, `.env.*`, `.venv/`, `tests/`, `migrations/`, `certs/`, `*.crt`, `*.pem`, `*.key`, and Git metadata.
- **Process & Signal Handling**:
  - Runs as non-root `appuser`.
  - Executes `exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1` so Cloud Run `SIGTERM` triggers graceful FastAPI `lifespan` shutdown (`close_db_pool`).

### Recommended Cloud Run Resource Configuration
- **CPU**: `1` vCPU
- **Memory**: `1 GiB` RAM (accommodates FastAPI + Psycopg 3 + NumPy/SciPy/scikit-learn DBSCAN + in-memory `TTLCache` and `InMemoryRateLimitBackend` without OOM risk)
- **Uvicorn Workers**: `1` (`--workers 1`)
- **Scaling**: `min-instances = 0` (avoids idle instance charges), `max-instances = 1` (temporary constraint)
- **Single-Instance Rate-Limiter Constraint**:
  - `InMemoryRateLimitBackend` stores sliding-window counters in process memory.
  - Counters reset on container restart and are **not** shared across multiple workers or instances.
  - Horizontal scaling (`max-instances > 1` or `--workers > 1`) requires implementing a shared store (e.g. Redis) behind `RateLimitBackend` in `apps/api/app/core/rate_limit.py`.

### Region Comparison: Mumbai (`asia-south1`) vs Seoul (`asia-northeast3`)
The Supabase PostgreSQL database is hosted in AWS `ap-northeast-2` (Seoul).

| Criterion | Mumbai (`asia-south1`) | Seoul (`asia-northeast3`) |
| --- | --- | --- |
| **Indian End-User Latency** | Low (~15–40 ms) | Higher (~100–130 ms) |
| **Supabase DB (`ap-northeast-2`) Latency** | Higher (~100–130 ms per DB roundtrip) | Very Low (~1–5 ms per DB roundtrip) |
| **Cloud Run Pricing Tier** | Tier 1 | Tier 1 |
| **Best Fit** | Prioritizing fast UI responsiveness for Indian users on cached/compute requests | Prioritizing minimal PostgreSQL RTT on multi-query report saves and reads |

---

## 3. Supabase CA Certificate Handling

- **Never** bake `.env`, `DATABASE_URL`, `DATABASE_ADMIN_URL`, or private keys into Docker build arguments or image layers.
- **Recommended (Secret Manager Volume Mount)**:
  1. Upload the official public Supabase CA certificate (`prod-ca-2021.crt` from Supabase Dashboard → Database Settings → SSL Configuration) to Google Secret Manager.
  2. Mount it read-only into Cloud Run at `/secrets/supabase/prod-ca-2021.crt`.
  3. Set `DATABASE_SSL_ROOT_CERT=/secrets/supabase/prod-ca-2021.crt`.
- **Runtime Role Only**: Cloud Run must receive **only** `DATABASE_URL` using the least-privilege `grambiz_runtime.<project_ref>` Session Pooler URI (port `5432`, `sslmode=verify-full`). Never configure `DATABASE_ADMIN_URL` in Cloud Run.

---

## 4. Production Environment Matrix

### Backend (`apps/api` — Cloud Run)

| Variable | Required | Example / Placeholder | Notes |
| --- | --- | --- | --- |
| `ENVIRONMENT` | Yes | `production` | Enables strict startup validation in `lifespan` |
| `PORT` | Managed | `8080` | Injected by Cloud Run; read by container `CMD` |
| `ENABLE_API_DOCS` | Recommended | `false` | Disables `/docs`, `/redoc`, `/openapi.json` |
| `SUPABASE_URL` | Yes | `https://<project_ref>.supabase.co` | Used for ES256 JWKS verification |
| `DATABASE_URL` | Yes | `postgresql://grambiz_runtime.<project_ref>:<URL_ENCODED_PASSWORD>@<POOLER_HOST>:5432/postgres` | Restricted runtime role only |
| `DATABASE_SSL_ROOT_CERT` | Yes | `/secrets/supabase/prod-ca-2021.crt` | Required for `sslmode=verify-full` |
| `CORS_ORIGINS` | Yes | `https://<vercel-app-domain>` | Comma-separated; wildcard `*` rejected |
| `ALLOWED_HOSTS` | Yes | `<cloud-run-service-host>` | Enforced by `TrustedHostMiddleware` |
| `TRUSTED_PROXY_IPS` | Optional | *(empty unless known proxy)* | Leave empty on Cloud Run unless terminating via a trusted static proxy |
| `MAX_REQUEST_BODY_BYTES` | Optional | `65536` | Rejects oversized payloads with `413` |
| `RATE_LIMIT_ENABLED` | Optional | `true` | Enables `InMemoryRateLimitBackend` |
| `RATE_LIMIT_WINDOW_SECONDS` | Optional | `60` | Sliding window duration |
| `RATE_LIMIT_LOCATIONS_PER_MIN` | Optional | `30` | Per-IP limit on `/api/v1/locations/search` |
| `RATE_LIMIT_PLACES_PER_MIN` | Optional | `30` | Per-IP limit on `/api/v1/places/nearby` |
| `RATE_LIMIT_MARKET_PER_MIN` | Optional | `20` | Per-IP limit on `/api/v1/market/analyze` |
| `RATE_LIMIT_FEASIBILITY_PER_MIN` | Optional | `60` | Per-IP limit on `/api/v1/feasibility/calculate` |
| `RATE_LIMIT_REPORTS_READ_PER_MIN` | Optional | `60` | Per-JWT-`sub` limit on `GET /api/v1/market/reports*` |
| `RATE_LIMIT_REPORTS_WRITE_PER_MIN` | Optional | `15` | Per-JWT-`sub` limit on `POST /api/v1/market/reports` |

### Frontend (`apps/web` — Vercel)

| Variable | Required | Example / Placeholder | Notes |
| --- | --- | --- | --- |
| `NEXT_PUBLIC_API_URL` | Yes | `https://<cloud-run-backend-url>` | Deployed HTTPS FastAPI origin (no trailing slash) |
| `NEXT_PUBLIC_SUPABASE_URL` | Yes | `https://<project_ref>.supabase.co` | Public Supabase project URL |
| `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` | Yes | `<supabase_publishable_key>` | Public anon/publishable key only |

---

## 5. Supabase Auth URL Configuration

In **Supabase Dashboard → Authentication → URL Configuration**:
- **Site URL**: `https://<vercel-app-domain>`
- **Redirect URLs**:
  - `https://<vercel-app-domain>/auth/callback`
  - `http://localhost:3000/auth/callback` (keep for local development)

---

## 6. Health, Liveness & Readiness Probes

- **Startup / Liveness Probe**: `GET /health/live` → `200 OK` (`{"status": "alive", ...}`, independent of PostgreSQL).
- **Readiness Probe**: `GET /health/ready` → `200 OK` (`{"status": "ready", "database": "connected", ...}`) or `503 Service Unavailable` when PostgreSQL is unreachable.
- **Legacy Health**: `GET /health` → `200 OK` (`{"status": "ok", ...}`).

---

## 7. Post-Deployment Smoke Tests

```bash
# 1. Backend liveness
curl -fsS https://<cloud-run-backend-url>/health/live

# 2. Backend readiness (verifies grambiz_runtime + verify-full SSL)
curl -fsS https://<cloud-run-backend-url>/health/ready

# 3. Protected endpoint rejects anonymous requests
curl -i https://<cloud-run-backend-url>/api/v1/market/reports

# 4. CORS preflight for Vercel origin
curl -i -X OPTIONS https://<cloud-run-backend-url>/api/v1/market/reports \
  -H "Origin: https://<vercel-app-domain>" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: Authorization, Content-Type"
```

---

## 8. Rollback & Cost Controls

- **Rollback**:
  - **Vercel**: Promote the previous healthy deployment in Vercel Dashboard → Deployments.
  - **Cloud Run**: Shift 100% traffic back to the previous healthy revision (`gcloud run services update-traffic ... --to-revisions <prev-rev>=100`).
  - **Database**: Migrations `001`–`006` are additive; only apply new migrations forward from a trusted admin workstation using `DATABASE_ADMIN_URL`.
- **Cost Controls**:
  - Keep Cloud Run `min-instances=0` and `max-instances=1` initially to avoid idle charges and prevent runaway scaling.
  - Configure Google Cloud Billing budgets/alerts before activating billing.
  - Existing Nominatim (1 req/s + DB cache) and Overpass (>= 6h DB cache) controls minimize external API traffic.
