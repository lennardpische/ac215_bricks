# Evaluation: model 0 (v0)

Engine `massing`, target 1500 pieces, programs `programs/model0`, spec `specs/landmarks.jsonl`, compiler run `model0`, generated 2026-11-01T11:31:29-0500 by `model-evaluation evaluate`.

## Aggregate

| metric | value |
|---|---|
| programs | 13 |
| compile rate | 1 |
| validity rate | 1 |
| mean validator score | 92.7 |
| mean abs(pieces - target) (%) | 1.847 |
| mean colours | 2.923 |
| collisions (total) | 0 |
| floating (total) | 0 |
| weak joints (total) | 34 |
| programs with a spec | 12 |
| median abs height error (%) | 0.155 |
| mean abs height error (%) | 3.033 |
| mean footprint IoU | 0.688 |
| median footprint IoU | 0.738 |

## Per building

| building | valid | score | pieces | pieces err % | colours | coll. | float. | weak | scale | model h (m) | spec h (m) | h err % | IoU | area err % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arc | yes | 93 | 1482 | -1.2 | 2 | 0 | 0 | 0 | 1:166 | 50.0 | 50.0 | 0.09 | 0.35 | -60.6 |
| burj | yes | 92 | 1463 | -2.47 | 2 | 0 | 0 | 0 | 1:768 | 788.5 | 828.0 | -4.78 | 0.697 | -0.06 |
| cctv | yes | 92 | 1503 | 0.2 | 3 | 0 | 0 | 4 | 1:816 | 234.9 | 234.0 | 0.37 | 0.388 | -50.0 |
| citic | yes | 92 | 1461 | -2.6 | 5 | 0 | 0 | 0 | 1:722 | 529.1 | 528.0 | 0.21 | 0.778 | 38.2 |
| esb | yes | 92 | 1497 | -0.2 | 4 | 0 | 0 | 0 | 1:466 | 381.6 | 381.0 | 0.17 | 0.938 | -3.65 |
| giza | yes | 94 | 1534 | 2.27 | 2 | 0 | 0 | 0 | 1:783 | 145.4 | 138.5 | 4.98 | 0.947 | 1.39 |
| lowell | yes | 92 | 1503 | 0.2 | 3 | 0 | 0 | 2 | 1:235 | 48.9 | n/a | n/a | n/a | n/a |
| patneff | yes | 90 | 1492 | -0.53 | 6 | 0 | 0 | 17 | 1:160 | 35.8 | 48.0 | -25.5 | 0.409 | -58.8 |
| petronas | yes | 92 | 1377 | -8.2 | 3 | 0 | 0 | 2 | 1:798 | 452.1 | 452.0 | 0.02 | 0.661 | 42.0 |
| shanghai | yes | 95 | 1543 | 2.87 | 2 | 0 | 0 | 0 | 1:729 | 632.4 | 632.0 | 0.06 | 0.442 | -56.3 |
| taipei | yes | 91 | 1503 | 0.2 | 2 | 0 | 0 | 9 | 1:495 | 508.7 | 508.0 | 0.14 | 0.886 | 18.0 |
| washington | yes | 95 | 1455 | -3 | 2 | 0 | 0 | 0 | 1:144 | 169.1 | 169.3 | -0.1 | 0.871 | 5.82 |
| willis | yes | 95 | 1499 | -0.07 | 2 | 0 | 0 | 0 | 1:521 | 442.0 | 442.0 | -0.01 | 0.886 | 6.76 |

![score](score.png)

![height_error](height_error.png)

![footprint_iou](footprint_iou.png)

## Caveats for this run (read before quoting the numbers)

- **The spec is approximate.** `specs/landmarks.jsonl` is hand-entered from published heights and simple footprint
  shapes (rectangles, circles, a Y plan, two circles for Petronas), not surveyed and not from OSM. Each entry has a
  `confidence` and a `note`. CCTV, Burj, Petronas, Shanghai, Taipei and Pat Neff footprints are low confidence; Pat
  Neff's height (48 m) is a rough guess. Workstream E's OSM-based `buildings.jsonl` replaces it with the same loader.
- **Heights are nearly circular for model 0.** The 12 massing programs were written by hand from these same published
  heights, so ~0% height error mostly checks that the compiler reproduces the program's height at the chosen scale.
  The informative cases: Burj (-4.8%: the spire is too thin to survive tiling at 1:768), Giza (+5%: the program uses
  the as-built 146.6 m, the spec the current 138.5 m) and Pat Neff (-25%: program vs a rough spec). For generated
  programs (fine-tuned, Claude) height error is a real test.
- **IoU is measured at the ground plate.** Arc de Triomphe (0.35) stands on four piers, CCTV (0.39) on two leaning
  tower bases, and Shanghai (0.44) on a smaller ground plate than the 83 m circle: low ground IoU there is correct
  for the model but partly a property of the building. Programs whose ground plate fills the plan (ESB, Giza,
  Willis, Taipei, Washington) score 0.87-0.95.
- `lowell` (the 13th program, added after the M1 benchmark) has no spec entry, so its geometry is n/a.
- Pieces, scale, score and weak-joint counts reproduce `milestone1/baseline/metrics.csv` exactly at version 0.

## How the numbers are computed

- **Compile**: each program goes through `compiler pipeline` (subprocess, the compiler container's CLI). A program
  that fails to compile counts as invalid; its geometry is n/a.
- **valid / score / collisions / floating / weak**: copied from the compiler's `validation.json`.
- **pieces err %**: (pieces - target) / target.
- **Model height**: (top plate - ground slab plates) x 0.4 x metersPerStud. metersPerStud comes from model.json
  (`options.metersPerStud`), else from the scale "1:N" assuming an 8 mm stud (N x 0.008 m). No scale -> n/a.
  A full-site ground slab (compiler versions >= 0.1, or a bottom plate covering >= 98% of the bounds) is excluded.
- **Footprint IoU**: the model's lowest building plate (above any slab), as stud cells, against the spec footprint
  polygon rasterised on the same stud grid (a cell is in if its centre is inside). The spec is centred on the
  model's centroid and the best of 4 rotations (0/90/180/270 degrees) is kept. The ground plate is used, not
  the roof projection, so cantilevers (CCTV) and tapering (pyramids) are judged at the ground.
- **area err %**: model ground-plate area vs the spec footprint area.
