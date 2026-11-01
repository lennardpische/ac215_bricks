# Evaluation: qwen05-v1-r0 (test)

Engine `massing`, target 1500 pieces, programs `$SCRATCH/data2/models/qwen05-v1-r0/eval/test/programs`, spec `$WORKTREE/src/model-evaluation/specs/landmarks.jsonl`, compiler run `eval-qwen05-v1-r0-test`, generated 2026-11-01T13:51:17-0500 by `model-evaluation evaluate`.

## Aggregate

| metric | value |
|---|---|
| programs | 40 |
| compile rate | 0.65 |
| validity rate | 0.65 |
| mean validator score (engine-specific) | 95.0 |
| mean pieces | 1328.0 |
| mean abs(pieces - target) (%), massing only | 12.7 |
| weak joints per 1000 pieces (mean) | 2.999 |
| mean colours | 2.038 |
| collisions (total) | 0 |
| floating (total) | 0 |
| weak joints (total) | 100 |
| programs with a spec | 2 |
| mean shape IoU (scale-invariant) | 0.75 |
| median shape IoU (scale-invariant) | 0.75 |
| median abs aspect-ratio error (%) | 87.8 |
| mean abs aspect-ratio error (%) | 87.8 |
| programs with a known scale | 26 |
| median abs height error (%), scale needed | 74.7 |
| mean abs height error (%), scale needed | 74.7 |
| mean ground-plate IoU at true scale, massing only | 0.295 |
| median ground-plate IoU at true scale, massing only | 0.295 |

## Per building

| building | valid | score | pieces | pieces err % | weak/1k | colours | coll. | float. | shape IoU | aspect | spec aspect | aspect err % | scale | model h (m) | spec h (m) | h err % | ground IoU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bank-of-china | yes | 95 | 1501 | 0.07 | 0 | 2 | 0 | 0 | n/a | 8.325 | n/a | n/a | 1:298 | 317.0 | n/a | n/a | n/a |
| bank-of-china_18 | yes | 94 | 1480 | -1.33 | 0 | 3 | 0 | 0 | n/a | 6.353 | n/a | n/a | 1:365 | 315.2 | n/a | n/a | n/a |
| brandenburg-gate | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| brandenburg-gate_10 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| brandenburg-gate_14 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| chrysler | yes | 94 | 1529 | 1.93 | 0 | 3 | 0 | 0 | n/a | 0.955 | n/a | n/a | 1:255 | 60.4 | n/a | n/a | n/a |
| chrysler_19 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| gherkin | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| gherkin_17 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| pantheon | yes | 92 | 1503 | 0.2 | 0 | 3 | 0 | 0 | n/a | 2.554 | n/a | n/a | 1:138 | 73.6 | n/a | n/a | n/a |
| pantheon_5 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| pisa | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-arch-0017 | yes | 98 | 1566 | 4.4 | 0 | 2 | 0 | 0 | n/a | 0.757 | n/a | n/a | 1:206 | 46.2 | n/a | n/a | n/a |
| proc-arch-0027 | yes | 97 | 1443 | -3.8 | 0 | 2 | 0 | 0 | n/a | 1.063 | n/a | n/a | 1:73 | 21.9 | n/a | n/a | n/a |
| proc-arch-0052 | yes | 96 | 1498 | -0.13 | 0 | 2 | 0 | 0 | n/a | 0.516 | n/a | n/a | 1:253 | 46.9 | n/a | n/a | n/a |
| proc-arch-0057 | yes | 100 | 0 | -100.0 | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 1:5000 | n/a | n/a | n/a | n/a |
| proc-arch-0068 | yes | 97 | 1505 | 0.33 | 0 | 2 | 0 | 0 | n/a | 0.558 | n/a | n/a | 1:147 | 34.8 | n/a | n/a | n/a |
| proc-arch-0088 | yes | 96 | 1466 | -2.27 | 0 | 2 | 0 | 0 | n/a | 1.106 | n/a | n/a | 1:166 | 75.1 | n/a | n/a | n/a |
| proc-arch-0091 | yes | 93 | 1514 | 0.93 | 0 | 2 | 0 | 0 | n/a | 0.983 | n/a | n/a | 1:340 | 93.5 | n/a | n/a | n/a |
| proc-arch-0095 | yes | 82 | 1440 | -4 | 56.2 | 2 | 0 | 0 | n/a | 0.808 | n/a | n/a | 1:36 | 12.2 | n/a | n/a | n/a |
| proc-arch-0098 | yes | 92 | 1487 | -0.87 | 1.34 | 3 | 0 | 0 | n/a | 0.913 | n/a | n/a | 1:143 | 40.7 | n/a | n/a | n/a |
| proc-arch-0104 | yes | 99 | 1508 | 0.53 | 0 | 2 | 0 | 0 | n/a | 0.439 | n/a | n/a | 1:113 | 16.2 | n/a | n/a | n/a |
| proc-dome-0075 | yes | 92 | 1511 | 0.73 | 0 | 3 | 0 | 0 | n/a | 0.827 | n/a | n/a | 1:160 | 31.7 | n/a | n/a | n/a |
| proc-lean-0025 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-lean-0073 | yes | 94 | 1510 | 0.67 | 0 | 2 | 0 | 0 | n/a | 1.969 | n/a | n/a | 1:243 | 99.3 | n/a | n/a | n/a |
| proc-lean-0092 | yes | 97 | 1496 | -0.27 | 0 | 2 | 0 | 0 | n/a | 1.223 | n/a | n/a | 1:135 | 46.4 | n/a | n/a | n/a |
| proc-obelisk-0026 | yes | 95 | 1508 | 0.53 | 0 | 3 | 0 | 0 | n/a | 9.3 | n/a | n/a | 1:82 | 97.0 | n/a | n/a | n/a |
| proc-profiled-0003 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-profiled-0015 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-profiled-0033 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-twin-0025 | yes | 94 | 1557 | 3.8 | 0 | 2 | 0 | 0 | n/a | 10.1 | n/a | n/a | 1:206 | 215.7 | n/a | n/a | n/a |
| proc-zigg-0017 | yes | 93 | 1492 | -0.53 | 0 | 2 | 0 | 0 | n/a | 0.436 | n/a | n/a | 1:152 | 23.3 | n/a | n/a | n/a |
| taj-mahal | yes | 95 | 1495 | -0.33 | 0 | 2 | 0 | 0 | n/a | 0.962 | n/a | n/a | 1:258 | 73.4 | n/a | n/a | n/a |
| taj-mahal_12 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| taj-mahal_13 | yes | 92 | 1494 | -0.4 | 11.4 | 2 | 0 | 0 | n/a | 0.357 | n/a | n/a | 1:294 | 47.1 | n/a | n/a | n/a |
| turning-torso | yes | 100 | 0 | -100.0 | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 1:5000 | n/a | n/a | n/a | n/a |
| turning-torso_11 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| turning-torso_6 | yes | 100 | 0 | -100.0 | n/a | 0 | 0 | 0 | n/a | n/a | n/a | n/a | 1:5000 | n/a | n/a | n/a | n/a |
| willis | yes | 96 | 1532 | 2.13 | 0 | 2 | 0 | 0 | 0.501 | 0.316 | 6.443 | -95.1 | 1:160 | 23.0 | 442.0 | -94.8 | 0.392 |
| willis_16 | yes | 97 | 1493 | -0.47 | 0 | 3 | 0 | 0 | 1 | 1.259 | 6.443 | -80.5 | 1:737 | 200.4 | 442.0 | -54.6 | 0.198 |

