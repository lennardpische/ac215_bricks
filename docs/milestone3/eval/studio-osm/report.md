# Evaluation: model 1 vs OSM

Engine `studio`, no piece target (studio), programs `/private/tmp/claude-501/-Users-gianfrancorandazzo-Library-CloudStorage-OneDrive-Personal-Desktop-Harvard-ConstructAI/cbea107d-0987-474e-8686-2286c8ba990d/scratchpad/m3int/studioprogs`, spec `../../docs/milestone3/data/buildings.jsonl`, compiler run `eval-1793555338`, generated 2026-11-01T12:49:13-0500 by `model-evaluation evaluate`.

## Aggregate

| metric | value |
|---|---|
| programs | 12 |
| compile rate | 1 |
| validity rate | 1 |
| mean validator score (engine-specific) | 83.6 |
| mean pieces | 5889.8 |
| mean abs(pieces - target) (%), massing only | n/a |
| weak joints per 1000 pieces (mean) | 7.927 |
| mean colours | 20.8 |
| collisions (total) | 0 |
| floating (total) | 0 |
| weak joints (total) | 534 |
| programs with a spec | 12 |
| mean shape IoU (scale-invariant) | 0.614 |
| median shape IoU (scale-invariant) | 0.677 |
| median abs aspect-ratio error (%) | 18.6 |
| mean abs aspect-ratio error (%) | 34.4 |
| programs with a known scale | 1 |
| median abs height error (%), scale needed | 2.45 |
| mean abs height error (%), scale needed | 2.45 |
| mean ground-plate IoU at true scale, massing only | n/a |
| median ground-plate IoU at true scale, massing only | n/a |

## Per building

| building | valid | score | pieces | pieces err % | weak/1k | colours | coll. | float. | shape IoU | aspect | spec aspect | aspect err % | scale | model h (m) | spec h (m) | h err % | ground IoU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arc | yes | 89 | 4203 | n/a | 2.62 | 24 | 0 | 0 | 0.517 | 1.042 | 0.871 | 19.6 | n/a | n/a | 50.0 | n/a | n/a |
| burj | yes | 85 | 4154 | n/a | 15.2 | 26 | 0 | 0 | 0.591 | 6.076 | 5.237 | 16.0 | n/a | n/a | 828.0 | n/a | n/a |
| cctv | yes | 84 | 10172 | n/a | 4.52 | 17 | 0 | 0 | 0.779 | 1.579 | 1.456 | 8.43 | n/a | n/a | 245.0 | n/a | n/a |
| citic | yes | 85 | 4740 | n/a | 7.59 | 22 | 0 | 0 | 0.877 | 5.978 | 6.55 | -8.74 | n/a | n/a | 528.0 | n/a | n/a |
| esb | yes | 91 | 6984 | n/a | 4.01 | 23 | 0 | 0 | 0.451 | 3.509 | 3.123 | 12.4 | 1 stud = 2.8 m (stated) | 432.3 | 443.2 | -2.45 | n/a |
| giza | yes | 88 | 4042 | n/a | 2.97 | 23 | 0 | 0 | 0.392 | 0.241 | 0.598 | -59.7 | n/a | n/a | 138.8 | n/a | n/a |
| patneff | yes | 85 | 4920 | n/a | 4.88 | 14 | 0 | 0 | 0.216 | 0.674 | n/a | n/a | n/a | n/a | n/a | n/a | n/a |
| petronas | yes | 82 | 8943 | n/a | 9.73 | 26 | 0 | 0 | 0.157 | 2.364 | 3.09 | -23.5 | n/a | n/a | 452.0 | n/a | n/a |
| shanghai | yes | 86 | 7955 | n/a | 7.29 | 18 | 0 | 0 | 0.857 | 7.309 | 6.163 | 18.6 | n/a | n/a | 632.0 | n/a | n/a |
| taipei | yes | 80 | 4731 | n/a | 9.93 | 28 | 0 | 0 | 0.768 | 8.613 | 3.435 | 150.7 | n/a | n/a | 508.0 | n/a | n/a |
| washington | yes | 65 | 4030 | n/a | 17.6 | 10 | 0 | 0 | 1 | 10.2 | 9.906 | 2.96 | n/a | n/a | 169.3 | n/a | n/a |
| willis | yes | 83 | 5803 | n/a | 8.79 | 18 | 0 | 0 | 0.763 | 6.88 | 4.37 | 57.4 | n/a | n/a | 527.0 | n/a | n/a |

![score](score.png)

![shape_iou](shape_iou.png)

![aspect_error](aspect_error.png)

![height_error](height_error.png)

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
