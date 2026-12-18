# BrickedUp - Design & Development

![BrickedUp: name any building, get a LEGO kit that actually stands up](docs/milestone5/cover.jpg)

[![CI](https://github.com/lennardpische/ac215_bricks/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/lennardpische/ac215_bricks/actions/workflows/ci.yml)
[![Deploy](https://github.com/lennardpische/ac215_bricks/actions/workflows/deploy.yml/badge.svg?branch=main)](https://github.com/lennardpische/ac215_bricks/actions/workflows/deploy.yml)
[![Integration](https://github.com/lennardpische/ac215_bricks/actions/workflows/integration.yml/badge.svg?branch=main)](https://github.com/lennardpische/ac215_bricks/actions/workflows/integration.yml)

A user names a building and gets back a LEGO model of it that can actually be built: a 3D view made of real parts,
a step-by-step build player, a validator score out of 100 (collisions, floating parts, weak joints), and the LDraw
file and parts list to download. An LLM writes a short program describing the building; a deterministic
**compiler** turns that program into real bricks, checks the result and exports it. The user picks who writes the
program: **Claude**, which first retrieves matching building steps from real LEGO manuals (RAG), or **Qwen + RAG**,
our own fine-tuned open model, whose prompt carries the building's real outline and height looked up from
OpenStreetMap.

The app runs on Google Kubernetes Engine, and every merge to `main` that passes the tests is deployed there
automatically. **The course deployment was taken down in December 2026**, so there is no live URL right now:
[step 9](#9-rebuild-everything-from-scratch) brings it back, in our project or your own, and
`pulumi stack output url` prints its address. That address changes with every rebuild (it is
`<load-balancer-ip>.sslip.io`), which is why this README does not list one.

The model behind Qwen retrains by itself when the training code or the data changes, and only a model that passes
the deploy gate replaces the one in production.

The application design is in [docs/milestone4/DESIGN.md](docs/milestone4/DESIGN.md), the test strategy in
[docs/milestone4/TESTING.md](docs/milestone4/TESTING.md), and the deployment notes in
[docs/milestone5/README.md](docs/milestone5/README.md).

| Step | What you do |
|---|---|
| [1. Use the live app](#1-use-the-live-app) | Open the public URL and build or generate a building |
| [2. Run the app locally](#2-run-the-app-locally) | Start the whole app with one command on your laptop |
| [3. Run the tests](#3-run-the-tests) | Lint, unit, integration and system tests, the same way CI runs them |
| [4. CI and CD](#4-ci-and-cd) | What GitHub Actions checks on every push, and how a merge reaches the cluster |
| [5. Make a request to the live API](#5-make-a-request-to-the-live-api) | Call the deployed API with curl or from Swagger |
| [6. Deploy to Kubernetes](#6-deploy-to-kubernetes) | The cluster as code, the one-time setup, scaling and turning Qwen on |
| [7. Run the data and model pipeline](#7-run-the-data-and-model-pipeline) | Scrape, caption, embed and compile, one container per step |
| [8. Training, retraining and monitoring](#8-training-retraining-and-monitoring) | Vertex AI training, the ML pipeline, automatic retraining and the deploy gate |
| [9. Rebuild everything from scratch](#9-rebuild-everything-from-scratch) | Buckets, registry, cluster and the Qwen model again, in your own project, with times and costs |
| [Known issues and limitations](#known-issues-and-limitations) | What does not work yet, and why |

![system](docs/system-diagram.svg)

| Folder | What it is | Where it runs |
|---|---|---|
| `src/frontend-app` | React app: pick or generate a building, choose the generator, 3D viewer, build player, validator panel, downloads | GKE (`frontend`); locally `make up`, http://localhost:3000 |
| `src/api-service` | FastAPI service: catalogue, predict, generate jobs, daily limits; runs the compiler inside its own image | GKE (`api`, 1-4 pods); locally http://localhost:8000 |
| `src/compiler` | Program -> bricks -> validation -> `.ldr` and parts list (Node engine in a Python container) | inside api-service; batch via `make pipeline` |
| `src/generator` | The agent that writes a building program and fixes it against the compiler | inside api-service; batch via `make generate` |
| `src/model-deploy` | The Qwen server: base model plus our LoRA adapter from the bucket, answers `POST /v1/spec` | GKE (`qwen`, on CPU; a GPU is optional); locally the `qwen` profile |
| `src/data-collector` | Scrapes LEGO manuals, Rebrickable tables and LDraw models into a versioned snapshot | batch, `make scrape` / `make pull-data` |
| `src/data-processor` | Captions manual pages, chunks and embeds them into ChromaDB, hybrid retrieval | batch, `make caption` / `make embed` / `make query` |
| `src/model-training` | Training-data builder and LoRA fine-tuning of the student model, tracked in W&B | Vertex AI custom job |
| `src/model-evaluation` | Benchmark harness: validity, score, shape and height error | batch, `make evaluate` |
| `src/ml-workflow` | Vertex AI pipeline: collect -> preprocess -> train -> infer -> evaluate -> gate, and its triggers | Vertex AI Pipelines |
| `src/deployment` | The GKE stack (Pulumi), the Cloud Run deploy script and Cloud Monitoring setup | your laptop and GitHub Actions, against Google Cloud |
| `src/mcp-service` | Course template placeholder, not used | |

## Prerequisites

- To use the app: a browser. Nothing to install.
- To run the app or the tests locally: Docker Desktop (or Docker Engine) with Compose v2. Nothing else.
- Node 20 only if you run the Playwright browser tests outside CI (Playwright 1.49 hangs under Node 24).
- For step 7 and local generation: an `ANTHROPIC_API_KEY`, and for step 7 a GCS service account key, see
  [src/deployment/README.md](src/deployment/README.md).
- For step 6 only: the `gcloud` CLI with `gke-gcloud-auth-plugin` (`gcloud components install gke-gcloud-auth-plugin`),
  [Pulumi](https://www.pulumi.com/docs/install/) (`brew install pulumi/tap/pulumi`), `kubectl`, and Owner (or
  Project IAM Admin) on the Google Cloud project for the one-time setup (ours is `ac215-bricks`; for your own,
  see [step 9](#9-rebuild-everything-from-scratch)).

## 1. Use the live app

1. Open the app's URL: `pulumi stack output url` in `src/deployment/gke`, or the last line of the latest
   `Deploy` run's summary. If nothing is deployed, start it with [step 9](#9-rebuild-everything-from-scratch), or
   run it on your laptop with [step 2](#2-run-the-app-locally) (the same app, at http://localhost:3000).
2. Under **From the catalogue**, pick an **Engine** (Brick Studio for the detailed landmarks, or Massing, which
   also asks for a piece budget), pick a **Landmark** and press **Build**. The model opens in the 3D viewer; the
   **Validator** panel shows its score, collisions, floating parts and weak joints, with download buttons for the
   LDraw file, the parts list and a render. The player under the viewer steps through the build.

3. To build something that is not in the catalogue, type its name under **Generate**, choose the generator and press
   **Generate**:

   | Generator | What it is | Time | Builds per day |
   |---|---|---|---|
   | **Claude** | "Detailed Model Designs." Claude Opus writes the program after retrieving matching steps from LEGO manuals; for Brick Studio it also looks at photos of the building | Massing 1-2 min, Brick Studio 5-8 min | 3 per user (100 for everyone) |
   | **Qwen + RAG** | "Our own fine-tuned (LoRA) model, trained on our GPU." Qwen 1.5B with our LoRA adapter, prompted with the building's outline and height from OpenStreetMap (its "RAG"). It is not shown the manuals: on 8 test buildings they made its towers worse, so that option (`--student-rag`) is off | 1.5-3 min | 10 per user |

   The panel shows how many builds you have left today. Over the limit it says so, and offers the other generator.
   Use the full name and the city for buildings that share a name ("Mather House Cambridge", not "Mather House").

   ![demo: the Washington Monument designed by Qwen + RAG, replayed step by step in the build player](docs/milestone5/demo.gif)

4. Every building you generate is listed under **Your builds**, below the Generate panel (it appears after your
   first generation). The list is kept in your browser (the last 20), and the API keeps each build's files for
   7 days, so after a refresh you click a build to open it again at once instead of generating it again.

## 2. Run the app locally

1. Clone the repository:

   ```bash
   git clone https://github.com/lennardpische/ac215_bricks && cd ac215_bricks
   ```

2. Build and start the app. This builds and starts `chromadb`, `redis`, `api-service` and `frontend-app`, then waits
   until they are healthy (about a minute on a warm Docker cache). No `.env`, no data pull and no API keys:

   ```bash
   make up
   ```

3. Open the app and the API:

   | Service | Address |
   |---|---|
   | App (frontend) | http://localhost:3000 |
   | API (Swagger at `/docs`) | http://localhost:8000 |
   | ChromaDB | http://localhost:8001 |

4. Build a landmark from the catalogue as in [step 1](#1-use-the-live-app).

5. To generate, copy `.env.example` to `.env`, set `ENABLE_GENERATE=1` and `ANTHROPIC_API_KEY`, and run `make up`
   again. Without them the Generate panel shows the API's reason instead. For Qwen locally, start its server with
   `docker compose --profile qwen up -d model-deploy` and add `QWEN_URL=http://model-deploy:8080` to `.env`
   (the model is a ~3 GB download at startup, and it runs on CPU, so expect minutes per build).

6. Stop the app:

   ```bash
   make down
   ```

Every screen, including the error and empty states, is in
[DESIGN.md, section 1](docs/milestone4/DESIGN.md#1-user-interface).

## 3. Run the tests

| Layer | What it covers | Tool |
|---|---|---|
| Unit | Each service on its own, inside its own Docker image | pytest + pytest-cov; Vitest for the frontend |
| Integration | Services together: api-service with the real compiler and generator, data-processor and generator against a real ChromaDB | pytest, on the host next to the ChromaDB container |
| System | The whole running app: HTTP smoke checks, then a real browser clicking through it | curl; Playwright |
| Live | The deployed API over HTTPS: health, catalogue, limits, docs, one catalogue build | pytest, `tests/integration/test_live_api.py` |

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
   scripts/test-in-docker.sh api-service api_service 70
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

6. The live tests against the deployed API (read-only, they never generate):

   ```bash
   API_URL=<the app's URL> uvx pytest tests/integration -v
   ```

Every service is held to **70% line coverage**. The numbers per service, and the modules that are not tested and
why, are in [docs/milestone5/COVERAGE.md](docs/milestone5/COVERAGE.md); why each layer exists is in
[docs/milestone4/TESTING.md](docs/milestone4/TESTING.md).

## 4. CI and CD

| Workflow | When | What it does |
|---|---|---|
| `CI` ([ci.yml](.github/workflows/ci.yml)) | every push and pull request (not docs-only ones) | ruff and ESLint; each Python service's tests with coverage in its own image (**fails under 70%**); model-training's tests on CPU torch; frontend tests; every image builds; `make up` on a clean runner with HTTP and Playwright checks |
| `Integration` ([integration.yml](.github/workflows/integration.yml)) | every push and pull request | the integration suites next to a real ChromaDB; fails if any test skips |
| `Deploy` ([deploy.yml](.github/workflows/deploy.yml)) | after `CI` passes on `main`, or by hand | builds the API and frontend images tagged with the commit, prints what will change (`pulumi preview --refresh`), runs `pulumi up` on the cluster, waits for the rollouts and smoke-tests the public URL |
| `Retrain` ([retrain.yml](.github/workflows/retrain.yml)) | a merge to `main` that changes training code, or by hand | rebuilds the pipeline's step images, uploads the pipeline template and submits a training run (see [step 8](#8-training-retraining-and-monitoring)) |
| `Live API` ([live-api.yml](.github/workflows/live-api.yml)) | by hand | the live tests against a deployed URL |

1. Push a commit, or open a pull request.
2. Open the repository's **Actions** tab. `CI` and `Integration` each start one run; on `main`, `Deploy` follows
   when `CI` passes.
3. Open a `test (<service>)` job: its summary page has the coverage table, and `coverage.xml` is attached as an
   artifact. If `system` fails, its log ends with every container's logs.

GitHub signs in to Google Cloud with Workload Identity Federation: a short-lived token for one service account,
only for workflows on this repository's `main`. There is no JSON key in GitHub.

## 5. Make a request to the live API

The API is at `<the app's URL>/api`, on the same address as the app (see [step 1](#1-use-the-live-app) for how to
find it; locally it is http://localhost:8000 without the `/api`). It is public, so no key or login is needed: open
`<the app's URL>/docs` to try every endpoint from Swagger. Every endpoint, with its
request and response shapes, is in [src/api-service/docs/API.md](src/api-service/docs/API.md). From a terminal:

1. Set the address once:

   ```bash
   API=<the app's URL>          # e.g. https://<ip-with-dashes>.sslip.io
   ```

2. Check that it is up. `engines` says which engines are available (`brickspec` is Qwen) and `generate` whether
   building from a name is switched on:

   ```bash
   curl -s $API/api/v1/health
   ```

3. List the buildings in the catalogue, per engine (`massing`, `studio`), and see today's generation limits:

   ```bash
   curl -s $API/api/v1/models
   curl -s $API/api/v1/limits
   ```

4. Build one. `building` is a key from step 3 (`esb`, `giza`, `burj`, `harvard-hall`, ...) and `target` the piece
   budget for massing (60 to 20000, default 1500). The answer has the piece count, the validator's score and
   verdict, and the paths of the files:

   ```bash
   curl -s -X POST $API/api/v1/predict \
     -H 'Content-Type: application/json' -d '{"engine": "massing", "building": "esb", "target": 1500}'
   ```

5. Download the LDraw file and the parts list from the paths in `files`:

   ```bash
   curl -s -O $API/api/outputs/v1-massing-esb-t1500-v0/esb/esb.ldr
   curl -s -O $API/api/outputs/v1-massing-esb-t1500-v0/esb/esb-parts.csv
   ```

6. Generate a building that is not in the catalogue. This is a paid Claude call (Brick Studio about $3-5) and takes
   minutes, so it runs as a job: start it, then ask for its status until `status` is `succeeded` (`result` then has
   the same shape as step 4), `failed` or `cancelled`. `engine` `brickspec` uses Qwen instead, when it is on:

   ```bash
   curl -s -X POST $API/api/v1/jobs \
     -H 'Content-Type: application/json' -d '{"mode": "generate", "engine": "massing", "name": "Lowell House Cambridge"}'
   curl -s $API/api/v1/jobs/<id>              # <id> from the answer above
   curl -s -X DELETE $API/api/v1/jobs/<id>    # cancel it
   ```

   The same from the browser, in `<the app's URL>/docs`:

   1. Open **POST /api/v1/jobs**, click **Try it out**, send
      `{"mode": "generate", "engine": "massing", "name": "Lowell House Cambridge"}` and press **Execute**. It
      answers at once with an `id`.
   2. Open **GET /api/v1/jobs/{job_id}**, paste the `id` and press **Execute** every 20-30 seconds. `status` stays
      `running` while `stage` goes from `generating` to `compiling`, until it says `succeeded`.
   3. `result.files` then has the same file links as step 5.

   Do not generate through **POST /api/v1/predict** from the browser: it holds the request open for minutes, and
   most browsers give up first ("Failed to fetch") even though the server finishes the build.

| Answer | Means |
|---|---|
| 404 | unknown building key, or a job id that does not exist (or expired) |
| 422 | the request body is invalid; `detail` says which field |
| 429 | today's limit for that generator is used up (`Retry-After` says until when), or too many jobs at once |
| 501 | generate is switched off on this deployment, or the engine is not available |

## 6. Deploy to Kubernetes

The whole app runs on GKE Autopilot in `us-central1`, behind one HTTPS hostname: `/` is the web app, `/api` the API
(same origin, so no CORS). Everything is code in [src/deployment/gke/](src/deployment/gke/) (Pulumi, Python):
network, cluster, Workload Identity, Redis, the API with its HorizontalPodAutoscaler (1-8 pods), the frontend, the
load balancer with a Google-managed certificate, and the Qwen server. The HPA alone sets the number of API pods: the
Deployment does not set `replicas`, so a deploy never fights the autoscaler.

**One-time setup** (a project owner, from the repo root). This assumes the project's buckets and Artifact Registry
repository exist; to start from an empty project, follow [step 9](#9-rebuild-everything-from-scratch) instead.

```bash
gcloud auth login && gcloud auth application-default login
gcloud services enable container.googleapis.com compute.googleapis.com aiplatform.googleapis.com --project ac215-bricks
gcloud storage buckets create gs://ac215-bricks-pulumi --project ac215-bricks --location us-central1   # Pulumi state
printf '%s' "$ANTHROPIC_API_KEY" | gcloud secrets create anthropic-api-key --data-file=- --project ac215-bricks
cd src/deployment/gke
pulumi login gs://ac215-bricks-pulumi && pulumi stack select dev --create    # pick a passphrase; share it with the team
pulumi config set gcp:project ac215-bricks && pulumi config set imageTag <an api-service tag in Artifact Registry>
# no image yet? skip `pulumi up` below, run setup-github-wif.sh, then Actions -> Deploy -> Run workflow (step 9)
pulumi config set anthropicKeySecret anthropic-api-key   # Claude through the Anthropic API with the key above
pulumi up                                     # ~15 min the first time; commit Pulumi.dev.yaml (it now has the salt)
cd ../../.. && src/deployment/gke/setup-github-wif.sh   # lets GitHub Actions deploy, with no JSON key
```

Then, in GitHub (Settings -> Secrets and variables -> Actions), add the variables `GCP_WIF_PROVIDER` and
`GCP_DEPLOY_SA` that the last script prints, and the secret `PULUMI_CONFIG_PASSPHRASE`. From then on a merge to
`main` deploys by itself ([step 4](#4-ci-and-cd)). Roll back by re-running `Deploy` on an earlier commit, or
`kubectl -n brickedup rollout undo deployment/api`.

**Qwen** runs when `qwenImage` is set in `src/deployment/gke/Pulumi.dev.yaml`. On `main` it is not set, to save
cost, so the Qwen + RAG engine reports unavailable until you add it. It runs on CPU (4 vCPU, 16 GiB, about $0.25 an hour), and a Qwen + RAG build takes 1.5-3 minutes. To set it up from scratch:

1. Build the server image on Cloud Build (10-15 minutes):

   ```bash
   TAG=qwen2 src/model-deploy/build.sh build
   ```

2. Add this line to `Pulumi.dev.yaml`, commit and merge to `main`. The deploy creates the `qwen` pod; allow up to
   30 minutes (it downloads the model at startup) before `health` shows `brickspec: true`:

   ```yaml
     brickedup-gke:qwenImage: model-deploy:qwen2
   ```

   Remove the line and merge again to turn Qwen off. For a GPU (an L4 or T4, about $0.35-1 an hour, needs a
   **GPUs (all regions)** quota of at least 1), also add `brickedup-gke:qwenGpu: "true"`. In December 2026
   `us-central1` had no L4 or T4 capacity, which is why the deployment uses CPU.

**Day to day:**

```bash
cd src/deployment/gke
pulumi stack output url                       # the public URL (https://<ip>.sslip.io unless a host is configured)
$(pulumi stack output getCredentials)         # point kubectl at the cluster
kubectl -n brickedup get pods,hpa
./smoke.sh "$(pulumi stack output url)"       # the same check the deploy workflow runs
./qr.sh                                       # docs/milestone5/qr.png + qr.svg for the booth
```

Scaling by hand and under load, with the commands and what to look for:
[docs/milestone5/scaling.md](docs/milestone5/scaling.md). Monitoring on GKE (dashboard, alerts, uptime check):
[src/deployment/monitoring/README.md](src/deployment/monitoring/README.md).

## 7. Run the data and model pipeline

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
| compiler | the programs in its own code (no `/data` input) | `--version` (0 = the first baseline) and the git commit; the run id names the output folder |
| api-service | the compiler's outputs | run id `v1-<engine>-<building>-t<target>-v<version>` |

## 8. Training, retraining and monitoring

| Task | How | Evidence |
|---|---|---|
| Reproduce training (W&B + Vertex AI) | [src/model-training/vertex/README.md](src/model-training/vertex/README.md): build the trainer image, set `WANDB_API_KEY`, then `uv run --extra vertex python vertex/submit_job.py --machine l4 --config configs/vertex-l4-qwen1.5b.json --dataset spec-v5 --run-name <name>` | [EVIDENCE.md](src/model-training/vertex/EVIDENCE.md), [W&B runs](src/model-training/vertex/evidence/wandb-runs.png), [Vertex jobs](src/model-training/vertex/evidence/vertex-custom-jobs.png) |
| Run the ML pipeline | [src/ml-workflow/README.md](src/ml-workflow/README.md): `make pipeline-compile`, then `ml-workflow run --project ...`; locally `make pipeline-local PIPELINE_ARGS=--dry-run` | [Vertex Pipelines run](src/ml-workflow/evidence/vertex-run.md), [console screenshot](src/ml-workflow/evidence/vertex-pipeline-console.png) |
| Automatic retraining | A training-code change merged to `main` runs `Retrain`; a new data snapshot in the bucket triggers a run through a Cloud Storage notification. One guard skips a run if one is active, the same change was already trained, or within a 6-hour cooldown | [docs/milestone5/RETRAINING.md](docs/milestone5/RETRAINING.md) |
| Deploy gate | A trained model replaces production only if, on the held-out split, validity >= 0.8, footprint IoU >= 0.7, and it is no worse than the model in production; it is then copied to `models/production/` | [docs/milestone5/THRESHOLDS.md](docs/milestone5/THRESHOLDS.md) |
| Monitoring | [src/deployment/monitoring/](src/deployment/monitoring/): log-based metrics, dashboard, alert policies, uptime check | [dashboard](docs/milestone3/screenshots/monitoring-dashboard.png), [alerts](docs/milestone3/screenshots/monitoring-alert-policies.png) |

To start a run by hand: **Actions -> Retrain -> Run workflow**. `dry_run` builds and uploads the template without
training; `params` passes pipeline parameters (`"max_steps=30 n_procedural=40"` for a short run).

## 9. Rebuild everything from scratch

The course deployment was taken down in December 2026: the cluster, the container images, the Pulumi state and the
data bucket, including the trained Qwen adapter, were deleted. These steps rebuild it, in our project or your own.
Claude alone is steps 1-5; Qwen + RAG also needs step 6, because the model has to be trained again.

| What | Time | Cost (us-central1 list prices, Dec 2026) |
|---|---|---|
| Steps 1-4: names, buckets, registry, stack, GitHub access | about 1 hour by hand | free |
| Step 5: the first deploy (images, cluster, load balancer, certificate) | 20-30 min, plus 15-60 min for HTTPS | under $1 |
| The app running with Claude only (api, frontend, Redis, load balancer) | | about $4 a day |
| Each Claude generation | 1-8 min | about $3-5 for Brick Studio, cents for Massing (Anthropic bills these) |
| Step 6: one full training pipeline run on an L4 GPU | about 3-4 h, unattended | about $5-10 |
| The Qwen pod (CPU) | up to 30 min to start | about $6 a day more |
| Buckets, images, secret | | cents a month |

**1. Choose the names.** The project id is the only name you pick; the buckets follow from it.

```bash
export PROJECT=<your-project-id> REGION=us-central1
export DATA_BUCKET=$PROJECT-data STATE_BUCKET=$PROJECT-pulumi
```

The repository spells out our project, `ac215-bricks`, and our buckets, `ac215-bricks-data` and
`ac215-bricks-pulumi`, in its workflows, deploy scripts, Pulumi config, pipeline and monitoring alerts. In your own
project, replace them all at once (from the repo root; the bucket names change with it), and check the diff:

```bash
git grep -l ac215-bricks -- ':!*.md' ':!docs' | xargs perl -pi -e "s/ac215-bricks/$PROJECT/g"
git diff --stat
```

Then, in `src/deployment/gke/Pulumi.dev.yaml`, delete the `encryptionsalt:` line: it belongs to our stack's
passphrase, and `pulumi stack init` writes a new one for yours. (In our own project, keep it if you have the
team's passphrase.)

**2. Create the cloud resources** (once, as a project Owner):

```bash
gcloud auth login && gcloud auth application-default login
gcloud config set project $PROJECT
gcloud services enable container.googleapis.com compute.googleapis.com artifactregistry.googleapis.com \
  secretmanager.googleapis.com cloudbuild.googleapis.com aiplatform.googleapis.com
gcloud storage buckets create gs://$STATE_BUCKET --location $REGION          # Pulumi state
gcloud storage buckets create gs://$DATA_BUCKET --location $REGION           # data, pipeline runs, models
gcloud artifacts repositories create brickedup --repository-format docker --location $REGION   # images
printf '%s' "$ANTHROPIC_API_KEY" | gcloud secrets create anthropic-api-key --data-file=-
```

**3. Create the Pulumi stack.** This only records the configuration; nothing is created in the cloud yet.

```bash
cd src/deployment/gke
pulumi login gs://$STATE_BUCKET
pulumi stack init dev                       # pick a passphrase; keep it, GitHub needs it in step 4
pulumi config set gcp:project $PROJECT
cd ../../..
```

Commit `Pulumi.dev.yaml` (it now carries your passphrase's salt, no secrets).

**4. Let GitHub Actions deploy** with Workload Identity Federation (no JSON key):

```bash
GITHUB_REPO=<owner>/<repo> src/deployment/gke/setup-github-wif.sh
```

In GitHub (Settings -> Secrets and variables -> Actions), add the variables `GCP_WIF_PROVIDER` and `GCP_DEPLOY_SA`
that the script prints, and the secret `PULUMI_CONFIG_PASSPHRASE` from step 3.

**5. Deploy.** Run **Actions -> Deploy -> Run workflow** on `main`. It builds the API and frontend images tagged with
the commit, so there is no separate image build, then `pulumi up` creates the network, the cluster, Redis, the API,
the frontend and the load balancer. The Google-managed certificate takes 15-60 minutes after that, so the first
run's smoke test can fail while the deploy itself worked: wait, then re-run the workflow. The address is

```bash
cd src/deployment/gke && pulumi stack output url
```

and it is new every time the load balancer is recreated. Claude works from here; Qwen shows as unavailable.

**6. Retrain Qwen and turn it on** (optional). The pipeline's collect step scrapes its own data, so the data
bucket can start empty. (`make pull-data` in [step 7](#7-run-the-data-and-model-pipeline) needs a snapshot in
`gs://$DATA_BUCKET/raw/`; `make scrape SCRAPE_ARGS=--upload-gcs` makes one.)

1. Create the account the pipeline runs as, if your project does not have it:

   ```bash
   gcloud iam service-accounts create brickedup-trainer --display-name "BrickedUp Vertex trainer"
   for role in roles/aiplatform.user roles/artifactregistry.reader; do
     gcloud projects add-iam-policy-binding $PROJECT --role $role \
       --member serviceAccount:brickedup-trainer@$PROJECT.iam.gserviceaccount.com
   done
   gcloud storage buckets add-iam-policy-binding gs://$DATA_BUCKET --role roles/storage.objectAdmin \
     --member serviceAccount:brickedup-trainer@$PROJECT.iam.gserviceaccount.com
   ```

2. **Actions -> Retrain -> Run workflow** with `dry_run` on: it builds the four step images and uploads the pipeline
   template. Then run it again with `dry_run` off to train (`params` `"max_steps=30 n_procedural=40"` makes a short
   smoke run first). Watch it in the console under Vertex AI -> Pipelines. If training fails with "Resources are
   insufficient in region", us-central1 is out of L4s: run it again later, a failed start costs nothing.
3. If the new model passes the deploy gate ([THRESHOLDS.md](docs/milestone5/THRESHOLDS.md)), its adapter is copied
   to `gs://$DATA_BUCKET/data/models/production/adapter`. Build the Qwen server and point the stack at it, in
   `src/deployment/gke/Pulumi.dev.yaml`, then merge to `main`:

   ```bash
   TAG=qwen2 src/model-deploy/build.sh build      # 10-15 min on Cloud Build
   ```

   ```yaml
     brickedup-gke:qwenImage: model-deploy:qwen2
     brickedup-gke:qwenAdapter: gs://<your-data-bucket>/data/models/production/adapter
   ```

4. For retraining on new data too, deploy the bucket trigger once: `src/ml-workflow/trigger_function/deploy.sh`
   (disarmed until `DRY_RUN=0`).

To take it all down again, see [Cleanup](#cleanup).

## Known issues and limitations

- **Generated buildings are not shared or cached by name.** Every Generate is a new call: with Claude about $3-5
  and 5-8 minutes for Brick Studio, cents and 1-2 minutes for Massing. Catalogue buildings are cached and free.
  **Your builds** reopens your own earlier builds, but only in the browser that made them. To show a generated
  building to everyone without paying, add its program to `src/compiler/studio/programs/`.
- **Built files are kept for 7 days.** Each build is written to the API pod's disk and copied (gzipped) to Redis,
  so any API pod serves it for 7 days. Redis has no persistence and a 200 MB cap: a Redis restart, or a cap reached
  (oldest evicted first), removes them sooner. Download what you want to keep.
- **A generate job runs in the API pod that accepted it.** Job state and the daily limits are in Redis, so any of the
  1-4 API pods answers for any job, but if the pod running a job is removed (scale-down, deploy) the job is marked
  failed after 30 s and the user has to start it again. Redis itself is one pod with no persistence: a restart forgets
  jobs in flight and resets the day's counters.
- **Qwen runs on CPU, and suits one compact building.** A build takes 1.5-3 minutes, and Qwen draws simpler
  buildings than Claude. Its format (tiers, a roof, towers) cannot describe a courtyard or wings, and when
  OpenStreetMap stores a building as a relation (Lowell House) the lookup falls back to its bounding box, so complexes
  come out as a flat block. The app says so when Qwen is chosen. If the `qwen` pod is not running
  ([step 6](#6-deploy-to-kubernetes)), the app shows Qwen as unavailable.
- **The building lookup depends on public services.** Before writing, the generator looks the name up on
  OpenStreetMap and Wikipedia (place, outline, summary) and Claude searches Wikimedia Commons for photos. Overpass,
  which gives the outline, is often at capacity, and then the model has no floor plan. Names shared by several
  buildings can resolve to the wrong one: add the city.
- **Claude runs with an Anthropic API key.** Vertex AI granted no Claude quota, so the cluster reads the key from
  Secret Manager (`anthropicKeySecret`); without that setting the stack uses Claude on Vertex AI with no key.
- **The first HTTPS deploy is slow.** The Google-managed certificate provisions 15-60 minutes after the load
  balancer's IP first resolves; until then HTTPS fails (the smoke test retries for 10 minutes).
- **`sslip.io` hostname.** Without a domain, the public name is `<ip-with-dashes>.sslip.io`, which depends on that
  free public DNS service; `pulumi config set host <your domain>` and an A record replace it.
- **The Cloud Run API is the earlier single-container deployment.** It still answers at
  https://brickedup-api-ht7p3a5zja-uc.a.run.app ([src/deployment/cloudrun/](src/deployment/cloudrun/README.md)),
  but the GKE app above replaces it.

## Review the code

| File | What it does |
|---|---|
| [Makefile](Makefile) | Every command in this README: `up`, `down`, `test`, `test-integration`, `run` and each pipeline step |
| [docker-compose.yml](docker-compose.yml) | The local stack; all services share `./data` at `/data`; batch jobs sit behind the `jobs` profile, Qwen behind `qwen` |
| [.github/workflows/](.github/workflows/) | CI, Integration, Deploy, Retrain and Live API |
| [src/deployment/gke/stack.py](src/deployment/gke/stack.py) | The whole cluster as code |
| [scripts/test-in-docker.sh](scripts/test-in-docker.sh) | Runs one service's pytest with coverage inside that service's image |
| [src/api-service/api_service/main.py](src/api-service/api_service/main.py) | API routes; [jobs.py](src/api-service/api_service/jobs.py) runs generation in the background, [limits.py](src/api-service/api_service/limits.py) counts the daily builds |
| [src/frontend-app/src](src/frontend-app/src) | The React app; its tests sit next to the components, Playwright tests in `e2e/` |
| [src/compiler](src/compiler/README.md) | The engines, the validator and the exporter |
| [src/model-deploy](src/model-deploy/README.md) | The Qwen server |
| [src/ml-workflow/ml_workflow/gate.py](src/ml-workflow/ml_workflow/gate.py) | The deploy gate |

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
| Generate answers that it is turned off | Expected locally without keys: set `ENABLE_GENERATE=1` and `ANTHROPIC_API_KEY` in `.env`, then `make up` again |
| Qwen is greyed out in the app | No Qwen pod is running: see "Turn Qwen on" in [step 6](#6-deploy-to-kubernetes) |
| A generated building looks nothing like the real one | The lookup found no outline or the wrong place: retry with the city in the name, or use Massing first to check |
| The GKE URL fails over HTTPS right after the first deploy | The managed certificate is still provisioning (15-60 min): `kubectl -n brickedup describe managedcertificate brickedup` |
| The deploy workflow is skipped | The repository variables `GCP_WIF_PROVIDER` / `GCP_DEPLOY_SA` are not set yet (see step 6) |
| The deploy fails with a 403 on `secretmanager.versions.get` | Re-run `src/deployment/gke/setup-github-wif.sh`: it grants the deploy account read access to the Claude key |
| Playwright hangs with no output | Use Node 20: `npx -y node@20 node_modules/.bin/playwright test` in `src/frontend-app` |
| Integration tests all skip locally | ChromaDB is not reachable: `docker compose up -d chromadb` and pass `CHROMA_HOST=localhost CHROMA_PORT=8001` |
| A `test (<service>)` job fails on coverage | Every service has a 70% floor; its summary page lists the uncovered lines |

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

Turn off the paid parts of the cloud deployment: remove `qwenImage` from `src/deployment/gke/Pulumi.dev.yaml` and
merge (the Qwen pod), or `pulumi destroy` in `src/deployment/gke` (the whole cluster). `pulumi destroy` leaves the
buckets, the Artifact Registry images and the Claude key, which cost cents a month; deleting those too means the
trained Qwen adapter is gone and has to be retrained ([step 9](#9-rebuild-everything-from-scratch)).

All configuration comes from environment variables in `.env` (copied from `.env.example`). Never commit `.env` or
service account keys; keep GCP keys outside the repository (`~/secrets`, mounted read-only at `/secrets`).

## License and citation

The code is released under the [MIT License](LICENSE). The LEGO manuals, LDraw parts, OpenStreetMap data and models
we build on keep their own terms: see [NOTICE.md](NOTICE.md). To cite BrickedUp, use [CITATION.cff](CITATION.cff)
(GitHub's "Cite this repository" button reads it).
