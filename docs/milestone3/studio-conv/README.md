# BrickSpec -> Brick Studio (workstream ST)

The student writes BrickSpec JSON (docs/milestone3/structured/SPEC.md). Until now that JSON was expanded by
`js/spec.js` into the crude **massing** engine (grey tiled voxels), which is why student outputs looked bad even when
the JSON was right. `src/compiler/js/spec_studio.js` converts the same JSON into a **Brick Studio design program** and
builds it with the real Brick Studio engine:

```
compiler pipeline --engine studio --spec-input esb.json --run-id R     # model.json, validation.json, .ldr, parts, program.js
node src/compiler/js/spec_studio.js esb.json --out esb.js               # just the program (+ a JSON summary)
```

Judged **by eye on real Brick Studio renders** (studio/tools/shot.js through the render queue, one Chrome at a time),
not by the score.

- `gallery-teacher.png`: 17 teacher specs (the 10 held-out landmarks, Eiffel, ESB, Petronas, Taipei 101, Burj,
  Arc, CCTV): massing engine render | Brick Studio render of the converted spec | the hand-written gallery program
  where one exists.
- `gallery-student-r4.png`: the round-4 student's completions (best-of-8, held-out #p0 prompts) through the same converter.
- `programs/`: the 27 generated studio programs (self-contained; they also load in the Brick Studio app).
  `stats.jsonl`: pieces, errors, scale, style per model.
- `tools/`: `make_inputs.py` (inputs from the dataset), `convert_all.js`, `serve.js` (overlay server, studio read-only),
  `render_all.js` (one render at a time, RENDER_SLOTS=1), `make_gallery.py`.

## Mapping

| BrickSpec | Brick Studio |
|---|---|
| footprint + tiers / masses / bridges / towers / lean / twist / taper / openings / roofs | the exact solid that `spec.js` expands (same code, nothing dropped), voxelised on the stud x plate grid. Scale chosen per building (1 stud = 0.9 m Brandenburg .. 8.3 m Burj; 1 plate = 0.4 stud, true proportion) and searched with the studio compiler so the model lands at 2,000-4,000 pieces incl. setting |
| footprint drawn at an angle (Manhattan, Eiffel) | grid turned to the footprint's minimum-area box, so faces run along stud rows |
| every tier face | gallery skin after `programs/esb.js stage()` and `petronas.js`: faces split into runs, piers at the run ends and every bay, recessed glass strips one stud in with a spandrel every 4-plate storey, dark core behind, ~5% lit panes; ribbon glazing on curved / diagonal faces; lit lobby storey; an entrance with a gold lintel on the longest south face |
| tier tops (real setbacks, not one-stud lean / taper steps) | trim head course + a one-plate cornice ledge projecting one stud |
| `bands_every_m` | trim courses |
| roof regions | roof colour; `hip` / `pyramid` on a rectangular top -> real 45-degree slopes (`B.hip`); pointed / domed roofs get a gold finial |
| `colours` | studio colour names (tan -> warmtan on stone, glass walls -> transparent glass with silver mullions) |
| openings | the spec's arch / rect cuts (in the solid); cells over them merged into spanning parts |
| setting | skirted base; plaza (paving), park (grass, tan apron), street (asphalt, lane dashes, kerb, cars) + lamps, sturdy lollipop trees outside the building's box, flower beds, figures |
| v3 `facade`, `setting`, `crown` | see SPEC.md "BrickSpec v3 style fields"; inferred when absent |

Structural repair: an overhang takes the colour of the held neighbour it hangs from (chained up to 6 studs) so the
packer merges it into a spanning part; parts the packer still leaves unconnected are propped (gap under them filled)
or dropped (<= 4% of cells), and 3 nearby scales are tried, keeping the best. B.weather is not used (its recoloured
cells split those merges).

## Results (teacher specs; all renders in gallery-teacher.png)

Pieces 1,607-3,325; 15 of 17 valid (0 errors); Taipei 101 has 1 unconnected plate, Eiffel 61.

