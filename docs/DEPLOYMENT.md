# Deployment

> Educational system. Do not deploy against real, non-consenting people — see
> [../PRIVACY.md](../PRIVACY.md).

All targets use the same images; only the host/orchestration differs.

## 0. Configure secrets (all targets)

```bash
cp .env.example .env
# Fill in, generating strong values:
python -c "import os,base64;print('ENCRYPTION_MASTER_KEY=',base64.b64encode(os.urandom(32)).decode())"
openssl rand -hex 32   # JWT_SECRET
openssl rand -hex 24   # WORKER_INGEST_TOKEN
# Set POSTGRES_PASSWORD and SEED_ADMIN_PASSWORD too.
```

## 1. Docker Compose (recommended for single PC / local server)

```bash
docker compose up --build -d
# api runs migrations + seeds the admin on first boot.
# Open https://localhost (accept the self-signed cert).
```

Services: `db`, `api`, `worker`, `web` (nginx TLS on :443, redirect on :80).
First boot downloads the InsightFace model into the `models` volume (a few hundred MB).

### Webcam vs RTSP for the worker

- **RTSP/ONVIF camera:** set `CAMERA_SOURCE=rtsp://user:pass@host/...` in `.env`. No device passthrough needed.
- **Local webcam (Linux host):** uncomment the `devices:` mapping under the `worker` service in `docker-compose.yml`.
- **No real camera (demo):** set `USE_STUB_EMBEDDER=true` and use the dashboard's **Capture & Identify** button against your laptop webcam via the browser (this path doesn't need the worker).

## 2. Windows PC

Docker Desktop can't pass a USB webcam into Linux containers. Two options:

- **Browser capture (simplest):** run `db`, `api`, `web` via `docker compose up db api web`. Use the dashboard's webcam **Capture & Identify** (the browser accesses the camera, not the container).
- **Native worker:** install Python 3.11, `pip install -r backend/requirements.txt`, then:
  ```powershell
  set DATABASE_URL=postgresql+psycopg://crs:crs@localhost:5432/crs
  python -m app.workers.camera_worker
  ```
  with `CAMERA_SOURCE=0` for the default webcam.

## 3. Local server (no Docker)

```bash
# Postgres running and reachable via DATABASE_URL
cd backend && pip install -r requirements.txt
alembic upgrade head && python -m app.seed
uvicorn app.main:app --host 0.0.0.0 --port 8000 --proxy-headers
python -m app.workers.camera_worker            # separate process
cd ../frontend && npm install && npm run build  # serve dist/ behind nginx/caddy with TLS
```

## 4. Cloud

- Build and push `backend` and `frontend` images to your registry.
- Run `api` (1+ replica) and `web` behind a managed load balancer with a real TLS cert
  (replace the self-signed cert step). Terminate TLS at the LB or keep nginx.
- Use a managed PostgreSQL; put `ENCRYPTION_MASTER_KEY` in a secrets manager and load it
  into the container env (swap `KeyProvider` in `app/core/encryption.py` for a KMS-backed
  implementation for envelope key rotation).
- The `worker` only makes sense where it can reach a camera; for cloud demos rely on the
  browser-capture `/identify` path instead.
- **Multi-replica note:** disable the in-process retention scheduler on all but one
  replica (or move it to an external cron job) so the daily purge runs once.

## Health & rollout

- Liveness/readiness: `GET /health`.
- Metrics: `GET /metrics` (Prometheus).
- Migrations are forward-only; the `api` entrypoint runs `alembic upgrade head` on boot.
