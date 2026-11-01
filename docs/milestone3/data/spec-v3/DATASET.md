# Dataset card: BrickedUp spec-v3 (building info + real footprint -> BrickSpec JSON)

**Task.** BrickSpec v1 (`docs/milestone3/structured/SPEC.md`). The prompt gives the building name/city/type, the
height, the **real OSM footprint polygon** (<= 16 points, local metres) and a short description; the completion is
**BrickSpec JSON only** (tiers, roof, twist, taper, courtyard, towers, colours, bands). The footprint is never
generated: the expander (`src/compiler/js/spec.js`, `compiler pipeline --spec-input`) combines it with the JSON.
Built 2026-11-01 by workstream S2 (teacher: claude (agent)), seed 215, `tools/build_v3.py` -> `tools/gate.py` -> `tools/finalize.py`.

## Record format (v1-style)

```json
{"id": "real-esb#p1",
 "prompt": "Building: Empire State Building, New York (type: tower)\nHeight: 443.2 m\nFootprint (local metres, x east, z south, simplified): [[0,52],...]\nDescription: ...\nWrite the BrickSpec JSON.",
 "completion": "{\"tiers\": [{\"top_m\": 30, \"inset_m\": 0}, ...], \"roof\": {...}, \"colours\": {...}}",
 "meta": {"source": "teacher", "building_key": "esb", "footprint_m": [[0,52],...], "height_m": 443.2,
          "split_reason": "train", "kind": "teacher", "name": "...", "city": "...", "phrasing": 1, "copy": 0,
          "footprint_iou_vs_osm": 0.98, "height_note": null,
          "gate": {"verdict": "pass", "shape_iou": 0.9, "aspect_err": 3.1, "pieces": 600}}}
```

`meta.footprint_m` / `meta.height_m` are exactly what the prompt shows, so evaluation can expand a predicted
completion (`model_evaluation.dataset.brickspec_input` reads them). Completions use a canonical form: fixed key order,
rounded numbers, and optional fields left out when they are at their default (flat roof, no twist/taper/courtyard/
towers/bands). Tower `height_m` is the shaft top; the expander adds the tower roof (dome r, cone 2r, spire 4r).

## Sources

See `stats.json` for the exact counts (filled in below at build time).