| Building | Verdict (honest, by eye) |
|---|---|
| Empire State | **Good.** Reads as ESB: warm stone setbacks, recessed window strips, white cornices at every setback, mast + finial, street with cabs. Gallery original is clearly richer (channel, crown, mast detail, lit shopfronts). |
| Willis | **Good.** Black bundled-tube setbacks with lit windows and twin antennas; close to the gallery's silhouette and colour, plainer facade. |
| Burj Khalifa | **OK.** Stepped silver spire, recognisable silhouette; the gallery's Y-plan wings and fins are missing (the spec has no Y). |
| Petronas | **OK.** Twin silver stepped towers with skybridge and spires; facets/fins of the gallery missing; lobes become a square-ish octagon. |
| Taipei 101 | **Weak-OK.** Tall green glass shaft with tiers; the flared pagoda segments are just straight tiers (spec cannot say "flare"). |
| CCTV | **OK.** The leaning loop with both bridges reads; plain grey metal facade, no diagonal grid. |
| Chrysler | **OK.** Grey setbacks, spire, finial; no sunburst crown (spec cannot express it). |
| Transamerica | **OK.** White stepped pyramid with spire; wings missing. |
| Flatiron | **Good.** Triangular stone wedge with punched grid windows, cornice, plaza. |
| Washington | **Good.** Plain white obelisk with pyramidion on a street base; gallery has the Mall setting. Below the piece window (1,607) because it is thin. |
| Gherkin | **OK.** Blue glass bullet with ribbon bands; no diagrid spiral. |
| Brandenburg Gate | **Good.** Columns (from the 5 rect openings) under a cornice and attic, park. |
| Arc de Triomphe | **OK.** Stone block with the arch through it and a cornice; plain faces (no reliefs, attic detail). |
| Taj Mahal | **OK.** White platform, stepped dome with finial, four minarets, park. Dome is stepped voxels, not smooth. |
| Hagia Sophia | **OK.** Brown brick mass with a grey dome and four minarets; facade is generic grid windows. |
| Pisa | **Weak.** White leaning cylinder, but the lean shows as jagged one-stud steps and there are no arcade galleries. |
| Eiffel | **Weak-OK.** The silhouette (four legs, arches, platforms, tapered shaft, finial) is right, but it is a solid brown "brick" tower with window strips, not a lattice, and 61 parts stay unconnected. Needs `facade.material: metal`, a lattice window type. |

Overall: the studio conversion is a big step over the massing engine for every building (real facades, cornices,
settings, colours), and the shape is exactly the spec's. It is **not Opus / gallery calibre**: the gallery programs
carry building-specific features (ESB's channel, Petronas' star plan with fins, Taipei's flared segments, CCTV's
diagrid, Arc reliefs) that a generic skin cannot invent and the JSON cannot say. Roughly: "decent LEGO Architecture
set of the massing", about half to two thirds of the way from massing to gallery.

## Results (student round 4, gallery-student-r4.png)

The converter makes the student's specs look much better than the massing renders, but it cannot fix wrong
structure: Washington becomes a glass skyscraper (the student wrote a single flat tier with wall `transclear`),
Brandenburg a white box (no openings), Taj Mahal a box with one minaret (no dome), Pisa no lean, Gherkin a stepped
spire on a drum instead of a bullet. Chrysler, Willis, Flatiron and Transamerica come out as plausible buildings.
Pisa and Transamerica have 1 error entry (unconnected parts). So the bottleneck for the student is now the
**content** of its JSON, not the renderer.

## What the JSON can / cannot express

Can: footprint (given), setbacks, twin/triple masses, bridges, towers, lean, twist, taper, passages and arches,
domes / spires / pyramids / hips / ogives / shells, a colour scheme, and now facade type, material, bay, setting, crown.
Cannot: plan shapes other than the footprint scaled/inset (Y-plan, star, flares, overhangs that grow outward),
diagonal grids and lattices, sculptural detail (reliefs, sunburst crowns, statues), smooth curved roofs (domes are
stepped voxels), per-tier facade changes, a site context (the Mall, KLCC Park).

## Extra fields that would help most

1. **Per-tier `facade` / colour overrides** (a lit crown, a glass top on a stone base): cheap, high visual payoff.
2. **`facade.windows: lattice | diagrid`** for Eiffel, CCTV, Gherkin, Hearst: the converter can draw both.
3. **Tier `flare` / `grow`** (a tier wider at its top than its bottom) for Taipei 101 and pagodas.
4. **Plan shape per mass** (`star`, `y`, `cross`) for Burj, Petronas, Willis-style bundles.
5. **`arcade`** (colonnade galleries per tier) for Pisa, Colosseum, cloisters.
6. Smooth domes / cones via studio parts (dome 2x2 / round bricks) when the radius is small.

## Reproduce

```
python3 docs/milestone3/studio-conv/tools/make_inputs.py /tmp/sc-in
node docs/milestone3/studio-conv/tools/convert_all.js /tmp/sc-in/teacher /tmp/sc-progs
node docs/milestone3/studio-conv/tools/convert_all.js /tmp/sc-in/student /tmp/sc-progs s-     # then copy into /tmp/sc-progs
STUDIO=../studio PROG=/tmp/sc-progs PORT=8802 node docs/milestone3/studio-conv/tools/serve.js &
STUDIO=../studio node docs/milestone3/studio-conv/tools/render_all.js /tmp/sc-progs /tmp/sc-shots   # one Chrome at a time
# massing renders: run.js pipeline --spec-input F --target 2500, then trainer.render model (no browser)
python3 docs/milestone3/studio-conv/tools/make_gallery.py /tmp/sc-shots /tmp/sc-mshots stats.jsonl gallery-teacher.png
```
Tests: `src/compiler/tests/test_spec_studio.py` (6 specs compile valid through `--engine studio --spec-input`, style
field validation, massing unchanged by style fields).
