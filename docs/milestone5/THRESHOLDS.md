# Deploy gate: metrics and thresholds

Draft. A trained adapter is deployed to the `qwen` service only if it passes every row, on the held-out test split.

| Metric | Threshold | Why |
|---|---|---|
| Validity (compiles, no collisions or floating parts) | >= 0.8 | Already in the M3 gate; a build that falls apart is useless |
| Footprint IoU vs OpenStreetMap | TBD | Validity alone rewards plain boxes; this checks the building's shape |
| Compared with the model in production | not worse on either metric | Retraining must never make the live model worse |
