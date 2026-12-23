# Observability

Monitor and debug your application in production.

## Levels

The observability level controls logging and metrics. It is independent of error
tracking, which is enabled separately by the "Include Sentry error tracking?" prompt.

### Minimal

- Structured JSON logging
- Health and readiness endpoints (`/health/alive/`, `/health/health/`)

### Standard

- Everything in Minimal
- Production request logging with enriched fields (per-request and Celery task logs)

### Full

- Everything in Standard
- **Prometheus** metrics (`django-prometheus`)
- **OpenTelemetry** distributed tracing

With the Kubernetes deployment target, the Full level also generates a Prometheus
`ServiceMonitor` and a Grafana dashboard under `deploy/k8s/monitoring/`.

## Prometheus metrics

`/metrics` answers only requests that send `Authorization: Bearer <METRICS_TOKEN>`.
Everyone else gets a 403, and while `METRICS_TOKEN` is unset nobody can read it. Set
the variable on the app and give Prometheus the same token:

```yaml
scrape_configs:
  - job_name: my-project
    authorization:
      credentials: <METRICS_TOKEN>
    static_configs:
      - targets: ["my-project.example.com"]
    scheme: https
```

The endpoint answers before the host check and the HTTPS redirect, so Prometheus can
also scrape each container by IP over plain HTTP inside your network. The Kubernetes
`ServiceMonitor` does that and reads the token from `METRICS_TOKEN` in the app Secret.

Gunicorn serves requests from several worker processes. The generated `gunicorn.conf.py`
turns on `prometheus_client`'s
[multiprocess mode](https://prometheus.github.io/client_python/multiprocess/), so the
workers share their metrics through files in a temporary directory and every scrape
returns the totals for the whole instance. That mode has no per-process metrics such as
`process_cpu_seconds_total` or `python_gc_objects_collected_total`. Projects with
Channels serve from a single Daphne process and don't need it.

## Error tracking (Sentry)

Sentry is controlled by its own prompt, not the observability level, so it works at
any level. When enabled it is wired in `config/settings/prod.py` and reads
`SENTRY_DSN` from the environment; at the Full level the Redis integration is added
as well.

See the [Features Overview](overview.md) for the full option list.
