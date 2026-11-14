# Milestone 3: integration and deployment

What changed since Milestone 2, how to run every new piece, and what is proven vs. still to run in the cloud.
Requirements: harvard-iacs.github.io/2026-AC215/milestone3 (due Nov 12). The plan and the contracts between
components are in [PLAN.md](PLAN.md).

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
| `src/compiler` (changed) | `--engine studio` next to `--engine massing` (byte-identical M2 behaviour); vendored engine, studio programs, 0-100 score + liveliness in `validation.json` | `make studio` or `docker compose run --rm compiler pipeline --engine studio --buildings all --run-id studio` | 61 tests; runs in the Node 18 image |
| `src/generator` (new) | the program-writing agent: spec -> retrieve examples/techniques -> draft -> compile/fix loop -> metric critique -> keep best | `make generate NAME="Lowell House"` (needs `ANTHROPIC_API_KEY`) | 55 tests (fake LLM + real compiler); real API not run |
| `src/data-collector` (changed) | `buildings` source: real buildings from Wikipedia + OpenStreetMap (footprint polygon, height); 454-building seed list, 50-building benchmark | `docker compose run --rm data-collector scrape --sources buildings` | 39 tests; 50/50 benchmark buildings fetched live (`data/buildings.jsonl`) |
| `src/model-training` (new) | dataset builder (procedural + Claude-written programs, compiler-filtered) and LoRA/QLoRA fine-tuning with W&B; Vertex AI custom job | `trainer --data-dir D train --dataset v1 --run-name R`; Vertex: `src/model-training/vertex/README.md` | 59 tests; real local smoke run (below); **run on Vertex AI 2026-11-09** (`src/model-training/vertex/EVIDENCE.md`) |
| `src/model-evaluation` (new) | benchmark harness: validity, score, height error, footprint IoU, comparisons, charts | `make evaluate` | 34 tests; model-0 report committed |
| `src/ml-workflow` (new) | Vertex AI pipeline (KFP v2): collect -> preprocess -> train -> infer -> evaluate -> deploy gate; local runner | `make pipeline-compile`, `make pipeline-local PIPELINE_ARGS=--dry-run`, `ml-workflow run ...` | 35 tests; **ran on Vertex AI Pipelines 2026-11-11** (`brickedup-train-20261111150917`, smoke parameters; the gate correctly rejected the 30-step model) (`src/ml-workflow/evidence/vertex-run.md`) |
| `src/api-service` (changed) | `POST /api/v1/predict`, `GET /api/v1/models`, Cloud Logging JSON logs, request ids, Prometheus `/metrics`; Cloud Run ready ($PORT, non-root) | `make app`; docs `src/api-service/docs/API.md` | 68 tests; local evidence incl. studio predict |
| `src/deployment/cloudrun`, `monitoring` (new) | deploy/redeploy/rollback script, Cloud Build config, dashboard + 4 alert policies + log-based metrics | `src/deployment/cloudrun/README.md` | **run on GCP**: `brickedup-api` public on Cloud Run, 4 revisions, redeploy + rollback exercised; dashboard, 4 alerts, 6 log metrics and uptime check created (`cloudrun/evidence/`, `docs/milestone3/screenshots/`) |

## Requirement checklist

| M3 requirement | Where | Proven here | Needs a teammate with GCP/W&B keys |
|---|---|---|---|
| Experiment tracking (W&B) | `src/model-training/trainer/train.py` | **done**: all three Vertex CustomJobs logged online to W&B project `brickedup`; loss curves, samples table, run-card artifact ([screenshot](../../src/model-training/vertex/evidence/wandb-runs.png); it shows the first two, the third finished after the capture). The Vertex Pipelines run logs W&B offline to `models/<run>/wandb/` in the bucket | - |
| Serverless training on Vertex AI | `src/model-training/vertex/` | **done**: 3 CustomJobs SUCCEEDED on 1x L4; 804-step full run on `spec-v5`, re-run with the sample-check fix gives **8/8 samples compiling and validating** ([evidence](../../src/model-training/vertex/EVIDENCE.md), [screenshot](../../src/model-training/vertex/evidence/vertex-custom-jobs.png)) | - |
| Cloud Run deployment | `src/deployment/cloudrun/deploy.sh` | **done**: public at https://brickedup-api-ht7p3a5zja-uc.a.run.app (Swagger at `/docs`), 4 revisions, redeploy + rollback exercised, 29 public predicts (`cloudrun/evidence/`); [Swagger](screenshots/cloudrun-swagger-public.png), [a live `POST /api/v1/predict` answering 200, with its curl](screenshots/cloudrun-predict-200.png) | - |
| ML workflow (pipeline) | `src/ml-workflow/pipeline.yaml` | **done**: run `brickedup-train-20261111150917` SUCCEEDED on Vertex AI Pipelines (collect, train, infer, evaluate and the deploy gate ran; preprocess reused from cache; gate `passed=false` at 0.742 < 0.8, so mark-candidate was correctly skipped) ([evidence](../../src/ml-workflow/evidence/vertex-run.md), [console screenshot](../../src/ml-workflow/evidence/vertex-pipeline-console.png), [run graph](../../src/ml-workflow/evidence/vertex-pipeline-graph.png)) | - |
| Monitoring | `src/api-service` logging + `/metrics`; `src/deployment/monitoring/` | **done**: `monitoring/create.sh` created the email channel, 6 log-based metrics, the dashboard, 4 alert policies and the `/health` uptime check; traffic sent 8 Nov; `screenshots/monitoring-{dashboard,alert-policies,uptime-check}.png` | - |
| Working, documented, tested API | `src/api-service/docs/API.md`, `/docs` | 68 tests; curl evidence in `src/api-service/evidence/m3-*.txt` | - |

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

