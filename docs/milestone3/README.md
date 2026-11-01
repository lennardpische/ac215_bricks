# Milestone 3: integration and deployment

What changed since Milestone 2, how to run every new piece, and what is proven vs. still to run in the cloud.
Requirements: harvard-iacs.github.io/2026-AC215/milestone3 (due Nov 12). The plan and the contracts between
components are in [PLAN.md](PLAN.md); the reasoning behind the new model is in [WHY-THE-SHIFT.md](WHY-THE-SHIFT.md).

## In one paragraph

Model 0 (Milestones 1-2) turned a massing program into a valid but massing-only brick model. Milestone 3 brings in
**model 1**: the Brick Studio engine (facades, roofs, setting, people, liveliness metrics) as `compiler --engine
studio`, plus an **agent** that writes programs (`src/generator`), a **small fine-tuned open model** for the massing
language (`src/model-training`), a **benchmark harness** (`src/model-evaluation`), a **Vertex AI pipeline** that
chains data -> training data -> training -> evaluation -> deploy gate (`src/ml-workflow`), and a **deployable API**
with structured logging and metrics (`src/api-service`, `src/deployment/cloudrun`, `src/deployment/monitoring`).

## Before and after: the 12 benchmark landmarks

Same buildings, model 0 vs model 1 (images in [compare/](compare/), table in [compare/README.md](compare/README.md)):

| | model 0 (massing) | model 1 (studio engine) |
|---|---|---|
| ![](compare/cctv-before.png) | 1,503 pcs, 3 colours, 221 cells dropped | ![](compare/cctv-after.png) 10,172 pcs, 17 colours, 0 errors, plaza + people |
| ![](compare/esb-before.png) | 1,497 pcs, 4 colours | ![](compare/esb-after.png) 6,984 pcs, 23 colours, setbacks, windows, mast, street |

All 12 compile through `compiler pipeline --engine studio` with 0 errors and 0 floating parts (scores 65-91;
`docs/milestone3/eval/`). The studio models are larger (4-10k pieces) because they are full landmark sets with a site.

## Components (new or changed in M3)

| Component | What it does | Run it | Status |
|---|---|---|---|
| `src/compiler` (changed) | `--engine studio` next to `--engine massing` (byte-identical M2 behaviour); vendored engine, studio programs, 0-100 score + liveliness in `validation.json` | `make studio` or `docker compose run --rm compiler pipeline --engine studio --buildings all --run-id studio` | 15 tests; runs in the Node 18 image |
| `src/generator` (new) | the program-writing agent: spec -> retrieve examples/techniques -> draft -> compile/fix loop -> metric critique -> keep best | `make generate NAME="Lowell House"` (needs `ANTHROPIC_API_KEY`) | 38 tests (fake LLM + real compiler); real API not run |
| `src/data-collector` (changed) | `buildings` source: real buildings from Wikipedia + OpenStreetMap (footprint polygon, height) | `docker compose run --rm data-collector scrape --sources buildings` | see its README |
| `src/model-training` (new) | dataset builder (procedural + Claude-written programs, compiler-filtered) and LoRA/QLoRA fine-tuning with W&B; Vertex AI custom job | `trainer --data-dir D train --dataset v1 --run-name R`; Vertex: `src/model-training/vertex/README.md` | 16 tests; real local smoke run (below); Vertex not run |
| `src/model-evaluation` (new) | benchmark harness: validity, score, height error, footprint IoU, comparisons, charts | `make evaluate` | 21 tests; model-0 report committed |
| `src/ml-workflow` (new) | Vertex AI pipeline (KFP v2): collect -> preprocess -> train -> evaluate -> deploy gate; local runner | `make pipeline-compile`, `make pipeline-local PIPELINE_ARGS=--dry-run`, `ml-workflow run ...` | 29 tests; compiled spec committed; Vertex not run |
| `src/api-service` (changed) | `POST /api/v1/predict`, `GET /api/v1/models`, Cloud Logging JSON logs, request ids, Prometheus `/metrics`; Cloud Run ready ($PORT, non-root) | `make app`; docs `src/api-service/docs/API.md` | 55 tests; local evidence incl. studio predict |
| `src/deployment/cloudrun`, `monitoring` (new) | deploy/redeploy/rollback script, Cloud Build config, dashboard + 4 alert policies + log-based metrics | `src/deployment/cloudrun/README.md` | written, not run (no GCP credentials on the dev machine) |

