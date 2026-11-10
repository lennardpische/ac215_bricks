# Walkthrough: fine-tuning a small model to write massing programs

## The task

Model 0 asked a frontier LLM to write a massing program: a ~20-60 line CommonJS module in metres
(`prism`, `frustum`, `cylinder`, `union`, `subtract`, ...) that the deterministic compiler turns into bricks. The
programs are short, formulaic and checkable, which is the profile where a small fine-tuned model can replace a
large prompted one: the model has to learn one narrow language and the habit of transcribing numbers from the spec
into the right arguments. Workstream F produces `{prompt: spec, completion: program}` pairs, every one compiled and
validated; we teach a small open code model to produce the completion from the prompt.

## Why LoRA (and QLoRA)

Full fine-tuning updates every weight: for a 1.5B model that is ~6 GB of bf16 weights plus ~12 GB of Adam state
and gradients, and a full copy of the model per experiment. LoRA (Hu et al., 2021; L08) freezes the base model and
learns a low-rank update `W + (alpha/r) * B A` for chosen weight matrices, with `A` (r x d) and `B` (d x r):

- **Small**: r=16 on all attention and MLP projections of Qwen2.5-Coder-1.5B is ~18M trainable parameters
  (~1.2%); on the smoke model it was 4.9M of 139M (3.5%). The adapter is tens of MB, so every run's adapter is
  kept and compared, and the base model is downloaded once.
- **Enough**: our task is a narrow style/format adaptation of a model that already writes JavaScript, exactly what
  low-rank updates capture well. We target all linear layers (q,k,v,o + gate,up,down) because format learning
  benefits from the MLPs, not only attention.
- **QLoRA** (Dettmers et al., 2023): the frozen base is stored in 4-bit NF4 with double quantisation and paged
  8-bit AdamW, cutting base-weight memory ~4x. That is what fits the 7B option on one 24 GB L4 / 40 GB A100.
  `--qlora true` turns it on; bitsandbytes is CUDA-only, so on the Mac the trainer logs a notice and uses LoRA.
- Hyperparameters follow the usual LoRA defaults: `alpha = 2r`, dropout 0.05, lr 2e-4 cosine with 3% warmup
  (1e-4 for 7B), effective batch 16, `max_length` 2048 (our examples are ~450 tokens; longer ones are dropped,
  not truncated, because half a program is a broken program).
- **Loss on the program only**: prompt tokens are labelled -100 (`trainer/data.py`), so the model is not
  rewarded for reproducing the spec.

## Why Qwen2.5-Coder-1.5B-Instruct (and the 7B option)

- **Code-pretrained** on a large JavaScript share, and **instruct-tuned with a chat template**, so the
  system/user/assistant format we train in is the format it already uses.
- **Open weights, Apache-2.0**, so the adapter can be served from our own Cloud Run / Vertex endpoint.
- **1.5B** trains in ~1 h on one L4 (~$1 per run) and serves on CPU or a small GPU; long context (32k) is far more
  than our ~500-token examples need.
- **7B option** (`configs/vertex-a100-qwen7b-qlora.json`, `Qwen/Qwen2.5-Coder-7B-Instruct`, QLoRA r=32): use if
  the 1.5B valid-program rate plateaus. Same code, different config; ~$8-12 per run on an A100.
- **Smoke model**: `HuggingFaceTB/SmolLM2-135M-Instruct` (270 MB, Llama architecture, same projection names). It
  is only there to prove the pipeline on a 17 GB Mac; its outputs are not a quality signal.

## How W&B is used (L13: experiment tracking)

`wandb.init(project="brickedup", name=<run-name>, config=<every TrainConfig field + data sizes + device>)` before
training; HF Trainer's W&B callback then logs `train/loss`, `train/learning_rate`, `train/grad_norm` every
`logging_steps` and `eval/loss` every `eval_steps` (plus a step-0 baseline eval we add, so every curve starts at the
untuned model). After training we log:

- `samples`: a W&B **Table** of val prompt / generated program / reference program / compiled / valid / score,
  which is the qualitative check that loss curves cannot give,
- `loss_curve`: the matplotlib PNG, and the run summary (steps, first/last losses, wall time, peak memory,
  trainable params, sample valid rate),
- a `run-card` **artifact** with `run_card.json` (config, data file paths + sha256, library versions, device).

With `WANDB_MODE=offline` (this machine has no key) wandb writes the same run to `<run>/wandb/offline-run-*`;
`wandb sync <that dir>` uploads it later. Independently of W&B the trainer always writes `metrics.jsonl/.csv`,
`loss.png` and the run card, so nothing depends on a W&B account. `--wandb false` or `WANDB_MODE=disabled` turns
it off.

## Reproduce on Vertex AI (L15)

Serverless training = a Vertex AI **CustomJob** that runs our container on a GPU machine Google provisions for the
job and tears down afterwards. Steps (exact commands in `vertex/README.md`; **run on 2026-11-09**, see
`vertex/EVIDENCE.md`):

1. Build the image for linux/amd64 with Cloud Build (`vertex/cloudbuild.yaml`) and push it to Artifact Registry.
2. Upload F's dataset to `gs://$GCS_BUCKET/data/processed/train/<v>/`.
3. `uv run --extra vertex python vertex/submit_job.py --machine l4 --dataset <v> --run-name <name>`
   (g2-standard-8 + 1 L4; `--machine a100` for a2-highgpu-1g). The job runs
   `trainer --data-dir /gcs/$GCS_BUCKET/data train --dataset <v> --run-name <name> --config configs/...`; Vertex
   mounts the bucket at `/gcs/` with Cloud Storage FUSE, so the job reads and writes the same paths as a local run
   and the adapter lands in `gs://$GCS_BUCKET/data/models/<name>/`.
4. Follow logs with `gcloud ai custom-jobs stream-logs`, and the curves in W&B (pass `WANDB_API_KEY`).

The Vertex pipeline (workstream H) calls the same `trainer ... train` entry point as its training step.

## What the smoke run showed (real, local)

`docs/milestone3/training/`: 48 LoRA steps (1 epoch over 48 smoke examples, batch 1) on MPS took 31.5 s of
training (99 s wall including model load, evals and 3 sample generations); train loss 1.52 -> 0.18, val loss
1.54 -> 0.19; peak process RSS 0.83 GB (MPS driver allocation 5.1 GB). Of 3 greedy val samples, 1 compiled and
validated (score 99); the other two were syntactically broken (a missing `}` and a degenerate repeated `scheme`
key) and in the valid one the geometry did not follow the spec. That is the expected result for a 135M model after
one epoch on a templated sample: it proves data -> formatting -> LoRA -> eval -> W&B -> adapter -> generation ->
compiler check works end to end, and it is why the compile-checked valid rate (not loss) is the metric to watch on
the real run.
