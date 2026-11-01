# Evaluation: model 0 vs OSM

Engine `massing`, target 1500 pieces, programs `programs/model0`, spec `../../docs/milestone3/data/buildings.jsonl`, compiler run `eval-1793555279`, generated 2026-11-01T12:48:57-0500 by `model-evaluation evaluate`.

## Aggregate

| metric | value |
|---|---|
| programs | 13 |
| compile rate | 1 |
| validity rate | 1 |
| mean validator score (engine-specific) | 92.7 |
| mean pieces | 1485.5 |
| mean abs(pieces - target) (%), massing only | 1.847 |
| weak joints per 1000 pieces (mean) | 1.755 |
| mean colours | 2.923 |
| collisions (total) | 0 |
| floating (total) | 0 |
| weak joints (total) | 34 |
| programs with a spec | 12 |
| mean shape IoU (scale-invariant) | 0.667 |
| median shape IoU (scale-invariant) | 0.716 |
| median abs aspect-ratio error (%) | 16.5 |
| mean abs aspect-ratio error (%) | 32.5 |
| programs with a known scale | 13 |
| median abs height error (%), scale needed | 0.21 |
| mean abs height error (%), scale needed | 4.028 |
| mean ground-plate IoU at true scale, massing only | 0.501 |
| median ground-plate IoU at true scale, massing only | 0.421 |

## Per building

| building | valid | score | pieces | pieces err % | weak/1k | colours | coll. | float. | shape IoU | aspect | spec aspect | aspect err % | scale | model h (m) | spec h (m) | h err % | ground IoU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arc | yes | 93 | 1482 | -1.2 | 0 | 2 | 0 | 0 | 0.49 | 1.139 | 0.871 | 30.8 | 1:166 | 50.0 | 50.0 | 0.09 | 0.206 |
| burj | yes | 92 | 1463 | -2.47 | 0 | 2 | 0 | 0 | 0.647 | 6.114 | 5.237 | 16.8 | 1:768 | 788.5 | 828.0 | -4.78 | 0.578 |
| cctv | yes | 92 | 1503 | 0.2 | 2.66 | 3 | 0 | 0 | 0.678 | 1.44 | 1.456 | -1.12 | 1:816 | 234.9 | 245.0 | -4.13 | 0.374 |
| citic | yes | 92 | 1461 | -2.6 | 0 | 5 | 0 | 0 | 1 | 7.633 | 6.55 | 16.5 | 1:722 | 529.1 | 528.0 | 0.21 | 0.722 |
| esb | yes | 92 | 1497 | -0.2 | 0 | 4 | 0 | 0 | 0.424 | 3.012 | 3.123 | -3.57 | 1:466 | 381.6 | 443.2 | -13.9 | 0.596 |
| giza | yes | 94 | 1534 | 2.27 | 0 | 2 | 0 | 0 | 0.964 | 0.627 | 0.598 | 4.8 | 1:783 | 145.4 | 138.8 | 4.76 | 0.973 |
| lowell | yes | 92 | 1503 | 0.2 | 1.33 | 3 | 0 | 0 | n/a | 0.464 | n/a | n/a | 1:235 | 48.9 | n/a | n/a | n/a |
| patneff | yes | 90 | 1492 | -0.53 | 11.4 | 6 | 0 | 0 | 0.272 | 0.509 | n/a | n/a | 1:160 | 35.8 | n/a | n/a | 0.269 |
| petronas | yes | 92 | 1377 | -8.2 | 1.45 | 3 | 0 | 0 | 0.129 | 2.622 | 3.09 | -15.1 | 1:798 | 452.1 | 452.0 | 0.02 | 0.174 |
| shanghai | yes | 95 | 1543 | 2.87 | 0 | 2 | 0 | 0 | 0.868 | 10.8 | 6.163 | 75.9 | 1:729 | 632.4 | 632.0 | 0.06 | 0.363 |
| taipei | yes | 91 | 1503 | 0.2 | 5.99 | 2 | 0 | 0 | 0.754 | 8.56 | 3.435 | 149.2 | 1:495 | 508.7 | 508.0 | 0.14 | 0.293 |
| washington | yes | 95 | 1455 | -3 | 0 | 2 | 0 | 0 | 1 | 9.787 | 9.906 | -1.21 | 1:144 | 169.1 | 169.3 | -0.1 | 1 |
| willis | yes | 95 | 1499 | -0.07 | 0 | 2 | 0 | 0 | 0.782 | 6.235 | 4.37 | 42.7 | 1:521 | 442.0 | 527.0 | -16.1 | 0.469 |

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
