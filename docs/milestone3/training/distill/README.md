# Distillation loop, round 0 -> round 1 (Qwen2.5-Coder-0.5B, local MPS)

## The loop

1. **Round 0 student.** Qwen2.5-Coder-0.5B-Instruct with LoRA, trained on v1 (`../real-run-qwen05/`, run `qwen05-v1-r0`).
   It wrote one program each for 79 real buildings that are not held out (`student-r0.jsonl`).
   - 70 of the 79 compile and are valid.
   - Only 28 pass the teacher's quality gate. The gate requires a valid program, score >= 85, no more than 5% dropped
     cells, and a shape IoU of at least 0.6 against the OSM footprint.
2. **Teacher.** Workstream K wrote `docs/milestone3/data/distill-r1/`: 201 programs, one per building for 67 buildings,
   built on the real OSM footprints and gated the same way.
   - `tools/corrections.py` gated the student's 79 programs. It found 51 bad: 9 do not compile, and 34 are valid but
     have shape IoU < 0.6. The remaining 8 bad ones are buildings with no teacher program.
   - It wrote **43 correction rows** (`corrections-r0.jsonl`). Each pairs the student's own prompt with the teacher's
     program, which is DAgger-style.
   - `tools/assemble.py` then re-verified all 67 teacher programs (67/67 pass) and produced 244 rows: 201 teacher rows
     plus 43 corrections (`distill-r1-with-corrections-stats.json`).
   - The 201 teacher rows are byte-identical to the committed `distill-r1/train.jsonl`.
   - I ran the tools from copies in my scratch folder: paths fixed, missing-height guards added, output written to
     scratch. The teacher's committed folder was not modified.
3. **Dataset v2** (`dataset-v2-mix.json`, built by `trainer/mix.py`): v1 train (1,337 rows) plus the 244 distill rows
   repeated **3 times**, giving **2,069 rows**. Val and test are the v1 splits, unchanged.
   - **Leakage was checked in code.** No distill row has a `building_key` that appears among the 306 v1 val/test
     keys, and no distill prompt equals a val/test prompt. `mix.py` exits non-zero if either check fails.
4. **Round 1** (`r1/`, run `qwen05-v2-r1`): trained from the **base** model, not the r0 adapter. The settings and
   step budget match r0: LoRA r=16, bf16 base, batch 1, 300 steps, lr 2e-4 cosine, gradient checkpointing,
   `max_length` 1536, which dropped 6 rows. Evaluation used the same 40 prompts (`v1-sub40`) and the same decoding:
   greedy, 700 new tokens, `repetition_penalty` 1.1.

## Round 1 results

### Validity (40 held-out test prompts)

| split_reason | model | n | valid | valid & non-empty | mean score (all) |
|---|---|---|---|---|---|
| heldout_real_building | base Qwen2.5-Coder-0.5B | 20 | 0% | 0% | 0.0 |
| heldout_real_building | SmolLM2-135M FT (v1, no rep pen.) | 20 | 35% | 35% | 33.8 |
| heldout_real_building | Qwen r0 (v1) | 20 | 50% | 40% | 48.2 |
| heldout_real_building | Qwen r1 (v2) | 20 | 65% | 65% | 61.7 |
| heldout_family | base Qwen2.5-Coder-0.5B | 10 | 0% | 0% | 0.0 |
| heldout_family | SmolLM2-135M FT (v1, no rep pen.) | 10 | 20% | 20% | 18.9 |
| heldout_family | Qwen r0 (v1) | 10 | 100% | 90% | 95.5 |
| heldout_family | Qwen r1 (v2) | 10 | 90% | 80% | 86.9 |
| heldout_building | base Qwen2.5-Coder-0.5B | 10 | 0% | 0% | 0.0 |
| heldout_building | SmolLM2-135M FT (v1, no rep pen.) | 10 | 30% | 30% | 29.0 |
| heldout_building | Qwen r0 (v1) | 10 | 60% | 60% | 56.2 |
| heldout_building | Qwen r1 (v2) | 10 | 80% | 80% | 76.2 |
| ALL | base Qwen2.5-Coder-0.5B | 40 | 0% | 0% | 0.0 |
| ALL | SmolLM2-135M FT (v1, no rep pen.) | 40 | 30% | 30% | 28.9 |
| ALL | Qwen r0 (v1) | 40 | 65% | 57% | 62.0 |
| ALL | Qwen r1 (v2) | 40 | 75% | 72% | 71.6 |

SmolLM2 was decoded without a repetition penalty. "Valid & non-empty" excludes programs that pass the compiler gate
but produce 0 bricks.

### Faithfulness

