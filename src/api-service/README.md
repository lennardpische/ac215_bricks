# api-service

The app. A FastAPI backend on port 8000 that also serves the web page. You pick a building and a piece budget,
press **Generate**, and the backend runs the compiler for that building. The page then shows the validator
score, the piece count, a 3D view of the model, the parts list, and `.ldr` / `.csv` downloads.

The compiler (Node + `src/compiler`) is **inside this image**, so Generate runs the same
`compiler pipeline` command `make pipeline` runs, and calls no other container. Reasons and alternatives are in
[WALKTHROUGH.md](WALKTHROUGH.md).

## Run

From the repo root, after `cp .env.example .env`:

```
make build                                    # builds compiler and api-service
make app                                      # http://localhost:8000 (also starts chromadb)
```

Without make: `docker compose up api-service`. On a laptop without Docker (Node 18+ on PATH):

```
cd src/api-service
DATA_DIR=../../data uv run api-service        # same app on http://localhost:8000
```

From the command line:

```
curl localhost:8000/health
curl localhost:8000/api/buildings
curl -X POST localhost:8000/api/generate -H 'Content-Type: application/json' -d '{"building": "washington", "target": 1500}'
curl -O localhost:8000/api/outputs/app-washington-t1500-v0/washington/washington.ldr
```

## Milestone 5: jobs on Redis, daily limits

- Generate jobs keep their state in Redis when `REDIS_URL` is set, so the API can run several replicas: any replica
  answers `GET`/`DELETE /api/v1/jobs/{id}`; the work runs in the replica that took the `POST`. `make up` starts a
  `redis` container. Without `REDIS_URL` everything stays in memory, as in M4.
- Daily generation limits per anonymous user (`X-User-Id` header, else the client IP): Claude 3, Qwen 10, and 100
  Claude builds a day for everyone. Over a limit is `429` with `Retry-After`; `GET /api/v1/limits` shows what is left.
- Design, Redis keys and what happens when Redis is down: [docs/milestone5/JOBS-AND-LIMITS.md](../../docs/milestone5/JOBS-AND-LIMITS.md).

## Milestone 3: API v1, monitoring, Cloud Run

- **`POST /api/v1/predict`**: `{building | program | name+spec, engine: massing|studio, mode: catalogue|program|generate, target}`
  returns pieces, score, validity, studio's liveliness metrics and file URLs. **`GET /api/v1/models`** lists the
  programs per engine. Full reference with curl examples and the security notes on submitted programs:
  [docs/API.md](docs/API.md). OpenAPI at `/docs`.
- **Monitoring**: JSON logs in Cloud Logging's format (severity, message, httpRequest, latency, trace), an
  `X-Request-ID` on every request and log line, Prometheus counters and latency histograms at **`GET /metrics`**.
  Queries, log-based metrics, dashboard and alerts: [../deployment/monitoring/README.md](../deployment/monitoring/README.md).
- **Cloud Run**: listens on `$PORT`, non-root, `/health` probes; `src/deployment/cloudrun/deploy.sh` and
  `cloudbuild.yaml` ([README](../deployment/cloudrun/README.md)). Not run yet (no GCP access when written).
- `engine=studio` needs workstream A's compiler (`--engine studio`); before it is merged the API answers 501.
  `mode=generate` needs workstream D's `generator` CLI and `ENABLE_GENERATE=1`; otherwise 501.
- Evidence of a local run: `evidence/m3-*.txt` and `evidence/m3-server-log.jsonl`.

## Endpoints

| Method and path | What it does |
|---|---|
| `GET /` | Links to `/docs`, `/health` and the frontend (the app itself is `src/frontend-app`) |
| `POST /api/v1/jobs`, `GET`/`DELETE /api/v1/jobs/{id}` | Generate a building in the background and poll it (see `docs/API.md`) |
| `GET /api/v1/limits` | Generations the caller (`X-User-Id`, or the IP) has left today, per generator |
| `GET /health` | `{"status": "ok"}`, polled by the compose healthcheck and Cloud Run's probes |
| `GET /metrics` | Prometheus metrics |
| `POST /api/v1/predict`, `GET /api/v1/models`, `GET /api/v1/health` | API v1, see [docs/API.md](docs/API.md) |
| `GET /api/buildings` | Every building the compiler knows (`key`, `name`, `city`), read from `massing.js` |
| `POST /api/generate` | `{building, target=1500, force=false}`: compile, validate and export one building, then return its summary (scale, pieces, colours, dropped cells, validator result, file URLs) plus the compiler log. Unknown building gives 404; a target outside 60..20000 gives 422 |
| `GET /api/runs` | Every compiled building on disk, from each run's `metrics.csv`, including `make pipeline`'s `latest` |
| `GET /api/outputs/{run_id}/{building}` | The summary of one compiled building |
| `GET /api/outputs/{run_id}/{building}/{file}` | `model.json`, `validation.json`, `<building>.ldr` or `<building>-parts.csv`. Any other name gives 400 |

