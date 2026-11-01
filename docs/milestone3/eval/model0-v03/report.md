# Evaluation: model 0 (compiler 0.3)

Engine `massing`, target 1500 pieces, programs `programs/model0`, spec `specs/landmarks.jsonl`, compiler run `model0-v03`, generated 2026-11-01T11:32:05-0500 by `model-evaluation evaluate`.

## Aggregate

| metric | value |
|---|---|
| programs | 13 |
| compile rate | 1 |
| validity rate | 1 |
| mean validator score | 92.2 |
| mean abs(pieces - target) (%) | 1.145 |
| mean colours | 4.846 |
| collisions (total) | 0 |
| floating (total) | 0 |
| weak joints (total) | 26 |
| programs with a spec | 12 |
| median abs height error (%) | 0.18 |
| mean abs height error (%) | 3.279 |
| mean footprint IoU | 0.711 |
| median footprint IoU | 0.691 |

## Per building

| building | valid | score | pieces | pieces err % | colours | coll. | float. | weak | scale | model h (m) | spec h (m) | h err % | IoU | area err % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arc | yes | 93 | 1497 | -0.2 | 2 | 0 | 0 | 0 | 1:179 | 49.7 | 50.0 | -0.54 | 0.391 | -58.7 |
| burj | yes | 92 | 1519 | 1.27 | 4 | 0 | 0 | 0 | 1:1142 | 826.3 | 828.0 | -0.21 | 0.688 | 1.61 |
| cctv | yes | 91 | 1495 | -0.33 | 4 | 0 | 0 | 8 | 1:1075 | 233.9 | 234.0 | -0.06 | 0.381 | -52.4 |
| citic | yes | 92 | 1446 | -3.6 | 5 | 0 | 0 | 0 | 1:913 | 528.8 | 528.0 | 0.15 | 0.694 | 26.3 |
| esb | yes | 92 | 1525 | 1.67 | 6 | 0 | 0 | 0 | 1:613 | 380.8 | 381.0 | -0.05 | 0.885 | -2.73 |
| giza | yes | 94 | 1510 | 0.67 | 2 | 0 | 0 | 0 | 1:808 | 142.2 | 138.5 | 2.66 | 1 | 2.06 |
| lowell | yes | 91 | 1491 | -0.6 | 11 | 0 | 0 | 8 | 1:456 | 78.9 | n/a | n/a | n/a | n/a |
| patneff | yes | 91 | 1496 | -0.27 | 11 | 0 | 0 | 10 | 1:297 | 64.7 | 48.0 | 34.7 | 0.578 | -42.1 |
| petronas | yes | 92 | 1496 | -0.27 | 4 | 0 | 0 | 0 | 1:1031 | 451.8 | 452.0 | -0.05 | 0.622 | 46.9 |
| shanghai | yes | 93 | 1516 | 1.07 | 4 | 0 | 0 | 0 | 1:1000 | 633.5 | 632.0 | 0.24 | 0.443 | -53.6 |
| taipei | yes | 92 | 1563 | 4.2 | 4 | 0 | 0 | 0 | 1:625 | 508.0 | 508.0 | -0 | 0.852 | 9.91 |
| washington | yes | 94 | 1504 | 0.27 | 2 | 0 | 0 | 0 | 1:140 | 168.3 | 169.3 | -0.59 | 1 | 13.6 |
| willis | yes | 92 | 1493 | -0.47 | 4 | 0 | 0 | 0 | 1:859 | 442.5 | 442.0 | 0.1 | 1 | 0.3 |

![score](score.png)

![height_error](height_error.png)

![footprint_iou](footprint_iou.png)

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
