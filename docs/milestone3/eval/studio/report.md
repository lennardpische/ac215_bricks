# Evaluation: model 1 (studio)

Engine `studio`, no piece target (studio), programs `src/compiler/studio/programs (the 12 benchmark keys, copied to a temp dir)`, spec `specs/landmarks.jsonl`, compiler run `studio`, generated 2026-11-01T11:48:17-0500 by `model-evaluation evaluate`.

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
| mean shape IoU (scale-invariant) | 0.775 |
| median shape IoU (scale-invariant) | 0.851 |
| median abs aspect-ratio error (%) | 7.37 |
| mean abs aspect-ratio error (%) | 13.0 |
| programs with a known scale | 1 |
| median abs height error (%), scale needed | 13.5 |
| mean abs height error (%), scale needed | 13.5 |
| mean ground-plate IoU at true scale, massing only | n/a |
| median ground-plate IoU at true scale, massing only | n/a |

## Per building

| building | valid | score | pieces | pieces err % | weak/1k | colours | coll. | float. | shape IoU | aspect | spec aspect | aspect err % | scale | model h (m) | spec h (m) | h err % | ground IoU |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arc | yes | 89 | 4203 | n/a | 2.62 | 24 | 0 | 0 | 0.897 | 1.042 | 1.111 | -6.25 | n/a | n/a | 50.0 | n/a | n/a |
| burj | yes | 85 | 4154 | n/a | 15.2 | 26 | 0 | 0 | 0.756 | 6.076 | 6.71 | -9.45 | n/a | n/a | 828.0 | n/a | n/a |
| cctv | yes | 84 | 10172 | n/a | 4.52 | 17 | 0 | 0 | 0.762 | 1.579 | 1.462 | 7.96 | n/a | n/a | 234.0 | n/a | n/a |
| citic | yes | 85 | 4740 | n/a | 7.59 | 22 | 0 | 0 | 0.877 | 5.978 | 6.769 | -11.7 | n/a | n/a | 528.0 | n/a | n/a |
| esb | yes | 91 | 6984 | n/a | 4.01 | 23 | 0 | 0 | 0.83 | 3.509 | 2.953 | 18.8 | 1 stud = 2.8 m (stated) | 432.3 | 381.0 | 13.5 | n/a |
| giza | yes | 88 | 4042 | n/a | 2.97 | 23 | 0 | 0 | 0.39 | 0.241 | 0.601 | -59.9 | n/a | n/a | 138.5 | n/a | n/a |
| patneff | yes | 85 | 4920 | n/a | 4.88 | 14 | 0 | 0 | 0.545 | 0.674 | 0.686 | -1.65 | n/a | n/a | 48.0 | n/a | n/a |
| petronas | yes | 82 | 8943 | n/a | 9.73 | 26 | 0 | 0 | 0.485 | 2.364 | 3.092 | -23.6 | n/a | n/a | 452.0 | n/a | n/a |
| shanghai | yes | 86 | 7955 | n/a | 7.29 | 18 | 0 | 0 | 0.903 | 7.309 | 7.614 | -4.01 | n/a | n/a | 632.0 | n/a | n/a |
| taipei | yes | 80 | 4731 | n/a | 9.93 | 28 | 0 | 0 | 0.982 | 8.613 | 8.194 | 5.12 | n/a | n/a | 508.0 | n/a | n/a |
| washington | yes | 65 | 4030 | n/a | 17.6 | 10 | 0 | 0 | 1 | 10.2 | 10.1 | 1.22 | n/a | n/a | 169.3 | n/a | n/a |
| willis | yes | 83 | 5803 | n/a | 8.79 | 18 | 0 | 0 | 0.873 | 6.88 | 6.443 | 6.78 | n/a | n/a | 442.0 | n/a | n/a |

![score](score.png)

![shape_iou](shape_iou.png)

![aspect_error](aspect_error.png)

![height_error](height_error.png)

## Caveats for this run (read before quoting the numbers)

- **No scale in studio models.** Studio designs are built by eye at a scale the author describes; model.json stores
  no metres per stud. Absolute height error is reported only where the description states "1 stud = X m" (ESB:
  2.8 m), and that height includes the mooring mast while the spec gives the 381 m roof. Use shape IoU and
  aspect-ratio error, which need no scale, to compare with model 0.
- **Studio scenes are sites, not single buildings.** They include streets, plazas, trees, people and neighbours
  (other Loop towers, the Suria KLCC mall, the lesser Giza pyramids). Setting parts are ignored and only connected
  masses that reach half the building height count as the building, but tall neighbours stay: Giza's "building" is
  Khufu plus Khafre, which lowers its shape IoU and aspect against a single-pyramid spec.
- **Studio designs exaggerate or compress proportions on purpose** (readability at brick scale), so aspect error
  partly measures design choice, not compiler error.
- **The validator score is engine-specific.** Studio's score adds liveliness credits and penalises weak joints
  differently; do not compare it with model 0's. Piece targets do not apply: pieces are reported only.
- The spec is the same approximate hand-entered `specs/landmarks.jsonl` as model 0 (see its notes).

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
