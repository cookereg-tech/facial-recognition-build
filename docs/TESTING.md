# Testing Strategy

## Layers

| Layer | Tooling | What it covers |
|-------|---------|----------------|
| Unit | pytest | Tier classification (`classify`/`to_result`), encryption round-trips & AAD binding |
| API/integration | pytest + FastAPI `TestClient` (SQLite) | auth, token rotation, RBAC, consent gating, enrolment, identify, withdrawal, audit |
| Privacy invariants | pytest | embeddings/signatures never appear in any response or log |
| Frontend | `tsc` type-check + `vite build` | compile-time correctness of the SPA |

## Running

```bash
cd backend && . .venv/bin/activate && pytest        # backend
cd frontend && npm run build                         # frontend type-check + build
```

Tests run with `USE_STUB_EMBEDDER=true` and a temporary SQLite DB (see
`tests/conftest.py`), so they need neither Postgres nor the native CV stack.

## Key guarantees asserted

- **False-positive bias:** `test_tiers.py` pins the 0.90/0.70/floor boundaries and that
  an unknown result never carries a customer id.
- **Consent-first:** a customer cannot be created without a valid, unbound consent
  record; a consent can't be reused; withdrawal removes the customer from recognition.
- **No biometric leakage:** `test_embeddings_never_exposed` scans customer-detail and
  identify responses for `embedding`/`vector`; `test_consent_signature_not_returned`
  checks the signature is never echoed back.
- **Audit completeness:** login, consent collection, customer creation, and match
  confirmation each produce an audit row.
- **RBAC:** staff are denied user-management and customer-deletion.

## Suggested additions for production

- Playwright end-to-end (enrol → consent → capture → confirm) against a running stack.
- A recognition-accuracy harness with a labelled face set to tune `THRESHOLD_*` and
  measure the false-positive rate at the chosen operating point.
- Load testing the `/identify` and WebSocket paths.
