# Vertex AI training runs — evidence (Milestone 3, Objective 1)

Serverless training on Vertex AI with experiment tracking. Both jobs below ran on project
`ac215-bricks`, region `us-central1`, on a `g2-standard-8` + 1x **NVIDIA L4**, using the
container `us-central1-docker.pkg.dev/ac215-bricks/brickedup/trainer:v1`
(built by Cloud Build `91508444-05cd-4705-ac5a-b951dbadfd12`, 2026-11-05, from `485ce2e`).

Data and outputs go through the Cloud Storage FUSE mount at `/gcs/ac215-bricks-data`, so the job
reads and writes the bucket directly — outputs appear progressively during training, not in one
upload at the end.

## Runs

| | smoke | full |
|---|---|---|
| job id | `3093928491092017152` | `3408723068170797056` |
| display name | `brickedup-train-qwen15-smoke` | `brickedup-train-qwen15-r16-spec-v5` |
| state | SUCCEEDED | SUCCEEDED |
| steps | 30 (`--max-steps 30`) | 804 (3 epochs) |
| train wall time | 132.1 s | 3640.7 s (61 min) |
| train loss first → last | 0.7951 → 0.2865 | 0.9157 → **0.0448** |
| eval loss first → last | 0.7667 → 0.2371 | 0.7667 → **0.1761** |
| peak CUDA allocated | 10.16 GB | 10.31 GB (of 24 GB) |
| W&B run | `h3ry36j2` | `8gradnuf` |

Base model `Qwen/Qwen2.5-Coder-1.5B-Instruct`; LoRA r=16 alpha=32 dropout=0.05 on all attention and
MLP projections; 18,464,768 trainable of 1,562,179,072 total. Dataset `spec-v5` (4280 train / 47 val
/ 53 test); **0 examples dropped** at `max_length: 2048`. Config: `configs/vertex-l4-qwen1.5b.json`.

![Vertex AI custom jobs: both finished in us-central1](evidence/vertex-custom-jobs.png)

*Vertex AI > Training > Custom jobs, region us-central1. Both jobs `Finished`, labelled
`app: brickedup`. Console durations are billed wall time and include container startup and the
model download, so they exceed the training time in the table above: 1 hr 3 min against 3640.7 s
of training for the full run, 5 min 2 s against 132.1 s for the smoke run.*

Artifacts per run in `gs://ac215-bricks-data/data/models/<run-name>/`:
`adapter/` (73.9 MB `adapter_model.safetensors`), `RUN_CARD.md`, `run_card.json`, `loss.png`,
`metrics.csv`, `metrics.jsonl`, `samples.jsonl`, `wandb/`.

W&B project `brickedup` (entity `joshzhang-harvard`) holds the loss curves, the generated-samples
table and the run-card artifact for both runs.

![W&B project brickedup: both runs finished](evidence/wandb-runs.png)

*Both runs reporting `finished` in W&B project `brickedup`. Note the auto-applied `massing` tag: the
trainer labels runs with the massing engine regardless of dataset, which is the same wrong assumption
behind the `compile_rate` bug below — these runs trained on BrickSpec (`spec-v5`) data, not massing
programs.*

## Environment used

```bash
export GCP_PROJECT=ac215-bricks
export GCP_REGION=us-central1
export GCS_BUCKET=ac215-bricks-data
export TRAINER_IMAGE_URI=us-central1-docker.pkg.dev/ac215-bricks/brickedup/trainer:v1
export VERTEX_SERVICE_ACCOUNT=brickedup-trainer@ac215-bricks.iam.gserviceaccount.com
export WANDB_API_KEY=...        # never committed; see .env

cd src/model-training
uv run --extra vertex python vertex/submit_job.py --machine l4 \
    --config configs/vertex-l4-qwen1.5b.json --dataset spec-v5 \
    --run-name qwen15-r16-spec-v5
```

Two defaults are traps worth naming: `TRAINER_IMAGE_URI` defaults to `trainer:latest`, but the
pushed tag is `v1`; and a missing `WANDB_API_KEY` silently falls back to `WANDB_MODE=offline`.
`gcloud auth login` is also not sufficient — the `google-cloud-aiplatform` SDK reads Application
Default Credentials, so `gcloud auth application-default login` is required as well.

## Known bug: `compile_rate` is not measured

Both run cards report `samples: {"n": 8, "compile_rate": 0.0, "valid_rate": 0.0}`. **This is a
harness failure, not a model result, and should not be quoted as a validity rate.**

All 8 samples in each run fail identically in ~5 s with a Node stack trace at
`/app/compiler/js/run.js:137`, which is inside the `engine === "massing"` branch
(`resolveBuildings(a)`). The model emits BrickSpec JSON, which requires `--spec-input` and the
**studio** engine.

`trainer/train.py` calls `compile_program(...)` in `trainer/infer.py`, which hardcodes `"--program"`
— the massing path — and has no spec branch. `trainer/best_of_n.py` already does this correctly,
selecting `--spec-input` or `--program` per row.

This stayed latent because all nine `real-mac-*` configs set `n_samples: 0`, so training-time sample
compilation has never run against spec data; `smoke-mac.json` enables it but uses synthetic *massing*
programs, where the massing path is correct. The `vertex-*` configs are the first to enable sample
compilation on BrickSpec data.

Fixing it means giving `compile_program` the spec branch (and the row geometry that
`best_of_n.row_geometry` supplies). Owner: workstream G.
