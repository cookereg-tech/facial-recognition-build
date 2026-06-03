#!/usr/bin/env bash
# SessionStart hook: prepare the repo so tests and linters run in a fresh web session.
# Installs the lightweight backend test deps and the frontend deps. Idempotent and quiet.
set -euo pipefail
cd "$(dirname "$0")/.."

echo "[session-start] preparing CRS dev environment…"

# Backend (light deps: stub embedder path, no heavy CV stack needed for tests).
if command -v python3 >/dev/null 2>&1; then
  python3 -m venv backend/.venv 2>/dev/null || true
  # shellcheck disable=SC1091
  . backend/.venv/bin/activate
  pip install --quiet --upgrade pip >/dev/null 2>&1 || true
  pip install --quiet -r backend/requirements-dev.txt >/dev/null 2>&1 || \
    echo "[session-start] backend dep install skipped/failed (offline?)"
  deactivate || true
fi

# Frontend.
if command -v npm >/dev/null 2>&1 && [ -d frontend ]; then
  (cd frontend && npm install --silent >/dev/null 2>&1) || \
    echo "[session-start] frontend dep install skipped/failed (offline?)"
fi

echo "[session-start] done. Backend tests: (cd backend && . .venv/bin/activate && pytest)"
