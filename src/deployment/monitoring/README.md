# Monitoring the api-service in production

> **Status: created in `ac215-bricks` and receiving traffic (Lenny, 5-8 Nov 2026).** `create.sh` made the email
> channel, the six log-based metrics, the dashboard, the four alert policies and (once the service was public on
> 8 Nov) the `/health` uptime check. Screenshots: `docs/milestone3/screenshots/monitoring-{dashboard,alert-policies,uptime-check}.png`.
> The app side (structured logs, request ids, `/metrics`) is tested in `src/api-service/tests/test_observability.py`
> (`evidence/m3-server-log.jsonl`, `evidence/m3-metrics.txt`). `create.sh` is idempotent: it fills the channel id
> into the alert policies and skips the uptime check unless `PUBLIC=1`. `deploy.sh monitoring` is the older one-shot
> version that still needs the channel id pasted into `alerts/*.json` by hand.

Following Lecture 17's three layers:

| Layer | Question | Signals here |
|---|---|---|
| System health | Is the service up and fast? | Cloud Run's built-in `request_count`, `request_latencies`, `instance_count`, CPU/memory; app `latency_ms` per route; 5xx and exceptions; uptime check on `/health` |
| Model performance | Are the models still good? | validator `score` and `valid` of every fresh prediction (`brickedup_prediction_score`), share of submitted programs that fail to compile (422s), generator failures (502) |
| Data quality / drift | Are the inputs changing? | distribution of `pieces` and `target`, mix of engine and mode, programs rejected for size; compare each week's score/pieces distribution to the benchmark run (`milestone1/baseline/metrics.csv`) |

## What the app emits

**Logs** (stdout, one JSON object per line). Cloud Logging lifts `severity`, `message`, `httpRequest`,
`logging.googleapis.com/trace`, `.../spanId` and `.../sourceLocation` into the LogEntry; the rest is `jsonPayload`:

```json
{"severity": "INFO", "message": "POST /api/v1/predict 200 3324ms", "time": "...", "logger": "brickedup.api",
 "request_id": "evidence-washington-1", "logging.googleapis.com/trace": "projects/ac215-bricks/traces/<id>",
 "httpRequest": {"requestMethod": "POST", "requestUrl": "/api/v1/predict", "status": 200, "latency": "3.324s", ...},
 "route": "/api/v1/predict", "latency_ms": 3324.1, "event": "request"}
{"severity": "INFO", "message": "prediction", "event": "prediction", "engine": "massing", "mode": "catalogue",
 "run_id": "v1-massing-washington-t1500-v0", "key": "washington", "cached": false, "pieces": 1455, "score": 95.0,
 "valid": true, "target": 1500, "compile_seconds": 3.302, "request_id": "evidence-washington-1", ...}
```

`event` is one of `request` (every request except successful `/health` and `/metrics`), `prediction`,
`prediction_failed` (with `status`), `generator_start`. Unhandled exceptions add `stack_trace`, which Error
Reporting groups automatically. Cloud Run's front end also writes its own request log
(`run.googleapis.com/requests`); the app's lines join it through the shared trace id.

