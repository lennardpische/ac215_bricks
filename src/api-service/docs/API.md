# BrickedUp API (v1)

The api-service turns a building into a buildable brick model and returns the model's numbers and files. It is
one FastAPI app; the compiler (Node + `src/compiler`) runs inside the same container as a subprocess.

- Local: `cd src/api-service && DATA_DIR=../../data uv run api-service` serves http://localhost:8000
  (`PORT=8810` to change it). Docker: `make app`.
- Cloud Run: the URL printed by `src/deployment/cloudrun/deploy.sh url` (deployment: `src/deployment/cloudrun/README.md`).
- Interactive docs: `/docs` (Swagger UI) and `/openapi.json`. Every v1 request and response model there has examples.

In the examples, `B=http://localhost:8000` (or the Cloud Run URL). If the service is IAM-only (not public), add
`-H "Authorization: Bearer $(gcloud auth print-identity-token)"` to each `curl`.

## API contract

Every route the service answers. Bodies are JSON unless noted; every response carries an `X-Request-ID` header.
Errors are `{"detail": ...}` (a message, `{error, log}` for compiler failures, or pydantic's list for 422).

| Method | Path | Request | Success | Errors | Used by |
|---|---|---|---|---|---|
| `POST` | `/api/v1/predict` | `PredictRequest`: `building`, `program` or `name` (+ `engine`, `generator`, `target`, `spec`, `photo`, `agent`); header `X-User-Id` | `200` model summary (below) | 400, 404, 413, 422, 429, 500, 501, 502, 503, 504 | frontend (catalogue builds), curl |
| `POST` | `/api/v1/jobs` | `PredictRequest` with `mode` = `generate`; header `X-User-Id` | `202` job, `Location: /api/v1/jobs/{id}` | 400, 422, 429, 501, 503 | frontend (Generate panel) |
| `GET` | `/api/v1/jobs/{id}` | | `200` job; `result` = the predict body once `succeeded` | 404, 503 | frontend, polled every 1.5 s |
| `DELETE` | `/api/v1/jobs/{id}` | | `200` job, ends `cancelled` | 404, 409, 503 | frontend (Cancel) |
| `GET` | `/api/v1/limits` | header `X-User-Id` | `200` generations left today per generator | 400, 503 | frontend (before Generate) |
| `GET` | `/api/v1/models` | | `200` programs per engine, modes served, limits | | frontend (picker, Generate on or off) |
| `GET` | `/api/v1/health` | | `200` Node version, engines, generate on or off, Cloud Run revision | | ops |
| `GET` | `/health` | | `200` `{"status": "ok"}` | | compose healthcheck, Cloud Run probes, uptime check |
| `GET` | `/metrics` | | `200` Prometheus text | | monitoring |
| `GET` | `/api/outputs/{run_id}/{key}` | | `200` summary of a compiled model | 400, 404 | frontend (deep links) |
| `GET` | `/api/outputs/{run_id}/{key}/{file}` | `file` = `model.json`, `validation.json`, `<key>.ldr`, `<key>-parts.csv` | `200` the file | 400, 404 | frontend (viewer, downloads) |
| `GET` | `/` | | `200` a browser gets a work-in-progress page; anything else gets links to `/docs`, `/health` and the frontend as JSON | | people who open the API URL |
| `GET` | `/docs`, `/openapi.json` | | Swagger UI, OpenAPI schema | | developers |
| `GET`, `POST` | `/api/buildings`, `/api/generate`, `/api/runs` | | Milestone 2 routes, unchanged but hidden from `/docs` (nothing uses them; see [docs/MILESTONES.md](../../../docs/MILESTONES.md)) | | M2 scripts |

The API serves no app of its own: the app is `src/frontend-app`, a separate service. `GET /` only says where to go.

## POST /api/v1/predict

### Request

| Field | Type | Default | Meaning |
|---|---|---|---|
| `engine` | `"massing"`, `"studio"` or `"brickspec"` | `massing` | Model 0 (massing solids voxelised and tiled), the Brick Studio design language (facades, roofs, setting), or (mode=generate only) the **student agent**: the fine-tuned small model writes BrickSpec JSON for the real footprint, see below |
| `mode` | `"catalogue"`, `"program"`, `"generate"` | inferred | `catalogue` if `building` is given, `program` if `program` is given, `generate` if only `name` is given |
| `building` | string | | mode=catalogue: a key from `GET /api/v1/models` for that engine |
| `program` | string | | mode=program: program source text, at most 200 KB (`PROGRAM_MAX_BYTES`) |
| `name` | string | | mode=generate: the building to design; mode=program: the key the program is saved under (slugged) |
| `spec` | object | | mode=generate: optional building spec (the buildings-dataset record: `height_m`, `footprint_m`, ...) |
| `photo` | string | | mode=generate, engine=studio only: the visitor's photo as a data URL (`data:image/jpeg;base64,...`; JPEG, PNG, GIF or WebP). Claude's designer treats it as the main reference. The whole body must fit `MAX_BODY_BYTES` (1 MB), so shrink it first (the frontend sends 1568 px JPEGs). Deleted when the run ends; never stored with the job |
| `target` | int, 60..20000 | 1500 | Piece budget (1500 is the benchmark budget) |
| `version` | string of digits | `"0"` | Compiler version flag |
| `force` | bool | false | Recompile even when this exact input is already on disk |
| `agent` | object | | engine=brickspec only: `{n: 1..16 = 4, repair_rounds: 0..5 = 2, fallback: "none" \| "teacher" = "none"}` |

Unknown fields, two inputs at once, or a mode without its input are rejected with 422; so are `engine=brickspec`
outside mode=generate, `agent` without `engine=brickspec`, and `agent` values out of range.

Program formats: a **massing** program is a CommonJS module exporting one building entry, or `(api) => entry`
(`src/compiler/js/ENCODING.md`, example `src/compiler/js/examples/stepped-tower.js`). A **studio** program is a
CommonJS module exporting `{ key, title, design(B, Math) { ... } }` (`src/compiler/studio/LANGUAGE.md`).

### Response (200)

```json
{
  "run_id": "v1-massing-washington-t1500-v0",
  "key": "washington",
  "name": "Washington Monument 1:144",
  "engine": "massing",
  "mode": "catalogue",
  "cached": false,
  "pieces": 1455,
  "score": 95.0,
  "valid": true,
  "scale": "1:144",
  "colours": 2,
  "dropped_cells": 0,
  "target": 1500,
  "lively": null,
  "validation": {"valid": true, "score": 95.0, "collisions": 0, "floating": 0, "disconnected": 0, "weak": 0, "errors": [],
                 "warnings": ["All elevated parts meet the minimum support threshold."]},
  "files": {
    "model": "/api/outputs/v1-massing-washington-t1500-v0/washington/model.json",
    "validation": "/api/outputs/v1-massing-washington-t1500-v0/washington/validation.json",
    "ldr": "/api/outputs/v1-massing-washington-t1500-v0/washington/washington.ldr",
    "parts": "/api/outputs/v1-massing-washington-t1500-v0/washington/washington-parts.csv"
  },
  "compile_seconds": 3.302,
  "request_id": "evidence-washington-1",
  "generator": null,
  "program_source": null,
  "log": "$ compiler --data-dir $DATA_DIR pipeline --buildings washington ..."
}
```

(Real output from `evidence/m3-predict-massing.txt`, with the log shortened. It matches the Milestone 1 baseline row: 1455 pieces, 95/100.) For the
studio engine, `lively` carries the liveliness metrics from `validation.json` and `pieces` comes from the
validator. For mode=generate, `generator` is the generator's `summary.json` and `program_source` the program it
wrote. `log` is the compiler output with server paths replaced by `$DATA_DIR` and `<compiler>`.

### engine=brickspec: the student agent

`{"mode": "generate", "engine": "brickspec", "name": ..., "spec": {...}, "agent": {...}}` runs
`generator generate --engine brickspec --client student --n N --repair-rounds R --fallback F --target T --data-dir $DATA_DIR`
(src/generator, "Student agent"): N BrickSpec samples from the fine-tuned student, each expanded + compiled and
scored shape-first; repair rounds that show the student its best attempt and the concrete defects; with
`fallback: "teacher"`, an escalation to the LLM teacher when the student stays below the bar (accepted teacher
specs are appended to `$DATA_DIR/distill/escalations.jsonl` as training rows). The winner (`<key>.spec.json`) is
then compiled here with `compiler pipeline --spec-input`, through the same untrusted-run limits as a program.
`spec` must carry (or the buildings dataset must have) `height_m` and `footprint_m`; optional `reference_spec` (a gold
BrickSpec) or `reference_profile` (10 silhouette bands) turns on the silhouette check. The response adds:

```json
"brickspec": {"tiers": [{"top_m": 25, "inset_m": 0}, {"top_m": 90, "inset_m": 8}, {"top_m": 320, "scale": 0.45}, {"top_m": 381, "scale": 0.25}],
              "roof": {"type": "spire", "height_m": 62, "scale": 0.08}},
"agent": {"candidates_tried": 4, "rounds": 2, "student_samples": 4, "best_score": 0.960, "shape_iou": 0.966,
          "silhouette_error": 0.007, "winner": "teacher", "escalated": true, "escalation_accepted": true,
          "stop_reason": "escalated_accepted", "defects": []}
```

(A real run through this API with the real generator CLI, a scripted FakeStudent (`STUDENT_FAKE`) whose squat and
slab specs stay below the bar, and a scripted teacher (`TEACHER_FAKE`): 632 pieces, valid, 94/100.) `generator`
still carries the full summary (every round's history, the student's best, the bar). The server needs the student
weights (`STUDENT_ADAPTER`, optionally `STUDENT_BASE`; torch in the generator's environment), and
`ANTHROPIC_API_KEY` for `fallback: "teacher"`. `STUDENT_FAKE` / `TEACHER_FAKE` (paths to scripts) make the
generator run without weights or keys, for tests and demos.

### Errors

| Status | When | Body |
|---|---|---|
| 404 | `building` is not a key of that engine | `{"detail": "unknown massing building 'atlantis'; see GET /api/v1/models"}` |
| 413 | program over `PROGRAM_MAX_BYTES`, or request body over `MAX_BODY_BYTES` | `{"detail": "program is 250005 bytes; the limit is 200000 (PROGRAM_MAX_BYTES)"}` |
| 422 | request fails validation, or the submitted program does not compile | pydantic's error list, or `{"detail": {"error": "compiler exited with 1", "log": "..."}}` |
| 500 | a catalogue key failed to compile (a bug on our side) | `{"detail": {"error", "log"}}` |
| 501 | `engine=studio` on a build without the studio engine (`brickspec` without `--spec-input`); `mode=generate` when it is off or not installed | `{"detail": "mode=generate is turned off on this deployment (set ENABLE_GENERATE=1; it calls a paid LLM)"}` |
| 502 | the generator failed, wrote no program / `<key>.spec.json`, or wrote one that does not compile | `{"detail": {"error", "log"}}` |
| 504 | the compiler (`PROGRAM_TIMEOUT` for programs, `COMPILER_TIMEOUT` for keys) or the generator timed out | `{"detail": {"error": "compiler timed out after 60 s", "log": ""}}` |

Every response carries an `X-Request-ID` header (yours, if you sent one); the same id is in every log line.

### Caching

The compiler is deterministic, so the run id is the cache key: `v1-<engine>-<key>-t<target>-v<version>` for a
catalogue key, `v1-<engine>-p<sha256[:12]>-t<target>-v<version>` for program source (the hash covers the source
and its key). A repeat returns `cached: true` in milliseconds. Generate runs are never cached
(`v1-<engine>-g-<slug>-<random>`), since the LLM is not deterministic.

## Generate jobs: POST/GET/DELETE /api/v1/jobs

Generating a building takes tens of seconds (the LLM agent, then the compiler), too long for one browser request,
so the frontend starts a job and polls it. The design and the reasons are in `docs/milestone4/GENERATE-JOBS.md`.
`POST /api/v1/predict` with `mode=generate` still works and blocks until the model is built.

**Start.** `POST /api/v1/jobs` takes the same body as `/predict` with `mode` = `generate` (or just `name`). It checks
the body, that generate is on and that the engine exists, then answers `202` at once:

```json
{"id": "j-3f9c2a71b04e", "status": "queued", "stage": null, "message": null,
 "request": {"mode": "generate", "name": "Lowell House", "engine": "studio", "target": 1500, "version": "0", "force": false},
 "created_at": "2026-11-28T15:04:05Z", "updated_at": "2026-11-28T15:04:05Z", "elapsed_s": 0.0, "result": null, "error": null}
```

**Poll.** `GET /api/v1/jobs/{id}` returns the same object as it changes:

| Field | Values |
|---|---|
| `status` | `queued`, then `running`, then one of `succeeded`, `failed`, `cancelled` (final) |
| `stage` | while running: `generating` (the agent writes the program), then `compiling` (the compiler builds it); `null` otherwise |
| `message` | one line for the UI, e.g. `Writing the program` |
| `elapsed_s` | seconds since the job was created (stops when it finishes) |
| `result` | when `succeeded`: exactly the body `POST /api/v1/predict` returns |
| `error` | when `failed`: `{status, detail}`, the status code and detail `/predict` would have answered (502 generator failed or wrote a program that does not compile, 504 timed out) |

**Cancel.** `DELETE /api/v1/jobs/{id}` kills the generator or compiler subprocess and the job ends `cancelled`;
`409` if it had already finished.

**Limits.** `JOBS_MAX_RUNNING` jobs run at once (default 2); up to `JOBS_MAX_QUEUED` more wait as `queued` (default
10), past that `POST` answers `429`. Finished jobs are kept for `JOBS_TTL_S` (default 3600 s), then `GET` answers
`404`; their output files stay in `DATA_DIR`. With `REDIS_URL` set, job state is in Redis and any API replica answers
`GET` and `DELETE`, and the 429 cap counts jobs on every replica; without it, jobs live in the API process and a
restart forgets them. Redis unreachable: `503`.

**Daily limits.** Each accepted generation counts against the caller's budget for its generator: Claude (engines
`massing`, `studio`) 3 per user per UTC day and 100 for everyone, Qwen (`brickspec`, or `"generator": "qwen-rag"`)
10 per user. The caller is the `X-User-Id` header (8-64 characters of `A-Z a-z 0-9 _ -`), or the client IP without it.
Over a limit: `429`, `Retry-After`, and `{detail, limit, generator, scope, max, used, remaining, reset_at,
retry_after_s}`. `GET /api/v1/limits` returns what is left. Details, Redis keys and failure modes:
[docs/milestone5/JOBS-AND-LIMITS.md](../../../docs/milestone5/JOBS-AND-LIMITS.md).

**Without an API key.** `GENERATOR_FAKE_SCRIPT=/path/script.json` (with `ENABLE_GENERATE=1`) runs the generator with
its scripted model (`--client fake`, or `--student-fake` for `brickspec`) instead of the Claude API: the whole job
path, with the real compiler, at no cost. The tests and CI's system job use it.

```bash
id=$(curl -s -X POST $B/api/v1/jobs -H 'Content-Type: application/json' -d '{"name": "Lowell House", "engine": "studio"}' | jq -r .id)
curl -s $B/api/v1/jobs/$id | jq '{status, stage, elapsed_s}'      # repeat until status is final
curl -s $B/api/v1/jobs/$id | jq .result.files                      # the model's files once it succeeded
curl -s -X DELETE $B/api/v1/jobs/$id                                # or cancel it
```

## curl examples

```bash
B=http://localhost:8000

# health, the catalogue, what this deployment serves
curl -s $B/health
curl -s $B/api/v1/models | python3 -m json.tool

# 1. a catalogue building, massing engine (model 0)
curl -s -X POST $B/api/v1/predict -H 'Content-Type: application/json' \
  -d '{"building": "washington", "engine": "massing", "target": 1500}'

# 2. the same with the studio engine (needs workstream A's compiler; 501 before it is merged)
curl -s -X POST $B/api/v1/predict -H 'Content-Type: application/json' \
  -d '{"building": "lowell", "engine": "studio", "target": 3000}'

# 3. your own program: JSON-encode the file into the request body
python3 -c 'import json,sys; print(json.dumps({"mode": "program", "engine": "massing", "name": "stepped-tower",
  "target": 600, "program": open(sys.argv[1]).read()}))' src/compiler/js/examples/stepped-tower.js > /tmp/req.json
curl -s -X POST $B/api/v1/predict -H 'Content-Type: application/json' -d @/tmp/req.json

# 4. the LLM generator (needs ENABLE_GENERATE=1, the generator CLI and ANTHROPIC_API_KEY on the server)
curl -s -X POST $B/api/v1/predict -H 'Content-Type: application/json' \
  -d '{"mode": "generate", "engine": "studio", "name": "Lowell House", "spec": {"city": "Cambridge", "height_m": 45}}'

# 5. the student agent (ENABLE_GENERATE=1, STUDENT_ADAPTER on the server; fallback teacher also needs ANTHROPIC_API_KEY)
curl -s -X POST $B/api/v1/predict -H 'Content-Type: application/json' \
  -d '{"engine": "brickspec", "name": "Empire State Building", "target": 600,
       "spec": {"city": "New York", "height_m": 443, "footprint_m": [[0,0],[129,0],[129,57],[0,57]]},
       "agent": {"n": 8, "repair_rounds": 2, "fallback": "teacher"}}'

# download the files a prediction lists
curl -s -O $B/api/outputs/v1-massing-washington-t1500-v0/washington/washington.ldr
curl -s -O $B/api/outputs/v1-massing-washington-t1500-v0/washington/washington-parts.csv

# metrics
curl -s $B/metrics | grep ^brickedup_
```

Recorded runs of each of these (and the error paths) are in `src/api-service/evidence/m3-*.txt`.

## Security of submitted programs

A program is JavaScript, and the compiler runs it by `require()`-ing it in Node. **Anyone who can call
`/api/v1/predict` with `mode=program` can run code in the container.** What the API does about it:

| Control | Where | Effect |
|---|---|---|
| Size limit 200 KB (`PROGRAM_MAX_BYTES`), body limit 1 MB (`MAX_BODY_BYTES`), no NUL bytes | `predict.check_program`, middleware | 413 / 422 before anything runs |
| Only through the compiler subprocess, never `eval` in the API process | `runner.pipeline` | a crash or hang cannot take down the server |
| Wall-clock timeout 60 s (`PROGRAM_TIMEOUT`), then the whole process group is killed | `runner.run_command` | `while(true){}` gives 504 (tested) |
| `RLIMIT_CPU` and `RLIMIT_FSIZE` (200 MB per file), V8 heap cap 512 MB (`NODE_MAX_OLD_SPACE`) | `runner._LIMITER`, `NODE_OPTIONS` | bounded CPU, disk and memory per run |
| Scrubbed environment: only `PATH`, `HOME`, `LANG`, `DATA_DIR`, `NODE_OPTIONS` | `runner._sandbox_env` | the program cannot read `ANTHROPIC_API_KEY` or `GOOGLE_*` from `process.env` (tested) |
| Non-root user (uid 10001) in the image | `Dockerfile` | no root inside the container |
| Cloud Run: gVisor sandbox, its own service account with only log/metric/trace writer roles, `--max-instances 3` | `deploy.sh` | the blast radius is one disposable instance with no data access and a spend cap |
| Server paths redacted from returned logs | `runner.redact` | |

**What is not prevented (be honest about it):** the Node process is sandboxed only by the container. A program
can still read any file the container user can read (the app code, other users' outputs and programs under
`DATA_DIR`), open outbound network connections, spawn child processes (`require('child_process')`), and use its
full CPU/time budget. On Cloud Run the metadata server is reachable, so a program could obtain a token for the
runtime service account; that account is deliberately given no data roles, but it can still write logs and
metrics. With `mode=generate` enabled, `ANTHROPIC_API_KEY` is in the server's environment (not the program's),
and a program could in principle read it from `/proc/<parent pid>/environ` because it runs as the same user.
**Keep `ENABLE_GENERATE` off on a public URL**, or make the service IAM-only when it is on.

