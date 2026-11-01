# Gallery: what the fine-tuned SmolLM2-135M actually builds

![gallery](gallery.png)

These are 8 of the 40 held-out test prompts from the before/after evaluation (`README.md` in this folder). There are no
new generations here: the fine-tuned programs are the saved outputs in `before_after_results.jsonl`.
- **Compilation:** the fine-tuned program and the reference (gold) program were each compiled by the real compiler at
  a 600-piece target.
- **Renders:** each compiled `model.json` was drawn isometrically from its bricks by `trainer/render.py` (matplotlib,
  LDraw colours from `src/api-service/api_service/static/colors.js`).
- **Scale:** each render is scaled to fit its own panel, so sizes are not comparable between panels.
- **Per-example images:** in `gallery/`; their scores and errors are in `gallery/summary.json`.
- **Selection:** 6 of the 12 valid fine-tuned outputs (5 real landmarks plus 1 procedural building) and 2 failures.

| # | example | fine-tuned output | reference |
|---|---|---|---|
| 1 | taj-mahal#p0 (real) | valid, score 99, 601 pieces: a single thin tan tower. It copied the 6.7 m plinth height into the width; no plinth, dome or minarets | valid, 93, 613: plinth, minarets, mausoleum and dome |
| 2 | gherkin#p2 (real) | valid, 97, 618: a squat banded tan box. No bulge, no taper, and the wrong colour | valid, 93, 613: grey/blue bullet with a spiral band |
| 3 | brandenburg-gate#p0 (real) | valid, 97, 601: two grey slabs in an L shape. No columns, no attic | valid, 85, 595: colonnade, attic, quadriga, side wings |
| 4 | willis#p2 (real) | valid, 99, 596: a tan banded box. No bundled tubes or setbacks, and the wrong colour (should be black) | valid, 95, 545: black stepped tower of bundled tubes |
| 5 | turning-torso#p1 (real) | valid, 92, 549: a tall stacked tower of segments with a notched plan. **The closest of the set**, but tan instead of white and no twist | valid, 92, 615: white segmented tower |
| 6 | proc-dome-0075 (unseen building) | valid, 98, 646: a tall banded box. The 0.15 m drum radius and oversized prism hide the dome | valid, 92, 598: red podium, sandstone drum, blue dome |
| 7 | turning-torso#p0 (real) | **failed**: `SyntaxError: Unexpected end of input`. The model looped `stages([...])` entries until the 700-token cap | valid, 92, 615 |
| 8 | pisa#p0 (real) | **failed**: `TypeError: f is not a function`. It passed a `polygonOf(...)` footprint to `union` as if it were a solid | valid, 92, 613 |

What the pictures show:
- The fine-tuned model has learned the *format*: a valid module, a site box, a colour scheme, facade bands, and stacked
  prisms that stand up (hence the high validity scores).
- It has not learned to *transcribe the spec*. Most valid outputs are generic banded boxes or towers whose dimensions
  and colours come from the wrong numbers in the prompt.
- Turning Torso #p1 is the only one with a recognisable massing.
- This matches the 0.20 mean footprint IoU from workstream I.
- The run was 300 steps (0.23 epoch) on a 135M model. The planned Qwen2.5-Coder run on an L4 GPU is where faithful
  geometry should start.

Regenerate:

```bash
cd src/model-training
uv run python -m trainer.render gallery --results ../../docs/milestone3/training/real-run-v1/before_after_results.jsonl \
  --ids "taj-mahal#p0,gherkin#p2,brandenburg-gate#p0,willis#p2,turning-torso#p1,proc-dome-0075,turning-torso#p0,pisa#p0" \
  --out ../../docs/milestone3/training/real-run-v1/gallery
```
