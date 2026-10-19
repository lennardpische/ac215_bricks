# BrickedUp geometry encoding

## Why the old encoding failed

The first prototype hardcoded a single front silhouette and extruded it 7 studs deep.
That loses the third dimension entirely. Voxel lists and brick lists are also the wrong
level: an LLM cannot hold thousands of placements, and a 1-token error anywhere breaks
the model.

## Principle

The LLM writes a **massing program** in the vocabulary architects use. A deterministic
compiler turns it into voxels, then bricks. The LLM never touches bricks.

Three levels, each compiled by code, never by the model:

    massing program (meters, named parts, relations)
      -> solid geometry (implicit function: is (x,z,y) inside?)
      -> stud/plate voxel grid at a chosen scale
      -> brick tiling -> validation -> repair -> LDraw

## The massing program

Units are **meters in the real world**. A separate `scale` picks studs-per-meter, so the
same program produces a 300-piece desk model or a 3,000-piece display model.

### Primitives

| op       | meaning                                                       | one-line example |
|----------|---------------------------------------------------------------|------------------|
| `prism`  | extrude a 2D plan polygon from `y0` up by `height`            | rectangular or L-shaped tower |
| `shear`  | (modifier on prism) offset per meter of height along x and z  | a 6-degree lean is `dx = tan(6deg)` |
| `taper`  | (modifier) scale the footprint with height                    | setbacks, pyramids |
| `loft`   | blend between two plan polygons at two heights                | twisted or flared towers |
| `sweep`  | drag a rectangular section along a 3D polyline                | bridges, sky lobbies, cantilevers |
| `subtract` | boolean cut                                                 | courtyards, arches, notches |
| `repeat` | copy a part along a vector N times                           | floors, bays, colonnades |
| `mirror` | reflect across a plane                                        | symmetric wings |

### Plan polygons

Footprints are 2D polygons in plan. Helpers: `rect`, `L`, `U`, `ring`, `polygon(points)`.
For real buildings the footprint can be pulled from OpenStreetMap building outlines, which
removes the single hardest thing for a model to guess.

### Relations instead of coordinates

Parts expose anchors: `towerA.top.center`, `podium.top`, `towerB.face.north`. A sweep path
can reference anchors, so "join the top of A to the top of B through the NE corner" is one
line and stays correct when a lean angle changes. The compiler resolves anchors.

### Surface tags (later)

Faces can carry `facade: {pattern, primary_color, accent_color}`. The tiler maps these to
tile colors. Geometry and appearance stay separate.

## CCTV Headquarters as a program

Published dimensions: ~160 x 160 m site, towers 234 m and 210 m, ~6 degree lean in two
axes, 13-storey overhang (~56 m), ~75 m cantilever. Tower A at NW, tower B at SE.

    podium   = prism( L along west+south edges, arm 160, thickness 45 ; y0 0, height 40 )
    towerA   = prism( rect(0,0,45,45),      height 234, shear(+tan6, +tan6) )   # leans toward B
    towerB   = prism( rect(115,115,45,45),  height 210, shear(-tan6, -tan6) )   # leans toward A
    overhang = sweep( section 45x45x56, path towerA.top -> corner(towerB.x, towerA.z) -> towerB.top ; y0 178 )
    model    = union(podium, towerA, towerB, overhang)

The production version lives in `src/massing.js` (`BUILDINGS.cctv`), alongside the CITIC Tower program, which uses `profiledTower` (plan width as a smooth function of height). `scripts/massing-spike.js` is the original standalone spike and prints plan and elevation views:

    node scripts/massing-spike.js 4      # 1:500, 44x44 studs, 49 layers, ~3,300 bricks
    node scripts/massing-spike.js 6.4    # 1:800, 29x29 studs, 31 layers,   ~800 bricks

## Why this encoding suits an LLM harness

1. Small programs. The whole CCTV loop is five lines. Edits are one number.
2. Same vocabulary as the sources. Wikipedia, drawings, and OSM give heights, footprints,
   angles, and spans. The model transcribes rather than invents.
3. Errors are legible. A wrong podium orientation shows up as a disconnected tower in the
   ground-floor plan view. Both a human and a VLM can read that ASCII or rendered ortho view.
4. Multi-view checking is natural. Compile once, render plan, north, east elevations as
   orthographic images, compare against reference photos side by side.
5. Scale is decoupled. Fit a piece budget by changing one number after the geometry is right.
6. Escape hatch. `import_mesh(file)` voxelizes an external model when a building is too
   irregular for primitives, while still flowing through the same compiler and validator.

## Compiler notes

- Sample at stud centers and brick-layer centers. For thin walls also test corners and take
  a per-part "inclusive" or "conservative" policy to avoid dropouts.
- Leans produce fractional offsets per layer. Quantize with error diffusion so a 6-degree
  lean is a smooth staircase, not a burst of jumps.
- Every part becomes a labelled region in the voxel grid. The tiler can then stagger seams
  within a part and force overlap across part boundaries, which is where models break.
- Structural reinforcement (plates, Technic spine through the cantilever) is a compiler
  pass on labelled regions, not something the LLM plans.

## Detail layer (implemented 2026-09-17)

The envelope is sampled per plate, and a stack of deterministic passes turns it into parts:
tiles on tops, bricks where three plates are free, plates elsewhere, slopes on one-stud steps,
Technic bricks with pins inside tagged `spines`, 1x1 round bricks on convex corners of `rounded`
buildings. Each pass is a rule on labelled geometry, so the validator still owns correctness.

Program tags that drive the passes:

    rounded: true                                   # CITIC, Shanghai
    spines: [{ axis: "x", y0, y1, footprint }]     # CCTV overhang legs, Petronas skybridge

Colour is decided per exposed stud cell; interior cells are wildcards. A part may only cover
cells of one colour, so patterns split parts at colour boundaries the way real sets do.

## Program files (the LLM's output, Milestone 3)

A program file is one building, written as a CommonJS module, passed with
`compiler compile --program <file>` (or `pipeline --program <file>`). The file name (without `.js`)
becomes the building key, so outputs land in `/data/outputs/<run-id>/<file-name>/`.

The module exports either the building entry itself or a function `(api) => entry`, where `api` is
`massing.js` and `api.primitives` holds `prism, profiledTower, twistedTower, frustum, stages, sweep,
union, subtract, cylinder, dome, rect, chamferedSquare, roundedTriangle, polygonOf, starPlan, profile`.
An entry has the same fields as a `BUILDINGS` entry in `massing.js`:

| field | required | meaning |
|---|---|---|
| `name`, `city` | yes | shown in metrics.csv and the app |
| `site` | yes | `{ width, depth, height }` in metres, the bounding box the scale search fits to the piece budget |
| `build()` | yes | returns one solid (a primitive or `union`/`subtract` of them), in metres |
| `scheme` | yes | LDraw colour codes: `{ wall, trim, roof, base, glass, override? }` |
| `facade(b, ctx)` | yes | per-brick colour: returns an LDraw colour code (`b.layer`, `b.interior`, ...); bands and patterns go here |
| `rounded`, `spines` | no | detail-pass tags (see "Detail layer") |

Rules for generated programs: no `require` of anything except what `api` provides, no file or network
access, and the whole building in metres (the compiler picks the scale). A complete example is
`js/examples/stepped-tower.js`; `tests/test_smoke.py` compiles it.
