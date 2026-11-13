# BrickedUp: Agentic Brick Building (AC215 Milestone 3)

> **Milestone 3 (branch `milestone3`)**: start at [docs/milestone3/README.md](docs/milestone3/README.md): the Brick Studio
> engine as `compiler --engine studio`, the program-writing agent (`src/generator`), fine-tuning with W&B and Vertex AI
> (`src/model-training`), the benchmark harness (`src/model-evaluation`), the Vertex AI pipeline (`src/ml-workflow`),
> API v1 with logging and metrics, and Cloud Run deployment (`src/deployment/cloudrun`). Why the model changed:
> [docs/milestone3/WHY-THE-SHIFT.md](docs/milestone3/WHY-THE-SHIFT.md). Everything below describes the Milestone 2 base it builds on.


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
git clone <repo> && cd ac215_bricks && git switch milestone2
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
