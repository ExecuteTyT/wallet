FROM python:3.12-slim AS base

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends \
        build-essential libpq-dev curl \
    && rm -rf /var/lib/apt/lists/*

COPY backend/pyproject.toml /app/pyproject.toml
COPY backend/src /app/src

RUN pip install --upgrade pip wheel && pip install /app

# Alembic migrations live alongside the package.
COPY backend/alembic.ini /app/alembic.ini
COPY backend/alembic /app/alembic

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD curl -fsS http://localhost:8000/health || exit 1

CMD ["uvicorn", "hisab.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "2"]