All metrics are scale-invariant and computed with workstream I's `geometry.py` (`trainer/faithful.py`):
- **"shape IoU vs ref"** compares the footprint cells of the candidate's compiled model with those of the reference
  (gold) program's model, using the best of four 90-degree rotations.
- **"vs OSM"** compares against the building's real OSM outline and height. Only real landmarks in
  `docs/milestone3/data/buildings*.jsonl` have one: chrysler, gherkin, pisa, taj-mahal, willis and brandenburg-gate,
  13 of the 40 prompts.
- The first table averages over the **valid & non-empty outputs only**, so each row covers a different subset.
- The second table counts a failed program as IoU 0. It is the fairer single number.

| split_reason | model | valid & non-empty | shape IoU vs ref (mean) | abs aspect err vs ref (median) | shape IoU vs OSM (mean, n) | abs aspect err vs OSM (median) |
|---|---|---|---|---|---|---|
| heldout_real_building | reference (gold) | 20/20 | 1.00 | 0% | 0.74 (n=13) | 27% |
| heldout_real_building | SmolLM2-135M FT (v1) | 7/20 | 0.82 | 86% | 0.75 (n=5) | 191% |
| heldout_real_building | Qwen r0 (v1) | 8/20 | 0.85 | 68% | 0.74 (n=5) | 72% |
| heldout_real_building | Qwen r1 (v2: v1 + distill) | 14/20 | 0.72 | 55% | 0.67 (n=10) | 55% |
| heldout_family | reference (gold) | 10/10 | 1.00 | 0% | - (n=0) | - |
| heldout_family | SmolLM2-135M FT (v1) | 2/10 | 0.84 | 4% | - (n=0) | - |
| heldout_family | Qwen r0 (v1) | 9/10 | 0.80 | 3% | - (n=0) | - |
| heldout_family | Qwen r1 (v2: v1 + distill) | 8/10 | 0.55 | 9% | - (n=0) | - |
| heldout_building | reference (gold) | 10/10 | 1.00 | 0% | - (n=0) | - |
| heldout_building | SmolLM2-135M FT (v1) | 3/10 | 0.94 | 20% | - (n=0) | - |
| heldout_building | Qwen r0 (v1) | 6/10 | 0.81 | 7% | - (n=0) | - |
| heldout_building | Qwen r1 (v2: v1 + distill) | 9/10 | 0.71 | 42% | - (n=0) | - |
| ALL | reference (gold) | 40/40 | 1.00 | 0% | 0.74 (n=13) | 27% |
| ALL | SmolLM2-135M FT (v1) | 12/40 | 0.85 | 76% | 0.75 (n=5) | 191% |
| ALL | Qwen r0 (v1) | 23/40 | 0.82 | 15% | 0.74 (n=5) | 72% |
| ALL | Qwen r1 (v2: v1 + distill) | 31/40 | 0.68 | 42% | 0.67 (n=10) | 55% |

| group | model | n | expected shape IoU vs ref (failures = 0) | expected shape IoU vs OSM (failures = 0), real landmarks with OSM spec |
|---|---|---|---|---|
| heldout_real_building | SmolLM2-135M FT (v1) | 20 | 0.29 | 0.29 (n=13) |
| heldout_real_building | Qwen r0 (v1) | 20 | 0.34 | 0.28 (n=13) |
| heldout_real_building | Qwen r1 (v2: v1 + distill) | 20 | 0.51 | 0.52 (n=13) |
| heldout_family | SmolLM2-135M FT (v1) | 10 | 0.17 | - |
| heldout_family | Qwen r0 (v1) | 10 | 0.72 | - |
| heldout_family | Qwen r1 (v2: v1 + distill) | 10 | 0.44 | - |
| heldout_building | SmolLM2-135M FT (v1) | 10 | 0.28 | - |
| heldout_building | Qwen r0 (v1) | 10 | 0.49 | - |
| heldout_building | Qwen r1 (v2: v1 + distill) | 10 | 0.64 | - |
| ALL | SmolLM2-135M FT (v1) | 40 | 0.26 | 0.29 (n=13) |
| ALL | Qwen r0 (v1) | 40 | 0.47 | 0.28 (n=13) |
| ALL | Qwen r1 (v2: v1 + distill) | 40 | 0.52 | 0.52 (n=13) |

Paired (valid & non-empty in both r0 and r1, n=21): mean shape IoU vs ref r0 0.82, r1 0.70; r1 better on 5, worse on 12, tied 4

Workstream I's pipeline mode (`r1/eval.json`, 1500-piece target) gives 30/40 valid and a mean absolute footprint IoU
of 0.166, against 26/40 and 0.295 for r0.
- **Caveat on the metric:** absolute footprint IoU depends on the model's scale. The shape IoU above does not.
- **Compiler hang:** one r1 program, `proc-arch-0091`, made the compiler hang at the 1500-piece target for more than
  25 minutes. I killed that `node` process and the evaluator carried on, recording the program as failed.
  `model-evaluation` has no compile timeout, and I have flagged this.

