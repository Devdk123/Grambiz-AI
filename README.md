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

## Current Milestone: Foundation

Implemented in this milestone:
- Next.js App Router + TypeScript + Tailwind CSS dashboard shell (`apps/web`)
- FastAPI + Pydantic backend with `/health` and `/` endpoints (`apps/api`)
- Local CORS configuration allowing `http://localhost:3000` and `http://127.0.0.1:3000`
- Live API health status indicator in the frontend header
- Environment variable templates (`.env.example`) without credentials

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

### 4. Production Build Check (Frontend)

From `D:\Development\Projects\grambiz-ai\apps\web`:

```powershell
npm run build
```
