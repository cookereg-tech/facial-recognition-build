# Monitoring & Logging

## Structured logging

All backend logs are JSON (structlog) on stdout — ready for Docker/journald/Loki/CloudWatch.
A redaction processor (`app/core/logging.py`) replaces any field whose key looks
biometric/secret (`embedding`, `vector`, `signature`, `password`, `master_key`, …) with
`[REDACTED]`, so sensitive data can't leak into logs even by accident.

Key events: `user.login`, `index_reloaded`, `detection`, `scheduled_retention_done`,
`insightface_unavailable_using_stub`.

## Metrics

`GET /metrics` exposes Prometheus default process/runtime metrics. Add app counters as
needed, e.g. detections per tier or identify latency:

```python
from prometheus_client import Counter
DETECTIONS = Counter("crs_detections_total", "Detections", ["status"])
DETECTIONS.labels(result.status.value).inc()
```

Scrape example:

```yaml
scrape_configs:
  - job_name: crs-api
    static_configs: [{ targets: ["api:8000"] }]
```

## Health checks

- `GET /health` → `{status, index_size, index_backend}` (use for liveness/readiness).
- Compose defines a Postgres healthcheck; `api` waits for it before starting.

## Audit trail vs logs

Operational logs are ephemeral; the **audit trail** (`audit_logs` table, surfaced at
`/api/v1/admin/audit-logs`) is the durable, queryable record of who did what, when, from
which IP — the source of truth for privacy/compliance review.

## Alerting suggestions

- Spike in `user.login_failed` (credential stuffing).
- `insightface_unavailable_using_stub` in production (model/stack misconfiguration — the
  system is not doing real recognition).
- Retention sweep not observed in 24h.
- 5xx rate / identify-latency SLO breaches.