| source | what |
|---|---|
| `teacher` (REAL, core, upweighted x2 in train) | 87 real buildings with an OSM footprint (88 minus Cristo Redentor, which has none). One BrickSpec per building hand-written by the teacher (`tools/teacher_specs.py`) from the OSM footprint and height, the distill-r1 programs' structure (tiers, roofs, towers) and published figures. 3 prompt phrasings each: p0 = Wikipedia summary (<= 60 words), p1 = the teacher's structural description, p2 = "Well-known <type> in <city>." (no detail: name + plan + height only). |
| `augmented_real_footprint` | 15 designs per train-split real footprint: a sampler (`sample_design`, 13 archetypes: setback, slab, obelisk, twist, profiled, podium+shaft, courtyard, ziggurat, pyramid, domed hall, church, campanile, corner turrets) picks tiers/roof/towers/colours and writes a description that states those choices in words and numbers (fictional name and city; 40% keep the real height). Teaches description words -> spec choices on real plans. |
| `procedural` | the same sampler on synthetic footprints (rect, square, L, U, T, cross, octagon, hexagon, circle, ellipse, triangle, trapezoid, chamfered, rotated rectangle). Capped at 30% of train. Keys `pv3-<split>-NNNN` (new; unrelated to train-v1's `proc-*`). |

Height fixes (`meta.height_note`): OSM heights that contradict the building were overridden by the teacher
(Guggenheim Bilbao 50 m, Westminster 98.5 m, Radcliffe Camera 40 m), and missing heights estimated (Robie 10,
Colosseum 48, Harvard Stadium 16, Widener 24, Nassau Hall 30, Pat Neff Hall 40, Lowell House 48 m).
Footprints: Douglas-Peucker or Visvalingam-Whyatt (whichever has the higher raster IoU vs the full OSM outline) to
<= 16 points, integer metres (0.5 m under 40 m); `meta.footprint_iou_vs_osm` is that IoU (mean 0.966).
OSM holes (courtyards) are not in the prompt; `courtyard_inset_m` expresses them.

## Splits (no leakage)

- Every key that is `meta.building_key` in `train-v1/val.jsonl` or `test.jsonl` is held out (checked in code;
  `brandenburg` == `brandenburg-gate`, recorded under the v1 key). The v1 assignment is kept:
  **val real** = flatiron, hagia-sophia, transamerica, washington; **test real** = chrysler, gherkin, pisa, taj-mahal,
  willis, brandenburg(-gate). The other v1 held-out landmarks (jin-mao, bank-of-china, pantheon, turning-torso) have
  no OSM footprint in the buildings files and are absent. Held-out footprints are never augmented.
- `heldout-real.jsonl` = all 10 held-out real buildings x 3 phrasings (val + test real rows), the real-building
  evaluation set; the teacher spec is the reference completion.
- val/test also carry 40 procedural rows each (fresh synthetic plans).
- Held-out teacher rows are kept whatever the gate says (they are references; `meta.gate` records the result).

## Gate (every unique completion compiled)

`tools/gate.py`: write `{name, height_m, footprint_m, spec}`, run `node src/compiler/js/run.js pipeline --spec-input F
--target 600`, then `model_evaluation.geometry` (the evaluator's metrics). **pass** = compiled, valid, pieces > 0,
shape IoU vs the input footprint >= 0.85, |aspect error| <= 20%.
Some real plans cannot reach 0.85 at 600 pieces at all (thin, tall or curved outlines: a plain full-footprint prism
scores 0.65-0.84 on them). For those footprints the bar is relative: **pass_relative** = IoU >= baseline IoU - 0.05
(and the same validity/aspect bars), the baseline being that plain prism (`stats.json: baseline_iou`). Train keeps
pass + pass_relative; gate counts per split/source are in `stats.json` (`gate`), and the failures in `work/failures.json`.

## Counts (this build)

| split | teacher (real) | augmented real footprint | procedural | total |
|---|---|---|---|---|
| train | 462 (77 buildings x 3 phrasings x 2 copies) | 1,089 (84 footprints) | 344 (18.2%) | 1,895 |
| val | 12 (4 buildings x 3) | 0 | 35 | 47 |
| test | 18 (6 buildings x 3) | 0 | 34 | 52 |
| heldout-real | 30 (val + test real) | | | 30 |

Train shares: teacher 24.4%, augmented 57.5%, procedural 18.2%.
Real train buildings: 76 of the 77 train-split OSM buildings + `aqua-chicago` (teacher spec, from the 20261101-buildings-rest
OSM snapshot, partial at build time). `432-park` failed the gate (IoU 0.81 vs a 0.92 prism ceiling; the faithful
28 m shaft on a 54 m lot) and is in train only through its augmented designs. Seven more snapshot buildings
(bt-tower, colpatria, heron-tower, lloyds, one-canada-square, palacio-salvo, walkie-talkie) got augmented designs only.

Gate (unique candidates per row): train teacher 420 pass / 42 pass_relative / 6 fail; augmented 1,024 / 65 / 186;
procedural 344 / 0 / 76 (train procedural is all that passed; the 30% cap did not bind); val teacher 12/12 pass;
test teacher 15 pass + 3 pass_relative (chrysler, IoU 0.84 vs a 0.85 bar). Failures are mostly courtyard and
twisted designs whose hollow / rotated plan cannot match a filled OSM outline at IoU 0.85.

Tokens (Qwen2.5-Coder-0.5B tokenizer): completion median 108-146, p95 ~245-285, max 293 (tower-heavy specs);
prompt median 126-173, max 251; prompt + completion max 513.

## Rebuild

```
cd docs/milestone3/data/spec-v3/tools
python3 build_v3.py --extra-buildings <osm snapshot buildings.jsonl>   # candidates -> work/
python3 gate.py --jobs 6                                              # compiles via src/compiler/js/run.js --spec-input
<python with transformers> finalize.py                                # splits, heldout-real, stats.json
```
`work/gate.jsonl` caches results by (footprint, height, completion), so reruns only compile new candidates.
