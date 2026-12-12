# Deploy gate: metrics and thresholds

A trained adapter is promoted to `models/production/` (what the `qwen` service loads) only if it passes every
row, on the held-out test split. All three are read from the run's `eval.json`, written by `model-evaluation`;
the code is [`src/ml-workflow/ml_workflow/gate.py`](../../src/ml-workflow/ml_workflow/gate.py), and the gate
runs as the `deploy-gate` step of the pipeline. Failing any row leaves production unchanged, and the run's
gate output says which row failed.

| Metric (`eval.json` key) | Threshold | Why |
|---|---|---|
| Validity: compiles, no collisions or floating parts, not empty (`validity_rate`) | >= 0.8 (`validity_threshold`) | Already in the M3 gate; a build that falls apart is useless |
| Footprint IoU vs OpenStreetMap, ground plate at true scale (`mean_footprint_iou`) | >= 0.7 (`footprint_iou_threshold`) | Validity alone rewards plain boxes; this checks the building's shape. Missing IoU fails (no shape check, no deploy) |
| Compared with the model in production (`models/production/eval.json`) | not worse on either metric (ties pass) | Retraining must never make the live model worse. Skipped while nothing is in production |

## Why 0.7 for footprint IoU

The numbers we already have, all from `model-evaluation` on a held-out split:

| Model | Validity | Mean footprint IoU | Source |
|---|---|---|---|
| `real-run-v1` (M3 first real run; a "valid" Taj Mahal is a 95 m stick) | 0.30 | 0.198 | `docs/milestone3/training/real-run-v1/eval.json` |
| `pipeline-smoke-5` (30-step pipeline smoke run, deliberately under-trained) | 0.742 | 0.467 | `src/ml-workflow/evidence/vertex-run.md` |
| `qwen35-08b-spec-v5-e1`, test split (53 prompts) | 0.962 | 0.920 | `docs/milestone3/training/qwen35-0.8b/eval/qwen35-08b-spec-v5-e1-test.json` |
| `qwen35-08b-spec-v5-e1`, held-out real landmarks, best of 8 (30) | 1.0 | 0.943 | `docs/milestone3/training/qwen35-0.8b/eval/qwen35-08b-spec-v5-e1-bo8-heldout-real.json` |

0.7 rejects both models we know are bad, by a wide margin (0.47 and 0.20), and leaves the good model about 0.2
of room for a different test split before it would fail. It is a floor; the production comparison is what
keeps the bar rising once a good model is live.

## Caveats

- The comparison with production uses each model's own test split. When a retrain rebuilds the dataset from a
  new snapshot, the two splits differ, so "not worse" is approximate. It errs towards keeping the live model.
- With 30-50 test prompts, one prompt moves validity by 2-3 points; a strict "not worse" therefore rejects some
  retrains that are only unlucky. That is the intended direction of error.
- Both thresholds are pipeline parameters, so a run can override them (`--param footprint_iou_threshold=...`);
  automatic runs use the defaults above.
