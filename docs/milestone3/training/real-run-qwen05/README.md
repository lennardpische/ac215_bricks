# Round 0: Qwen2.5-Coder-0.5B-Instruct + LoRA on dataset v1 (local, MPS)

This is a real run, made on 2026-11-01 on the 17 GB Mac. Nothing else heavy was running. W&B was in offline mode
(`WANDB_MODE=offline`). Run name: `qwen05-v1-r0`.

**Short version:**
- **Validity:** on the same 40 held-out test prompts as the SmolLM2 run, the fine-tuned Qwen writes valid programs
  65% of the time. Counting only programs that actually produce bricks, it is 57%. The base Qwen gets 0%, and the
  SmolLM2-135M run got 30%.
- **Faithfulness is better than SmolLM2's but still poor:** mean footprint IoU is 0.30 over the valid programs,
  against 0.20 for SmolLM2.

## Base vs fine-tuned, compared with the SmolLM2-135M run

The prompts are the same 40 for every model (`../real-run-v1/test-subset-40.jsonl`):
- 20 real landmarks (`heldout_real_building`)
- 10 prompts from shape families the model never trained on (`heldout_family`)
- 10 new buildings from families it did train on (`heldout_building`)

Decoding is greedy with `max_new_tokens` 700. The Qwen rows use `repetition_penalty` 1.1, for both the base and the
fine-tuned model. **The SmolLM2 numbers were generated without a repetition penalty**, so that comparison is not
perfectly like for like. Every program was compiled by the real compiler at a 600-piece target.

| split_reason | model | n | valid | valid & non-empty | mean score (all) |
|---|---|---|---|---|---|
| heldout_real_building | base Qwen2.5-Coder-0.5B (rep 1.1) | 20 | 0% | 0% | 0.0 |
| heldout_real_building | SmolLM2-135M FT (no rep penalty) | 20 | 35% | 35% | 33.8 |
| heldout_real_building | Qwen2.5-Coder-0.5B FT r0 (rep 1.1) | 20 | 50% | 40% | 48.2 |
| heldout_family | base Qwen2.5-Coder-0.5B (rep 1.1) | 10 | 0% | 0% | 0.0 |
| heldout_family | SmolLM2-135M FT (no rep penalty) | 10 | 20% | 20% | 18.9 |
| heldout_family | Qwen2.5-Coder-0.5B FT r0 (rep 1.1) | 10 | 100% | 90% | 95.5 |
| heldout_building | base Qwen2.5-Coder-0.5B (rep 1.1) | 10 | 0% | 0% | 0.0 |
| heldout_building | SmolLM2-135M FT (no rep penalty) | 10 | 30% | 30% | 29.0 |
| heldout_building | Qwen2.5-Coder-0.5B FT r0 (rep 1.1) | 10 | 60% | 60% | 56.2 |
| ALL | base Qwen2.5-Coder-0.5B (rep 1.1) | 40 | 0% | 0% | 0.0 |
| ALL | SmolLM2-135M FT (no rep penalty) | 40 | 30% | 30% | 28.9 |
| ALL | Qwen2.5-Coder-0.5B FT r0 (rep 1.1) | 40 | 65% | 57% | 62.0 |

**"valid & non-empty"**: the compiler's validity gate passes an *empty* model (0 bricks, score 100).
- 3 of the 26 valid Qwen outputs are empty (`turning-torso#p0`, `turning-torso#p1`, `proc-arch-0057`). They are
  `twistedTower` shapes the voxeliser never hits.
- The plain "valid" rate and workstream I's `eval.json` both count these empty models as valid.
- I have flagged this to the evaluation workstream.

How the programs fail (checked with `node --check` and the compiler):
- **Base Qwen, 40 failures:**
  - 35 parse but throw when compiled. The base model writes plausible JavaScript against an API it does not know.
  - 3 have syntax errors.
  - 2 never close.
- **Fine-tuned r0, 14 failures:**
  - 10 parse but throw when compiled. These are mostly wrong primitive arguments, for example
    `TypeError: p.width is not a function` when it passes numbers to `profiledTower`.
  - 3 have syntax errors.
  - Only 1 runs away until the 700-token cap. Runaway repetition was the main SmolLM2 failure; with Qwen it nearly
    disappears.

