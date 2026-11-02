# Round 3: BrickSpec v2. Qwen2.5-Coder-0.5B + LoRA on spec-v4 (local, MPS)

spec-v4 is spec-v3 with the teacher's specs for the landmarks that v1 could not draw rewritten in **BrickSpec v2**.
v2 adds `masses`, `bridges`, `lean_deg`, `openings`, and `ogive` and `shell` roofs (`docs/milestone3/structured/SPEC.md`,
`docs/milestone3/data/spec-v4/DATASET.md`). The splits and held-out keys are the same as spec-v3.

## Training (`qwen05-spec-v4-r3`): the round-2 recipe, with one change

| | |
|---|---|
| recipe | The same as round 2. Trained from the **base** Qwen2.5-Coder-0.5B-Instruct with a bf16 base and fp32 LoRA r=16 / alpha 32 / dropout 0.05 on all projections. Batch 1 × accumulation 8 (effective 8), lr 2e-4 cosine, 5% warmup, gradient checkpointing, a 60-minute cap, and the same BrickSpec system prompt |
| **max_length 800, not the requested 704** | 704 counted only prompt plus completion (611 tokens). With the ~170-token system prompt the longest row is 779 tokens, and at 704 the **10 rows dropped were all v2 teacher rows** (Petronas p0/p1 and St Basil's p0-p2, both copies), the rarest and most valuable examples. At 800 nothing is dropped: 1,880 train and 47 val rows |
| length | 400 steps (the step cap, reached before the time cap). That is 3,200 examples, **1.70 epochs** |
| loss | train 0.863 -> 0.098. **Val 0.980 -> 0.233 (step 50) -> 0.154 (step 200) -> 0.152 (step 400)** |
| time and memory | 3,101 s of training at about 7.8 s per step. RSS 1.1 GB, MPS 5.7 GB, peak footprint 10.2 GB. No swap-guard events |

The adapter is **not committed**. It is at `scratchpad/g-scratch/data2/models/qwen05-spec-v4-r3/adapter/`.

![loss](loss.png)

## Evaluation (model-evaluation pipeline mode, shape first, 600-piece target; decoding as in round 2)

| split | system | n | valid & non-empty | mean shape IoU | median abs aspect err | mean silhouette err (vs v2 teacher) | mean score |
|---|---|---|---|---|---|---|---|
| test | base Qwen (single-shot) | 53 | 0/53 (0%) | - | - | - | - |
| test | r3 fine-tuned, single-shot (greedy) | 53 | 51/53 (96%) | 0.95 | 3% | 0.139 | 92.2 |
| test | r3 fine-tuned, best-of-8 (T=0.8) | 53 | 53/53 (100%) | 0.98 | 1% | 0.115 | 92.2 |
| heldout-real | base Qwen (single-shot) | 30 | 0/30 (0%) | - | - | - | - |
| heldout-real | r3 fine-tuned, single-shot (greedy) | 30 | 29/30 (97%) | 0.94 | 12% | 0.304 | 92.6 |
| heldout-real | r3 fine-tuned, best-of-8 (T=0.8) | 30 | 30/30 (100%) | 0.97 | 1% | 0.289 | 92.4 |

- **Validity:** the base model is 0% valid again. The fine-tuned r3 is 96-97% valid single-shot (1-2 JSON errors per
  split, against 0 in round 2) and 100% with best-of-8.
- **Shape IoU and aspect error** move as in round 2.
- **Silhouette error is not comparable with round 2 for 4 buildings.** It is measured against the *v2* teacher, whose
  Gherkin, Pisa, Brandenburg and Flatiron changed shape.

## Held-out real landmarks: r2 best-of-8 | r3 single-shot | r3 best-of-8 | v2 teacher

`gallery.png` shows all 10 buildings and `per-building/*.png` one building each. Each panel is the best output per
building and system, chosen by shape IoU against the real OSM outline. White bricks are now drawn slightly darker so
they show on the white page.

| building | r2 best-of-8 (spec-v3) | r3 single-shot | r3 best-of-8 | v2 teacher reference |
|---|---|---|---|---|
| washington | 1.00 / -1% | 1.00 / -1% | 1.00 / -0% | 1.00 / -7% |
| flatiron | 0.97 / -7% | 0.94 / +18% | 0.97 / +4% | 0.87 / -2% |
| transamerica | 0.99 / +1% | 0.96 / -31% | 0.99 / +0% | 0.94 / +5% |
| hagia-sophia | 0.87 / +1% | 0.88 / +6% | 0.90 / +2% | 0.88 / +6% |
| willis | 1.00 / -4% | 0.98 / +28% | 0.99 / -6% | 0.98 / -0% |
| chrysler | 0.99 / -0% | 0.99 / -0% | 0.99 / -0% | 0.83 / +9% |
| gherkin | 0.99 / -1% | 0.97 / -2% | 0.97 / -1% | 0.91 / -5% |
| pisa | 0.97 / -0% | 0.96 / -12% | 0.97 / -0% | 0.90 / -18% |
| brandenburg-gate | 0.97 / -1% | 0.95 / +38% | 0.98 / +0% | 0.97 / -2% |
| taj-mahal | 0.99 / +1% | 0.98 / +29% | 0.98 / -0% | 0.98 / -1% |
| mean best shape IoU (fail = 0) | **0.97** | **0.96** | **0.97** | **0.93** |

## Visual verdict (by eye, every panel opened)

| building | r2 best-of-8 | r3 single-shot | r3 best-of-8 | v2 teacher |
|---|---|---|---|---|
| Washington Monument | partly: a square banded shaft with no pyramidion | partly: a plain white shaft, the most obelisk-like, but no tip | partly: a tan banded shaft | **recognisable**: an obelisk with a stepped tip |
| Flatiron | partly: the wedge with invented setbacks | partly: a grey extruded wedge | partly: the wedge with an invented spire | **recognisable**: a tan banded wedge with a cornice |
| Transamerica | partly: a needle on a base | partly: a setback pyramid top on a bulky shaft | not: a needle on a cube | **recognisable**: a tapering pyramid with a spire |
| Hagia Sophia | partly: a low mass with two minarets | partly: stacked masses, no dome | partly: a low mass with a green central drum | partly: a brown stepped mass with a dome cluster and a minaret |
| Willis | not: a needle on a podium | partly: a grey setback tower | partly: **black** at last, but a needle on a podium | **recognisable**: a black stepped tower with antennas |
| Chrysler | partly: a setback tower | partly: a pale setback tower with no spire | partly: a setback tower with a spire, the closest yet | **recognisable**: a stepped crown with a spire |
| Gherkin | not: a setback skyscraper | not: a podium and a slab | not: a podium and two slabs | **recognisable**: a blue swelling bullet (v2 `ogive`) |
| Pisa | not: a wedding-cake stack | not: a tan tiered cylinder | not: a brown wedding cake | partly: a white leaning cylinder, coarse steps (v2 `lean_deg`) |
| Brandenburg Gate | not: a block | not: a stepped block | not: a stepped block | **recognisable**: columns and passages under an attic (v2 `openings`) |
| Taj Mahal | partly: a plinth, a block and two towers | partly: a white plinth, a stepped centre and corner turrets, the closest yet | not: a grey plinth with a gold slab and one tower | **recognisable**: a plinth, a central mass with a dome, and 4 minarets |
| **count (recognisable / partly / not)** | **0 / 6 / 4** | **0 / 7 / 3** | **0 / 5 / 5** | **8 / 2 / 0** |

## Honest reading

- **The student did not learn BrickSpec v2.** None of the r3 single-shot or best-of-8 outputs on held-out landmarks
  uses `openings`, `lean_deg`, `ogive`, `shell`, `masses` or `bridges`, and only 6 of the 240 best-of-8 candidates do.
  - The reason is in the data. Only **42 of 1,880 train rows (2.2%)** carry v2 features: 7 buildings × 6 rows. Counted
    by row: `masses` 18, `bridges` 18, `openings` 12, `lean_deg` 6, and **`ogive` 0**.
  - The three held-out buildings that v2 fixes for the teacher (Gherkin `ogive`, Pisa lean, Brandenburg openings)
    therefore have nothing to imitate in train.
  - The v2 teacher is now recognisable on 8 of 10. The student stays at 0 recognisable.
- **r3 versus r2 is a wash by eye:** 7 partly against 6 single-shot.
  - **Better:** Willis comes out black in best-of-8. Chrysler's best-of-8 has a spire. The Taj Mahal single-shot has
    corner turrets.
  - **Unchanged:** the Gherkin and Pisa still come out as wedding-cake towers.
- **Best-of-8 again helps the metrics more than the pictures.** It reaches 100% valid and the lowest aspect error, but
  by eye it is worse than single-shot on Transamerica and the Taj Mahal. The reranker scores plan and proportion, not
  character, so it keeps choosing needles and plain blocks.
- **What would move the needle:**
  1. v2 augmentations in train: the DATASET.md says "v2 augmentation was not added in this pass". For example, sampled
     designs with `ogive` / `lean` / `openings` on real footprints, in the hundreds of rows, not tens.
  2. A reranker that rewards the description's keywords: "leaning" -> `lean_deg`, "bullet" or "gherkin" -> `ogive`,
     "gate" or "arch" -> `openings`.
  3. Then a longer run on the Vertex L4 GPU.

## Files

- **Run:** `loss.png`, `RUN_CARD.md`, `run_card.json`, `metrics.*`, `train-stdout.log`.
- **Metrics:** `eval_table.md`; `eval/<run>-<split>.json` (model-evaluation pipeline output: base, r3 and r3-bo8 ×
  test and heldout-real).
- **Predictions:** `predictions/*.jsonl`, the `{id, completion}` files that were evaluated;
  `predictions/best_of_8-candidates-heldout-real.jsonl` holds every candidate.
- **Landmarks:** `landmarks_table.md`, `landmarks.json`.
- **Pictures:** `gallery.png`, `per-building/*.png`.

Reproduce: as in `../brickspec-r2/README.md`, with `--dataset spec-v4`, `configs/real-mac-qwen05-spec-v4-r3.json` and
`trainer.landmarks --heldout D/processed/train/spec-v4/heldout-real.jsonl --system "r2 best-of-8 (spec-v3)=<r2 bo8
preds>:<spec-v3 heldout>" --system "r3 single-shot=..." --system "r3 best-of-8=..." --reference-label "v2 teacher reference"`.
