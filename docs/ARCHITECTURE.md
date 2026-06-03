# Architecture & Tech Stack

> Educational consent-based system. Read [../PRIVACY.md](../PRIVACY.md) first.

## 1. System overview

CRS has four runtime components plus a database:

| Component | Tech | Responsibility |
|-----------|------|----------------|
| **API** | FastAPI / Uvicorn | Auth, RBAC, customer/consent/recognition/admin endpoints, WebSocket hub, audit logging, retention scheduler |
| **Camera worker** | Python + OpenCV + InsightFace | Reads webcam/RTSP frames, detects+embeds faces, identifies against the index, emits detection events |
| **Web** | React + TS (Vite) behind nginx | Dashboard, enrolment/consent, profiles, admin; nginx terminates TLS and proxies API/WS/media |
| **DB** | PostgreSQL 16 | All persistent state; embeddings stored encrypted |

```
        ┌──────────────┐   frames    ┌─────────────────────┐
 webcam │ camera_worker │────────────▶│ embedder (ArcFace)  │
 / RTSP └──────┬───────┘             └─────────┬───────────┘
               │ detection event + broadcast    │ 512-d vector
               ▼                                 ▼
        ┌─────────────┐   reload      ┌──────────────────┐
        │  PostgreSQL │◀─────────────▶│  FAISS index     │ (in API + worker)
        │ (encrypted  │               └──────────────────┘
        │ embeddings) │
        └──────┬──────┘
               │ SQLAlchemy
        ┌──────▼──────┐   WS/REST    ┌─────────────┐  HTTPS  ┌──────────┐
        │  FastAPI    │◀────────────▶│   nginx     │◀───────▶│ browser  │
        │  (JWT/RBAC) │              │ (TLS, proxy)│         │  (SPA)   │
        └─────────────┘              └─────────────┘         └──────────┘
```

## 2. Tech-stack justification

- **FastAPI** — async, first-class OpenAPI docs, Pydantic validation, native WebSocket; ideal for a JSON API with a live stream.
- **InsightFace (SCRFD + ArcFace)** — state-of-the-art open-source face embeddings; ArcFace's angular-margin embeddings give well-separated 512-d vectors, which is what lets us bias against false positives with a high cosine threshold.
- **FAISS** — exact inner-product search; trivially fast at our scale (≤1000 customers). A numpy brute-force fallback keeps the system runnable without the native wheel.
- **PostgreSQL** — reliable relational store; JSON columns for audit detail/settings; easy encryption-at-column-level via app-side AES-GCM. (pgvector is a viable alternative to FAISS if you prefer in-DB search.)
- **AES-256-GCM envelope encryption** — authenticated encryption with per-record nonces and the customer id bound as AAD, so a stolen row can't be decrypted without the master key and can't be transplanted to another customer.
- **Argon2id** — memory-hard password hashing (OWASP-recommended).
- **React + TanStack Query** — predictable data fetching and a responsive 3-panel dashboard.

## 3. Recognition flow & false-positive bias

1. A frame yields one or more faces (worker) or a single uploaded image (`/identify`).
2. The best face → ArcFace embedding → L2-normalised → FAISS cosine search.
3. The top score maps to a tier:
   - **≥ 0.90** → *Likely Match*
   - **0.70–0.89** → *Possible Match* (verify-identity warning)
   - **floor–0.69** → *Low Confidence* (unreliable warning; UI steers to "create new profile")
   - **< 0.45 (floor)** or no candidate → *Unknown*
4. The engine returns only a **suggestion**. No tier auto-confirms or auto-enrols; staff make the call, which is recorded in the audit log.

Thresholds are configurable (`THRESHOLD_*`). The defaults intentionally favour "unknown / create new profile" over a risky match.

## 4. Security model

- TLS everywhere (nginx). HSTS + CSP + anti-clickjacking headers on every response.
- JWT access (15 min) + rotating refresh (server-side revocation via `refresh_tokens`).
- RBAC: `staff` vs `admin`; admin-only for user management, audit, deletion, settings, export, retention.
- Rate limiting (slowapi) with a stricter login/refresh bucket.
- Embeddings & sensitive PII (email/phone/notes, consent signatures) encrypted at rest; embeddings never serialised to API responses or logs (enforced by a log redaction processor and covered by a test).

## 5. Data model

See [../backend/app/models](../backend/app/models) and the migration in
[../backend/alembic/versions/0001_initial.py](../backend/alembic/versions/0001_initial.py).
Entities: `roles`, `users`, `refresh_tokens`, `customers`, `customer_photos`,
`face_embeddings`, `consent_records`, `detection_events`, `audit_logs`, `system_settings`.
Indexes cover all foreign keys and common filter columns (email, name, status, action, timestamps).