Interactive docs: http://localhost:8000/docs.

## Files

| Reads | Writes |
|---|---|
| `/data/outputs/<run-id>/<building>/` (its own runs, and anything `make pipeline` wrote) | `/data/outputs/app-<building>-t<target>-v<version>/<building>/`: the compiler's four files, plus `compiler.log` and `metrics.csv` for that run |
| `massing.js` in its own image (the building catalogue) | `/data/outputs/.locks/<run-id>.lock` (empty lock files) |

The run id is built from the inputs. The compiler is deterministic, so a second Generate with the same
building and budget returns the files already on disk; tick "Re-run even if cached" (`force`) to compile again.

## Data version

Generate reads no versioned data: its input is a building key, plus the programs in the compiler's
`massing.js` baked into this image. The output folder records the inputs in its name (`t<target>`,
`v<compiler version>`), and the compiler code version is the git commit the image was built from. In Milestone 3,
the retrieval step will read Josh's ChromaDB collection `manual_steps`, whose every chunk carries
the `snapshot_id` of the raw data it came from.

## Configuration

| Variable | Default | Used for |
|---|---|---|
| `DATA_DIR` | `/data` in the image, `./data` otherwise | Root of the shared data folder |
| `COMPILER_TIMEOUT` | `120` | Seconds before a compile is killed and a 500 is returned |
| `PORT` | `8000` | Container listen port (Cloud Run sets 8080) |
| `API_PORT` | `8000` | Host port only (compose maps it to 8000 in the container) |
| `REDIS_URL` | unset; compose sets `redis://redis:6379/0` | Generate jobs and the daily limit counters in Redis, shared by every API replica. Unset: kept in this process's memory |
| `LIMIT_CLAUDE_PER_DAY` | `3` | Claude generations per user per UTC day (`0` = unlimited) |
| `LIMIT_QWEN_PER_DAY` | `10` | Qwen (`engine=brickspec`) generations per user per UTC day |
| `LIMIT_CLAUDE_GLOBAL_PER_DAY` | `100` | Claude generations per UTC day for all users together |
| `JOBS_POLL_S` / `JOBS_STALE_S` | `1` / `30` | Job heartbeat and remote-cancel check interval; a job without a heartbeat this long is marked failed |

The v1 settings (`PROGRAM_TIMEOUT`, `PROGRAM_MAX_BYTES`, `ENABLE_GENERATE`, `LOG_FORMAT`, ...) are listed in
[docs/API.md](docs/API.md#configuration). The only secret is `ANTHROPIC_API_KEY`, read by the generator in
mode=generate: from `.env` locally, from Secret Manager on Cloud Run.

## Test

```
make test                                     # inside the container (with the compiler's tests)
cd src/api-service && uv run pytest -q        # on a laptop with Node 18+
```

`tests/test_api.py` runs the real compiler into a temporary data folder. It checks the catalogue, Generate and
the cache hit, the downloads, the gallery, the 404 and 422 responses, and that only the four output files can
be fetched (no `../`).

`tests/test_v1.py` covers `/api/v1`: mode inference and schema validation (422s), the OpenAPI document, the
catalogue and program modes against the real compiler with the cache, the size limits (413), the timeout kill
(504), that a program cannot read `ANTHROPIC_API_KEY`, the 501s (studio missing, generate off or not
installed), generate mode end to end with a fake generator CLI, and the studio summary shape.
`tests/test_jobs.py` covers the jobs API on the in-memory store; `tests/test_jobs_redis.py` runs it on fakeredis with
two stores standing for two replicas (GET and cancel from the other one, shared capacity, TTL, a dead replica, Redis
down). `tests/test_limits.py` covers the daily limits: under and over (429, `Retry-After`), reset at UTC midnight,
the global cap, IP fallback, bad user ids, what costs quota, and Redis down. Design:
[docs/milestone5/JOBS-AND-LIMITS.md](../../docs/milestone5/JOBS-AND-LIMITS.md).
`tests/test_observability.py` covers the JSON log format (severity, httpRequest, trace from
`X-Cloud-Trace-Context` and `traceparent`), request ids, `/metrics` counters and histograms, and that unhandled
exceptions are counted and logged with a stack trace.
