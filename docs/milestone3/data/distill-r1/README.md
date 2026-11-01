# distill-r1: teacher-written massing programs on real OSM footprints

**What.** A knowledge-distillation set for the student model (Qwen2.5-Coder-0.5B, `src/model-training`). A strong
teacher (`claude (agent)`, workstream K, Milestone 3) wrote one massing program per real building in the buildings
dataset (`docs/milestone3/data/buildings.jsonl` + `buildings-rest40.jsonl`), using the **actual OpenStreetMap footprint
polygon** and the OSM height, then gated every program with its own critic (compiler + geometry vs the OSM spec) and
fixed failures (rejection sampling + self-correction). All examples are in the **train** split.

Built 2026-11-01, compiler `--target 600` (identical to `compiler pipeline --program F --target 600`).

## Files

| file | what |
|---|---|
| `train.jsonl` | 201 examples = 67 buildings x 3 prompts (prose, terse spec line, short request); v1 record format |
| `manifest.jsonl` | one row per building: status (`kept`, `skipped_spec`), attempts, first-try pass, final gate metrics |
| `stats.json` | counts, gate thresholds, metric summaries of the kept set, token lengths |
| `attempts.jsonl` | every critic run during writing (the self-correction log) |
| `programs/<key>.js` | the 67 kept programs (same text as the completions) |
| `gallery/` | isometric renders of 8 programs (`trainer.render`), `gallery.png` is the grid |
| `tools/` | the scripts used (spec prep, critic, prompt composer, assembly, DAgger corrections, gallery); scratch paths are absolute and must be edited to rerun |

Record format (as train-v1, plus the distillation fields):

```json
{"id": "distill-esb#p1", "prompt": "Spec: height 443.2 m; OSM footprint 142 x 115 m bounding box, 4-point outline in local metres (0, 52) (113, 115) (142, 63) (29, 0); tower. ...",
 "completion": "module.exports = (api) => { ... }",
 "meta": {"source": "teacher", "teacher": "claude (agent)", "building_key": "esb", "engine": "massing", "valid": true, "score": 92,
          "pieces": 600, "dropped_frac": 0.0, "shape_iou": 0.847, "aspect_err": -11.1, "attempts": 2, "kind": "teacher", "split_reason": "train"}}
```

`aspect_err` is a signed percentage; `kind` is `teacher` or `correction` (DAgger rows, see below).

## Selection (no leakage)

- 88 buildings in the two spec files. Excluded: every key that is `meta.building_key` in `train-v1/val.jsonl` or
  `test.jsonl` (checked in code), plus `brandenburg`, which is the held-out `brandenburg-gate` under another key.
  That leaves out chrysler, flatiron, gherkin, hagia-sophia, pisa, taj-mahal, transamerica, washington, willis and brandenburg.
- Also excluded: 8 buildings without `footprint_m` or `height_m` (cristo-redentor, patneff, robie, colosseum,
  harvard-stadium, lowell-house, widener, nassau-hall). That leaves 70.
- **Skipped for spec errors (3):** the OSM height contradicts the building, so a faithful program cannot pass the
  aspect gate against that spec. Guggenheim Bilbao (OSM 10.5 m, the galleries reach about 50 m), Palace of Westminster
  (OSM 78 m, but the 98.5 m Victoria Tower is inside the outline), Radcliffe Camera (OSM 17.5 m is the drum, the dome
  reaches about 40 m). The teacher did not write programs that match wrong data. Reasons are in `manifest.jsonl`.
