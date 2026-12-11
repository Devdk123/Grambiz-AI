# GramBiz AI

**GramBiz AI** is a data-driven Business Intelligence platform designed for small-town and rural entrepreneurs in India. It helps entrepreneurs evaluate business opportunities using hyperlocal market intelligence, geospatial competitor discovery, financial feasibility modeling, ML demand forecasting, government scheme RAG, and Indian-language AI assistance.

## Repository Structure

```text
grambiz-ai/
├── apps/
│   ├── web/              # Next.js (App Router), TypeScript, Tailwind CSS frontend
│   └── api/              # Python, FastAPI, Pydantic REST backend
├── ml/
│   ├── datasets/         # Local dataset pointers / schemas (large data stored on E:)
│   ├── notebooks/        # Exploratory notebooks
│   ├── models/           # Model artifacts (gitignored)
│   └── training/         # Training scripts & pipelines
├── docs/                 # Architecture & milestone documentation
├── infrastructure/       # Deployment & infrastructure configs
├── .env.example          # Root environment variable template
├── .gitignore
├── AGENTS.md             # Engineering & agent workspace guidelines
└── README.md
```

## Current Milestones

### Milestone 1: Foundation
- Next.js App Router + TypeScript + Tailwind CSS dashboard shell (`apps/web`)
- FastAPI + Pydantic backend with `/health` and `/` endpoints (`apps/api`)
- Local CORS configuration allowing `http://localhost:3000` and `http://127.0.0.1:3000`
- Live API health status indicator in the frontend header
- Environment variable templates (`.env.example`) without credentials

### Milestone 2: Hyperlocal Business Discovery
- **Backend (`apps/api/app/`)**:
  - `GET /api/v1/locations/search?q=...` — explicit-submission Nominatim geocoding with `User-Agent: GramBizAI/0.1`, 1 req/sec rate limiting, and in-memory TTL caching
  - `GET /api/v1/places/nearby?lat=...&lon=...&radius_m=1000&category=all` — sequential Overpass API POI discovery (`radius_m <= 2000`, categories: `all`, `shops`, `schools`, `hospitals`, `banks`), 6-hour caching, and GeoJSON `FeatureCollection` normalization
- **Frontend (`apps/web/`)**:
  - Client-side **MapLibre GL JS** map (`https://tiles.openfreemap.org/styles/liberty`) centered initially on India with visible OpenStreetMap attribution
  - Explicit location search form, `1 km` / `2 km` radius toggle, category filters, interactive business list, and map markers

### Milestone 3: Market Intelligence Engine
- **Backend (`apps/api/app/`)**:
  - `GET /api/v1/market/analyze?lat=...&lon=...&radius_m=1000&business_type=...` — computes explainable market analytics reusing the 6-hour Overpass cache (no duplicate external requests)
  - Supports 7 business profiles (`computer_centre`, `pharmacy`, `grocery_store`, `stationery_shop`, `restaurant`, `clothing_store`, `coaching_centre`)
  - Haversine distance statistics, POI/competitor density per km², nearby facility counts, `scikit-learn` DBSCAN spatial clustering (radians + Haversine, `eps=250 m`, `min_samples=3`, noise excluded), coverage warnings, and per-metric calculation explanations
- **Frontend (`apps/web/`)**:
  - Business type selector, Market Overview KPI cards, category distribution chart, distance analysis, 5 nearest matching competitors, nearby facility indicators, DBSCAN cluster markers on the MapLibre map, metric explainability cards, and Excel-compatible CSV report export

### Business Feasibility & Financial Scenarios
- **Backend (`apps/api/app/`)**:
  - `POST /api/v1/feasibility/calculate` — deterministic financial scenario engine computing Conservative (`75%`), Base (`100%`), and Optimistic (`125%`) projections (monthly revenue, gross/net profit, break-even months, annual ROI %, and break-even daily customers) from user-supplied assumptions
- **Frontend (`apps/web/`)**:
  - Interactive `FeasibilityCalculator` panel in the dashboard with INR formatting, scenario comparison cards, and formula/assumption transparency

## Prerequisites

- **Node.js** 20+ (verified on 25.9.0) and **npm**
- **Python** 3.13+ (managed via **UV** in `apps/api/.venv`)

## Local Development Setup

### 1. Environment Variables

Copy the example files if you need custom local overrides:

```powershell
Copy-Item apps\api\.env.example apps\api\.env
Copy-Item apps\web\.env.example apps\web\.env.local
```

### 2. Run the Backend (FastAPI)

From `D:\Development\Projects\grambiz-ai\apps\api`:

```powershell
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

- Backend URL: `http://127.0.0.1:8000`
- Health endpoint: `http://127.0.0.1:8000/health`
- Interactive API docs (Swagger): `http://127.0.0.1:8000/docs`

### 3. Run the Frontend (Next.js)

From `D:\Development\Projects\grambiz-ai\apps\web`:

```powershell
npm run dev
```

- Frontend URL: `http://localhost:3000`

#### MapLibre GL JS v6 Web Worker Configuration

MapLibre GL JS v6 loads its Web Worker as an ES module (`maplibre-gl-worker.mjs` with sibling `maplibre-gl-shared.mjs`). Under Next.js 16 + Turbopack, the default relative worker URL cannot be resolved from bundled chunk paths.

To serve the worker from the same origin without an external CDN:
- `apps/web/scripts/copy-maplibre-worker.mjs` copies `maplibre-gl-worker.mjs` and `maplibre-gl-shared.mjs` from `node_modules/maplibre-gl/dist/` into `apps/web/public/maplibre/`.
- `predev` and `prebuild` hooks in `apps/web/package.json` run this copy script automatically before `npm run dev` and `npm run build`.
- `apps/web/lib/maplibre-worker.ts` calls `setWorkerUrl("/maplibre/maplibre-gl-worker.mjs")` in the browser before any `Map` instance is created.

### 4. Production Build & Tests

From `D:\Development\Projects\grambiz-ai\apps\web`:

```powershell
npm run lint
npm run build
```

From `D:\Development\Projects\grambiz-ai\apps\api`:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
