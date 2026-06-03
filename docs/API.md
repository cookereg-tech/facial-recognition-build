# API Reference

Base path: `/api/v1`. Interactive docs (OpenAPI/Swagger) are served at `/docs` and the
raw schema at `/openapi.json`. All endpoints except `/auth/login`, `/auth/refresh`,
`/health`, and `/metrics` require a `Bearer` access token.

## Auth

| Method | Path | Role | Body | Notes |
|--------|------|------|------|-------|
| POST | `/auth/login` | – | `{email, password}` | Returns `{access_token, refresh_token, expires_in}` |
| POST | `/auth/refresh` | – | `{refresh_token}` | Rotates tokens; old refresh revoked |
| POST | `/auth/logout` | any | `{refresh_token}` | Revokes the refresh token |
| GET | `/auth/me` | any | – | Current user |

## Consent

| Method | Path | Role | Body | Notes |
|--------|------|------|------|-------|
| POST | `/consent` | staff | `{signature, consent_text_version?}` | Capture opt-in **before** profile exists; returns `consent_id` |
| POST | `/consent/{customer_id}/withdraw` | staff | `{reason?}` | Withdraws consent, removes from recognition |

The signature is encrypted at rest and never returned.

## Customers

| Method | Path | Role | Body | Notes |
|--------|------|------|------|-------|
| POST | `/customers` | staff | `{full_name, consent_id, email?, phone?, notes?}` | Requires a valid, unbound consent |
| POST | `/customers/{id}/photos` | staff | multipart `files[]` | Generates encrypted embeddings |
| GET | `/customers?q=&limit=&offset=` | staff | – | Summary list (no PII, no embeddings) |
| GET | `/customers/{id}` | staff | – | Detail incl. decrypted optional fields |
| PATCH | `/customers/{id}` | staff | `{full_name?, email?, phone?, notes?}` | – |
| DELETE | `/customers/{id}` | **admin** | – | Full erasure (photos, embeddings, consent) |

## Recognition

| Method | Path | Role | Body | Notes |
|--------|------|------|------|-------|
| GET | `/recognition/detections?limit=&status=` | staff | – | Recent detections |
| GET | `/recognition/detections/{id}` | staff | – | View (audited) |
| POST | `/recognition/detections/{id}/confirm` | staff | `{customer_id}` | Confirm or override match (audited) |
| POST | `/recognition/identify` | staff | multipart `file` | On-demand single-frame identify |
| WS | `/ws/detections?token=` | staff | – | Live detection stream |

`identify` and detection payloads return a **suggestion** (status, score, confidence,
matched customer name/photo) — never an embedding.

## Admin

| Method | Path | Role | Body | Notes |
|--------|------|------|------|-------|
| POST | `/admin/users` | admin | `{email, password, role, full_name?}` | – |
| GET | `/admin/users` | admin | – | – |
| PATCH | `/admin/users/{id}` | admin | `{full_name?, role?, is_active?, password?}` | – |
| GET | `/admin/audit-logs?action=&target_id=&limit=&offset=` | admin | – | – |
| GET | `/admin/settings` / PUT `/admin/settings/{key}` | admin | `{value}` | System config |
| GET | `/admin/export/customers` | admin | – | CSV (no embeddings), audited |
| POST | `/admin/retention/run` | admin | – | Manual retention purge |

## System

| Method | Path | Notes |
|--------|------|-------|
| GET | `/health` | `{status, index_size, index_backend}` |
| GET | `/metrics` | Prometheus exposition |

## Error format

FastAPI default: `{"detail": "<message>"}` (or a validation error list for 422).
Common codes: 401 (auth), 403 (RBAC/CSRF), 404, 409 (consent conflicts),
413 (photo too large), 422 (no face / validation), 429 (rate limited).
