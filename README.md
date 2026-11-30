# BrickedUp: Agentic Brick Building (AC215 Milestone 4)

[![CI](https://github.com/lennardpische/ac215_bricks/actions/workflows/ci.yml/badge.svg?branch=milestone4)](https://github.com/lennardpische/ac215_bricks/actions/workflows/ci.yml?query=branch%3Amilestone4)

# Milestone 4: what changed since Milestone 3, and how to run it

Plan and owners: [docs/milestone4/PLAN.md](docs/milestone4/PLAN.md). Design document:
[docs/milestone4/DESIGN.md](docs/milestone4/DESIGN.md). Test strategy: [docs/milestone4/TESTING.md](docs/milestone4/TESTING.md).

**Changes since Milestone 3**
- **CI on GitHub Actions** ([.github/workflows/ci.yml](.github/workflows/ci.yml)), on every push and pull request:
  - `lint`: ruff on every Python service ([ruff.toml](ruff.toml)), ESLint on the frontend;
  - `test`: one job per Python service, pytest with coverage inside that service's Docker image, a coverage table on each job's summary page and
    `coverage.xml` as an artifact. **The job fails if `api-service` coverage is under 50%**; the rest are reported;
  - `test-frontend`: Vitest, inside the frontend image build;
  - `build`: `make build`, every service image;
  - `system`: `make up` on a clean runner, then real requests to the API and the frontend (health, catalogue, a
    build of Giza with the frontend's CORS origin, the model file it returns) and the Playwright browser tests.
- **Integration tests** ([.github/workflows/integration.yml](.github/workflows/integration.yml), `make test-integration`),
  on every push and pull request. These cross component boundaries: api-service with the real compiler and
  generator, data-processor embedding into and querying a real ChromaDB, and generator retrieval through
  data-processor and Chroma with the LLM faked. Unlike the unit tests they run **on the runner, not inside a
  service image**, next to a real ChromaDB container from `docker-compose.yml`. They need two things no single
  service image has: a reachable ChromaDB, and the generator suite also needs the `data_processor` package, brought
  in at run time. Inside the service images they skip themselves, so the job fails if any of them skips or if fewer
  than the expected count ran. Details in [TESTING.md](docs/milestone4/TESTING.md).
- **One command to run the app**: `make up` from a fresh clone, with no `.env`, no data pull and no API keys.

**Run the app**

```bash
git clone https://github.com/lennardpische/ac215_bricks && cd ac215_bricks
make up        # builds and starts chromadb, api-service and frontend-app, waits until all are healthy
```

Then open http://localhost:3000 (the app) and http://localhost:8000/docs (the API). `make down` stops it. Needs only
Docker with Compose v2. The LLM `generate` path stays off unless `ENABLE_GENERATE=1` and `ANTHROPIC_API_KEY` are in
`.env` (see `.env.example`).

**Run the tests**

| What | Command |
|---|---|
| Lint | `uvx ruff check src/`, and `npm run lint` in `src/frontend-app` |
| One service's tests with coverage, inside its Docker image (what CI runs) | `scripts/test-in-docker.sh api-service api_service 50` (coverage in `coverage-out/api-service/`) |
| Every service's tests in its own image | `make test` |
| Integration tests (what CI's `Integration` workflow does) | `docker compose up -d chromadb`, then `CHROMA_HOST=localhost CHROMA_PORT=8001 make test-integration` |
| The whole app (what CI's `system` job does) | `make up`, then `curl localhost:8000/health` |

Where results are: the Actions tab, one run per push. Each `test (<service>)` job's summary page has its coverage
table.

# Milestone 3: what changed since Milestone 2, and how to run it

Full write-up, requirement checklist and results: [docs/milestone3/README.md](docs/milestone3/README.md). The
sections after this one describe the Milestone 2 base that Milestone 3 builds on.

**Changes since Milestone 2**
- `src/compiler`: a second engine, `--engine studio` (the Brick Studio design language: facades, roofs, setting), next
  to the unchanged `--engine massing`.
- `src/generator` (new): an agent that writes building programs and fixes them against the compiler.
- `src/model-training` (new): training-data builder and LoRA fine-tuning with **W&B**, runnable as a **Vertex AI**
  custom job.
- `src/model-evaluation` (new): benchmark harness (validity, score, shape and height error).
- `src/ml-workflow` (new): a **Vertex AI Pipelines** pipeline (collect, preprocess, train, infer, evaluate, deploy gate).
- `src/api-service`: versioned API (`POST /api/v1/predict`, `GET /api/v1/models`), structured Cloud Logging, request
  ids and Prometheus `/metrics`; deployed on **Cloud Run** (`src/deployment/cloudrun`) with monitoring
  (`src/deployment/monitoring`).
- `src/frontend-app` (new): a React app with a step-by-step 3D build player, also on Cloud Run.

| Task | How | Evidence |
|---|---|---|
| Reproduce training (W&B + Vertex AI) | [src/model-training/vertex/README.md](src/model-training/vertex/README.md): build the trainer image, set `WANDB_API_KEY`, then `uv run --extra vertex python vertex/submit_job.py --machine l4 --config configs/vertex-l4-qwen1.5b.json --dataset spec-v5 --run-name <name>` | [EVIDENCE.md](src/model-training/vertex/EVIDENCE.md), [W&B runs](src/model-training/vertex/evidence/wandb-runs.png), [Vertex jobs](src/model-training/vertex/evidence/vertex-custom-jobs.png) |
| Deploy the service (Cloud Run) | [src/deployment/cloudrun/README.md](src/deployment/cloudrun/README.md): `deploy.sh` builds, deploys, smoke-tests and can roll back | [evidence](src/deployment/cloudrun/evidence/), [Swagger](docs/milestone3/screenshots/cloudrun-swagger-public.png), [curl from a terminal](docs/milestone3/screenshots/cloudrun-predict-curl.png) |
| Run the ML pipeline | [src/ml-workflow/README.md](src/ml-workflow/README.md): `make pipeline-compile`, then `ml-workflow run --project ...`; locally `make pipeline-local PIPELINE_ARGS=--dry-run` | [Vertex Pipelines run](src/ml-workflow/evidence/vertex-run.md), [console screenshot](src/ml-workflow/evidence/vertex-pipeline-console.png) |
| Monitoring | [src/deployment/monitoring/](src/deployment/monitoring/): log-based metrics, dashboard, 4 alert policies, uptime check | [dashboard](docs/milestone3/screenshots/monitoring-dashboard.png), [alerts](docs/milestone3/screenshots/monitoring-alert-policies.png) |
| Access the API | public at https://brickedup-api-ht7p3a5zja-uc.a.run.app (Swagger at `/docs`); endpoints, formats and examples in [src/api-service/docs/API.md](src/api-service/docs/API.md) | [live predict answering 200](docs/milestone3/screenshots/cloudrun-predict-200.png) |

```bash
curl -s -X POST https://brickedup-api-ht7p3a5zja-uc.a.run.app/api/v1/predict \
  -H 'Content-Type: application/json' -d '{"engine": "massing", "building": "esb"}'
```

Tests: `make test` runs every container's tests inside its image; the API alone: `cd src/api-service && uv run pytest`.

---

A user names a building. An LLM writes a short *massing program* (the building's shape in metres). A
deterministic **compiler** turns that into a LEGO model: picks a scale to hit a piece budget, tiles the shape
with real bricks, checks it (collisions, floating parts, weak joints, score out of 100) and exports an `.ldr`
file plus a parts list. Milestone 1 proved the compiler on twelve landmarks. Milestone 2 turns it into
infrastructure: one container per service, versioned data, a RAG index over LEGO's own instruction manuals,
an app skeleton, and one command that runs the pipeline.

![system](docs/system-diagram.svg)

## Architecture

Four containers plus ChromaDB, run by `docker compose`. **The containers never call each other.** Each one is
a step that reads and writes agreed folders under `/data` (on a laptop the repo's `./data`; on a VM the team's
GCS bucket mounted at the same path). The two network services are shared infrastructure, like the bucket:
ChromaDB, which `data-processor` writes and the Milestone 3 app will read, and the app itself.

| Container | Kind | Reads | Writes |
|---|---|---|---|
| [`data-collector`](src/data-collector/README.md) | batch | Rebrickable dumps, the LDraw OMR, lego.com manuals; the GCS bucket for `pull-data` | `/data/raw/<snapshot-id>/` plus `manifest.json` and `raw/LATEST` |
| [`data-processor`](src/data-processor/README.md) | batch + query CLI | `/data/raw/<LATEST>/manuals/`; Claude for captions | `/data/processed/<snapshot-id>/chunks.jsonl`; ChromaDB collection `manual_steps` |
| [`compiler`](src/compiler/README.md) | batch | massing programs in `js/massing.js` (M3: `--program` files) | `/data/outputs/<run-id>/<building>/` plus `metrics.csv` |
| [`api-service`](src/api-service/README.md) | long-running, :8000 | `/data/outputs/` | `/data/outputs/app-…/`, via the compiler inside its own image |
| `chromadb` | long-running, :8001 | | the `chroma_data` volume |

Why it is built this way is written down next to the code, one walkthrough per container:
[data-collector](src/data-collector/WALKTHROUGH.md), [compiler](src/compiler/WALKTHROUGH.md),
[api-service](src/api-service/WALKTHROUGH.md), and [data-processor](src/data-processor/README.md) (its
design notes are in its README). The short version:

- **Files, not service calls, between steps.** Every step is a batch job. Files keep the steps decoupled and
  re-runnable, let you inspect each one, and leave evidence behind. On the VM the same paths are the bucket.
- **Versioned data without extra tooling.** Raw data is immutable snapshots with a sha256 manifest and a
  `LATEST` pointer. Processed data is namespaced by the snapshot id, and every chunk records it. Outputs are
  namespaced by run id. GCS object versioning is on. DVC was considered and not needed: the data is public and
  re-downloadable, so a hash manifest identifies a version as well as DVC would.
- **Deterministic compiler, validator as the hard check.** The LLM decides *what* (a program in metres). The
  compiler decides *how* (real bricks), and the validator scores the result.
- **The app runs the compiler itself.** Its image contains Node and `src/compiler`, and Generate runs the same
  `compiler pipeline` command `make pipeline` runs. No Docker socket, no HTTP service for the compiler.

## Data versions (which data each container uses)

| Container | Input version | Where it is recorded |
|---|---|---|
| data-collector | makes snapshots; `make run` pulls snapshot **`20261019-225024`** | `DATA_VERSION` in the `Makefile`; `data/raw/LATEST`; `manifest.json` (sha256 per file) |
| data-processor | the snapshot in `raw/LATEST` | `processed/<snapshot-id>/`; the `snapshot_id` field of every chunk in ChromaDB |
| compiler | the programs in its own code (no `/data` input) | `--version` (0 = the Milestone 1 baseline) and the git commit; the run id names the output folder |
| api-service | the compiler's outputs | run id `app-<building>-t<target>-v<version>` |

## Project structure

The layout follows the course template ([dlops-io/project-setup-template, milestone2](https://github.com/dlops-io/project-setup-template/tree/milestone2)).

```
.
├── docker-compose.yml        # Local stack: ChromaDB and our services. All share ./data at /data
├── Makefile                  # build · run · scrape · pull-data · caption · embed · query · compile · validate · export · pipeline · app · test
├── .env.example              # Environment variables template; copy to .env (never commit .env)
├── data/                     # Shared folder, git-ignored: raw/ processed/ outputs/ (programs/ in M3)
├── docs/                     # System diagram and the end-to-end evidence
├── milestone1/               # Milestone 1 baseline: the benchmark we compare against
└── src/
    ├── data-collector/       # scrape manuals, Rebrickable tables, LDraw models -> /data/raw/
    ├── data-processor/       # caption, chunk, embed -> /data/processed/ + ChromaDB; hybrid query
    ├── compiler/             # compile -> validate -> export (JS engine in a Python + Node container)
    ├── api-service/          # FastAPI + page: pick a building, Generate, 3D view, score, .ldr
    ├── frontend-app/         # M3: Vite/React app with the 3D build player, on Cloud Run
    ├── deployment/           # environment setup: local Docker and the GCP VM
    ├── mcp-service/          # template placeholder, not used in Milestone 2
    ├── model-training/       # M3: training data builder, LoRA fine-tuning (W&B), Vertex AI custom job
    ├── model-deploy/         # template placeholder, not used in Milestone 2
    └── ml-workflow/          # M3: Vertex AI pipeline (collect -> preprocess -> train -> infer -> evaluate -> gate)
```

Every service is self-contained and follows the template layout:

```
src/<service-name>/
├── Dockerfile
├── pyproject.toml            # dependencies, managed with uv (commit uv.lock too)
├── README.md                 # what it reads, what it writes, how to run it
├── <source code>
└── tests/
```

## Quick start

Prerequisites: Docker with Compose v2. Full setup, including credentials and the VM, is in
[src/deployment/README.md](src/deployment/README.md).

```bash
git clone <repo> && cd ac215_bricks && git switch milestone3
cp .env.example .env            # then add ANTHROPIC_API_KEY; put your GCS key at ~/secrets/brickedup-sa.json
make build                      # builds all four containers
make run                        # the whole pipeline, one command (below)
make app                        # the app on http://localhost:8000
make test                       # every container's tests, inside its own image (offline)
```

`make run` chains the steps and stops at the first one that fails:

| Step | Container | What it does |
|---|---|---|
| `pull-data` | data-collector | copies snapshot `DATA_VERSION` from `gs://ac215-bricks-data/raw/` into `data/raw/` and sets `LATEST` |
| `caption` | data-processor | renders the chosen manual pages and captions each build step with Claude (`CAPTION_ARGS`; about 30 pages, resumable, so a re-run costs nothing) |
| `embed` | data-processor | `chunks.jsonl` into the ChromaDB collection `manual_steps` (local MiniLM embeddings, no API calls) |
| `query` | data-processor | one retrieval: `QUERY` to the top technique chunks (hybrid BM25 + dense) |
| `compile`, `validate`, `export` | compiler | the 12 benchmark buildings at 1500 pieces to `data/outputs/latest/` (reproduces `milestone1/baseline/metrics.csv`) |

Keyless pieces: `make pipeline` (the compiler alone), `make app`, `make test`. A new raw snapshot comes from
`make scrape` (add `SCRAPE_ARGS=--upload-gcs` to publish it), never from `make run`.

| Service    | Address               |
|------------|-----------------------|
| API + page | http://localhost:8000 |
| ChromaDB   | http://localhost:8001 |

Useful: `docker compose logs -f <service>`, `docker compose down` (stop), `docker compose down -v` (stop and
delete database volumes).

## Configuration

All configuration comes from environment variables. Copy `.env.example` to `.env`; Compose loads it into the
app containers. Never commit `.env` or service account keys. Keep GCP keys outside the repository (`~/secrets`,
mounted read-only at `/secrets`); on the VM, the attached service account replaces the key file.
