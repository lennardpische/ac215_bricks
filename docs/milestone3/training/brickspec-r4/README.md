# Round 4: Qwen2.5-Coder-0.5B + LoRA on spec-v5 (feature-diverse BrickSpec v2, local MPS)

spec-v5 has 4,280 train rows, including 225 new real teacher buildings, and every v2 feature appears in at least
about 100 rows. Val, test and heldout-real are unchanged from spec-v4 (`docs/milestone3/data/spec-v5/DATASET.md`).

## Training (`qwen05-spec-v5-r4`)

| | |
|---|---|
| recipe | Trained from the **base** Qwen2.5-Coder-0.5B-Instruct with a bf16 base and fp32 LoRA r=16 / alpha 32 / dropout 0.05 on all projections. Batch 1 × accumulation 8 (effective 8), lr 2e-4 cosine, 5% warmup, gradient checkpointing, **max_length 912** (the longest row is 903 tokens with the system prompt; nothing dropped), and the same BrickSpec system prompt as rounds 2 and 3 |
| length | 600 steps (the step cap; the 90-minute cap was not reached). That is 4,800 examples, **1.12 epochs** |
| loss | train 1.012 -> 0.101. **Val 0.980 -> 0.218 (step 75) -> 0.158 (step 225) -> 0.141 (step 450) -> 0.142 (step 600)** |
| time and memory | 4,700 s of training at about 7.8 s per step. RSS 1.1 GB, MPS 5.7 GB, peak footprint 11.9 GB. The swap guard (3 GB) never fired |

The adapter is **not committed**. It is at `scratchpad/g-scratch/data2/models/qwen05-spec-v5-r4/adapter/`.

![loss](loss.png)

## Evaluation (model-evaluation pipeline mode, 600-piece target, `--compile-timeout 120`)

- **Single-shot:** greedy decoding, 600 new tokens.
- **Best-of-8:** `trainer.best_of_n` with N=8, T=0.8, top-p 0.95, `--batch-size 2`, and the **keyword rerank on**
  (`--keyword-weight 1.0`).
- **r3 rows** are copied from round 3. Its best-of-8 ran without the keyword rerank, which did not exist yet.

| split | system | n | valid & non-empty | mean shape IoU | median abs aspect err | mean silhouette err (vs v2 teacher) |
|---|---|---|---|---|---|---|
| test | r3 single-shot (spec-v4 eval) | 53 | 51/53 (96%) | 0.95 | 3% | 0.139 |
| test | r3 best-of-8 (no keyword rerank) | 53 | 53/53 (100%) | 0.98 | 1% | 0.115 |
| test | r4 single-shot (greedy) | 53 | 53/53 (100%) | 0.95 | 4% | 0.108 |
| test | r4 best-of-8 (T=0.8, keyword rerank) | 53 | 53/53 (100%) | 0.97 | 1% | 0.118 |
| heldout-real | r3 single-shot (spec-v4 eval) | 30 | 29/30 (97%) | 0.94 | 12% | 0.304 |
| heldout-real | r3 best-of-8 (no keyword rerank) | 30 | 30/30 (100%) | 0.97 | 1% | 0.289 |
| heldout-real | r4 single-shot (greedy) | 30 | 30/30 (100%) | 0.94 | 4% | 0.226 |
| heldout-real | r4 best-of-8 (T=0.8, keyword rerank) | 30 | 30/30 (100%) | 0.97 | 1% | 0.236 |

r4 is the first round that is 100% valid single-shot on both splits. Its single-shot silhouette error on held-out
landmarks fell from 0.304 to 0.226. Best-of-8 adds little on top of that, because the keyword term trades some
silhouette for feature use.

## BrickSpec v2 feature use by the student on the held-out landmarks (30 prompts)

| system | rows using any v2 feature | which |
|---|---|---|
| r3 single-shot / r3 best-of-8 | 0 / 0 | – |
| **r4 single-shot** | **3 / 30** | `openings`: brandenburg#p1; `lean_deg`: pisa#p0, pisa#p1 |
| **r4 best-of-8** (keyword rerank) | **4 / 30** (28 of 240 candidates) | `openings`: brandenburg#p0, #p1; `lean_deg`: pisa#p0, #p1 |

- **The features are used in the right places:** lean on Pisa and openings on the Brandenburg Gate.
- **They are never used on the wrong buildings** (0 false positives).
- **They are still missing where needed:** no `ogive` for the Gherkin, and no `masses` or `openings` anywhere else.
- **Details:** the Pisa outputs set `lean_deg: 4`, the real value. The Brandenburg outputs put 1-12 openings on the
  north or east face.
- **Pictures:** `v2-feature-outputs.png` renders all 7 of these outputs.

## Held-out landmarks: r3 best-of-8 | r4 single-shot | r4 best-of-8 | v2 teacher

Each system's best output per building by shape IoU is in `gallery.png` and `per-building/*.png`. Because that
selection is by IoU, it hides some feature outputs: a leaning or perforated building scores slightly lower IoU. So I
judged each system by eye on the gallery **plus** its feature outputs in `v2-feature-outputs.png`.

