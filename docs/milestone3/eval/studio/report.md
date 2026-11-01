# Evaluation: model 1 (studio)

Engine `studio`, target 1500 pieces, programs `/private/tmp/claude-501/-Users-gianfrancorandazzo-Library-CloudStorage-OneDrive-Personal-Desktop-Harvard-ConstructAI/cbea107d-0987-474e-8686-2286c8ba990d/scratchpad/m3int/studioprogs`, spec `specs/landmarks.jsonl`, compiler run `eval-1793550865`, generated 2026-11-01T11:34:40-0500 by `model-evaluation evaluate`.

## Aggregate

| metric | value |
|---|---|
| programs | 12 |
| compile rate | 1 |
| validity rate | 1 |
| mean validator score | 83.6 |
| mean abs(pieces - target) (%) | 292.6 |
| mean colours | 0 |
| collisions (total) | 0 |
| floating (total) | 0 |
| weak joints (total) | 534 |
| programs with a spec | 12 |
| median abs height error (%) | n/a |
| mean abs height error (%) | n/a |
| mean footprint IoU | n/a |
| median footprint IoU | n/a |

## Per building

| building | valid | score | pieces | pieces err % | colours | coll. | float. | weak | scale | model h (m) | spec h (m) | h err % | IoU | area err % |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| arc | yes | 89 | 4203 | 180.2 | 0 | 0 | 0 | 11 | n/a | n/a | 50.0 | n/a | n/a | n/a |
| burj | yes | 85 | 4154 | 176.9 | 0 | 0 | 0 | 63 | n/a | n/a | 828.0 | n/a | n/a | n/a |
| cctv | yes | 84 | 10172 | 578.1 | 0 | 0 | 0 | 46 | n/a | n/a | 234.0 | n/a | n/a | n/a |
| citic | yes | 85 | 4740 | 216.0 | 0 | 0 | 0 | 36 | n/a | n/a | 528.0 | n/a | n/a | n/a |
| esb | yes | 91 | 6984 | 365.6 | 0 | 0 | 0 | 28 | n/a | n/a | 381.0 | n/a | n/a | n/a |
| giza | yes | 88 | 4042 | 169.5 | 0 | 0 | 0 | 12 | n/a | n/a | 138.5 | n/a | n/a | n/a |
| patneff | yes | 85 | 4920 | 228.0 | 0 | 0 | 0 | 24 | n/a | n/a | 48.0 | n/a | n/a | n/a |
| petronas | yes | 82 | 8943 | 496.2 | 0 | 0 | 0 | 87 | n/a | n/a | 452.0 | n/a | n/a | n/a |
| shanghai | yes | 86 | 7955 | 430.3 | 0 | 0 | 0 | 58 | n/a | n/a | 632.0 | n/a | n/a | n/a |
| taipei | yes | 80 | 4731 | 215.4 | 0 | 0 | 0 | 47 | n/a | n/a | 508.0 | n/a | n/a | n/a |
| washington | yes | 65 | 4030 | 168.7 | 0 | 0 | 0 | 71 | n/a | n/a | 169.3 | n/a | n/a | n/a |
| willis | yes | 83 | 5803 | 286.9 | 0 | 0 | 0 | 51 | n/a | n/a | 442.0 | n/a | n/a | n/a |

![score](score.png)

![height_error](height_error.png)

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
