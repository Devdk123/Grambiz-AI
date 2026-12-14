# Production Dockerfile for GramBiz AI FastAPI Backend (Google Cloud Run compatible)
FROM python:3.13-slim

COPY --from=ghcr.io/astral-sh/uv:0.10.9 /uv /bin/uv

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_COMPILE_BYTECODE=1 \
    UV_LINK_MODE=copy \
    PATH="/app/.venv/bin:$PATH"

WORKDIR /app

# Install locked production dependencies without dev extras
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

# Copy application source only (never .env, .venv, tests, or certs)
COPY app ./app

RUN groupadd --system appuser \
    && useradd --system --gid appuser --create-home appuser \
    && chown -R appuser:appuser /app

USER appuser

EXPOSE 8080

# Single worker required while InMemoryRateLimitBackend is active; exec preserves SIGTERM handling
CMD ["sh", "-c", "exec uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --workers 1"]
