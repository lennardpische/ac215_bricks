# Evaluation: model 0 (compiler 0.3)

Engine `massing`, target 1500 pieces, programs `programs/model0`, spec `specs/landmarks.jsonl`, compiler run `model0-v03`, generated 2026-11-01T11:47:30-0500 by `model-evaluation evaluate`.

## Aggregate

| metric | value |
|---|---|
| programs | 13 |
| compile rate | 1 |
| validity rate | 1 |
| mean validator score (engine-specific) | 92.2 |
| mean pieces | 1503.9 |
| mean abs(pieces - target) (%), massing only | 1.145 |
| weak joints per 1000 pieces (mean) | 1.338 |
| mean colours | 4.846 |
| collisions (total) | 0 |
| floating (total) | 0 |
| weak joints (total) | 26 |
| programs with a spec | 12 |
| mean shape IoU (scale-invariant) | 0.896 |
| median shape IoU (scale-invariant) | 0.962 |
| median abs aspect-ratio error (%) | 5.185 |
| mean abs aspect-ratio error (%) | 11.2 |
| programs with a known scale | 13 |
| median abs height error (%), scale needed | 0.18 |
| mean abs height error (%), scale needed | 3.279 |
| mean ground-plate IoU at true scale, massing only | 0.718 |
| median ground-plate IoU at true scale, massing only | 0.764 |

## Per building

| building | valid | score | pieces | pieces err % | weak/1k | colours | coll. | float. | shape IoU | aspect | spec aspect | aspect err % | scale | model h (m) | spec h (m) | h err % | ground IoU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arc | yes | 93 | 1497 | -0.2 | 0 | 2 | 0 | 0 | 1 | 1.123 | 1.111 | 1.03 | 1:179 | 49.7 | 50.0 | -0.54 | 0.43 |
| burj | yes | 92 | 1519 | 1.27 | 0 | 4 | 0 | 0 | 0.787 | 6.457 | 6.71 | -3.77 | 1:1142 | 826.3 | 828.0 | -0.21 | 0.663 |
| cctv | yes | 91 | 1495 | -0.33 | 5.35 | 4 | 0 | 0 | 0.672 | 1.432 | 1.462 | -2.11 | 1:1075 | 233.9 | 234.0 | -0.06 | 0.345 |
| citic | yes | 92 | 1446 | -3.6 | 0 | 5 | 0 | 0 | 0.96 | 7.24 | 6.769 | 6.95 | 1:913 | 528.8 | 528.0 | 0.15 | 0.84 |
| esb | yes | 92 | 1525 | 1.67 | 0 | 6 | 0 | 0 | 0.963 | 2.874 | 2.953 | -2.69 | 1:613 | 380.8 | 381.0 | -0.05 | 0.885 |
| giza | yes | 94 | 1510 | 0.67 | 0 | 2 | 0 | 0 | 0.997 | 0.611 | 0.601 | 1.62 | 1:808 | 142.2 | 138.5 | 2.66 | 1 |
| lowell | yes | 91 | 1491 | -0.6 | 5.37 | 11 | 0 | 0 | n/a | 0.697 | n/a | n/a | 1:456 | 78.9 | n/a | n/a | n/a |
| patneff | yes | 91 | 1496 | -0.27 | 6.68 | 11 | 0 | 0 | 0.694 | 0.907 | 0.686 | 32.2 | 1:297 | 64.7 | 48.0 | 34.7 | 0.56 |
| petronas | yes | 92 | 1496 | -0.27 | 0 | 4 | 0 | 0 | 0.729 | 2.61 | 3.092 | -15.6 | 1:1031 | 451.8 | 452.0 | -0.05 | 0.689 |
| shanghai | yes | 93 | 1516 | 1.07 | 0 | 4 | 0 | 0 | 0.946 | 11.3 | 7.614 | 48.6 | 1:1000 | 633.5 | 632.0 | 0.24 | 0.47 |
| taipei | yes | 92 | 1563 | 4.2 | 0 | 4 | 0 | 0 | 1 | 9.236 | 8.194 | 12.7 | 1:625 | 508.0 | 508.0 | -0 | 0.852 |
| washington | yes | 94 | 1504 | 0.27 | 0 | 2 | 0 | 0 | 1 | 10.7 | 10.1 | 6.6 | 1:140 | 168.3 | 169.3 | -0.59 | 0.879 |
| willis | yes | 92 | 1493 | -0.47 | 0 | 4 | 0 | 0 | 1 | 6.44 | 6.443 | -0.05 | 1:859 | 442.5 | 442.0 | 0.1 | 1 |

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
