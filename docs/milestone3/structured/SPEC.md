# BrickSpec v1: the structured output of the small model

Why: free-form JS made the 0.5B student invent geometry (and copy numbers into the wrong slots), so it produced
valid-but-wrong boxes. In BrickSpec the **real footprint is an input**, never generated; the student only decides the
vertical structure and character in a short JSON, and a deterministic expander turns it into a massing program that
the existing compiler builds. Shape match is then bounded by how well tiers/roof are chosen, not by inventing a plan.

## Student input (the prompt)

```
Building: Empire State Building, New York (type: tower)
Height: 381 m (roof), 443 m (tip)
Footprint (local metres, x east, z south, simplified): [[0,0],[129,0],[129,57],[0,57]]
Description: <= 60 words from Wikipedia: setbacks, crown, materials...
Write the BrickSpec JSON.
```
The footprint polygon (<= 16 points, from OSM `footprint_m`, simplified) and height come from the buildings dataset.

## Student output (the completion): JSON only

```json
{
  "tiers": [
    {"top_m": 25, "inset_m": 0},
    {"top_m": 85, "inset_m": 8},
    {"top_m": 320, "scale": 0.45},
    {"top_m": 381, "scale": 0.25}
  ],
  "roof": {"type": "spire", "height_m": 62, "scale": 0.08},
  "twist_deg": 0,
  "taper_top": 0,
  "courtyard_inset_m": 0,
  "towers": [],
  "colours": {"wall": "tan", "trim": "white", "roof": "lightgray", "base": "darkgray", "glass": "transblack"},
  "bands_every_m": 0
}
```

Fields (all but `tiers` optional; unknown fields are an error):
- `tiers`: ordered from the ground; each tier is the footprint shrunk either by `inset_m` (metres, polygon offset)
  or by `scale` (about the footprint centroid, 0 < scale <= 1), from the previous tier's top to `top_m`.
  `top_m` strictly increasing; the last tier's top + roof height should be about the total height.
- `roof`: `{type: flat|pyramid|hip|dome|spire|cone, height_m, scale}`: shape on top of the last tier, `scale` its
  base relative to the last tier.
- `twist_deg`: total rotation from bottom to top (twisting towers), applied per tier about the centroid.
- `taper_top`: 0..0.9, continuous linear shrink of the top tier (tapering shafts).
- `courtyard_inset_m`: > 0 hollows the base tiers keeping a ring of this width (courtyard blocks, cloisters).
- `towers`: `[{u, v, r_m, height_m, roof: spire|dome|cone|flat}]`, `u, v` in 0..1 of the footprint's bounding box
  (corner minarets, turrets, flanking towers).
- `colours`: Brick Studio / massing colour names (`white, lightgray, darkgray, black, tan, darktan, reddishbrown,
  darkred, red, sandgreen, darkgreen, green, darkblue, blue, mediumblue, transblack, transclear, pearlgold`...),
  mapped to LDraw codes by the expander.
- `bands_every_m`: horizontal trim bands every N metres (0 = none).

## Expander and compiler

```
compiler pipeline --spec-input esb.json [--target 600] [--version 0|0.3] --run-id R     # src/compiler
node src/compiler/js/spec.js esb.json                                                  # validate + expansion summary only
```
The input file is `{name, city?, height_m, footprint_m, spec}` (`spec` is the BrickSpec object, or its JSON text so
a parse error is reported like a schema error). The key is the file name without `.spec.json` / `.json`.
`src/compiler/js/spec.js` validates the spec, expands it into a massing program entry (site, scheme, facade, build)
and the usual compile / validate / export runs; outputs are the same as `--program` plus
`outputs/<R>/<key>/brickspec.json` (site, placement shift, per-tier method and area, warnings). Schema errors stop
the compile with exit 1 and **every** problem listed (`compiler: BrickSpec errors in esb.json:` then one line each).
Example: `src/compiler/js/examples/esb.spec.json`. Tests: `src/compiler/tests/test_spec.py`.

### Implementation details (tightened from the first draft)

- **Tiers** are always relative to the ground footprint (not to the tier below). A tier gives `inset_m` **or**
  `scale`, not both; neither = the full footprint. At most 12 tiers. `top_m` > 0 and strictly increasing.
