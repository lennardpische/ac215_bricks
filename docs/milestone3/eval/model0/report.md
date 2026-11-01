# Evaluation: model 0 (massing)

Engine `massing`, target 1500 pieces, programs `programs/model0`, spec `specs/landmarks.jsonl`, compiler run `model0`, generated 2026-11-01T11:46:39-0500 by `model-evaluation evaluate`.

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
| mean shape IoU (scale-invariant) | 0.877 |
| median shape IoU (scale-invariant) | 0.982 |
| median abs aspect-ratio error (%) | 4.365 |
| mean abs aspect-ratio error (%) | 10.5 |
| programs with a known scale | 13 |
| median abs height error (%), scale needed | 0.155 |
| mean abs height error (%), scale needed | 3.033 |
| mean ground-plate IoU at true scale, massing only | 0.706 |
| median ground-plate IoU at true scale, massing only | 0.742 |

## Per building

| building | valid | score | pieces | pieces err % | weak/1k | colours | coll. | float. | shape IoU | aspect | spec aspect | aspect err % | scale | model h (m) | spec h (m) | h err % | ground IoU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arc | yes | 93 | 1482 | -1.2 | 0 | 2 | 0 | 0 | 0.971 | 1.139 | 1.111 | 2.55 | 1:166 | 50.0 | 50.0 | 0.09 | 0.381 |
| burj | yes | 92 | 1463 | -2.47 | 0 | 2 | 0 | 0 | 0.719 | 6.114 | 6.71 | -8.88 | 1:768 | 788.5 | 828.0 | -4.78 | 0.65 |
| cctv | yes | 92 | 1503 | 0.2 | 2.66 | 3 | 0 | 0 | 0.656 | 1.44 | 1.462 | -1.54 | 1:816 | 234.9 | 234.0 | 0.37 | 0.36 |
| citic | yes | 92 | 1461 | -2.6 | 0 | 5 | 0 | 0 | 1 | 7.633 | 6.769 | 12.8 | 1:722 | 529.1 | 528.0 | 0.21 | 0.778 |
| esb | yes | 92 | 1497 | -0.2 | 0 | 4 | 0 | 0 | 1 | 3.012 | 2.953 | 1.97 | 1:466 | 381.6 | 381.0 | 0.17 | 0.971 |
| giza | yes | 94 | 1534 | 2.27 | 0 | 2 | 0 | 0 | 0.994 | 0.627 | 0.601 | 4.26 | 1:783 | 145.4 | 138.5 | 4.98 | 1 |
| lowell | yes | 92 | 1503 | 0.2 | 1.33 | 3 | 0 | 0 | n/a | 0.464 | n/a | n/a | 1:235 | 48.9 | n/a | n/a | n/a |
| patneff | yes | 90 | 1492 | -0.53 | 11.4 | 6 | 0 | 0 | 0.614 | 0.509 | 0.686 | -25.8 | 1:160 | 35.8 | 48.0 | -25.5 | 0.415 |
| petronas | yes | 92 | 1377 | -8.2 | 1.45 | 3 | 0 | 0 | 0.658 | 2.622 | 3.092 | -15.2 | 1:798 | 452.1 | 452.0 | 0.02 | 0.707 |
| shanghai | yes | 95 | 1543 | 2.87 | 0 | 2 | 0 | 0 | 0.914 | 10.8 | 7.614 | 42.4 | 1:729 | 632.4 | 632.0 | 0.06 | 0.442 |
| taipei | yes | 91 | 1503 | 0.2 | 5.99 | 2 | 0 | 0 | 1 | 8.56 | 8.194 | 4.47 | 1:495 | 508.7 | 508.0 | 0.14 | 0.886 |
| washington | yes | 95 | 1455 | -3 | 0 | 2 | 0 | 0 | 1 | 9.787 | 10.1 | -2.88 | 1:144 | 169.1 | 169.3 | -0.1 | 1 |
| willis | yes | 95 | 1499 | -0.07 | 0 | 2 | 0 | 0 | 1 | 6.235 | 6.443 | -3.23 | 1:521 | 442.0 | 442.0 | -0.01 | 0.886 |

![score](score.png)

![shape_iou](shape_iou.png)

![aspect_error](aspect_error.png)

![height_error](height_error.png)

![footprint_iou](footprint_iou.png)

## Caveats for this run (read before quoting the numbers)

- **The spec is approximate.** `specs/landmarks.jsonl` is hand-entered from published (roof) heights and simple
  footprint shapes (rectangles, circles, a Y plan, two circles for Petronas), not surveyed and not from OSM. Each
  entry has a `confidence` and a `note`. CCTV, Burj, Petronas, Shanghai, Taipei and Pat Neff footprints are low
  confidence; Pat Neff's height (48 m) is a rough guess. Workstream E's OSM-based `buildings.jsonl` replaces it.
- **Absolute heights are nearly circular for model 0.** The 12 massing programs were written from these same
  published heights, so ~0% height error mostly checks that the compiler keeps the program's height at its scale.
  Informative cases: Burj (-4.8%: the spire is too thin to survive tiling), Giza (+5%: the program uses the as-built
  146.6 m, the spec today's 138.5 m), Pat Neff (-25%: program vs a rough spec).
- **Shape IoU and aspect-ratio error are the cross-engine metrics** (scale-invariant). Ground-plate IoU at true
  scale is massing only: Arc (four piers), CCTV (two leaning tower bases) and Shanghai score low on it by design.
- `lowell` (the 13th program, added after the M1 benchmark) has no spec entry, so its geometry is n/a.
- Pieces, scale, score and weak-joint counts reproduce `milestone1/baseline/metrics.csv` exactly at version 0.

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
