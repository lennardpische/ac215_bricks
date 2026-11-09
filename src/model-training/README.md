# Model Training

Fine-tunes a small open code model to map a **building spec** (words + numbers) to a **massing program** (the
CommonJS module the compiler compiles, `src/compiler/js/ENCODING.md`), with LoRA (QLoRA on CUDA), W&B tracking,
and a Vertex AI custom job. One uv project for the training container:

| folder | owner | what |
|---|---|---|
| `trainer/` | workstream G | `train.py` (LoRA/QLoRA + W&B), `infer.py` (generate / compile / evaluate hook), `cli.py` (`trainer` entry point), `smoke_data.py` (smoke sample) |
| `data_builder/` | workstream F | builds `processed/train/<version>/{train,val,test}.jsonl` |
| `configs/` | G | `smoke-mac.json`, `vertex-l4-qwen1.5b.json` (default), `vertex-a100-qwen7b-qlora.json` |
| `vertex/` | G | `submit_job.py`, `cloudbuild.yaml`, `README.md` (exact gcloud commands, costs) |
| `Dockerfile` | G | CUDA 12.4 runtime + uv + node, entrypoint `trainer` (written, not built) |

Why LoRA, why this base model, and how W&B is used: [WALKTHROUGH.md](WALKTHROUGH.md).

## Contract

- **in**: `$DATA_DIR/processed/train/<version>/{train,val}.jsonl`, one `{id, prompt, completion, meta}` per line
  (`docs/milestone3/PLAN.md`). Rows with `meta.engine != "massing"` or `meta.valid == false` are skipped; rows
  longer than `max_length` tokens are dropped (never truncated).
- **out**: `$DATA_DIR/models/<run-name>/` = `adapter/` (LoRA weights + tokenizer), `run_card.json` + `RUN_CARD.md`,
  `metrics.jsonl` + `metrics.csv`, `loss.png`, `samples.jsonl`, `wandb/` (offline run dir when `WANDB_MODE=offline`).
  Optional upload to `gs://` when `--gcs-uri`, `$GCS_MODEL_URI` or `$AIP_MODEL_DIR` is set.
- **W&B**: project `brickedup`, run name = `<run-name>`.

## CLI

```bash
uv sync                                     # add --extra cuda on Linux GPUs (QLoRA), --extra gcs, --extra vertex
# the pipeline / container entry point (workstream H calls exactly this)
uv run trainer --data-dir D train --dataset V --run-name R [--max-steps K] [any flag below]
uv run trainer --data-dir D generate --adapter D/models/R/adapter --spec "Stepped tower, 90 m ..." --compile
uv run trainer --data-dir D evaluate --adapter D/models/R/adapter --split D/processed/train/V/test.jsonl --out-dir D/models/R/eval --compile
uv run trainer --data-dir D smoke-data --n 60          # SMOKE sample only (not the real dataset)
```

`train` flags (all optional; a `--config file.json` sets any of them, CLI wins): `--base-model`
(default `Qwen/Qwen2.5-Coder-1.5B-Instruct`), `--max-length 2048`, `--lora-r 16 --lora-alpha 32 --lora-dropout 0.05`,
`--target-modules q_proj,k_proj,v_proj,o_proj,gate_proj,up_proj,down_proj` (or `all-linear`), `--qlora true`
(CUDA only; falls back to LoRA elsewhere), `--epochs 3 | --max-steps K`, `--learning-rate 2e-4`, `--batch-size 4
--grad-accum 4`, `--gradient-checkpointing true`, `--eval-steps 50 --logging-steps 5`, `--n-samples 4
--compile-samples true` (compile generated val samples with the real compiler), `--device auto|cuda|mps|cpu`,
`--wandb false`, `--gcs-uri gs://...`. Also installed: `brickedup-train` / `brickedup-infer` (same code).

Python hook for evaluation (workstream I): `from trainer.infer import load_model, generate_program,
compile_program, evaluate_split` (see the docstring of `trainer/infer.py`).

## Reproduce the local smoke run (what actually ran, Apple Silicon, 17 GB)

```bash
cd src/model-training && uv sync
uv run trainer --data-dir ./data smoke-data --n 60                     # 60 programs, all compiled valid
WANDB_MODE=offline uv run trainer --data-dir ./data train --config configs/smoke-mac.json
```

Result: 48 steps of SmolLM2-135M-Instruct + LoRA r=16 on MPS, train loss 1.52 -> 0.18, val loss 1.54 -> 0.19,
31.5 s of training, 0.83 GB peak RSS; 1 of 3 generated val programs compiled valid. Evidence (loss curve, run
card, metrics, samples, W&B offline log): `docs/milestone3/training/`. This is a plumbing check on a templated
smoke sample, not a model-quality result.

## Real run on dataset v1 (local)

`docs/milestone3/training/real-run-v1/`: SmolLM2-135M + LoRA, 300 steps (0.23 epoch) on MPS, val loss 1.39 -> 0.22.
On 40 held-out test prompts the valid-program rate went from **0% (base) to 30% (fine-tuned)**, reproduced by
workstream I's evaluator. Most valid programs are still not faithful to the spec (mean footprint IoU 0.20). Larger
models did not fit on the Mac alongside other jobs; that README lists every attempt.

Before/after evaluation (base = adapter disabled, same prompts):

```bash
uv run python -m trainer.before_after --data-dir D --dataset v1 --run-name R --per-reason heldout_real_building=20,heldout_family=10,heldout_building=10
# writes D/models/R/predictions/test.jsonl ({id, completion}, for model-evaluation pipeline mode), predictions/base-test.jsonl,
# D/models/R/before_after/{table.md,table.json,results.jsonl}, and the subset as dataset v1-sub<N>
```

`--max-train-minutes M` stops training cleanly (final eval, then save) after M minutes. `MAX_SWAP_GROWTH_GB` (default 4)
stops it if macOS swap grows by more than that amount.

## Vertex AI

Run on 2026-11-09: three CustomJobs on `ac215-bricks` (us-central1, 1x L4), all SUCCEEDED, all logged online
to W&B project `brickedup`. The third (`qwen15-r16-spec-v5-fix`) re-runs the second with the sample-check fix
and reports **8 of 8 generated specs compiling and validating**. Job ids, metrics and screenshots:
[vertex/EVIDENCE.md](vertex/EVIDENCE.md). Exact build /
submit / logs commands and cost estimates: [vertex/README.md](vertex/README.md).

## Tests

```bash
uv run pytest -q     # config parsing, data formatting + masking, CLI, compile hook, a real 2-step LoRA train
                     # on hf-internal-testing/tiny-random-LlamaForCausalLM (skipped if it cannot be downloaded)
```
