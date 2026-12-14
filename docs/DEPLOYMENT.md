# GramBiz AI — Production Deployment & Operations Guide

> **Scope**: Reference architecture and pre-deployment checklist for **GramBiz AI** (`apps/web` + `apps/api` + Supabase PostgreSQL/PostGIS/Auth). Never place real passwords, tokens, or certificates in this document or in Git.

---

## 1. Frontend (`apps/web`) — Next.js 16

- **Root Directory**: `apps/web`
- **Node.js**: `>= 22` (tested on Node 25.9.0)
- **Install & Build Commands**:
  ```bash
  npm ci
  npm run build
  ```
  `prebuild` automatically copies same-origin MapLibre GL worker assets (`maplibre-gl-worker.mjs`, `maplibre-gl-shared.mjs`) into `public/maplibre/`.
- **Required Environment Variables** (see `apps/web/.env.local.example`):
  - `NEXT_PUBLIC_API_URL` — Public HTTPS origin of the FastAPI backend (e.g. `https://api.example.com`)
  - `NEXT_PUBLIC_SUPABASE_URL` — Supabase project URL (`https://<project_ref>.supabase.co`)
  - `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY` — Supabase publishable (`anon`) key
- **Hosting Notes (Vercel / Node Server)**:
  - Set Root Directory to `apps/web`.
  - Never expose `DATABASE_URL`, `DATABASE_ADMIN_URL`, or Supabase `service_role` keys to Next.js.

---

## 2. Backend (`apps/api`) — FastAPI + Psycopg 3

- **Root Directory**: `apps/api`
- **Python Runtime**: Python `>= 3.13`
- **Dependency Installation**:
  ```bash
  uv sync --frozen --no-dev
  ```
- **ASGI Start Command (Single-Worker Constraint)**:
  ```bash
  uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 1
  ```
  > **Important**: Keep `--workers 1` while `InMemoryRateLimitBackend` is active. Multiple workers or multiple container replicas do **not** share in-memory rate-limit counters. For multi-worker or horizontally scaled deployments, implement a shared Redis backend conforming to `RateLimitBackend` in `app/core/rate_limit.py`.

---

## 3. Backend Hosting Comparison (No Vendor Lock-In)

| Option | Single-Worker Fit | Notes |
| --- | --- | --- |
| **Fly.io / Render / Railway (Single Container)** | Best initial fit | Supports persistent single-worker ASGI process (`--workers 1`), easy CA cert mount, predictable cold-start behavior. |
| **Google Cloud Run (min-instances=1, concurrency=80, max-instances=1)** | Viable with instance cap | Must cap to 1 instance until Redis `RateLimitBackend` is added; stateless filesystem requires mounting or bundling `prod-ca-2021.crt` read-only. |
| **Multi-worker Gunicorn / Autoscaled Cluster** | Not ready yet | Requires replacing `InMemoryRateLimitBackend` with Redis first. |

---

## 4. Required Backend Environment Variables

Copy `apps/api/.env.example` and configure via your host's secret manager (never commit `.env`):

- `ENVIRONMENT=production`
- `ENABLE_API_DOCS=false` (disables `/docs`, `/redoc`, `/openapi.json` in production)
- `SUPABASE_URL=https://<project_ref>.supabase.co`
- `DATABASE_URL=postgresql://grambiz_runtime.<project_ref>:<URL_ENCODED_PASSWORD>@<POOLER_HOST>:5432/postgres`
- `DATABASE_SSL_ROOT_CERT=certs/prod-ca-2021.crt`
- `CORS_ORIGINS=https://app.example.com` (explicit origins only; wildcard `*` is rejected at startup)
- `ALLOWED_HOSTS=api.example.com` (validated by `TrustedHostMiddleware`)
- `TRUSTED_PROXY_IPS=` (leave empty unless behind a known reverse proxy whose IP you explicitly trust for `X-Forwarded-For`)
- `MAX_REQUEST_BODY_BYTES=65536`
- Rate limits (per `RATE_LIMIT_WINDOW_SECONDS=60`):
  - `RATE_LIMIT_ENABLED=true`
  - `RATE_LIMIT_LOCATIONS_PER_MIN=30`
  - `RATE_LIMIT_PLACES_PER_MIN=30`
  - `RATE_LIMIT_MARKET_PER_MIN=20`
  - `RATE_LIMIT_FEASIBILITY_PER_MIN=60`
  - `RATE_LIMIT_REPORTS_READ_PER_MIN=60`
  - `RATE_LIMIT_REPORTS_WRITE_PER_MIN=15`

> **Administrative URI Boundary**: `DATABASE_ADMIN_URL` (`postgres.<project_ref>`) is strictly for applying SQL migrations and controlled test cleanup. Never set `DATABASE_ADMIN_URL` as `DATABASE_URL` in production; `validate_production_settings()` rejects identical URLs at startup.

---

## 5. Supabase & SSL Configuration

1. Download the official Supabase CA certificate from **Supabase Dashboard → Database Settings → SSL Configuration** and mount it at `apps/api/certs/prod-ca-2021.crt` (read-only, never committed to Git).
2. Connect using the **Session Pooler** on port `5432` with `grambiz_runtime.<project_ref>` (`sslmode=verify-full` is enforced by `app/core/database.py`).
3. Keep the `grambiz` schema excluded from Supabase Data API (PostgREST) exposed schemas.

---

## 6. Health, Liveness & Readiness Probes

- **Liveness**: `GET /health/live` -> `200 OK` (`{"status": "alive", ...}`). Does not touch PostgreSQL; safe for container restart probes.
- **Readiness**: `GET /health/ready` -> `200 OK` when `SELECT 1` succeeds via `grambiz_runtime`, or `503 Service Unavailable` when PostgreSQL is unreachable (never exposes credentials or SQL errors).
- **General Health**: `GET /health` -> `200 OK` (`{"status": "ok", ...}`).

---

## 7. Startup, Shutdown & Secrets Hygiene

- **Startup**: When `ENVIRONMENT=production`, `lifespan` runs `validate_production_settings()` and aborts startup if required keys are missing, then opens `AsyncConnectionPool(min_size=1, max_size=3)`.
- **Shutdown**: `lifespan` calls `close_db_pool()` to close pooled PostgreSQL connections cleanly.
- **Logging**: `SecretRedactingFilter` scrubs `postgresql://...` URIs, `Bearer` tokens, and secret key-value pairs, and attaches `X-Request-ID` correlation IDs without logging request bodies, query strings, cookies, or `Authorization` headers.

---

## 8. Post-Deployment Smoke Tests

```bash
# 1. Liveness (must return 200)
curl -fsS https://api.example.com/health/live

# 2. Readiness (must return 200 and database=connected)
curl -fsS https://api.example.com/health/ready

# 3. Protected route without token (must return 401)
curl -i https://api.example.com/api/v1/market/reports

# 4. CORS preflight for allowed frontend origin (must return 200 with Access-Control-Allow-Origin)
curl -i -X OPTIONS https://api.example.com/api/v1/market/reports \
  -H "Origin: https://app.example.com" \
  -H "Access-Control-Request-Method: POST" \
  -H "Access-Control-Request-Headers: Authorization, Content-Type"
```
