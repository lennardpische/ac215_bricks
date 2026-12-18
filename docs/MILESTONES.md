# How BrickedUp got here: Milestone 1 to Milestone 5

What each milestone added, and what was retired along the way. The current state and how to run it are in the
[root README](../README.md).

| Milestone | Branch | What it added |
|---|---|---|
| [1. Baseline](#milestone-1-the-baseline) | `milestone1/` folder | The compiler: a program in metres -> a buildable LEGO model, on 12 landmarks |
| [2. Containers and data](#milestone-2-containers-and-data) | `milestone2` | One container per step, versioned data, a RAG index over LEGO manuals, an app skeleton |
| [3. Models and the cloud](#milestone-3-models-and-the-cloud) | `milestone3` | A second engine, the generator agent, fine-tuning on Vertex AI, the API on Cloud Run, monitoring |
| [4. The app, CI and tests](#milestone-4-the-app-ci-and-tests) | `milestone4` | The React app with Generate, a jobs API, GitHub Actions CI, unit + integration + system tests |
| [5. Deployment and scaling](#milestone-5-deployment-and-scaling) | `milestone5` (also `main`) | Kubernetes, a public app, automated retraining and gated deployment |

## Milestone 1: the baseline

- **The compiler (model 0).** An LLM writes a short *massing program*, the building's shape in metres. The compiler
  picks a scale to hit a piece budget, tiles the shape with real bricks, validates the result (collisions, floating
  parts, weak joints, a score out of 100) and exports an LDraw `.ldr` file plus a parts list.
- **The benchmark.** 12 landmarks at a 1,500-piece budget: code, `.ldr` exports, parts lists, renders, metrics and a
  reproduce script in [milestone1/baseline/](../milestone1/baseline/). Every later milestone is compared to it.
- **The first UI mock-up** ([docs/wireframes/](wireframes/)).

## Milestone 2: containers and data

- **One container per pipeline step, run by `docker compose`:** `data-collector` (LEGO manuals, Rebrickable
  tables, LDraw models), `data-processor` (captions each manual step with Claude, chunks and embeds them into
  ChromaDB, hybrid retrieval), `compiler`, and `api-service`, plus ChromaDB.
- **Files, not service calls, between steps.** Every step reads and writes agreed folders under `/data` (the GCS
  bucket in the cloud).
- **Versioned data:** immutable raw snapshots with a sha256 manifest and a `LATEST` pointer (snapshot
  `20261019-225024`); processed data and every ChromaDB chunk record their snapshot id.
- **An app skeleton:** a static page served by `api-service` to pick a landmark, compile it and view it.
- **`make run`:** the whole pipeline in one command.

## Milestone 3: models and the cloud

Full write-up: [docs/milestone3/README.md](milestone3/README.md).

- **A second engine, Brick Studio** (`--engine studio`): facades, roofs, windows and real parts, next to the
  unchanged massing engine.
- **`generator`:** an agent that writes a program for any named building, compiles it, fixes it against the
  compiler's errors, critiques it and keeps the best.
- **`model-training`:** a small student model (Qwen2.5-Coder + LoRA) fine-tuned on compiler-filtered programs, with
  Claude as the teacher; trained as Vertex AI custom jobs on an L4 GPU and tracked in Weights & Biases.
- **`model-evaluation`:** a benchmark harness (validity, score, shape and height error).
- **`ml-workflow`:** a Vertex AI pipeline (collect -> preprocess -> train -> infer -> evaluate -> deploy gate); a
  smoke run succeeded end to end, and the gate correctly held back a model under the threshold.
- **The API on Cloud Run:** versioned `/api/v1/...` endpoints, structured logs, request ids and Prometheus metrics;
  redeploy and rollback exercised; name-to-model generation live on the public URL.
- **Monitoring:** log-based metrics, a dashboard, 4 alert policies and an uptime check, created by one script.
- **`frontend-app`:** a React app with a 3D viewer and a step-by-step build player.

## Milestone 4: the app, CI and tests

Design: [docs/milestone4/DESIGN.md](milestone4/DESIGN.md). Tests: [docs/milestone4/TESTING.md](milestone4/TESTING.md).

- **The app end to end:** pick a landmark or type any building name and press Generate; the result opens in the
  viewer, the build player and the validator panel, with loading, empty and error states.
- **RAG in generation:** before Claude designs a building, the generator retrieves matching building techniques
  from the LEGO-manual index and puts them in its prompt. The index is built from the committed captions when the API image is built, so it is the
  same locally, in CI and on Cloud Run, with no API key and no separate database.
- **A jobs API** (`POST/GET/DELETE /api/v1/jobs`): generation (1-2 minutes) runs in the background, with progress
  and Cancel, instead of holding one request open.
- **`make up`:** the whole app from a fresh clone with one command, no `.env`, no data pull and no keys.
- **GitHub Actions CI** on every push and pull request: ruff and ESLint; each service's tests inside its own Docker
  image with coverage (the API must stay at 50% or more); the frontend's tests; every image built; then the whole
  app started and driven with a real browser (Playwright). A second workflow runs the integration tests against a
  real ChromaDB.
- **The Cloud Run API redeployed** with the Milestone 4 code; its root shows a work-in-progress page until the app
  is public.

## Milestone 5: deployment and scaling

Docs: [docs/milestone5/](milestone5/README.md).

- **Kubernetes:** the app ran on GKE Autopilot (taken down in December 2026; README step 9 rebuilds it),
  defined with Pulumi and deployed by GitHub Actions on every merge to `main` that passes CI. The API scales from 1 to 8 pods
  ([scaling.md](milestone5/scaling.md)).
- **Two engines:** Claude through the Anthropic API (the key is kept in Google Secret Manager) with RAG over the
  LEGO manuals, or Qwen + RAG, our fine-tuned Qwen prompted with the building's OpenStreetMap outline and height.
- **Jobs and limits:** generation jobs and per-user daily limits on Redis, so any API pod can answer for any job
  ([JOBS-AND-LIMITS.md](milestone5/JOBS-AND-LIMITS.md)).
- **Retraining:** new training code or new data retrains Qwen, and only a model that passes the deploy gate
  replaces the one in production ([RETRAINING.md](milestone5/RETRAINING.md), [THRESHOLDS.md](milestone5/THRESHOLDS.md)).
- **Coverage:** CI fails any service under 70% line coverage ([COVERAGE.md](milestone5/COVERAGE.md)).
- **Blog and video:** [BLOG.md](milestone5/BLOG.md).

## Retired along the way

Kept for the record. None of these is used by the current app.

| What | Added | Status | Replaced by |
|---|---|---|---|
| `GET /api/buildings` | M2 | still answers, hidden from `/docs` since M4 | `GET /api/v1/models` |
| `POST /api/generate` (compiles a catalogue building; no LLM, despite the name) | M2 | still answers, hidden from `/docs` since M4 | `POST /api/v1/predict` with a `building` key |
| `GET /api/runs` (every compiled building on disk) | M2 | still answers, hidden from `/docs` since M4 | nothing; only the M2 page listed runs |
| The M2 static page in `api-service` (`static/app.js`, `index.html`) | M2 | removed in M4 | `src/frontend-app` |
| The "work in progress, Milestone 3" placeholder at the Cloud Run root | M3 | replaced in M4 | the work-in-progress page |
| Per-person branches `m3/<name>` | M3 | deleted, kept as tags `archive/m3/<name>` | `milestone3` |
| `src/mcp-service` | course template | placeholder, never used | |
