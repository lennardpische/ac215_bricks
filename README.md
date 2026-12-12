# BrickedUp - Design & Development

A user names a building and gets back a LEGO model of it that can actually be built: a 3D view made of real parts,
a step-by-step build player, a validator score out of 100 (collisions, floating parts, weak joints), and the LDraw
file and parts list to download. An LLM writes a short program describing the building; a deterministic
**compiler** turns that program into real bricks, checks the result and exports it. Milestone 2 split the pipeline
into containers, Milestone 3 put the API, training and monitoring on Google Cloud
([docs/milestone3/README.md](docs/milestone3/README.md)), and this milestone adds the user-facing app, continuous
integration and an automated test suite.

The application design is in [docs/milestone4/DESIGN.md](docs/milestone4/DESIGN.md) and the test strategy in
[docs/milestone4/TESTING.md](docs/milestone4/TESTING.md). What each milestone added, and what was retired along the way, is in
[docs/MILESTONES.md](docs/MILESTONES.md).

| Step | What you do |
|---|---|
| [1. Run the app](#1-run-the-app) | Start the whole app with one command and build a landmark in the browser |
| [2. Run the tests](#2-run-the-tests) | Lint, unit, integration and system tests, the same way CI runs them |
| [3. Continuous integration](#3-continuous-integration) | What GitHub Actions checks on every push, and where to see the results |
| [4. Run the data and model pipeline](#4-run-the-data-and-model-pipeline) | Scrape, caption, embed and compile, one container per step |
| [5. Google Cloud (Milestone 3)](#5-google-cloud-milestone-3) | Training on Vertex AI, the Cloud Run API, the ML pipeline and monitoring |
| [6. Make a request to the live API](#6-make-a-request-to-the-live-api) | Call the deployed API on Google Cloud with curl or from Swagger |
| [7. Deploy to Kubernetes (Milestone 5)](#7-deploy-to-kubernetes-milestone-5) | The app on GKE behind one HTTPS URL, deployed by GitHub Actions on every merge to `main` |
| [Known issues and limitations](#known-issues-and-limitations) | What does not work yet, and why |

![system](docs/system-diagram.svg)

| Folder | What it is | Where it runs |
|---|---|---|
| `src/frontend-app` | React app: pick or generate a building, 3D viewer, build player, validator panel, downloads | `make up`, http://localhost:3000 |
| `src/api-service` | FastAPI service: catalogue, predict, generate jobs; runs the compiler inside its own image | `make up`, http://localhost:8000 |
| `src/compiler` | Program -> bricks -> validation -> `.ldr` and parts list (Node engine in a Python container) | inside api-service; batch via `make pipeline` |
| `src/generator` | The agent that writes a building program and fixes it against the compiler | inside api-service; batch via `make generate` |
| `src/data-collector` | Scrapes LEGO manuals, Rebrickable tables and LDraw models into a versioned snapshot | batch, `make scrape` / `make pull-data` |
| `src/data-processor` | Captions manual pages, chunks and embeds them into ChromaDB, hybrid retrieval | batch, `make caption` / `make embed` / `make query` |
| `src/model-training` | Training-data builder and LoRA fine-tuning of the student model, tracked in W&B | Vertex AI custom job |
| `src/model-evaluation` | Benchmark harness: validity, score, shape and height error | batch, `make evaluate` |
| `src/ml-workflow` | Vertex AI pipeline: collect -> preprocess -> train -> infer -> evaluate -> gate | Vertex AI Pipelines |
| `src/deployment` | Cloud Run deploy script and Cloud Monitoring setup | your laptop, against Google Cloud |
| `src/mcp-service`, `src/model-deploy` | Course template placeholders, not used yet | |

## Prerequisites

- Docker Desktop (or Docker Engine) with Compose v2. Nothing else is needed to run the app or the tests.
- Node 20 only if you run the Playwright browser tests outside CI (Playwright 1.49 hangs under Node 24).
- For steps 4 and 5 only: a GCS service account key and an `ANTHROPIC_API_KEY`, see
  [src/deployment/README.md](src/deployment/README.md).
- For step 7 only: the `gcloud` CLI with `gke-gcloud-auth-plugin` (`gcloud components install gke-gcloud-auth-plugin`),
  [Pulumi](https://www.pulumi.com/docs/install/) (`brew install pulumi/tap/pulumi`), `kubectl`, and Owner (or
  Project IAM Admin) on the `ac215-bricks` project for the one-time setup. No API key: deployed Claude runs on
  Vertex AI with Google credentials.

## 1. Run the app

1. Clone the repository:

   ```bash
   git clone https://github.com/lennardpische/ac215_bricks && cd ac215_bricks && git switch milestone4
   ```

2. Build and start the app. This builds and starts `chromadb`, `api-service` and `frontend-app`, then waits until
   all three are healthy (about a minute on a warm Docker cache). No `.env`, no data pull and no API keys:

   ```bash
   make up
   ```

3. Open the app and the API:

   | Service | Address |
   |---|---|
   | App (frontend) | http://localhost:3000 |
   | API (Swagger at `/docs`) | http://localhost:8000 |
   | ChromaDB | http://localhost:8001 |

4. Under **From the catalogue**, pick an **Engine** (Brick Studio for the detailed landmarks, or Massing, which
   also asks for a piece budget), pick a **Landmark** and press **Build**. The model opens in the 3D viewer; the
   **Validator** panel on the right shows its score, collisions, floating parts and weak joints, with download
   buttons for the LDraw file, the parts list and a render. The player under the viewer steps through the build.

   ![demo: building Harvard Hall in the app](docs/milestone4/screenshots/m4-demo.gif)

5. To generate a building that is not in the catalogue, type its name and press **Generate**. Generation calls a
   paid LLM, so it stays off unless `.env` has `ENABLE_GENERATE=1` and `ANTHROPIC_API_KEY` (copy `.env.example`);
   with it off the panel shows the API's reason instead.

6. Stop the app:

   ```bash
   make down
   ```

Every screen, including the error and empty states, is in
[DESIGN.md, section 1](docs/milestone4/DESIGN.md#1-user-interface).

## 2. Run the tests

| Layer | What it covers | Tool |
|---|---|---|
| Unit | Each service on its own, inside its own Docker image | pytest + pytest-cov; Vitest for the frontend |
| Integration | Services together: api-service with the real compiler and generator, data-processor and generator against a real ChromaDB | pytest, on the host next to the ChromaDB container |
| System | The whole running app: HTTP smoke checks, then a real browser clicking through it | curl; Playwright |

1. Lint:

   ```bash
   uvx ruff check src/
   ```

   ```bash
   cd src/frontend-app && npm ci && npm run lint
   ```

2. One service's unit tests with coverage, inside its Docker image, exactly as CI runs them. The third argument is
   the coverage floor; the report lands in `coverage-out/<service>/`:

   ```bash
   scripts/test-in-docker.sh api-service api_service 50
   ```

3. Every service's tests in its own image:

   ```bash
   make test
   ```

4. Integration tests against a real ChromaDB:

   ```bash
   docker compose up -d chromadb
   CHROMA_HOST=localhost CHROMA_PORT=8001 make test-integration
   ```

5. System tests, with the app running (`make up`):

   ```bash
   curl localhost:8000/health
   cd src/frontend-app && npx playwright install chromium && npm run test:e2e
   ```

Why each layer exists, every integration suite and the coverage numbers are in
[docs/milestone4/TESTING.md](docs/milestone4/TESTING.md).

## 3. Continuous integration

Two workflows run on every push and every pull request, except ones that only change docs (Markdown files or
anything under `docs/`).

| Job | What it checks | In which container |
|---|---|---|
| `lint` | ruff on every Python service ([ruff.toml](ruff.toml)), ESLint on the frontend | the runner |
| `test (<service>)` | pytest with coverage, one job per Python service; **fails if `api-service` coverage is under 50%** | that service's own Docker image |
| `test-frontend` | Vitest unit and component tests | the frontend image build |
| `build` | every service image builds (`make build`) | Docker on the runner |
| `system` | `make up` on a clean runner, then requests to the API and the frontend (health, catalogue, a Giza build with the frontend's CORS origin, the model file it returns), then the Playwright browser tests | the running app |
| `integration` | the integration suites; fails if any test skips or fewer than the expected count ran | the runner, next to a ChromaDB container |

1. Push a commit, or open a pull request.
2. Open the repository's **Actions** tab. `CI` ([ci.yml](.github/workflows/ci.yml)) and `Integration`
   ([integration.yml](.github/workflows/integration.yml)) each start one run.
3. Open a `test (<service>)` job: its summary page has the coverage table, and `coverage.xml` is attached as an
   artifact. If `system` fails, its log ends with every container's logs.

The integration tests run on the runner rather than inside a service image because they need two things no single
image has: a reachable ChromaDB, and (for the generator) the `data_processor` package. Inside the images they skip
themselves, which is why that workflow refuses to pass on a skip.

## 4. Run the data and model pipeline

This needs the keys from [Prerequisites](#prerequisites). Copy `.env.example` to `.env`, add `ANTHROPIC_API_KEY`
and put the GCS key at `~/secrets/brickedup-sa.json`.

1. Build every service image:

   ```bash
   make build
   ```

2. Run the pipeline. It stops at the first step that fails:

   ```bash
   make run
   ```

   | Step | Container | What it does |
   |---|---|---|
   | `pull-data` | data-collector | copies snapshot `DATA_VERSION` from `gs://ac215-bricks-data/raw/` into `data/raw/` and sets `LATEST` |
   | `caption` | data-processor | renders the chosen manual pages and captions each build step with Claude (`CAPTION_ARGS`; about 30 pages, resumable, so a re-run costs nothing) |
   | `embed` | data-processor | `chunks.jsonl` into the ChromaDB collection `manual_steps` (local MiniLM embeddings, no API calls) |
   | `query` | data-processor | one retrieval: `QUERY` to the top technique chunks (hybrid BM25 + dense) |
   | `compile`, `validate`, `export` | compiler | the 12 benchmark buildings at 1500 pieces to `data/outputs/latest/` (reproduces `milestone1/baseline/metrics.csv`) |

3. Without any keys, restore the committed captions and embed them instead of steps 1-2:

   ```bash
   make restore-corpus && make embed
   ```

Keyless pieces: `make pipeline` (the compiler alone), `make restore-corpus`, `make embed`, `make query`. A new raw
snapshot comes from `make scrape` (add `SCRAPE_ARGS=--upload-gcs` to publish it), never from `make run`.

**Containers never call each other.** Each step reads and writes agreed folders under `/data` (the repo's `./data`
on a laptop, the team's GCS bucket on a VM), and every version is recorded:

| Container | Input version | Where it is recorded |
|---|---|---|
| data-collector | makes snapshots; `make run` pulls snapshot **`20261019-225024`** | `DATA_VERSION` in the `Makefile`; `data/raw/LATEST`; `manifest.json` (sha256 per file) |
| data-processor | the snapshot in `raw/LATEST` | `processed/<snapshot-id>/`; the `snapshot_id` field of every chunk in ChromaDB |
| compiler | the programs in its own code (no `/data` input) | `--version` (0 = the Milestone 1 baseline) and the git commit; the run id names the output folder |
| api-service | the compiler's outputs | run id `app-<building>-t<target>-v<version>` |

## 5. Google Cloud (Milestone 3)

The full write-up and requirement checklist are in [docs/milestone3/README.md](docs/milestone3/README.md).

| Task | How | Evidence |
|---|---|---|
| Reproduce training (W&B + Vertex AI) | [src/model-training/vertex/README.md](src/model-training/vertex/README.md): build the trainer image, set `WANDB_API_KEY`, then `uv run --extra vertex python vertex/submit_job.py --machine l4 --config configs/vertex-l4-qwen1.5b.json --dataset spec-v5 --run-name <name>` | [EVIDENCE.md](src/model-training/vertex/EVIDENCE.md), [W&B runs](src/model-training/vertex/evidence/wandb-runs.png), [Vertex jobs](src/model-training/vertex/evidence/vertex-custom-jobs.png) |
| Deploy the API (Cloud Run) | [src/deployment/cloudrun/README.md](src/deployment/cloudrun/README.md): `deploy.sh` builds, deploys, smoke-tests and can roll back | [evidence](src/deployment/cloudrun/evidence/), [Swagger](docs/milestone3/screenshots/cloudrun-swagger-public.png), [curl from a terminal](docs/milestone3/screenshots/cloudrun-predict-curl.png) |
| Run the ML pipeline | [src/ml-workflow/README.md](src/ml-workflow/README.md): `make pipeline-compile`, then `ml-workflow run --project ...`; locally `make pipeline-local PIPELINE_ARGS=--dry-run` | [Vertex Pipelines run](src/ml-workflow/evidence/vertex-run.md), [console screenshot](src/ml-workflow/evidence/vertex-pipeline-console.png) |
| Monitoring | [src/deployment/monitoring/](src/deployment/monitoring/): log-based metrics, dashboard, 4 alert policies, uptime check | [dashboard](docs/milestone3/screenshots/monitoring-dashboard.png), [alerts](docs/milestone3/screenshots/monitoring-alert-policies.png) |

## 6. Make a request to the live API

The API runs on Cloud Run at https://brickedup-api-ht7p3a5zja-uc.a.run.app. It is public, so no key or login is
needed. Open it in a browser for the status page, or https://brickedup-api-ht7p3a5zja-uc.a.run.app/docs to try every
endpoint from Swagger. Every endpoint, with its request and response shapes, is in
[src/api-service/docs/API.md](src/api-service/docs/API.md). From a terminal:

1. Set the address once:

   ```bash
   API=https://brickedup-api-ht7p3a5zja-uc.a.run.app
   ```

2. Check that it is up. `generate` says whether building from a name is switched on:

   ```bash
   curl -s $API/api/v1/health
   ```

3. List the buildings in the catalogue, per engine (`massing`, `studio`):

   ```bash
   curl -s $API/api/v1/models
   ```

4. Build one. `building` is a key from step 3 (`esb`, `giza`, `burj`, `washington`, ...) and `target` the piece
   budget (60 to 20000, default 1500). The answer has the piece count, the validator's score and verdict, and the
   paths of the files. The first request after the service has been idle takes about 15 s to start:

   ```bash
   curl -s -X POST $API/api/v1/predict \
     -H 'Content-Type: application/json' -d '{"engine": "massing", "building": "esb", "target": 1500}'
   ```

5. Download the LDraw file and the parts list from the paths in `files`. Do it soon after step 4: outputs live in
   the running instance and are gone once it scales to zero.

   ```bash
   curl -s -O $API/api/outputs/v1-massing-esb-t1500-v0/esb/esb.ldr
   curl -s -O $API/api/outputs/v1-massing-esb-t1500-v0/esb/esb-parts.csv
   ```

6. Generate a building that is not in the catalogue. This calls a paid LLM and takes about 1-2 minutes with the
   `massing` engine and 3-4 minutes with `studio`, so it runs as a job: start it, then ask for its status until
   `status` is `succeeded` (`result` then has the same shape as step 4), `failed` or `cancelled`:

   ```bash
   curl -s -X POST $API/api/v1/jobs \
     -H 'Content-Type: application/json' -d '{"mode": "generate", "engine": "massing", "name": "Lowell House"}'
   curl -s $API/api/v1/jobs/<id>              # <id> from the answer above
   curl -s -X DELETE $API/api/v1/jobs/<id>    # cancel it
   ```

   The same from the browser, in [/docs](https://brickedup-api-ht7p3a5zja-uc.a.run.app/docs):

   1. Open **POST /api/v1/jobs**, click **Try it out**, send
      `{"mode": "generate", "engine": "massing", "name": "Lowell House"}` and press **Execute**. It answers at once
      with an `id`.
   2. Open **GET /api/v1/jobs/{job_id}**, paste the `id` and press **Execute** every 20-30 seconds. `status` stays
      `running` while `stage` goes from `generating` to `compiling`, until it says `succeeded`.
   3. `result.files` then has the same file links as step 5.

   Do not generate through **POST /api/v1/predict** from the browser: it holds the request open for minutes, and
   most browsers give up first ("Failed to fetch") even though the server finishes the build. Press **Execute** once:
   two generations at the same time share one instance and slow each other down.

| Answer | Means |
|---|---|
| 404 | unknown building key, or a job id that does not exist (or expired) |
| 422 | the request body is invalid; `detail` says which field |
| 429 | too many generate jobs running at once; try again shortly |
| 501 | generate is switched off on this deployment, or the engine is not available |

## 7. Deploy to Kubernetes (Milestone 5)

The whole app runs on GKE Autopilot in `us-central1`, behind one HTTPS hostname: `/` is the web app, `/api` the API
(same origin, so no CORS). Everything is code in [src/deployment/gke/](src/deployment/gke/) (Pulumi, Python):
network, cluster, Workload Identity, Redis, the API with its HorizontalPodAutoscaler, the frontend, the load balancer
with a Google-managed certificate, and the Qwen server on an L4 GPU once its image exists.

**One-time setup** (a project owner, from the repo root):

```bash
gcloud auth login && gcloud auth application-default login
gcloud services enable container.googleapis.com compute.googleapis.com aiplatform.googleapis.com --project ac215-bricks
gcloud storage buckets create gs://ac215-bricks-pulumi --project ac215-bricks --location us-central1   # Pulumi state
cd src/deployment/gke
pulumi login gs://ac215-bricks-pulumi && pulumi stack select dev --create    # pick a passphrase; share it with the team
pulumi config set gcp:project ac215-bricks && pulumi config set imageTag <an api-service tag in Artifact Registry>
pulumi up                                     # ~15 min the first time; commit Pulumi.dev.yaml (it now has the salt)
cd ../../.. && src/deployment/gke/setup-github-wif.sh   # lets GitHub Actions deploy, with no JSON key
```

Then, in GitHub (Settings -> Secrets and variables -> Actions), add the variables `GCP_WIF_PROVIDER` and
`GCP_DEPLOY_SA` that the last script prints, and the secret `PULUMI_CONFIG_PASSPHRASE`. Claude Opus 5.5 must also be
enabled once in the Vertex AI Model Garden for the project.

**Continuous deployment:** every merge to `main` runs CI; when it passes, [deploy.yml](.github/workflows/deploy.yml)
builds the API and frontend images tagged with the commit, runs `pulumi up` with that tag, waits for the rollouts
and smoke-tests the public URL ([smoke.sh](src/deployment/gke/smoke.sh)). It can also be started by hand from the
Actions tab. Roll back by re-running it on an earlier commit, or `kubectl -n brickedup rollout undo deployment/api`.

**Day to day:**

```bash
cd src/deployment/gke
pulumi stack output url                       # the public URL (https://<ip>.sslip.io unless a host is configured)
$(pulumi stack output getCredentials)         # point kubectl at the cluster
kubectl -n brickedup get pods,hpa
./smoke.sh "$(pulumi stack output url)"       # the same check the deploy workflow runs
./qr.sh                                       # docs/milestone5/qr.png + qr.svg for the booth
```

Scaling demo: [docs/milestone5/scaling.md](docs/milestone5/scaling.md). Monitoring on GKE (dashboard, alerts, uptime
check): [src/deployment/monitoring/README.md](src/deployment/monitoring/README.md#on-gke-milestone-5).

## Known issues and limitations

- **A generate job runs in the API pod that accepted it.** Job state and the daily limits are in Redis, so any of the
  1-4 API pods answers for any job, but if the pod running a job is removed (scale-down, rollout) the job is marked
  failed after 30 s and the user has to start it again. Redis itself is one pod with no persistence: a restart forgets
  jobs in flight and resets the day's counters.
- **The first HTTPS deploy is slow.** The Google-managed certificate provisions 15-60 minutes after the load
  balancer's IP first resolves; until then HTTPS fails (the smoke test retries for 10 minutes).
- **No Qwen pod until its server exists.** `src/model-deploy` (the Qwen serving container) is in progress, so the
  stack creates no GPU workload until `qwenImage` is set. GPU nodes also need Compute Engine L4 quota in
  `us-central1`, which is separate from the Vertex AI training quota.
- **Local `make up` generation still uses `ANTHROPIC_API_KEY`.** Deployments use Claude on Vertex AI; the local
  compose file has no Google credentials mounted, so `ENABLE_GENERATE=1` locally needs a key in `.env`.
- **Generation is paid per call.** Claude on Vertex AI bills per token (Google Cloud Marketplace; most promotional
  credits do not apply), so `enableGenerate` is off by default on GKE.
- **`sslip.io` hostname.** Without a domain, the public name is `<ip-with-dashes>.sslip.io`, which depends on that
  free public DNS service; `pulumi config set host <your domain>` and an A record replace it.

## Review the code

| File | What it does |
|---|---|
| [Makefile](Makefile) | Every command in this README: `up`, `down`, `test`, `test-integration`, `run` and each pipeline step |
| [docker-compose.yml](docker-compose.yml) | The local stack; all services share `./data` at `/data`; batch jobs sit behind the `jobs` profile |
| [.github/workflows/ci.yml](.github/workflows/ci.yml) | Lint, per-service tests with coverage, frontend tests, image build, system test |
| [.github/workflows/integration.yml](.github/workflows/integration.yml) | Integration suites next to a real ChromaDB |
| [scripts/test-in-docker.sh](scripts/test-in-docker.sh) | Runs one service's pytest with coverage inside that service's image |
| [src/api-service/api_service/main.py](src/api-service/api_service/main.py) | API routes; [jobs.py](src/api-service/api_service/jobs.py) runs generation in the background |
| [src/frontend-app/src](src/frontend-app/src) | The React app; its tests sit next to the components, Playwright tests in `e2e/` |
| [src/compiler](src/compiler/README.md) | The engines, the validator and the exporter |

Each service has its own README (what it reads, what it writes, how to run it), and the main ones have a
WALKTHROUGH.md with the reasoning: [data-collector](src/data-collector/WALKTHROUGH.md),
[data-processor](src/data-processor/WALKTHROUGH.md), [compiler](src/compiler/WALKTHROUGH.md),
[generator](src/generator/WALKTHROUGH.md), [api-service](src/api-service/WALKTHROUGH.md),
[model-training](src/model-training/WALKTHROUGH.md), [model-evaluation](src/model-evaluation/WALKTHROUGH.md).

Three things to notice:

- **Files, not service calls, between pipeline steps.** Every step is a batch job that reads and writes `/data`.
  That keeps steps decoupled and re-runnable and leaves evidence behind. Raw data is immutable snapshots with a
  sha256 manifest and a `LATEST` pointer, so a version is identified without DVC.
- **The compiler is the referee.** The LLM decides *what* (a program in metres); the compiler decides *how* (real
  bricks), and the validator scores every model the same way, whoever wrote the program.
- **The API runs the compiler itself.** Its image contains Node and `src/compiler`, and a build runs the same
  `compiler pipeline` command `make pipeline` runs: no Docker socket, no separate compiler service.

## Troubleshooting

| What you see | What to do |
|---|---|
| `make up` says a port is already allocated | Something else uses 3000, 8000 or 8001: stop it, or set `FRONTEND_PORT`, `API_PORT`, `CHROMA_PORT` in `.env` |
| The app says the API is unreachable | `docker compose ps`; if `api-service` is not healthy, `docker compose logs api-service` |
| Generate answers that it is turned off | Expected without keys: set `ENABLE_GENERATE=1` and `ANTHROPIC_API_KEY` in `.env`, then `make up` again |
| The GKE URL fails over HTTPS right after the first deploy | The managed certificate is still provisioning (15-60 min): `kubectl -n brickedup describe managedcertificate brickedup` |
| The deploy workflow is skipped | The repository variables `GCP_WIF_PROVIDER` / `GCP_DEPLOY_SA` are not set yet (see step 7) |
| Playwright hangs with no output | Use Node 20: `npx -y node@20 node_modules/.bin/playwright test` in `src/frontend-app` |
| Integration tests all skip locally | ChromaDB is not reachable: `docker compose up -d chromadb` and pass `CHROMA_HOST=localhost CHROMA_PORT=8001` |
| A `test (<service>)` job fails on coverage | Only `api-service` has a floor (50%); its summary page lists the uncovered lines |

## Cleanup

Stop the app:

```bash
make down
```

Stop everything and delete the ChromaDB volume:

```bash
docker compose down -v
```

Remove the images and the build cache:

```bash
docker system prune
```

All configuration comes from environment variables in `.env` (copied from `.env.example`). Never commit `.env` or
service account keys; keep GCP keys outside the repository (`~/secrets`, mounted read-only at `/secrets`).
