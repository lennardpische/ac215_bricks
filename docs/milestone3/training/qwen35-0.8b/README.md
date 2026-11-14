# E1: Qwen3.5-0.8B vs Qwen2.5-Coder-0.5B (r4) on spec-v5

## The model

- **What it is:** `Qwen/Qwen3.5-0.8B`, released 2026-03-02.
- **Licence:** **Apache-2.0** (checked on the HF model card: `license: apache-2.0`, and a LICENSE file ships with the
  weights).
- **Architecture:** a general multimodal model (`image-text-to-text`, `Qwen3_5ForConditionalGeneration`). Its text
  stack is a hybrid. Some layers use gated-delta-net linear attention (`in_proj_qkv`, `in_proj_z`, `in_proj_a/b`,
  `out_proj`), and the rest are standard q/k/v/o attention.
- **Download:** 1.77 GB of safetensors.

## Making it load

1. With the pinned `transformers 4.57.6`, loading fails with: `ValueError: ... model type qwen3_5 but Transformers
   does not recognize this architecture`.
2. I **upgraded the model-training uv env to `transformers 5.22.1`**: removed the `<5` pin, `uv lock
   --upgrade-package transformers`. `huggingface-hub` 1.33 and `tokenizers` 0.23 came along; `peft` 0.21.2 is
   unchanged.
3. `AutoModelForCausalLM` then loads it as **`Qwen3_5ForCausalLM`** (the text-only path, 752M parameters), and PEFT
   LoRA attaches.
4. One code change was needed for transformers 5, which removed `TrainingArguments(warmup_ratio=...)`. `train.py` now
   computes `warmup_steps` from the ratio. All 47 tests pass (one new).

**No fallback to Qwen3-0.6B was needed.**

The chat template inserts an empty `<think>\n\n</think>\n\n` block, which is non-thinking mode. Training and
inference both go through `apply_chat_template(add_generation_prompt=True)`, so they see the same prefix.

**Speed caveat.** On Apple Silicon the linear-attention kernels fall back to the reference PyTorch implementation:
`flash-linear-attention` and `causal-conv1d` are CUDA/Triton only. As a result:
- One training step takes **about 16 s**, against 7.8 s for Qwen2.5-Coder-0.5B.
- Best-of-8 sampling for the 30 held-out prompts took **about 40 min**, against about 5 min.

## Training (`qwen35-08b-spec-v5-e1`), the r4 recipe

- **Same as r4:** spec-v5 train (4,280 rows), max_length 912 (no row dropped; the longest is 904 tokens with this
  tokenizer), batch 1 × accumulation 8, lr 2e-4 cosine with 5% warmup, gradient checkpointing, bf16 base and fp32
  LoRA r=16 / alpha 32.
- **LoRA targets:** `all-linear`, which covers the linear-attention projections too. That gives 10.8M trainable
  parameters (1.42%), against 8.8M for Qwen2.5.
- **Step budget:** 600 steps does not fit the 90-minute cap at 16 s per step. I restarted it with `max_steps` 330 so
  the cosine schedule could finish inside the cap.
- **It stopped at step 177:** the swap guard (3 GB of growth) fired. Peak footprint was 15.5 GB, against 11.9 GB for
  r4, with the other agent's renders also running.
- **What the adapter saw:** **177 steps = 1,416 examples = 0.33 epoch**, with the learning rate still at about 60% of
  the peak. That is less than a third of r4's training.
- **Loss:** val 0.894 -> 0.164 (step 75) -> 0.144 (step 150) -> **0.141 (step 177)**. r4 reached 0.142 only at step
  600.

The adapter is not committed. It is at `scratchpad/g-scratch/data2/models/qwen35-08b-spec-v5-e1/adapter/`.

## Evaluation (as in r4: model-evaluation pipeline mode, 600-piece target, compile timeout 120 s)

| split | system | training | valid & non-empty | mean shape IoU | median abs aspect err | mean silhouette err |
|---|---|---|---|---|---|---|
| test | Qwen2.5-Coder-0.5B r4 single | 600 steps, 1.12 ep, 4,700 s | 53/53 (100%) | 0.95 | 4% | 0.108 |
| test | Qwen2.5-Coder-0.5B r4 best-of-8 | same | 53/53 (100%) | 0.97 | 1% | 0.118 |
| test | Qwen3.5-0.8B single | 177 steps, 0.33 ep, 2,915 s | 51/53 (96%) | 0.94 | 5% | 0.127 |
| test | Qwen3.5-0.8B best-of-8 | same | not run (time) | | | |
| heldout-real | Qwen2.5-Coder-0.5B r4 single | 600 steps, 1.12 ep, 4,700 s | 30/30 (100%) | 0.94 | 4% | 0.226 |
| heldout-real | Qwen2.5-Coder-0.5B r4 best-of-8 | same | 30/30 (100%) | 0.97 | 1% | 0.236 |
| heldout-real | Qwen3.5-0.8B single | 177 steps, 0.33 ep, 2,915 s | 29/30 (97%) | 0.93 | 4% | 0.259 |
| heldout-real | Qwen3.5-0.8B best-of-8 | same | 30/30 (100%) | 0.97 | 1% | 0.274 |

