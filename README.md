# Customer Recognition System (CRS)

> **⚠️ Educational / personal build.** This project exists to learn how real-time,
> embedding-based facial recognition works end-to-end. It is intended to be run by a
> developer **on themselves, locally**, using a standard webcam. It is **not** a
> production surveillance product. Before reading the code, read **[PRIVACY.md](./PRIVACY.md)**.

CRS is a full-stack reference implementation of a consent-based customer recognition
system: a FastAPI backend, a React/TypeScript dashboard, an InsightFace (SCRFD + ArcFace)
recognition pipeline with FAISS similarity search, encrypted-at-rest biometric storage,
role-based access control, digital-consent enrolment, and full audit logging.

## What it does

- Reads frames from a **local webcam** (default) or an RTSP/ONVIF camera.
- Detects faces, generates 512-d ArcFace embeddings, and searches a FAISS index of
  enrolled, consenting people.
- Surfaces matches on a live dashboard with confidence tiers and a **decision-support**
  UX — staff always make the final call; the system never auto-enrols or auto-confirms.
- Enrols people only after explicit, digitally-signed consent, with full
  withdrawal/deletion workflows and a 5-year retention policy.

## Design principle

The system is a **decision support tool, not an authority.** It biases hard against
false positives: high default match threshold, explicit "verify identity" and
"unreliable" warnings below 90%, and a human confirmation step at every tier.

## Quick start (local self-test)

```bash
cp .env.example .env            # then edit secrets
docker compose up --build       # api, worker, db, web, nginx
# open https://localhost (accept the self-signed cert)
# log in with the seeded admin (see .env), enrol yourself, point the worker at your webcam
```

For development without Docker, see [docs/DEVELOPMENT.md](./docs/DEVELOPMENT.md).

## Architecture

```
                    ┌─────────────┐
   webcam / RTSP ──▶│ camera_worker│──embeddings──▶ FAISS index
                    └──────┬──────┘                     ▲
                           │ detection events           │ enrol
                           ▼                             │
   React dashboard ◀─WS─── FastAPI API ──SQLAlchemy──▶ PostgreSQL
                           │                          (encrypted embeddings)
                           └── JWT auth / RBAC / audit log / nginx TLS
```

See [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) for the full description, tech-stack
justification, and the database schema.

## Repository layout

| Path | What |
|------|------|
| `backend/` | FastAPI app, recognition engine, camera worker, migrations, tests |
| `frontend/` | React + TypeScript + Vite dashboard |
| `nginx/` | TLS reverse proxy config |
| `docs/` | Architecture, API, deployment, development guides |
| `docker-compose.yml` | Full local stack |
| `PRIVACY.md` | Consent model and the legal limits on deploying this |

## License

See [LICENSE](./LICENSE). The privacy obligations in [PRIVACY.md](./PRIVACY.md) apply
regardless of license.