## Requirement checklist

| M3 requirement | Where | Proven here | Needs a teammate with GCP/W&B keys |
|---|---|---|---|
| Experiment tracking (W&B) | `src/model-training/trainer/train.py` | offline W&B run + loss curve from a real local LoRA run (`docs/milestone3/training/`) | `wandb login`, rerun, screenshot the run page |
| Serverless training on Vertex AI | `src/model-training/vertex/` | job spec dry-run | build/push image, `submit_job.py`, screenshot |
| Cloud Run deployment | `src/deployment/cloudrun/deploy.sh` | image runs as Cloud Run would (uid 10001, `$PORT=8080`, healthy) | `deploy.sh setup && deploy.sh deploy`, curl the URL, screenshot |
| ML workflow (pipeline) | `src/ml-workflow/pipeline.yaml` | compiled; local dry-run log | `ml-workflow run --project ...`, screenshot of the DAG |
| Monitoring | `src/api-service` logging + `/metrics`; `src/deployment/monitoring/` | JSON logs and metrics captured locally | create log metrics, dashboard, alerts |
| Working, documented, tested API | `src/api-service/docs/API.md`, `/docs` | 55 tests; curl evidence in `src/api-service/evidence/m3-*.txt` | - |

## Reproduce

```bash
git switch milestone3 && cp .env.example .env
make build                               # M2 services
make studio                              # model 1 on all studio programs -> data/outputs/studio/
make evaluate                            # benchmark report (model 0)
make jobs-build && make generate NAME="Lowell House"     # agent (ANTHROPIC_API_KEY in .env)
make pipeline-compile && make pipeline-local PIPELINE_ARGS=--dry-run
make app                                 # http://localhost:8000/docs
curl -s -X POST localhost:8000/api/v1/predict -H 'Content-Type: application/json' -d '{"engine":"studio","building":"esb"}'
```
Training (local smoke, as run): `cd src/model-training && WANDB_MODE=offline uv run trainer --data-dir ./data smoke-data && uv run trainer --data-dir ./data train --dataset smoke --run-name smoke --config configs/smoke-mac.json`.
Cloud: `src/model-training/vertex/README.md`, `src/ml-workflow/README.md`, `src/deployment/cloudrun/README.md`.

## Results so far

- **Model 0 benchmark** (`eval/model0/`): 13/13 valid, mean score 92.7, piece count within 1.85% of target, mean
  footprint IoU 0.69.
- **Model 1 on the same landmarks** (`eval/studio/`): 12/12 valid, 0 errors/floating, 10-28 colours vs 2-6.
- **Fine-tuning smoke run** (SmolLM2-135M + LoRA on 48 compiler-validated programs, Apple MPS, 31 s): train loss
  1.52 -> 0.18, val 1.54 -> 0.19; of 3 sample generations 1 compiled valid. This proves the plumbing, not quality: the
  real run is Qwen2.5-Coder-1.5B on the full dataset on a Vertex L4 (about $1-1.5 per run, estimated).
- **Brick Studio's own design loop** (outside the repo, `../studio/docs/DESIGN-LOOP.md`) now renders each version,
  sends the renders and metrics back to Claude, optionally runs a separate critic, and keeps the best version.

## Who did what (Gianfranco's M3 push)

Built with Claude Code agents working in parallel, one per component, then merged and integration-tested on this
branch. Teammates' M3 tasks per the course: run the cloud steps above with the project's credentials and capture the
screenshots; review each component's README and WALKTHROUGH before the TF meeting.
