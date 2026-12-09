# GramBiz AI — Engineering & Workspace Guidelines

## Workspace & Storage Rules

- All project code lives under `D:\Development\Projects\grambiz-ai`.
- Never write project files, caches, or temporary artifacts to `C:`.
- Large datasets and backups belong on `E:`.
- Use the existing `uv` binary at `D:\Development\Tools\uv\uv.exe` and `apps/api/.venv` for Python dependencies.

## Architecture Overview

- **Frontend (`apps/web`)**: Next.js (App Router), React, TypeScript, Tailwind CSS.
- **Backend (`apps/api`)**: Python, FastAPI, Pydantic.
- **Future Milestones**: Supabase PostgreSQL + PostGIS + pgvector, scikit-learn / LightGBM / XGBoost / MLflow, MapLibre GL JS, LangGraph RAG.

## Development Workflow

1. Work in small, verifiable steps (8 GB RAM constraint — avoid running multiple heavy builds simultaneously).
2. Keep `.env` files out of Git; document all required keys in `.env.example`.
3. Verify `npm run build` in `apps/web` and `GET /health` in `apps/api` before committing changes.
