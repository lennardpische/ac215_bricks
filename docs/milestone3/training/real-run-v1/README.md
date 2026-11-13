# Real fine-tune on dataset v1 (local, Apple Silicon, MPS)

Real run, 2026-11-01, on the 17 GB Mac while other agents' jobs (4 ffmpeg renders) were running. `WANDB_MODE=offline`.
**Short version: fine-tuning took a 135M model from 0% to 30% valid programs on 40 held-out test prompts. The model is
still weak. 300 steps is under a quarter of an epoch, and most "valid" programs do not match the building's dimensions.**

## Before vs after (40 fixed test prompts, greedy, max_new_tokens 700, compiled by the real compiler)

Subset: `test-subset-40.jsonl`, stratified by `meta.split_reason` with a seeded shuffle:
20 `heldout_real_building` (real landmarks: Pisa, Pantheon, Taj Mahal, Gherkin, Turning Torso, Willis, ...),
10 `heldout_family` (shape families never seen in training), 10 `heldout_building` (seen families, new buildings).
Base = same model with the LoRA adapter disabled; same prompts, same chat format, same decoding.

| split_reason | n | model | compile rate | valid rate | mean score (all) | mean score (valid) | mean pieces (valid) |
|---|---|---|---|---|---|---|---|
| heldout_real_building | 20 | base | 0% | 0% | 0.0 | - | - |
| heldout_real_building | 20 | fine-tuned | 35% | 35% | 33.8 | 96.6 | 595 |
| heldout_family | 10 | base | 0% | 0% | 0.0 | - | - |
| heldout_family | 10 | fine-tuned | 20% | 20% | 18.9 | 94.5 | 601 |
| heldout_building | 10 | base | 0% | 0% | 0.0 | - | - |
| heldout_building | 10 | fine-tuned | 30% | 30% | 29.0 | 96.7 | 619 |
| **ALL** | 40 | base | 0% | 0% | 0.0 | - | - |
| **ALL** | 40 | **fine-tuned** | **30%** | **30%** | 28.9 | 96.2 | 602 |

"Compiled" means the compiler produced `model.json`. "Valid" means `validation.json.valid` was true. Every program that
compiled was also valid. Scores and pieces are at a 600-piece target.

How the 40 base outputs and 28 invalid fine-tuned outputs failed (checked with `node --check`):
- **base:** 37 are unterminated or have syntax errors. The base model writes prose plus `require('prism')` and repeats a
  key until it hits the 700-token cap. 3 have no `module.exports` at all.
- **fine-tuned:** 16 are unterminated (runaway repetition up to 700 tokens). 2 have syntax errors. 10 parse but throw
  when loaded or compiled (wrong primitive arguments; Pisa, for instance, passes a `polygonOf(...)` footprint to `union` as if it were a solid).

**Workstream I's pipeline mode** (`model-evaluation --data-dir D evaluate --dataset v1-sub40 --run-name
smollm2-135m-lora-r16-v1-mac --split test --spec src/model-evaluation/specs/landmarks.jsonl`, target 1500) reads
`predictions/test.jsonl` and independently reproduces 12/40 valid (`validity_rate 0.3`, mean score 96.1); see
`eval.json` and `model-evaluation-report.md`.
- **Faithfulness:** mean footprint IoU is **0.198** over the 12 valid programs. Height error is only available for the
  2 programs that match a landmark in the spec file: median 54% off.
- **Conclusion:** valid does not mean faithful. See `samples.md`: the "valid" Taj Mahal is a 6.7 x 6.7 x 95 m stick.

## Training

| | |
|---|---|
| base model | `HuggingFaceTB/SmolLM2-135M-Instruct` (see "What did not fit" for why not Qwen2.5-Coder-0.5B) |
| method | LoRA r=16, alpha=32, dropout 0.05 on q/k/v/o/gate/up/down; 4.88M trainable of 139.4M (3.5%) |
| data | v1 train: 1,337 rows. 6 rows over `max_length` 1536 tokens (system prompt + spec + program) were **dropped, not truncated**, leaving 1,331. Val: first 24 of 95 (to keep each eval short). |
| optimisation | 300 steps, batch 1, no accumulation, lr 5e-4 cosine, 3% warmup, gradient checkpointing, fp32 on MPS; **300 examples seen = 0.23 epoch** |
| loss | train 1.300 -> 0.385 (last logged step; noisy at batch 1; mean over run 0.433). **Val 1.385 -> 0.219** (evals at 0/100/200/300) |
| time | 330.9 s training, 365 s whole command; before/after generation: base 173 s, fine-tuned 463 s (40 prompts each, batch 8) |
| memory | process RSS 1.3 GB, MPS driver 3.4 GB, `time -l` peak footprint 7.3 GB; MPS capped with `PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.4`; swap guard 2.5 GB never triggered |

Files: `loss.png`, `RUN_CARD.md` / `run_card.json`, `metrics.csv` / `metrics.jsonl`, `train-stdout.log`,
`before_after_table.{md,json}`, `before_after_results.jsonl` (every program, both models, with compile results),
`before_after-stdout.log`, `eval.json` + `model-evaluation-report.md` (workstream I), `samples.md` (one good, one
valid-but-unfaithful, one bad), `test-subset-40.jsonl`. The adapter (`adapter_model.safetensors`, 19.6 MB) is not committed.

## What did not fit (honest log of the attempts)

1. **Qwen/Qwen2.5-Coder-0.5B-Instruct** (requested; batch 2): the step-0 eval ran at about 15 s per batch. Machine swap
   climbed to 26.9 of 27.6 GB, with other jobs also running. I killed it before training started. Likely cause: fp32
   logits over the 152k-token vocabulary at about 700 tokens per row, on a machine with little free memory.
2. **SmolLM2-360M-Instruct** (the fallback; batch 1, accumulation 2): about 8 s per step, then a clean MPS out-of-memory
   at the 7.1 GB cap after 3 steps.
3. **SmolLM2-135M, batch 2**: about 5.5 s per step. The swap guard (1.5 GB growth) stopped it at step 37. A bug in the
   guard then made the final eval raise before saving; it is fixed (the guard no longer fires again once training has
   been stopped).
4. **SmolLM2-135M, batch 1** (this run): about 1 s per step, completed.

These runs mean the larger models are for the Vertex GPU (`configs/vertex-l4-qwen1.5b.json`), not this Mac. The next
real run should train Qwen2.5-Coder-1.5B on an L4 for about 3 epochs over the full 1,337 rows (about 250 steps at an
effective batch of 16). It should also raise `max_new_tokens` or add a repetition penalty, because runaway repetition
is the main remaining failure.

Reproduce:
```bash
cd src/model-training
cp -r ../../docs/milestone3/data/train-v1 D/processed/train/v1            # or data-builder
PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.4 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.3 MAX_SWAP_GROWTH_GB=2.5 WANDB_MODE=offline \
  uv run trainer --data-dir D train --config configs/real-mac-v1.json
uv run python -m trainer.before_after --data-dir D --dataset v1 --run-name smollm2-135m-lora-r16-v1-mac \
  --per-reason heldout_real_building=20,heldout_family=10,heldout_building=10 --max-new-tokens 700
uv run --directory ../model-evaluation model-evaluation --data-dir D evaluate --dataset v1-sub40 \
  --run-name smollm2-135m-lora-r16-v1-mac --split test --spec specs/landmarks.jsonl
```

![Held-out outputs of the SmolLM2-135M LoRA run](gallery.png)

![loss](loss.png)