**Model 0 vs model 1 on the 12 benchmark landmarks** (`eval/compare-model0-studio/compare.md`, scale-invariant so
the two engines are measured the same way):

| metric | model 0 (massing) | model 1 (studio) |
|---|---|---|
| compile / validity rate | 1.0 / 1.0 | 1.0 / 1.0 |
| collisions / floating parts | 0 / 0 | 0 / 0 |
| mean colours | 2.9 | 20.8 |
| mean pieces | 1,486 (target 1,500, within 1.85%) | 5,890 (no target: full landmark sets) |
| mean shape IoU (footprint, scale-invariant) | 0.88 | 0.78 |
| median aspect-ratio error | 4.4% | 7.4% |
| weak joints per 1,000 pieces | 1.8 | 7.9 |
| validator score | 92.7 | 83.6 (engine-specific, not comparable) |

Honest reading: model 1 is far richer (7x the colours, facades, roofs, setting) at the same validity, but not more
geometrically exact. Part of the IoU gap is that studio scenes include neighbours (Giza's site has Khafre), and
studio proportions are partly a design choice. Weak joints are the main engineering debt.

**Training data v1** (`data/train-v1/DATASET.md`): 1,557 programs, every one compiled and validated (score >= 80,
<= 5% dropped cells): 1,500 procedural across 12 building families + 57 curated real buildings (44 written by
Claude as teacher examples, 13 from `massing.js`). Split by building: 1,337 / 95 / 239; the test split holds out a
whole family (`arch_gate`) and real landmarks (Chrysler, Gherkin, Turning Torso, Pantheon, Pisa, Bank of China, Taj
Mahal, Brandenburg Gate, Willis).

### Small-model results (fine-tuned students)

The small models are fine-tuned with LoRA to write **BrickSpec** (a JSON building spec the studio engine compiles),
then every output is compiled and validated by the real compiler. Each round fixed the previous round's failure:

| run | base model | where | training | valid outputs | notes |
|---|---|---|---|---|---|
| `real-run-v1` | SmolLM2-135M | Mac (MPS) | 300 steps, massing programs | 30% of 40 held-out (base model 0%) | learns the format, not the dimensions |
| `brickspec-r4` | Qwen2.5-Coder-0.5B | Mac (MPS) | 600 steps, 1.12 epochs, `spec-v5` | **100%** test (53/53) and held-out landmarks (30/30); shape IoU 0.94 | every output buildable; mostly "partly" recognisable |
| `qwen35-0.8b` | Qwen3.5-0.8B | Mac (MPS) | 177 steps, 0.33 epoch (stopped by the swap guard) | 96% test, 97% held-out single-shot, 100% best-of-8 | first recognisable student outputs (Taj Mahal, Chrysler) |
| Vertex `qwen15-r16-spec-v5-fix` | Qwen2.5-Coder-1.5B | Vertex AI, 1x L4 | 804 steps, 3 epochs | **8/8** training-time samples compile and validate, scores 92-95 | [EVIDENCE.md](../../src/model-training/vertex/EVIDENCE.md), W&B run `kyd4bxqu`, [the 8 samples rendered](../../src/model-training/vertex/evidence/vertex-customjob-samples.png) |

Held-out real landmarks (never seen in training), best output per building. Columns: Qwen2.5-Coder-0.5B r4
single-shot, r4 best-of-8, Qwen3.5-0.8B single-shot, Qwen3.5-0.8B best-of-8, and the teacher (Claude-written) reference:

![Held-out landmarks, small models vs teacher](training/qwen35-0.8b/gallery.png)

Close-ups of the two recognisable student outputs (same columns):

![Chrysler](training/qwen35-0.8b/per-building/06-chrysler.png)
![Taj Mahal](training/qwen35-0.8b/per-building/10-taj-mahal.png)

Honest reading: the students are reliably **buildable** (97-100% valid) and get the overall massing and proportions
right (shape IoU 0.93-0.97), but by eye most outputs are only "partly" recognisable; the teacher still carries the
detail (crowns, domes, the Gherkin's curve). Details per run: [training/README.md](training/README.md),
[brickspec-r4](training/brickspec-r4/README.md), [qwen35-0.8b](training/qwen35-0.8b/README.md).

**Tests**: 442 offline tests across 8 containers pass on this branch (compiler 61, data-collector 39,
data-processor 91, api-service 68, generator 55, model-evaluation 34, ml-workflow 35, model-training 59).
Counted with `uv run pytest --collect-only -q` in each package on 2026-11-12.

## Who did what

| member | Milestone 3 work |
|---|---|
| Elvin Lo | `src/frontend-app`: Vite/React app with the step-by-step 3D build player (35 tests); frontend on Cloud Run |
| Joshua Zhang | Vertex AI training runs with W&B (3 CustomJobs on L4), the trainer's compile fix, `ml-workflow` step images and fixes |
| Lenny Pische | Cloud Run deployment of the API (redeploy, rollback, public traffic), monitoring (dashboard, alerts, uptime check), system diagram, integration merges |
| Nate Zhang | the first end-to-end Vertex AI Pipelines run and its evidence; reconciling docs with what ran |
| Gianfranco Randazzo | studio engine in the compiler, generator agent, model-training and model-evaluation code, BrickSpec data and the local fine-tuning experiments |