### Pictures: r0 | r1 | reference

![r0 vs r1](gallery-r0-vs-r1.png)

`gallery-r0-vs-r1.png` (per-panel status in `gallery-r0-vs-r1.json`) shows 8 held-out prompts.

## Honest reading

- **Distillation fixed real-landmark validity.** On the 20 real-landmark prompts, valid & non-empty went from 40% to
  65%. The expected shape IoU against the real OSM outline nearly doubled, from 0.28 to 0.52 over the 13 prompts that
  have an OSM spec.
  - Gherkin, Pisa, Chrysler and Brandenburg Gate all failed to compile in r0. In r1 they compile and stand up.
  - The main r0 failure, passing numbers where `profiledTower` expects functions, is mostly gone. The teacher's
    programs use the `fp` / `inset` / `box` idioms instead.
- **Within-shape fidelity got worse.** On the 21 prompts that are valid in both rounds, mean shape IoU against the
  reference dropped from 0.82 to 0.70 (r1 better on 5, worse on 12).
  - On the procedural `heldout_family` arches, the expected IoU fell from 0.72 to 0.44. The distilled rows (35% of v2
    after the 3x repeat) pull the model toward the teacher's prism-on-footprint style.
  - The pictures show the same thing. Most r1 outputs are a single extruded footprint or a stack of two boxes, so they
    are valid and roughly the right size but generic: the Gherkin is a thin grey prism, Pisa a green slab, the Taj Mahal
    a flat plate. They have none of the reference's features (bulge, arcades, domes, minarets).
- **Round 1 is not converged.** It saw 300 examples (0.15 epoch of v2), so it barely sampled each teacher program.
  These are small-budget local runs; the full run belongs on the Vertex L4 (`../../src/model-training/vertex/`).

## Files

- `student-r0.jsonl`: r0 student programs for 79 real buildings.
- `corrections-r0.jsonl`: the 43 DAgger correction rows.
- `distill-r1-with-corrections-stats.json`, `dataset-v2-mix.json`: dataset statistics and the leakage check.
- `r1/`: `RUN_CARD.md`, `run_card.json`, `loss.png`, `metrics.*`, `train-stdout.log`, `before_after_results.jsonl`
  (every program from the base and r1 models), `before_after_table.json`, `validity_table.md`,
  `faithfulness.json` / `faithfulness_table.md` / `paired_table.md`, `eval.json`.
- `gallery-r0-vs-r1.png`.

Round 1 training:
- 300 steps in 794 s, about 2.6 s per step. That is slower than r0 because the v2 rows are longer (mean 758 tokens
  against 671).
- Train loss went from 1.221 to 0.280. Val loss on the v1 val split went from 1.217 to 0.183; r0 reached 0.119, but
  r0 trained only on the v1 distribution.
- Peak footprint was 11.8 GB, with the MPS cap at `PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.65`.
- **Two earlier attempts did not finish:**
  1. The swap guard stopped one at step 10, because my faithfulness script was compiling programs at the same time.
  2. The other hit MPS out-of-memory at a 0.5 cap, because the v2 rows are longer.

The adapter is not committed. It is at `scratchpad/g-scratch/data2/models/qwen05-v2-r1/adapter/`.

Reproduce:
```bash
cd src/model-training
python ../../docs/milestone3/data/distill-r1/tools/corrections.py ../../docs/milestone3/training/distill/student-r0.jsonl   # after fixing gate.WT
python ../../docs/milestone3/data/distill-r1/tools/assemble.py
uv run python -m trainer.mix --data-dir D --base v1 --extra <assembled train.jsonl>:3 --out v2
PYTORCH_MPS_HIGH_WATERMARK_RATIO=0.65 PYTORCH_MPS_LOW_WATERMARK_RATIO=0.55 WANDB_MODE=offline uv run trainer --data-dir D train --config configs/real-mac-qwen05-r1.json
uv run python -m trainer.before_after --data-dir D --dataset v1 --run-name qwen05-v2-r1 --subset-file D/processed/train/v1-sub40/test.jsonl --repetition-penalty 1.1 --dtype bf16
uv run python -m trainer.faithful --results "...=PATH:finetuned" ... --spec ../../docs/milestone3/data/buildings.jsonl,../../docs/milestone3/data/buildings-rest40.jsonl --out faithfulness.json
uv run python -m trainer.render compare --run "Qwen r0 (v1)=...:finetuned" --run "Qwen r1 (v2, distilled)=...:finetuned" --ids ... --out gallery-r0-vs-r1.png
```
