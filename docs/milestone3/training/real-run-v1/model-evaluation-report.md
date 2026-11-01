# Evaluation: smollm2-135m-lora-r16-v1-mac (test)

Engine `massing`, target 1500 pieces, programs `$SCRATCH/data2/models/smollm2-135m-lora-r16-v1-mac/eval/test/programs`, spec `$WORKTREE/src/model-evaluation/specs/landmarks.jsonl`, compiler run `eval-smollm2-135m-lora-r16-v1-mac-test`, generated 2026-11-01T13:07:29-0500 by `model-evaluation evaluate`.

## Aggregate

| metric | value |
|---|---|
| programs | 40 |
| compile rate | 0.3 |
| validity rate | 0.3 |
| mean validator score (engine-specific) | 96.1 |
| mean pieces | 1516.6 |
| mean abs(pieces - target) (%), massing only | 2.095 |
| weak joints per 1000 pieces (mean) | 0 |
| mean colours | 2 |
| collisions (total) | 0 |
| floating (total) | 0 |
| weak joints (total) | 0 |
| programs with a spec | 2 |
| mean shape IoU (scale-invariant) | 1 |
| median shape IoU (scale-invariant) | 1 |
| median abs aspect-ratio error (%) | 79.5 |
| mean abs aspect-ratio error (%) | 79.5 |
| programs with a known scale | 12 |
| median abs height error (%), scale needed | 54.5 |
| mean abs height error (%), scale needed | 54.5 |
| mean ground-plate IoU at true scale, massing only | 0.198 |
| median ground-plate IoU at true scale, massing only | 0.198 |

## Per building

| building | valid | score | pieces | pieces err % | weak/1k | colours | coll. | float. | shape IoU | aspect | spec aspect | aspect err % | scale | model h (m) | spec h (m) | h err % | ground IoU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| bank-of-china | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| bank-of-china_18 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| brandenburg-gate | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| brandenburg-gate_10 | yes | 95 | 1553 | 3.53 | 0 | 2 | 0 | 0 | n/a | 3.08 | n/a | n/a | 1:75 | 37.0 | n/a | n/a | n/a |
| brandenburg-gate_14 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| chrysler | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| chrysler_19 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| gherkin | yes | 97 | 1490 | -0.67 | 0 | 2 | 0 | 0 | n/a | 0.955 | n/a | n/a | 1:767 | 181.7 | n/a | n/a | n/a |
| gherkin_17 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| pantheon | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| pantheon_5 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| pisa | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-arch-0017 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-arch-0027 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-arch-0052 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-arch-0057 | yes | 95 | 1493 | -0.47 | 0 | 2 | 0 | 0 | n/a | 0.945 | n/a | n/a | 1:61 | 20.2 | n/a | n/a | n/a |
| proc-arch-0068 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-arch-0088 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-arch-0091 | yes | 94 | 1535 | 2.33 | 0 | 2 | 0 | 0 | n/a | 0.895 | n/a | n/a | 1:313 | 94.2 | n/a | n/a | n/a |
| proc-arch-0095 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-arch-0098 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-arch-0104 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-dome-0075 | yes | 98 | 1461 | -2.6 | 0 | 2 | 0 | 0 | n/a | 1.431 | n/a | n/a | 1:106 | 31.6 | n/a | n/a | n/a |
| proc-lean-0025 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-lean-0073 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-lean-0092 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-obelisk-0026 | yes | 95 | 1494 | -0.4 | 0 | 2 | 0 | 0 | n/a | 8.257 | n/a | n/a | 1:105 | 97.3 | n/a | n/a | n/a |
| proc-profiled-0003 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-profiled-0015 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-profiled-0033 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-twin-0025 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| proc-zigg-0017 | yes | 96 | 1534 | 2.27 | 0 | 2 | 0 | 0 | n/a | 0.544 | n/a | n/a | 1:88 | 23.4 | n/a | n/a | n/a |
| taj-mahal | yes | 99 | 1476 | -1.6 | 0 | 2 | 0 | 0 | n/a | 1.9 | n/a | n/a | 1:200 | 72.9 | n/a | n/a | n/a |
| taj-mahal_12 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| taj-mahal_13 | yes | 99 | 1572 | 4.8 | 0 | 2 | 0 | 0 | n/a | 10.2 | n/a | n/a | 1:64 | 73.1 | n/a | n/a | n/a |
| turning-torso | yes | 93 | 1501 | 0.07 | 0 | 2 | 0 | 0 | n/a | 5.657 | n/a | n/a | 1:300 | 190.1 | n/a | n/a | n/a |
| turning-torso_11 | yes | 95 | 1497 | -0.2 | 0 | 2 | 0 | 0 | n/a | 0.957 | n/a | n/a | 1:88 | 19.0 | n/a | n/a | n/a |
| turning-torso_6 | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| willis | NO | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | n/a | 442.0 | n/a | n/a |
| willis_16 | yes | 97 | 1593 | 6.2 | 0 | 2 | 0 | 0 | 1 | 1.319 | 6.443 | -79.5 | 1:706 | 201.2 | 442.0 | -54.5 | 0.198 |

Errors:

- `bank-of-china`: Node.js v24.11.1
- `bank-of-china_18`: Node.js v24.11.1
- `brandenburg-gate`: Node.js v24.11.1
- `brandenburg-gate_14`: Node.js v24.11.1
- `chrysler`: Node.js v24.11.1
- `chrysler_19`: Node.js v24.11.1
- `gherkin_17`: Node.js v24.11.1
- `pantheon`: compiler: program $SCRATCH/data2/models/smollm2-135m-lora-r16-v1-mac/eval/test/programs/pantheon.js must export an object with build()
- `pantheon_5`: Node.js v24.11.1
- `pisa`: Node.js v24.11.1
- `proc-arch-0017`: Node.js v24.11.1
- `proc-arch-0027`: Node.js v24.11.1
- `proc-arch-0052`: Node.js v24.11.1
- `proc-arch-0068`: Node.js v24.11.1
- `proc-arch-0088`: Node.js v24.11.1
- `proc-arch-0095`: Node.js v24.11.1
- `proc-arch-0098`: Node.js v24.11.1
- `proc-arch-0104`: Node.js v24.11.1
- `proc-lean-0025`: Node.js v24.11.1
- `proc-lean-0073`: Node.js v24.11.1
- `proc-lean-0092`: Node.js v24.11.1
- `proc-profiled-0003`: Node.js v24.11.1
- `proc-profiled-0015`: Node.js v24.11.1
- `proc-profiled-0033`: Node.js v24.11.1
- `proc-twin-0025`: Node.js v24.11.1
- `taj-mahal_12`: Node.js v24.11.1
- `turning-torso_6`: Node.js v24.11.1
- `willis`: Node.js v24.11.1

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
