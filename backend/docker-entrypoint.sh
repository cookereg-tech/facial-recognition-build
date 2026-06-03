#!/usr/bin/env bash
# Run migrations + seed, then start the API. Used by the `api` service.
set -euo pipefail

echo "[entrypoint] running migrations…"
alembic upgrade head

echo "[entrypoint] seeding roles + admin…"
python -m app.seed

echo "[entrypoint] starting API…"
exec uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers --forwarded-allow-ips='*'