**Metrics** at `/metrics` (Prometheus text): see the table in `src/api-service/docs/API.md`. On Cloud Run these
are not scraped by default. Two options: (a) rely on Cloud Run's built-in metrics plus the log-based metrics
below (what the dashboard uses; nothing extra to run), or (b) add the Managed Service for Prometheus sidecar to
the service (`run-gmp-sidecar`, see https://cloud.google.com/stackdriver/docs/managed-prometheus/cloudrun-sidecar)
to scrape `/metrics` every 60 s, which makes the histograms queryable with PromQL. Locally, `curl :8000/metrics`.

## Cloud Logging queries (Logs Explorer)

```
# everything from the service
resource.type="cloud_run_revision" AND resource.labels.service_name="brickedup-api"

# errors and exceptions
resource.type="cloud_run_revision" AND resource.labels.service_name="brickedup-api" AND severity>=ERROR

# one request, every line (the id is in the X-Request-ID response header)
resource.labels.service_name="brickedup-api" AND jsonPayload.request_id="evidence-washington-1"

# slow requests (over 10 s)
resource.labels.service_name="brickedup-api" AND jsonPayload.event="request" AND jsonPayload.latency_ms>10000

# predictions that came out invalid, or scored under 70
resource.labels.service_name="brickedup-api" AND jsonPayload.event="prediction" AND (jsonPayload.valid=false OR jsonPayload.score<70)

# submitted programs that failed, timed out or were too large
resource.labels.service_name="brickedup-api" AND jsonPayload.event="prediction_failed" AND jsonPayload.status=(413 OR 422 OR 504)

# a bad deploy: errors from one revision
resource.labels.service_name="brickedup-api" AND resource.labels.revision_name="brickedup-api-00007-abc" AND severity>=WARNING
```

## Log-based metrics (`log-metrics/*.yaml`)

| Metric | Kind | From | Labels |
|---|---|---|---|
| `brickedup_predictions` | counter | `event="prediction"` | engine, mode, valid, cached |
| `brickedup_prediction_score` | distribution (0-100, 10 buckets) | `score` of uncached predictions | engine |
| `brickedup_prediction_pieces` | distribution (exponential) | `pieces` of uncached predictions | engine |
| `brickedup_prediction_failures` | counter | `event="prediction_failed"` | status, mode, engine |
| `brickedup_request_latency` | distribution (ms) | `latency_ms` of every logged request | route, status |
| `brickedup_app_errors` | counter | `severity>=ERROR` | |

Create one by hand: `gcloud logging metrics create brickedup_predictions --config-from-file log-metrics/brickedup_predictions.yaml`.
They appear as `logging.googleapis.com/user/<name>` and only count entries written after creation.

## Dashboard (`dashboard.json`)

`gcloud monitoring dashboards create --config-from-file src/deployment/monitoring/dashboard.json` creates
"BrickedUp API (Cloud Run)", 11 tiles:

1. Requests/s by response class (2xx/4xx/5xx), stacked
2. Request latency p50 / p95 / p99 (Cloud Run)
3. 5xx error rate
4. App latency p95 by route (log-based; separates cached hits from compiles)
5. Instances, active vs idle (cold starts, scaling)
6. CPU and memory utilisation p99 (sizing; memory includes the in-memory `/data`)
7. Predictions/min by engine, mode and validity
8. Validator score p5 / p50 by engine (model quality over time)
9. Pieces per model p50 / p95 (what users ask for: input drift)
10. Prediction failures by HTTP status
11. Logs panel: severity >= ERROR

## Alert policies (`alerts/*.json`)

Replace `REPLACE_WITH_CHANNEL_ID` with a notification channel first
(`gcloud beta monitoring channels create --type email --channel-labels email_address=<you> --display-name brickedup`,
then `gcloud beta monitoring channels list`). Create with `gcloud alpha monitoring policies create --policy-from-file <file>`.

| File | Fires when | Why |
|---|---|---|
| `5xx-rate.json` | 5xx > 0.05/s for 5 min | the service is failing; first check is the newest revision, then `deploy.sh rollback` |
| `latency-p95.json` | p95 latency > 30 s for 10 min | compiles queueing: raise max-instances or lower concurrency |
| `score-drop.json` | median validator score < 70 over 1 h | model-quality regression (compiler or generator change); the M1 benchmark median is ~92 |
| `uptime.json` | the `/health` uptime check fails | the service is down or cannot start |

Further suggestions, not written as files: alert on `brickedup_prediction_failures{status="504"}` > 5 in 10 min
(programs hitting the timeout, possible abuse); on `instance_count` at max-instances for 15 min (capacity);
on billing budget 50/90/100 %; on generate-mode 502 rate once the generator is enabled. Following L17, alerts
route to a person who investigates; none of them roll back automatically.

## On GKE (Milestone 5)

The same app logs reach Cloud Logging from the GKE pods (`resource.type="k8s_container"`, namespace `brickedup`,
container `api`); Autopilot ships stdout and parses the JSON lines exactly as Cloud Run does. What changed:

- **Log-based metrics** match both the Cloud Run service and the GKE `api` container, so one set of metrics covers
  both deployments while they run side by side.
- **`dashboard-gke.json`** ("BrickedUp app (GKE)"): requests/s and p95 latency at the load balancer, running pods
  per workload (the chart for the scaling demo), CPU against requests, memory, restarts, predictions and the
  validator score.
- **Alerts:** `alerts/5xx-rate-gke.json` on the load balancer's 5xx rate; `score-drop.json` has a GKE condition
  next to the Cloud Run one.
- **Uptime check** on the public host: `GKE_HOST=$(cd ../gke && pulumi stack output host) PUBLIC=1 ./create.sh`.

```
# Logs Explorer: the GKE api pods
resource.type="k8s_container" AND resource.labels.namespace_name="brickedup" AND resource.labels.container_name="api"
```

## Weekly drift check (manual for now)

Export a week of `event="prediction"` lines (`gcloud logging read ... --format json`) and compare the `score`
and `pieces` distributions against the benchmark (`milestone1/baseline/metrics.csv`, and the M3 evaluation
report) with a two-sample KS test, per engine. A significant shift is a prompt to look, not to retrain.