| building | r3 best-of-8 | r4 single-shot | r4 best-of-8 (keyword rerank) | v2 teacher reference |
|---|---|---|---|---|
| washington | 1.00 / -0% | 1.00 / +13% | 1.00 / -0% | 1.00 / -7% |
| flatiron | 0.97 / +4% | 0.97 / +0% | 0.97 / +0% | 0.87 / -2% |
| transamerica | 0.99 / +0% | 0.98 / -0% | 0.98 / -0% | 0.94 / +5% |
| hagia-sophia | 0.90 / +2% | 0.87 / -2% | 0.89 / -1% | 0.88 / +6% |
| willis | 0.99 / -6% | 0.95 / +108% | 1.00 / -1% | 0.98 / -0% |
| chrysler | 0.99 / -0% | 0.92 / +5% | 0.96 / -3% | 0.83 / +9% |
| gherkin | 0.97 / -1% | 0.95 / -5% | 0.96 / -2% | 0.91 / -5% |
| pisa | 0.97 / -0% | 0.93 / +3% | 0.97 / -0% | 0.90 / -18% |
| brandenburg-gate | 0.98 / +0% | 0.97 / -1% | 0.97 / -1% | 0.97 / -2% |
| taj-mahal | 0.98 / -0% | 0.98 / -1% | 0.98 / -1% | 0.98 / -1% |
| mean best shape IoU (fail = 0) | **0.97** | **0.95** | **0.97** | **0.93** |

### Visual verdict (every panel opened)

| building | r3 best-of-8 | r4 single-shot | r4 best-of-8 | v2 teacher |
|---|---|---|---|---|
| Washington Monument | partly: a tan banded shaft | partly: a tan shaft with a short stepped tip | partly: a plain white shaft | **recognisable** |
| Flatiron | partly: the wedge with an invented spire | partly: a clean grey wedge, no invented features | partly: the same wedge | **recognisable** |
| Transamerica | not: a needle on a cube | partly: a pyramidal top and spire on a squat box, the closest yet | partly: a squat pyramid with a tall mast | **recognisable** |
| Hagia Sophia | partly: a low mass with a green drum | partly: stacked masses, no dome | partly: a mass with a small grey cupola | partly |
| Willis | partly: black, but a needle | partly: a grey setback tower with an antenna (not black) | partly: a bulky grey setback tower | **recognisable** |
| Chrysler | partly: a setback tower with a spire | partly: a slender setback spire on a podium | partly: a tan setback tower with a spire | **recognisable** |
| Gherkin | not: a podium and two slabs | not: a banded cylinder with a stepped top, no swell | not: a stepped needle | **recognisable** |
| Pisa | not: a brown wedding cake | **partly: #p0 is a white leaning cylinder (lean 4°), as good as the teacher's** | partly: leaning, but a tapered stack | partly |
| Brandenburg Gate | not: a stepped block | not: a block; its openings are on the north face, hidden at this viewing angle | partly: #p1 shows arch passages on the east face | **recognisable** |
| Taj Mahal | not: a plinth, a gold slab and one tower | partly: a plinth and a central block with a lantern | not: a walled courtyard with one tower | **recognisable** |
| **count (recognisable / partly / not)** | **0 / 5 / 5** | **0 / 8 / 2** | **0 / 8 / 2** | **8 / 2 / 0** |

## Honest reading

- **Feature diversity helped.**
  - r4 is the best student so far by eye: 8 "partly" and 2 "not", against 0/5/5 for r3.
  - It is the first student to use BrickSpec v2 features, and in the right places.
  - It is 100% valid single-shot, and its silhouette error on held-out landmarks is about 25% lower.
- **Still 0 recognisable.**
  - The student gets the plan, the height and a plausible setback profile, but rarely the one signature element:
    the Gherkin's swell (it never uses `ogive`), Willis's black stepped tubes, the Taj Mahal's dome and minarets,
    Transamerica's full taper.
  - The Pisa lean is the one case where the student matches the teacher.
- **The keyword rerank works for features but not for looks.** It raises v2 feature use to 28 of 240 candidates and
  picks Brandenburg's arches. By eye it ties single-shot overall (better on the Brandenburg Gate, worse on the Taj
  Mahal).
- **The renderer has a blind spot:** it views from the south-east, so openings on north or west faces never show.

## Files

- **Run:** `loss.png`, `RUN_CARD.md`, `run_card.json`, `metrics.*`, `train-stdout.log`.
- **Metrics:** `eval_table.md`, `eval/*.json`.
- **Predictions:** `predictions/*.jsonl`, plus `predictions/best_of_8-candidates-heldout-real.jsonl`.
- **Landmarks:** `landmarks_table.md`, `landmarks.json`.
- **Pictures:** `gallery.png`, `per-building/*.png`, `v2-feature-outputs.png`.

Reproduce: as in `../brickspec-r3/README.md`, with `configs/real-mac-qwen05-spec-v5-r4.json`, `--dataset spec-v5`,
`best_of_n --keyword-weight 1.0 --batch-size 2` and `model-evaluation ... --compile-timeout 120`.
