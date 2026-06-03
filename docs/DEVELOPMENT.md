# Development

## Backend

```bash
cd backend
python -m venv .venv && . .venv/bin/activate
pip install -r requirements-dev.txt      # light stack: stub embedder, no native CV
pytest                                    # 28 tests, SQLite + stub embedder
ruff check .                              # lint
```

For real recognition locally install the full stack: `pip install -r requirements.txt`
and leave `USE_STUB_EMBEDDER=false`. The first run downloads the InsightFace model.

Run the API against a local Postgres:

```bash
export DATABASE_URL=postgresql+psycopg://crs:crs@localhost:5432/crs
export ENCRYPTION_MASTER_KEY=$(python -c "import os,base64;print(base64.b64encode(os.urandom(32)).decode())")
alembic upgrade head && python -m app.seed
uvicorn app.main:app --reload
```

### The stub embedder

When `insightface`/`onnxruntime` aren't importable (or `USE_STUB_EMBEDDER=true`), the
engine uses a deterministic hash-based embedder: the same image always yields the same
512-d vector. This lets the whole pipeline, API, and tests run without the native stack.
It is **not** a real face model — never use it on real people.

## Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173, proxies /api and /ws to :8000
npm run build      # type-check + production build
```

## Optional: auto-prepare web sessions

`scripts/session-start.sh` installs the backend test deps and frontend deps. To run it
automatically at the start of each Claude Code web session, add a `SessionStart` hook to
`.claude/settings.json` pointing at `bash scripts/session-start.sh` (not committed by
default, since it modifies agent startup config).

## Layout

```
backend/app/
  core/        config, security, encryption, logging, rate_limit, middleware, scheduler
  db/          base, session
  models/      SQLAlchemy models (one per entity)
  schemas/     Pydantic request/response models (never expose embeddings)
  recognition/ embedder (InsightFace + stub), faiss_index, engine (tiers)
  services/    audit, storage, enrollment, detection, retention
  api/v1/      auth, customers, consent, recognition, admin, ws
  workers/     camera_worker
  ocr/         optional ID scanning (flagged off)
frontend/src/  pages/, components/, api.ts, auth.tsx, types.ts
```
