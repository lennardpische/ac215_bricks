# Milestone 3: preliminary results

Open this file in VS Code's Markdown preview (⇧⌘V) to see the images.

## 1. Before / after: model 0 (massing) vs model 1 (Brick Studio engine)

Same building, left model 0 (M1/M2), right model 1 compiled by `compiler --engine studio`.

![CCTV](compare/cctv-compare.png)
![Empire State](compare/esb-compare.png)
![Taipei 101](compare/taipei-compare.png)
![Petronas](compare/petronas-compare.png)
![Arc de Triomphe](compare/arc-compare.png)
![Pat Neff Hall](compare/patneff-compare.png)

All 12: [compare/](compare/) (`<key>-compare.png`), table in [compare/README.md](compare/README.md).

## 2. Measured comparison (same harness, scale-invariant)

| metric | model 0 (massing) | model 1 (studio) |
|---|---|---|
| validity rate | 100% | 100% |
| collisions / floating | 0 / 0 | 0 / 0 |
| mean colours | 2.9 | **20.8** |
| mean pieces | 1,486 | 5,890 |
| mean footprint shape IoU | **0.88** | 0.78 |
| median aspect-ratio error | **4.4%** | 7.4% |
| weak joints per 1,000 pieces | **1.8** | 7.9 |

Model 1 is much richer at the same validity, but not more geometrically exact, and it has more weak joints.

![rates](eval/compare-model0-studio/compare_rates.png)
![shape IoU](eval/compare-model0-studio/compare_shape_iou.png)
![weak joints](eval/compare-model0-studio/compare_weak.png)

Full report: [eval/compare-model0-studio/compare.md](eval/compare-model0-studio/compare.md).

## 3. Training data v1 (for fine-tuning Qwen2.5-Coder)

1,557 programs, each compiled and validated: 12 procedural building families + 57 real buildings. Split by
building 1,337 / 95 / 239. One training example:

**Prompt:** Spec: height 98.6 m; footprint 24.7 x 24.7 m; setbacks 45.5/67.5/75.4 m. Harbour Centre, a 98.6 m
residential tower in Delhi, India, with a square 24.7 x 24.7 m footprint and three setbacks at 45.5, 67.5 and
75.4 m; pale limestone with dark tan string courses, banded at each setback, with a contrasting crown.

**Completion (the program the model must learn to write):**
```js
module.exports = (api) => {
  const { stages } = api.primitives;
  return {
    name: "Harbour Centre", city: "Delhi",
    site: { width: 24.7, depth: 24.7, height: 98.6 },
    scheme: { wall: 19, trim: 28, roof: 19, base: 28, glass: 40 },
    facade(b, ctx) { /* bands at each setback, crown above 91.6 m */ },
    build() {
      return stages([
        { y0: 0,    y1: 45.5, w: 24.7, d: 24.7 },
        { y0: 45.5, y1: 67.5, w: 18.1, d: 18.1 },
        { y0: 67.5, y1: 75.4, w: 13.3, d: 13.3 },
        { y0: 75.4, y1: 98.6, w: 9.7,  d: 9.7 } ], 12.3, 12.3);
    } }; };
```
Compiles to 599 pieces, score 97. Dataset card: [data/train-v1/DATASET.md](data/train-v1/DATASET.md).

## 4. Fine-tuning

- **Smoke run (done):** SmolLM2-135M + LoRA, 48 steps on the Mac: loss 1.52 -> 0.18 (plumbing check only).

  ![smoke loss](training/smoke-loss.png)

- **Real local run (done):** SmolLM2-135M + LoRA r=16 on dataset v1, 300 steps (0.23 epoch) on Apple MPS, 5.5 min.
  Qwen2.5-Coder-0.5B and SmolLM2-360M did not fit in memory on this Mac alongside the other jobs (attempt log in
  `training/real-run-v1/README.md`). Train loss 1.30 -> 0.39, val 1.39 -> 0.22. Every generated program compiled by
  the real compiler:

| held-out test prompts (40) | base model | fine-tuned (LoRA) |
|---|---|---|
| real landmarks (20) | 0% valid | **35% valid** |
| unseen building family (10) | 0% valid | **20% valid** |
| unseen buildings (10) | 0% valid | **30% valid** |
| **all 40** | **0%** | **30%** (mean score of valid programs 96) |

  Honest reading: fine-tuning teaches the format (0% -> 30% buildable), but valid programs often ignore the spec's
  dimensions (mean footprint IoU 0.20; a "valid" Taj Mahal is a 95 m stick). Main failure: runaway repetition until
  the token cap. Next: Qwen2.5-Coder-1.5B on a Vertex L4, ~3 epochs, repetition penalty -- the
  first two are done (below); the repetition penalty and a validity comparison for the 1.5B model are open.

  ![real-run loss](training/real-run-v1/loss.png)

  Samples (good / valid-but-unfaithful / bad): [training/real-run-v1/samples.md](training/real-run-v1/samples.md).
- **Milestone run (run 2026-11-09):** Qwen2.5-Coder-1.5B-Instruct, LoRA r=16, 3 epochs on `spec-v5`, on a
  Vertex AI CustomJob with 1x L4 (`qwen15-r16-spec-v5`, job `3408723068170797056`, 804 steps, 61 min,
  online W&B). Train loss 0.916 -> 0.045, eval loss 0.767 -> 0.176; 0 of 4280 examples dropped at
  `max_length` 2048 (the trainer drops over-long rows, it never truncates). Evidence, screenshots and the exact environment:
  [src/model-training/vertex/EVIDENCE.md](../../src/model-training/vertex/EVIDENCE.md).

  That run's card reports `compile_rate 0.0`, which was **not** a model result: the training-time sample
  check routed BrickSpec output to the compiler's `massing` engine, so all 8 samples crashed in ~5 s at
  `compiler/js/run.js:137` before compiling anything. Fixed in `trainer/train.py` by routing through
  `best_of_n.compile_candidate()`, which picks the engine from the completion kind.

- **Re-run with the fix (`qwen15-r16-spec-v5-fix`, job `3636225218097184768`, image `trainer:v2`):** same
  config, data and hardware, differing only in the sample check. Train loss 0.915 -> 0.045, eval 0.767 ->
  0.171, against 0.045 / 0.176 above: the train figures agree to three decimals, the eval figures differ by
  0.005. That is ordinary run-to-run variation, not a training change -- the fix touches only the
  post-training sample check.

  | | n | compile rate | valid rate | pieces | score |
  |---|---|---|---|---|---|
  | val samples | 8 | **1.00** | **1.00** | 512-631 (target 600) | 92-95 |

  **8 of 8 compile and validate.** Note what this is and is not: 8 samples from the 47-row validation
  split, not the held-out test set, and `valid` means the compiler accepts the model, not that the model
  resembles the requested building. **It is not comparable to the 30% above**, which is a different model
  (135M vs 1.5B) on a different dataset (v1 vs spec-v5) over 40 held-out buildings. A like-for-like number
  needs `model-evaluation` against this adapter. Full per-sample results:
  [src/model-training/vertex/EVIDENCE.md](../../src/model-training/vertex/EVIDENCE.md).

## 5. API (local evidence)

`POST /api/v1/predict {"engine":"studio","building":"esb"}` -> Empire State Building, 6,984 pieces, score 91, valid,
liveliness metrics ([src/api-service/evidence/m3-predict-studio.txt](../../src/api-service/evidence/m3-predict-studio.txt)).
