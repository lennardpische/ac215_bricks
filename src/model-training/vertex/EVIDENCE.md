# Vertex AI training runs — evidence (Milestone 3, Objective 1)

Serverless training on Vertex AI with experiment tracking. All three jobs below ran on project
`ac215-bricks`, region `us-central1`, on a `g2-standard-8` + 1x **NVIDIA L4**. The first two used
`trainer:v1` (Cloud Build `91508444-05cd-4705-ac5a-b951dbadfd12`, 2026-11-05); the third used
`trainer:v2` (Cloud Build `95821644-ebae-4c36-8eb4-0eb2949f3d3d`, 2026-11-09), which carries the
sample-check fix. Neither build records a source commit -- Cloud Build received an uploaded
tarball -- so the images cannot be tied to a revision from the build metadata alone.

Data and outputs go through the Cloud Storage FUSE mount at `/gcs/ac215-bricks-data`, so the job
reads and writes the bucket directly — outputs appear progressively during training, not in one
upload at the end.

## Runs

| | smoke | full (v1 image) | full, compile fix (v2 image) |
|---|---|---|---|
| job id | `3093928491092017152` | `3408723068170797056` | `3636225218097184768` |
| display name | `brickedup-train-qwen15-smoke` | `brickedup-train-qwen15-r16-spec-v5` | `brickedup-train-qwen15-r16-spec-v5-fix` |
| state | SUCCEEDED | SUCCEEDED | SUCCEEDED |
| steps | 30 (`--max-steps 30`) | 804 (3 epochs) | 804 (3 epochs) |
| train wall time | 132.1 s | 3640.7 s (61 min) | 3635.1 s (61 min) |
| train loss first → last | 0.7951 → 0.2865 | 0.9157 → 0.0448 | 0.9155 → **0.0447** |
| eval loss first → last | 0.7667 → 0.2371 | 0.7667 → 0.1761 | 0.7667 → **0.1710** |
| peak CUDA allocated | 10.16 GB | 10.31 GB (of 24 GB) | 10.31 GB |
| W&B run | `h3ry36j2` | `8gradnuf` | `kyd4bxqu` |
| **sample compile / valid rate** | not measured (bug) | not measured (bug) | **1.0 / 1.0 (8 of 8)** |

Base model `Qwen/Qwen2.5-Coder-1.5B-Instruct`; LoRA r=16 alpha=32 dropout=0.05 on all attention and
MLP projections; 18,464,768 trainable of 1,562,179,072 total. Dataset `spec-v5` (4280 train / 47 val
/ 53 test); **0 examples dropped** at `max_length: 2048`. Config: `configs/vertex-l4-qwen1.5b.json`.

![Vertex AI custom jobs: both finished in us-central1](evidence/vertex-custom-jobs.png)

*Vertex AI > Training > Custom jobs, region us-central1. Captured after the first two runs, so the third
(`qwen15-r16-spec-v5-fix`, job `3636225218097184768`, SUCCEEDED 08:24:38 UTC) is not pictured. Both jobs
shown are `Finished`, labelled
`app: brickedup`. Console durations are billed wall time and include container startup and the
model download, so they exceed the training time in the table above: 1 hr 3 min against 3640.7 s
of training for the full run, 5 min 2 s against 132.1 s for the smoke run.*

Artifacts per run in `gs://ac215-bricks-data/data/models/<run-name>/`:
`adapter/` (73.9 MB `adapter_model.safetensors`), `RUN_CARD.md`, `run_card.json`, `loss.png`,
`metrics.csv`, `metrics.jsonl`, `samples.jsonl`, `wandb/`.

W&B project `brickedup` (entity `joshzhang-harvard`) holds the loss curves, the generated-samples
table and the run-card artifact for all three runs.

![W&B project brickedup: the first two runs finished](evidence/wandb-runs.png)

*The first two runs reporting `finished` in W&B project `brickedup`; the third post-dates this capture.
Note the auto-applied `massing` tag: the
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

## Fixed: `compile_rate` was measuring nothing

The first two runs report `samples: {"n": 8, "compile_rate": 0.0, "valid_rate": 0.0}`. **That 0.0 was never
a model result** and must not be quoted as a validity rate.

All 8 samples in each run failed with a Node stack trace at `/app/compiler/js/run.js:137`, inside the
`engine === "massing"` branch (`resolveBuildings(a)`), and recorded `compiled: false, valid: false,
pieces: 0`. (The `gen_seconds` field in `samples.jsonl` -- 4.5 to 9.9 s -- times *generation*, not the
compile, so it says nothing about how quickly the compile failed.) The model emits BrickSpec JSON, which needs
`--spec-input` and the **studio** engine. `trainer/train.py` scored samples with `compile_program()` in
`trainer/infer.py`, which hardcodes `--program`; `trainer/best_of_n.py` already chose correctly between the
two per row.

It stayed latent because all nine `real-mac-*` configs set `n_samples: 0`, so training-time sample
compilation had never run against spec data. `smoke-mac.json` enables it but uses synthetic *massing*
programs, where the massing path is right. The `vertex-*` configs are the first to enable it on BrickSpec
data. A second symptom of the same stale assumption: W&B auto-tags these runs `massing` although they train
on `spec-v5`.

Fixed by routing through `best_of_n.compile_candidate()`, which picks the engine from
`completion_kind()`. The third run (`qwen15-r16-spec-v5-fix`, image `trainer:v2`) is the same config, data
and hardware as the second, differing only in that fix:

| sample | kind | compiled | valid | pieces | score |
|---|---|---|---|---|---|
| `real-washington#p0` | brickspec | yes | yes | 597 | 95 |
| `real-washington#p1` | brickspec | yes | yes | 631 | 95 |
| `real-washington#p2` | brickspec | yes | yes | 512 | 94 |
| `real-flatiron#p0` | brickspec | yes | yes | 598 | 92 |
| `real-flatiron#p1` | brickspec | yes | yes | 603 | 92 |
| `real-flatiron#p2` | brickspec | yes | yes | 598 | 92 |
| `real-transamerica#p0` | brickspec | yes | yes | 629 | 95 |
| `real-transamerica#p1` | brickspec | yes | yes | 606 | 92 |

**8 of 8 compile and validate**, piece counts 512-631 against a 600-piece target, scores 92-95.

The 8 samples rendered next to the teacher reference for the same prompt (each compiled again with the real compiler
from `samples.jsonl` in the bucket, 2026-11-13; same 8/8 valid):

![qwen15-r16-spec-v5-fix samples vs teacher](evidence/vertex-customjob-samples.png)

Training is essentially unchanged between the two runs, as expected for a fix that touches only the
post-training check: train loss 0.04482 vs 0.04469 and eval loss 0.17614 vs 0.17101. The train figures agree
to three decimals; the eval figures do **not** -- they differ by 0.0051, i.e. at the second decimal. That
small gap is ordinary run-to-run variation (sampling order, kernel non-determinism), not evidence of a
training change, but it is a difference and should not be described as a match.

`kind` is now recorded per sample, so a future routing regression appears in the evidence rather than as a
stack trace to re-diagnose.

**What this does not say.** These are 8 samples drawn from the 47-row validation split, not the held-out
test set, and `valid` means the compiler accepts the model -- it is not a measure of how faithfully the
output matches the requested building. The 30% figure quoted for the v1 model in
`docs/milestone3/PRELIMINARY-RESULTS.md` is a different model on a different dataset over 40 held-out
buildings; these numbers are not a like-for-like improvement on it. A comparable figure needs
`model-evaluation` run against this adapter.