Plan for Milestone 4:
1. Run user programs in a real JS sandbox: [`isolated-vm`](https://github.com/laverdet/isolated-vm) (a separate
   V8 isolate with no `require`, `process` or I/O, and hard memory/time limits) inside the compiler, with the
   design-language API passed in explicitly; or Node's permission model (`node --permission`, no fs-write,
   child-process or worker access) as a cheaper first step.
2. Move program compiles to a separate Cloud Run **job** (or a second service) with no service-account roles, no
   secrets and egress blocked (`--vpc-egress all-traffic` to a VPC without NAT), so even an escape reaches nothing.
3. A different OS user for the compile than for the API process, so `/proc/<pid>/environ` of the server is unreadable.
4. Per-IP rate limiting (Cloud Armor in front of a load balancer, or an API gateway with keys).

## Monitoring

Logs are JSON lines on stdout in Cloud Logging's structured format (`severity`, `message`, `httpRequest`,
`logging.googleapis.com/trace`, `request_id`, plus `event`, `route`, `latency_ms`, and for predictions `engine`,
`mode`, `pieces`, `score`, `valid`, `cached`). `/metrics` exposes:

| Metric | Type | Labels |
|---|---|---|
| `brickedup_http_requests_total` | counter | method, route, status |
| `brickedup_http_request_duration_seconds` | histogram | method, route |
| `brickedup_http_errors_total` | counter | route, kind (`server_error`, `exception`, `client_error`, `not_implemented`) |
| `brickedup_requests_in_progress` | gauge | |
| `brickedup_predictions_total` | counter | engine, mode, outcome (`ok`, `cached`, `invalid`, `error`, `rejected`, `unavailable`) |
| `brickedup_prediction_score` | histogram | engine |
| `brickedup_prediction_pieces` | histogram | engine |
| `brickedup_compile_duration_seconds` | histogram | engine, mode |
| `brickedup_program_rejected_total` | counter | reason (`too_large`, `not_text`) |

