# BrickSpec (v1 + v2): the structured output of the small model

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

## BrickSpec v2 (additions; every v1 spec is a v2 spec and expands identically)

Added only for landmarks that v1 could not draw recognisably (visual review: Petronas, Marina Bay Sands,
Brandenburg Gate, Eiffel, Pisa, Gherkin, CCTV, Arc de Triomphe). Example (Petronas):

```json
{"tiers": [{"top_m": 12, "scale": 1}],
 "masses": [{"part": [0, 0.42], "tiers": [{"top_m": 175, "scale": 0.9}, {"top_m": 400, "scale": 0.4}], "roof": {"type": "spire", "height_m": 52, "scale": 0.3}},
            {"part": [0.58, 1], "tiers": [{"top_m": 175, "scale": 0.9}, {"top_m": 400, "scale": 0.4}], "roof": {"type": "spire", "height_m": 52, "scale": 0.3}}],
 "bridges": [{"from": 0, "to": 1, "at_m": 170, "height_m": 9, "width_m": 6}],
 "colours": {"wall": "lightgray", "roof": "lightgray"}}
```

- `masses` (<= 6): independent tier-stacks on the site, each a full body with its own sub-footprint and its own
  `tiers` (required), `roof`, `twist_deg`, `taper_top`, `courtyard_inset_m`, `lean_deg`, `lean_dir_deg`, `openings`.
  The sub-footprint is exactly one of:
  `part: [f0, f1]` the strip of the real footprint between fractions f0 < f1 of its long (principal) axis, clipped to
  the footprint (twin / triple towers on one plot); `rect: [u0, v0, u1, v1]` and `circle: [u, v, r_m]` in fractions
  of the footprint's bounding box (-1..2, so a mass may stand beside the plot); `poly: [[x, z], ...]` (3..32 points,
  metres in the footprint's local frame, min corner 0,0). Tiers scale/inset relative to the mass's own sub-footprint.
  With `masses`, the top-level `tiers` become optional (a podium on the whole footprint when given). The site grows
  to contain every mass.
- `bridges` (<= 4): `{from, to, at_m, height_m, width_m, extend_m?}`: a box between the ground centroids of masses
  `from` and `to` (0-based indexes into `masses`), from `at_m` up by `height_m`, `width_m` wide, extended
  `extend_m` (default 0) past both ends (skybridge; Marina Bay's SkyPark deck with `extend_m` cantilevers; CCTV's
  base and top links).
- `lean_deg` (0..30) + `lean_dir_deg` (compass bearing the top moves toward: 0 north, 90 east, 180 south,
  270 west): the body is sheared, the top shifted by `height x tan(lean)` (Pisa: 4-5.5 deg, 180). Pointed-roof masts
  follow the lean; the site grows to contain it.
- `openings` (<= 4): `{face, count, width_m, height_m, kind}`, passages cut right through the body from the ground:
  `face` n/s = north-south passages spread east-west, e/w = east-west passages spread north-south, ne/sw and nw/se =
  diagonal passages (for footprints rotated 45 deg, e.g. Eiffel's legs). `count` 1..12 (default 1), evenly spaced
  with equal piers between them and at both ends (if they do not fit, the width is reduced with a warning);
  `kind` arch (default: straight jambs, semicircular head of radius width/2, apex at `height_m`) or rect.
  Brandenburg: `{"face": "e", "count": 5, "width_m": 4.5, "height_m": 13, "kind": "rect"}`; Eiffel: one ne and one
  nw arch on the tapered body leave four legs.
- roof types `ogive` and `shell`:
  `ogive` = tangent-ogive profile (bullet / Gherkin): radius 1 at the base to 0 at `height_m`, a small rounded cap;
  a squat ogive (height < base half-width) is a dome. Default height 1.5 x the base's short side.
  `shell` = `count` (1..6, default 3) sail shells along the bearing `dir_deg` (default 0 = mouths face north), each
  ridge falling linearly from its tall mouth to the back with a pointed-arch section, overlapping (step 0.75 shell
  length), each next one 0.8 x as tall. `count` and `dir_deg` are only allowed on shells. Default height 0.6 x the
  short side.
- Validation stays strict: unknown fields (with suggestions such as `lean` -> `lean_deg`), exactly one sub-footprint
  per mass, bridge indexes in range, counts and ranges are errors, all listed at once.
- `brickspec.json` gains `masses` (tiers, top, sub-footprint per mass). A height warning compares the tallest
  mass / bridge with `height_m` when masses are used.
- Known limit (visual review): `shell` still reads as a white heap at 600 pieces (Sydney Opera House stays out of
  the teacher set); `lean` shows as a few one-stud steps on small towers at 600 pieces.

## BrickSpec v3 style fields (optional; every v2 spec is a v3 spec)

Read only by the Brick Studio converter (`src/compiler/js/spec_studio.js`, `compiler pipeline --engine studio
--spec-input FILE`, docs/milestone3/studio-conv/README.md). The massing expander validates them and otherwise
ignores them (same model with or without). Absent fields are inferred from the colours and the height.

```json
{"facade": {"windows": "tall", "bays_m": 9, "material": "stone"}, "setting": "street", "crown": "finial"}
```

- `facade.windows`: `grid` (punched windows, 2 plates of glass per 4-plate storey) | `tall` (continuous recessed
  strips between piers, spandrel every storey: ESB) | `arched` (tall narrow recesses with a keystone course) |
  `ribbon` (flush glass bands with a spandrel every storey: curtain walls, Petronas) | `none` (solid masonry:
  monuments, obelisks). Default: glass walls ribbon; stone under 80 m or under 25 m across none; >= 100 m tall; else grid.
- `facade.bays_m` (1..60): pier spacing in metres (default 3 studs at any scale).
- `facade.material`: `brick` (masonry-profile bricks, white sills) | `stone` (tan reads as warmtan) | `glass` |
  `concrete` | `metal` (silver spandrels). Default from the wall colour.
- `setting`: `plaza` | `park` | `street` | `none`. Default: street for towers >= 100 m, park for low or very large
  footprints, else plaza.
- `crown`: `none` | `lantern` (lit drum + dome on the top deck) | `clock` (clock faces on the top tier) | `finial`
  (gold finial on the highest point; default for pointed / domed roofs) | `crenellation` (merlons round the top deck).
- Errors are listed with the rest (`facade.windows must be one of ...`, `unknown field "bay"`, `spec.setting must be one of ...`).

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
{id, completion} file for pipeline-mode evaluation. `--batch-size` (prompts per generate call, each returning N
sequences) defaults to 2.

Keyword rerank (`--keyword-weight`, default 1.0, 0 disables; `keyword_bonus(prompt, completion)`): keywords in the
prompt's Description / building name / type each require a BrickSpec feature, +0.15 when the candidate has it,
-0.3 when it does not (x weight, usable candidates only, JS programs exempt): three/triple towers -> >= 3 `masses`,
twin / two towers -> >= 2 `masses` (that many `towers` entries is partial, 0); bridge / skybridge -> `bridges`;
leaning -> `lean_deg` > 0; arch / gate(way) / colonnade / passage -> `openings`; dome / cupola -> dome or ogive
roof; bullet / egg / gherkin / ogive -> ogive roof; spire -> spire roof; twist -> `twist_deg` != 0; courtyard ->
`courtyard_inset_m` > 0; minaret / turret -> `towers`. Roofs and body fields count at the top level or on any mass
(roofs also on towers). Each candidate records `keyword_bonus` and the matched `keywords`.