- **Inset** is an exact inward polygon offset (mitered corners; an edge that shrinks to nothing is removed and its
  neighbours re-intersected, the straight-skeleton edge event). If the inset collapses or splits the polygon (e.g. a
  U whose base is thinner than 2 x inset) the tier falls back to a centroid scale `max(0.05, 1 - 2 inset / min side)`
  and a warning is printed. Centroid = the polygon's area centroid.
- **roof** defaults: `type` flat; `scale` 1 (spire 0.1); `height_m` flat 0, pyramid 0.4 x, hip 0.35 x, dome 0.5 x,
  cone 1.0 x the roof base's short side, spire 0.15 x the tiers' top. `flat` with `height_m` > 0 is a penthouse
  block (the scaled last tier). `hip` = inward offsets of the roof base rising to the ridge; `dome` = elliptical
  profile; `pyramid`/`spire` = the base shrinking to a point; `cone` = a circle inscribed in the base.
  Pointed roofs (pyramid, spire, cone) and tower spires/cones end in a one-stud mast up to their tip, so a thin
  spire keeps the building's height at coarse scales.
- **twist_deg** is continuous: rotation `twist_deg x y / top_of_tiers` about the footprint centroid (roof keeps the
  top angle). |twist_deg| <= 360. Towers do not twist.
- **taper_top** shrinks the last tier linearly from 1 at its bottom to `1 - taper_top` at its top; the roof sits on
  the tapered top.
- **courtyard_inset_m** hollows every tier (ring of that width inside the tier's own outline; a tier too small for
  the ring stays solid, with a warning) and flat / pyramid / hip roofs (ring roofs); domes, spires and cones stay solid.
- **towers**: at most 8; `roof` defaults to flat; optional `roof_height_m` (default dome r, cone 2r, spire 4r, flat 0);
  shafts are round, from the ground to `height_m`, roof above. The site grows to contain towers that overhang the
  footprint's bounding box.
- **colours**: roles `wall, trim, roof, base, glass`; names are matched case-, space-, `-`- and `_`-insensitively,
  with aliases (`grey`, `lightbluishgray`, `concrete`, `steel`, `glass`, `gold`, ...); a known LDraw code (integer) is
  also accepted. Defaults: wall lightgray 71, trim white 15, roof darkgray 72, base darkgray 72, no glass.
  Added names: yellow 14, orange 25. Roof region (above the tiers, tower roofs) is painted the roof colour.
- **bands_every_m**: 0 (none) or >= 1.
- The footprint must be a simple polygon (3..256 points, area >= 1 m2); a self-intersecting footprint is an error.
- A warning (not an error) when tiers top + roof height differs from `height_m` by more than 25%.

## Scoring (shape first)

`src/model-evaluation` (report.md and compare.md list these in this order):
1. **shape IoU** of the model footprint vs OSM (scale-invariant), 2. **aspect-ratio error**, 3. **silhouette**:
   the building's height in 10 equal bands, each band's mean footprint area normalised by the largest band, mean
   absolute difference vs the reference massing (pipeline mode: the split's gold completion compiled the same way),
   4. valid, 5. **non-empty** (pieces > 0 is required for "valid" everywhere: model-evaluation, trainer.infer,
   trainer.before_after).

Pipeline mode (`model-evaluation --data-dir D evaluate --dataset V --run-name R`) accepts BrickSpec completions:
each is wrapped with the row's `meta.footprint_m` / `meta.height_m` / `meta.name` (else the buildings spec entry
for `meta.building_key`) into `eval/<split>/programs/<key>.json` and compiled with `--spec-input`. Rows whose meta
carries footprint and height are also their own ground truth when no buildings.jsonl entry exists.

## Best-of-N (`src/model-training/trainer/best_of_n.py`)

Sample N completions per prompt (`--n`, `--temperature`, `--top-p`, batched), compile each (BrickSpec or JS), score
`shape_iou - 0.5 min(1, |aspect/spec - 1|) - 0.5 silhouette_error (+ 0.01 validator score / 100)`, with
-inf for anything that fails to compile, fails validation or is empty; keep the best. `--predictions` writes the
{id, completion} file for pipeline-mode evaluation.