`route` is the route template, so label cardinality stays bounded. Cloud Logging queries, log-based metrics,
the dashboard and alert policies: `src/deployment/monitoring/README.md`.

## Configuration

| Variable | Default | Used for |
|---|---|---|
| `DATA_DIR` | `/data` in the image, `./data` otherwise | Root of the shared data folder (outputs, programs, generated) |
| `PORT` | `8000` (Cloud Run sets `8080`) | Listen port |
| `LOCK_DIR` | `$DATA_DIR/outputs/.locks` | Lock files; set to local disk when `DATA_DIR` is a GCS FUSE volume |
| `COMPILER_TIMEOUT` | `120` | Seconds for a catalogue compile |
| `PROGRAM_TIMEOUT` | `60` | Seconds for an untrusted program compile |
| `PROGRAM_MAX_BYTES` | `200000` | Largest program source |
| `MAX_BODY_BYTES` | `1000000` | Largest request body |
| `NODE_MAX_OLD_SPACE` | `512` | V8 heap cap (MB) for program compiles |
| `ENABLE_GENERATE` | off | `1` turns on mode=generate |
| `GENERATOR_CMD` / `GENERATOR_MODEL` / `GENERATOR_TIMEOUT` | `generator` / unset / `900` | The generator CLI, its `--model`, its timeout |
| `GENERATOR_FAKE_SCRIPT` | unset | A scripted-model file: generate runs without the LLM (tests, CI) |
| `JOBS_MAX_RUNNING` / `JOBS_MAX_QUEUED` / `JOBS_TTL_S` | `2` / `10` / `3600` | Generate jobs running at once (per replica), queued + running before 429 (all replicas), seconds a finished job is kept |
| `JOBS_POLL_S` / `JOBS_STALE_S` | `1` / `30` | How often a replica heartbeats its jobs and checks for a remote cancel; a job silent this long is marked failed |
| `REDIS_URL` | unset | `redis://host:6379/0`: jobs and limit counters in Redis, shared by every replica. Unset: in memory |
| `LIMIT_CLAUDE_PER_DAY` / `LIMIT_QWEN_PER_DAY` / `LIMIT_CLAUDE_GLOBAL_PER_DAY` | `3` / `10` / `100` | Daily generations per user (Claude, Qwen) and for all users (Claude); `0` = unlimited |
| `ANTHROPIC_API_KEY` | unset | Read by the generator only; on Cloud Run it comes from Secret Manager |
| `STUDENT_ADAPTER` / `STUDENT_BASE` / `STUDENT_DEVICE` | unset / run card / `auto` | engine=brickspec: the student's LoRA adapter dir, base model id, torch device (read by the generator) |
| `STUDENT_FAKE` / `TEACHER_FAKE` | unset | engine=brickspec: scripted FakeStudent rounds / FakeClient teacher script instead of the real models (tests, demos) |
| `LOG_FORMAT` / `LOG_LEVEL` | `json` / `INFO` | `text` for reading logs on a laptop |
| `GOOGLE_CLOUD_PROJECT` | unset | Writes trace ids as `projects/<p>/traces/<id>` so Logs Explorer groups a request's lines |