**Workstream I's pipeline mode** (`model-evaluation --data-dir D evaluate --dataset v1-sub40 --run-name qwen05-v1-r0
--split test --spec src/model-evaluation/specs/landmarks.jsonl`, at a 1500-piece target) reproduces the result
independently, and its full output is in `eval.json`:

| run | valid (pipeline) | mean score | mean footprint IoU (valid ones) | median abs aspect error |
|---|---|---|---|---|
| SmolLM2-135M FT | 12/40 = 0.30 | 96.1 | 0.198 | n/a (n=2) |
| Qwen2.5-Coder-0.5B FT r0 | 26/40 = 0.65 | 95.0 | 0.295 | 87.8% |

Height error vs the spec is only available for the 2 prompts that `landmarks.jsonl` covers, so it is not a usable
metric yet.

## Training

| | |
|---|---|
| base model | `Qwen/Qwen2.5-Coder-0.5B-Instruct`. Weights are loaded in **bf16**; the LoRA weights are kept in fp32 (`--dtype bf16`) |
| method | LoRA r=16, alpha=32, dropout 0.05, on q/k/v/o/gate/up/down. 8.80M of 502.8M parameters are trainable (1.75%) |
| data | v1 train: 1,337 rows. 6 rows longer than 1536 tokens were **dropped**, leaving 1,331. Validation uses 24 of the 95 val rows |
| optimisation | 300 steps, batch 1, lr 2e-4 cosine, 3% warmup, gradient checkpointing. That is 300 examples, **0.23 epoch** (the same budget as the SmolLM2 run) |
| loss | train 1.057 -> 0.273 (mean 0.306). **Val 1.217 -> 0.119**; SmolLM2-135M went 1.385 -> 0.219 |
| time | 497 s of training at ~1.5 s per step; 530 s for the whole command. Before/after generation took 93 s for the base model and 136 s for the fine-tuned one (40 prompts each, batch 8) |
| memory | process RSS 1.1 GB; MPS driver 5.7 GB; peak footprint 9.1 GB (`time -l`). MPS was capped with `PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.5`. Swap grew about 2 GB from 7.2 GB, below the 2.5 GB guard |

The adapter (35 MB) is **not committed**. It is at
`scratchpad/g-scratch/data2/models/qwen05-v1-r0/adapter/`.

## Pictures

![gallery](gallery.png)

`gallery.png` and `gallery/` show 8 fine-tuned outputs next to their references. Six are valid: Taj Mahal, Willis,
Chrysler, Pantheon, Bank of China and a procedural dome. One is valid but empty (Turning Torso), and one fails
(Gherkin).
- **What is better:** Bank of China and Chrysler are recognisable tall stepped towers.
- **What is still wrong:**
  - Willis is a box, not the black stepped tower.
  - The Pantheon is a red stepped pyramid.
  - The Taj Mahal is a flat plinth with a twisted spike.
- **Overall:** the format is learned, and transcribing the spec is partly learned.

`samples.md` shows three outputs verbatim: a good one, a valid-but-empty one and a bad one.

## Student generations for distillation (`../distill/student-r0.jsonl`)

The r0 adapter wrote one program for each of 79 real buildings from `docs/milestone3/data/buildings.jsonl` and
`buildings-rest40.jsonl`.
- **Excluded buildings:** every building whose key is a `meta.building_key` in the v1 val/test splits, plus the 14
  held-out landmark keys given by the orchestrator.
- **Prompts** are built from each record in the v1 style: name, city, type, height, the bounding box of the
  footprint, the number of sides, the number of levels, and the first sentence of the summary.
- **Results:** **70/79 valid (88.6%)**, 69 of them non-empty. The 9 failures are 8 × `p.width is not a function`
  (profiledTower) and 1 × `.slice is not a function`.
- Each row is `{key, name, prompt, completion, compiled, valid, score, pieces, error}`.

## Reproduce

```bash
cd src/model-training
PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.5 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.4 MAX_SWAP_GROWTH_GB=2.5 WANDB_MODE=offline \
  uv run trainer --data-dir D train --config configs/real-mac-qwen05-r0.json
uv run python -m trainer.before_after --data-dir D --dataset v1 --run-name qwen05-v1-r0 \
  --subset-file D/processed/train/v1-sub40/test.jsonl --max-new-tokens 700 --repetition-penalty 1.1 --dtype bf16
uv run python -m trainer.student --adapter D/models/qwen05-v1-r0/adapter \
  --buildings ../../docs/milestone3/data/buildings.jsonl,../../docs/milestone3/data/buildings-rest40.jsonl \
  --exclude-from ../../docs/milestone3/data/train-v1/val.jsonl,../../docs/milestone3/data/train-v1/test.jsonl \
  --out ../../docs/milestone3/training/distill/student-r0.jsonl --dtype bf16
```