- Some buildings (CCTV, Petronas, Eiffel, St Peter's, Notre-Dame, ...) are also in train-v1's curated set under other
  keys, but the programs here are new: they use the OSM outline instead of published bounding dimensions. Those v1
  keys are all train split, so nothing held out appears here.

## How the programs are written

- The footprint is the OSM polygon, simplified with Douglas-Peucker to 4-25 points at integer metres (41 for none:
  Bilbao was skipped), and kept only if the simplified polygon's raster IoU vs the full polygon is at least 0.9
  (mean 0.967, min 0.90). It goes in the program as `const fp = [...]`, in the OSM's own local frame and orientation. The
  geometry metric only tries 90-degree rotations, so a building drawn axis-aligned would score poorly against a
  29-degree Manhattan lot.
- Some idioms come back again and again, so the student can learn them:
  `inset(k)` scales the outline about its centroid (setbacks, tapers, spires as slices). `box(w, d)` is a rectangle
  rotated into the building's axis (towers, naves, slabs on a turned lot). `P(u, v)` maps building-axis coordinates
  to plan coordinates (columns, spires, domes). A "podium" `prism({ footprint: fp, ... })` makes the plan match OSM.
  `subtract` cuts courtyards, arches and open crowns. `twistedTower` and `profiledTower` take the real outline or a
  polygon. Diagonal skybridges are thin plan strips, because `sweep` is axis-aligned.
- Real dimensions are in comments: storeys, setback heights, roof and spire heights. Spires and antennas thinner than
  a stud are widened slightly "to read at brick scale" so the model keeps its height.
- Facades use horizontal bands and zones in LDraw colours (diagrids only for CCTV, Hearst, John Hancock and the Bird's
  Nest). There is no lettering.

## The critic (quality gate)

Each program is compiled (`node src/compiler/js/run.js pipeline --program F --target 600`). It is kept only if all of these hold:
`validation.json` valid, score >= 85, dropped cells <= 5% (`droppedCells / (dropped + built plate cells)`),
**shape IoU >= 0.6** and **|aspect error| <= 25%**. The last two are scale-invariant and come from
`src/model-evaluation/model_evaluation/geometry.py` (`model_geometry`, `shape_iou`, `spec_aspect`), computed against
the full OSM `footprint_m` and `height_m`. A failing program was fixed and re-gated (at most 3 tries).

| | count |
|---|---|
| eligible buildings | 70 |
| skipped (spec error) | 3 |
| programs written | 67 |
| passed the gate on the first try | 62 / 67 (92.5%) |
| passed after self-correction (2nd try) | 5: petronas (shape IoU 0.54: skybridge drawn as an L-path; diagonal strip + wider stars), villa-savoye (score 82: pilotis too thin), john-hancock-chicago (aspect -27.8%: antennas below a stud), esb and cn-tower (first run failed only because the critic got a relative path, not a program fault) |
| kept | **67 / 67** (201 examples) |
| total critic runs | 76 (4 extra runs re-checked cleanups that do not change geometry: notre-dame, cologne, guggenheim-ny, fallingwater) |

A final verification pass recompiled every kept file exactly as committed; all 67 passed.

Kept-set metrics (final verification, `stats.json`):

| metric | mean | median | min | max |
|---|---|---|---|---|
| score | 92.2 | 92 | 88 | 96 |
| pieces | 601 | 600 | 551 | 641 |
| shape IoU vs OSM | **0.888** | 0.899 | 0.722 (St Pancras) | 1.0 |
| abs aspect error % | **4.5** | 3.8 | 0.0 | 18.7 (Lotus Temple) |
| dropped fraction | 0.003 | 0 | 0 | 0.045 |

The lowest IoUs (St Pancras, CCTV, Petronas, Hassan II, Bird's Nest, Copan, all 0.72-0.76) come from large or very
thin plans that a 600-piece model draws with only 15-30 studs across. The largest aspect errors come from spires one
stud wide that the tiler drops at the chosen scale (Trump -16.5%) and from shells or petals that come out taller than
their plan (Lotus +18.7%).

## Prompts

There are three per building, in the v1 curated style (they contain no code, and `tests/test_data_builder.py`'s code
markers are absent):
- **p0 prose**: name, city, the program's own feature notes (storeys, setbacks, spires, domes), the OSM footprint size,
  orientation and area, and the colours.
- **p1 terse spec line**: `Spec: height H m; OSM footprint W x D m bounding box, N-point outline in local metres (x, z) ...; type.`
  plus the name and colours.
- **p2 short request**: "Build X in City as a massing program: H m tall, true to its OpenStreetMap outline (x, z) ... (metres), with its signature features."

p1 and p2 include the simplified outline, so the student learns to copy a given footprint into `fp`. p0 asks it to
reconstruct the plan from words. Length is about 80 prompt tokens and 386 completion tokens on average (max total
about 710), so everything fits `max_length` 1024.

## Corrections (DAgger)

`tools/corrections.py <student-r0.jsonl>` gates every student program the same way. When one failed the compiler gate
or had shape IoU < 0.6, it adds a `kind: "correction"` row: the student's own prompt paired with the teacher's kept
program for that building, with the student's metrics in `meta.student`. Only buildings with a kept teacher program
get a correction, so held-out keys can never enter. **Round r1 status: not run.** The student file
`docs/milestone3/training/distill/student-r0.jsonl` had not been written by the training workstream when this set was
built, so `train.jsonl` has 0 correction rows. To add them later, run `corrections.py` and then `assemble.py`.

## Licence and provenance

Footprints and heights: (c) OpenStreetMap contributors, ODbL 1.0, via the buildings dataset (workstream E). This set
is a derived database, so the ODbL share-alike terms apply to it. Programs and prompts were written for this project by an LLM agent.
No Wikipedia text is copied, and the feature notes are the teacher's own. Building names are used descriptively only.
