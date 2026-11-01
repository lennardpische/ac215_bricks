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

`compiler pipeline --spec-json FILE.json --footprint FILE.footprint.json` (or a combined input file
`{name, height_m, footprint_m, spec}`) -> expander (`src/compiler/js/spec.js`) -> a massing program -> the usual
compile / validate / export. The expander validates the JSON (schema errors are returned like compile errors).

## Scoring (shape first)

1. **shape IoU** of the model footprint vs OSM (scale-invariant), 2. **aspect-ratio error**, 3. **silhouette**:
   per-height-band area profile vs the teacher spec's profile (where a teacher spec exists), 4. valid,
   5. **non-empty** (pieces > 0 is required for "valid").