Best-of-8 on the test split was **not run**: it would have taken about 70 minutes at Qwen3.5's sampling speed, and
the time went to E2.

**v2 feature use on the 30 held-out prompts**, against r4's 3 (single-shot) and 4 (best-of-8):
- Qwen3.5 single-shot: **4/30**. `openings` on brandenburg#p1; `lean_deg` on pisa#p0, #p1 and #p2 (4°, 0.4° and 10°).
- Qwen3.5 best-of-8: **4/30**. The same rows.

There are no false positives, and no `ogive` (the Gherkin) or `masses`.

## Visual verdict on the held-out landmarks (every panel opened)

![Held-out real landmarks: r4 single | r4 best-of-8 | Qwen3.5 single | Qwen3.5 best-of-8 | teacher](gallery.png)

The two first recognisable student outputs, close up (columns as above):

![Chrysler](per-building/06-chrysler.png)

![Taj Mahal](per-building/10-taj-mahal.png)

v2 features the student used (Pisa's lean, Brandenburg's openings):

![v2 feature outputs](v2-feature-outputs.png)

Training loss:

![loss](loss.png)

Panels: `gallery.png` and `per-building/*.png` (r4 single | r4 best-of-8 | Qwen3.5 single | Qwen3.5 best-of-8 | v2
teacher), plus `v2-feature-outputs.png`. The r4 verdicts are from `../brickspec-r4/README.md`.

| building | r4 single | r4 best-of-8 | Qwen3.5 single | Qwen3.5 best-of-8 |
|---|---|---|---|---|
| Washington Monument | partly | partly | partly: a tan shaft | partly: a grey banded shaft |
| Flatiron | partly | partly | partly: a grey wedge | partly: a tan banded wedge with a stepped top |
| Transamerica | partly | partly | partly: a slowly tapering tower, flat top | partly: a tapering setback tower with a stepped point |
| Hagia Sophia | partly | partly | partly: a low mass with a grey cupola | partly: a low white mass and a minaret |
| Willis | partly | partly | **not**: a plain grey box | **not**: a plain box |
| Chrysler | partly | partly | partly: a needle on a podium | **recognisable**: a grey setback tower with a stepped crown and spire, close to the teacher |
| Gherkin | not | not | not: a plain cylinder | not: a needle on a round base |
| Pisa | partly (#p0 leans) | partly | partly: a tan cylinder leaning 4°; #p2 leans an exaggerated 10° | partly: a white cylinder leaning 4° |
| Brandenburg Gate | not | partly (arches) | not: a tall column (tiers to 10 m plus a 24 m tower) | not: a block with 1 m slits |
| Taj Mahal | partly | not | **recognisable**: a plinth, a stepped central mass with a lantern, and 4 minarets; close to the teacher | not: a white block |
| **count (recognisable / partly / not)** | **0 / 8 / 2** | **0 / 8 / 2** | **1 / 6 / 3** | **1 / 6 / 3** |

## Reading

- **By eye, Qwen3.5-0.8B is different, not clearly better.**
  - It gives the **first two recognisable student outputs**: the Taj Mahal (single-shot) and the Chrysler
    (best-of-8).
  - But it has more failures than r4: Willis is a plain box, and the Brandenburg Gate is a column.
  - All this after **a third of r4's training**, with the learning rate not yet decayed.
- **By the metrics, r4 is better:** 100% valid single-shot against 97%, and held-out silhouette error 0.226 against
  0.259.
- **Validation loss suggests Qwen3.5 learns faster per example:** 0.141 at 0.33 epoch, against r4's 0.142 at 1.12
  epochs. A full-length run on a CUDA GPU, where the fast kernels exist, is the way to settle it.
- **Choice for E2 (learning curve): Qwen2.5-Coder-0.5B.**
  - It is the better model on the measured metrics.
  - Its 100% point (r4) is already a complete 1.12-epoch run, against Qwen3.5's incomplete one.
  - On this Mac it is about 2× faster to train and about 8× faster to sample, so two more runs fit.

## Files

- **Run:** `loss.png`, `RUN_CARD.md`, `run_card.json`, `metrics.*`, `train-stdout.log`.
- **Metrics:** `eval_table.md`, `eval/*.json`.
- **Predictions:** `predictions/*.jsonl`.
- **Landmarks:** `landmarks_table.md`, `landmarks.json`.
- **Pictures:** `gallery.png`, `per-building/`, `v2-feature-outputs.png`.
- **Config:** `src/model-training/configs/real-mac-qwen35-08b-spec-v5-e1.json`.