Errors:

- `brandenburg-gate`: Node.js v24.11.1
- `brandenburg-gate_10`: Node.js v24.11.1
- `brandenburg-gate_14`: Node.js v24.11.1
- `chrysler_19`: Node.js v24.11.1
- `gherkin`: Node.js v24.11.1
- `gherkin_17`: Node.js v24.11.1
- `pantheon_5`: Node.js v24.11.1
- `pisa`: Node.js v24.11.1
- `proc-lean-0025`: Node.js v24.11.1
- `proc-profiled-0003`: Node.js v24.11.1
- `proc-profiled-0015`: Node.js v24.11.1
- `proc-profiled-0033`: Node.js v24.11.1
- `taj-mahal_12`: Node.js v24.11.1
- `turning-torso_11`: Node.js v24.11.1

![score](score.png)

![shape_iou](shape_iou.png)

![aspect_error](aspect_error.png)

![height_error](height_error.png)

![footprint_iou](footprint_iou.png)

## How the numbers are computed

- **Compile**: each program goes through `compiler pipeline` (subprocess, the compiler container's CLI). A program
  that fails to compile counts as invalid; its geometry is n/a.
- **valid / score / collisions / floating / weak**: copied from the compiler's `validation.json`. The score is
  **engine-specific** (studio's adds liveliness credits and different penalties): compare it within an engine only.
- **pieces err %**: (pieces - target) / target, massing only (the target drives massing's scale search; studio
  designs are not built to a budget, so only their piece count is reported). **weak/1k**: weak joints per 1000 pieces.
- **Building cells**: stud columns whose top rises at least max(4 plates, 5% of the building height) above the
  ground, kept only in 4-connected masses that reach 50% of the height (drops neighbours and low setting;
  twin towers joined by a bridge or podium stay); studio setting parts (figures, trees, plants, lamps, fences,
  flags) are ignored. Ground = the slab top for
  massing, the lowest column top of the baseplate for studio.
- **shape IoU (scale-invariant, both engines)**: the building cells against the spec footprint, after a uniform
  scale that maps the spec's bounding box onto the model's (geometric mean of the two axis ratios), centroids
  aligned, best of 4 rotations. Measures plan *shape*, not size.
- **aspect err % (scale-invariant)**: model (height / long side of the building cells' bounding box) vs spec
  (height_m / long side of the footprint's bounding box). Catches squat or stretched models at any scale.
- **Absolute height** (only with a scale): (top - ground) plates x 0.4 x metres per stud. Massing: model.json
  `options.metersPerStud`. Studio: no scale is stored; if the author wrote "1 stud = X m" in the description or
  code it is used as a *stated* scale (marked in the scale column), otherwise n/a.
- **ground IoU (massing only)**: the lowest building plate at true scale against the spec polygon rasterised on
  the same stud grid, centroids aligned, best of 4 rotations.
