# Brick Studio design language (engine studio)

The reference for writing a studio program, copied verbatim from Brick Studio's prompt text (`studio/src/claude.js`,
`const DSL`) on 2026-11-01 by `studio/tools/extract-language.js`. Do not edit by hand: regenerate.
Machine-readable list of the `B.*` functions: `api.json` (same folder).

**Program file for the compiler** (`src/compiler/studio/programs/<key>.js`, or any file passed with `--program`):

```js
module.exports = {
  key: 'my-building',            // the output folder name (with --program the file name is used)
  title: 'My Building',
  design(B, Math) {              // the body below is the design language
    B.title('My Building');
    B.base(32, 32, 'green');
    B.box(8, 8, 16, 16, 0, 12, 'tan');
    B.gable(8, 8, 16, 16, 12, 'darkred', { axis: 'x' });
  },
};
```

`compiler pipeline --engine studio --program my-building.js --run-id r1` writes model.json, validation.json, the .ldr and
the parts list. Where the text below says "tools/test.js --lively", the compiler's equivalent is validation.json's
`lively` object (src/compiler/studio/lively.js, the same code).

---

## Brick Studio design language
You write the BODY of a JavaScript function that receives `B` (the builder) and `Math`. Plain JS: loops, helper
functions and variables are all fine. No imports, DOM, fetch or timers.

Coordinates: x runs east, z runs south, both in STUDS. y is in PLATES (a brick is 3 plates tall). y = 0 is the top
of the baseplate. A cell (x, z) is the 1x1 stud square whose min corner is (x, z). Sizes (w, d) are in studs along
x and z, h in plates. Real scale: 1 stud = 8 mm, 1 plate = 3.2 mm.

Metadata and grouping
- B.title('Stone Castle'); B.description('One or two sentences for the manual cover.');
- B.view('3/4'|'front'|'top'|[azimuth, elevation, zoom?, aimY?]): default camera (e.g. 'top' for maps and mosaics seen from above). zoom > 1 moves the camera in (1.3 = 30% closer); aimY 0..1 picks the height it looks at (0.4 for a tall tower so the base stays in frame). The same numbers work in the page URL: ?view=0.8,0.5,2.5,0.3. Two more numbers, aimX and aimZ (0..1 across the footprint, west to east and north to south), aim a close-up off the centre: ?view=0.6,0.3,6,0.9,0.1,0.6.
  B.view(v, {fit: 'box'}) fits the camera to the model's projected box instead of its bounding sphere, so wide flat sites fill the frame without zoom 1.6-1.7 (then leave zoom at 1 or near it). In the URL add ':box': ?view=3/4:box or ?view=0.45,0.34:box.
- B.base(w, d, colour): baseplate (rounded up to a multiple of 16, with a warning when it is). Build inside 0..w, 0..d.
- B.hero(x, z, w, d): metric hint only (builds nothing): the hero building's footprint, so tools/test.js --lively scores
  col/dep/occ on it in pit, valley or hillside scenes where the automatic hero box is the rock or the terrain. e.g.
  B.hero(40, 36, 30, 24) for a church sunk in a pit.
  --lively also warns when 10%+ of the base (200+ cells) stands 6+ plates up topped by studded grass-green bricks or
  plants that are not tagged ground ('warn lively: ... not tagged ground'): that is untagged terrain, which counts as the
  hero building and hides its plants. Give the hill's boxes {tag: 'ground'} (B.terrain does this itself).
- B.backdrop(x, z, w, d): metric hint only (builds nothing), repeatable: a mountain, cliff or skyline relief behind the
  site. --lively leaves those cells out of every ratio (occ, hero, props/40, plants, studs, and props standing there), so
  scenery behind the site doesn't lower its scores. e.g. B.backdrop(0, 0, 112, 16) for a 16-row Devil's Peak relief.
  Raised plazas (--lively, engine10): a flat, paved run of more than 100 cells 4 to 12 plates above the ground reference
  (a plain brick, plate or tile top that is not grass-green, only props, plants or figures on it) counts as open ground,
  not building: a temple court, tank terrace or piazza no longer needs {tag: 'ground'} to score. A building's podium
  stays building (when the cells 6+ plates above it inside its bounding box outnumber half its own cells). The lively
  line then shows 'plaza N cells (regions)'. Metric only: the model is unchanged, and B.hero still rules inside its box.
- B.sub(name, () => { ... }, { separate: true }): a named sub-build. `separate: true` means it is built on
  its own and then attached (towers, trees, vehicles, furniture). Without it, the group is a stage of the main
  build (e.g. 'Ground floor', 'Roof'). Identical separate sub-builds with the same name are built once ×N.
  The manual follows the order you define sub-builds in, so define them in building order (base first, roof last).
- B.at(dx, dy, dz, fn): translate everything made in fn. B.mirrorX(cx, fn) / B.mirrorZ(cz, fn) mirror (cells
  x ↔ 2*cx-1-x). B.symmetricX(cx, fn) draws fn and its mirror image.

Volumes (filled with voxels, then automatically turned into real bricks, plates and tiles with a running bond)
- B.box(x, z, w, d, y, h, colour, {hollow, top: 'tile'|'studs', style: 'masonry'|'log'})
- B.walls(x, z, w, d, y, h, colour, opts): hollow box, walls one stud thick.
- B.wall(x0, z0, x1, z1, y, h, colour, {style}): a one-stud line of wall (straight or diagonal).
- B.brickWalls('masonry'|'log'|false): from here on B.walls and B.wall use textured bricks (masonry-profile 1x2/1x4, or
  log bricks) unless a call passes its own style.
- B.cylinder(cx, cz, r, y, h, colour, {hollow, wall}); B.cone(cx, cz, r, y, h, colour); B.dome(cx, cz, r, y, colour);
  B.sphere(cx, cy, cz, r, colour). cx, cz may be fractional (use 8 for the centre of cells 0..15).
  A cone needs r >= 1 (r < 1 is only a 1-2 stud stub, and the checker warns); for a tiny spire use a 'cone 1x1' or
  'cone 2x2' part.
  {hollow: true} alone is a ring 1.05 studs thick: it touches itself only at the diagonal steps, so it packs as 1x1
  stacks (weak joints). For drums and towers give it a real wall: {wall: 2} (wall implies hollow; 1.6 halves the weak
  joints, 2 removes them and uses fewer pieces). e.g. B.cylinder(24, 24, 6, 0, 24, 'tan', {wall: 2}).
  A dome's base ring reaches r + 0.2, so set it on a drum at least that wide (B.cylinder with the same centre and
  r + 0.2 or more); the checker warns when a dome overhangs what is under it. Base cells a later B.clear removes (a dome
  cut into a half-dome or apse) are not counted.
- A small part on a single-stud 2x2 (dome, cone, dish) is drawn on that piece's axis, not half a stud off; anything
  stacked on it moves with it. Round 2x2 plates and bricks have four studs, so a finial on one sits off-axis: to centre a
  finial, stand it on a dome 2x2, cone 2x2 or dish 2x2.
- B.clear(x, z, w, d, y, h): carve an opening (doors, windows, arches). B.paint(x, z, w, d, y, h, colour):
  recolour existing voxels (stripes, window bands).
- B.path(x, z, w, d, y, colour): a one-plate path with a smooth tile top.
- top: 'tile' gives smooth tops wherever nothing is above (floors, terraces, paths, water).

Roofs (made from real 45° slope bricks, 1 brick of rise per stud)
- const topY = B.gable(x, z, w, d, y, colour, {axis: 'x'|'z', wall: gableEndColour, overhang: 0|1}):
  ridge along the axis. Returns the y above the ridge. Use an even depth across the ridge for a clean ridge.
  {gaps: [[gx, gz, gw, gd], ...]} leaves those rectangles open through the whole roof (slopes and fill), so a chimney,
  cupola or dormer built after it rises through the roof instead of colliding with its slopes. A slope column is dropped
  when any of its cells is in a gap, so make gaps span the 2-stud slope strips (even gx/gz offsets from x/z) for clean
  edges. e.g. B.gable(7, 7, 22, 14, 12, 'darkred', {gaps: [[11, 11, 2, 2]]}); B.box(11, 11, 2, 2, 12, 21, 'reddishbrown').
- B.hip(x, z, w, d, y, colour): slopes on all four sides with corner slopes. Even w and d.
- Shallow 33° hips by hand: each ring is 'slope33 corner' at the four corners (r=2 at the min-x/min-z corner, r=1 at
  max-x/min-z, r=0 at max-x/max-z, r=3 at min-x/max-z, each 3x3) and 'slope45 3x1' (the 33° 3x1) along the sides
  between them; the next ring sits 2 studs in and 3 plates up.

Parts (explicit elements). (x, z) is the min corner of the footprint AFTER rotation; r = quarter turns.
Slopes face +z (south) at r=0, +x at r=1, -z at r=2, -x at r=3. An AxB brick/plate/tile lies with its long side
along x at r=0 (a 'plate 1x10' spans 10 studs in x) and along z at r=1. Part names:
  brick AxB (1x1..1x16, 2x2..2x10), plate AxB (1x1..1x12, 2x2..2x16, 4x4..8x16), tile AxB (1x1..1x8, 2x2..2x6),
  'slope45 2x1', 'slope45 2x2', 'slope45 2x4', 'slope45 3x1' (a 33° 3x1), 'slope45 corner',
  'slope33 corner' (3x3, one stud at its high corner), 'slope45 2x1 double',
  'slope45 2x2 double', 'slope inverted 2x1', 'slope inverted 2x2', 'slope30 1x2', 'cheese', 'curve 2x1', 'curve 4x1',
  'round brick 1x1', 'round plate 1x1', 'round tile 1x1', 'round brick 2x2', 'round plate 2x2', 'round tile 2x2',
  'round brick 4x4', 'round plate 4x4', 'cone 1x1', 'cone 2x2', 'cone 4x4', 'dome 2x2', 'dish 2x2', 'dish 4x4',
  'bar 3', 'bar 4', 'bar 6', 'arch 1x3', 'arch 1x4', 'arch 1x6', 'arch 1x4x2', 'arch 1x6x2', 'fence 1x4',
  'fence spindled 1x4', 'window 1x2x2', 'window 1x2x3', 'window 1x4x3', 'door 1x2x3', 'door 1x4x6', 'flower', 'leaves',
  'pine 2x2', 'tree 4x4', 'lamp', 'brick 1x2 masonry', 'brick 1x4 masonry', 'brick 1x2 log', 'brick 1x1 headlight',
  'tile 1x2 grille', 'plate 1x2 jumper'.
  Style parts: 'plate 1x1 clip', 'bar 1', 'bar 2', 'lantern' (4 plates; hangs by its top from an underside, or stands;
  {trim} colour), 'figure' (micro-figure, 3 plates; {head} colour), 'flower 2x2', 'leaf plate' (1x1, studded), 'grass',
  'lily pad', 'foliage 3x3' (tree tier, stud in the centre), 'roof tile 2x1'/'2x2'/'2x4' (ribbed barrel tiles, slope
  connectivity), 'eave corner' (upturned corner), printed parts (patterns only): 'tile 1x2 lattice', 'tile 1x4 beam',
  'tile 2x2 relief', 'tile 2x2 clock', 'brick 1x2 lattice', 'brick 1x4 lattice', 'brick 1x2 beam', 'brick 1x4 beam',
  'brick 1x4 relief', 'brick 1x2x2 clock' (bricks are printed on their +z face at r=0), 'post', 'chain 1x3'..'chain 1x6'
  (clips onto two post tops N-1 studs apart), 'flag' (9 plates; cloth flies toward +x; {pole} colour), 'finial'.
  Heights in plates: brick 3, plate/tile 1, slopes 3 (cheese, slope30, curve 2x1: 2), window 1x2x2: 6,
  1x2x3/1x4x3: 9, door 1x2x3: 9, door 1x4x6: 18, arch 1xN: 3, arch 1xNx2: 6, cone 2x2: 6, dome: 5, pine: 12, tree 4x4: 7.
- B.part(name, x, z, y, colour, r)
- B.ledge(x, z, w, d, y, colour): a cornice/eave course one plate thick projecting one stud past the rectangle's walls
  (built from plates straddling the wall edge so nothing floats). Use it for cornices, string courses and eaves.
- B.window(x, z, y, facing 'z'|'x', {size: 2|3, wide, color, glass}); B.door(x, z, y, facing, {color, leaf, small})
  (small: true gives the 1x2x3 door for low walls)
  (facing 'z' = the wall runs along x). Put them in a gap you left or cleared in the wall.
- B.tree(x, z, y, {kind: 'pine'|'round'|'bricks', color, size, sturdy}); B.flower(x, z, y, colour); B.lamp(x, z, y);
  B.fence(x0, z0, x1, z1, y, colour). {sturdy: true} ('round'/'bricks'): a trunk of round 2x2 bricks at (x, z) (x..x+1,
  z..z+1: centred under the 4x4 crown) instead of 1x1s, so a tree on a plate or terrace adds 0 weak joints instead of 1.
- B.animal(kind, x, z, y, {colour, legs, head, turn: 0..3}): a small 6-10 piece animal, 0 weak joints: kind 'deer',
  'llama', 'sheep', 'camel' (curved hump) or 'horse'; thin round-plate legs, a plate body, a neck and a cheese-slope head.
  (x, z) is the rear leg; the head points +x (turn 0), +z (1), -x (2) or -z (3). Footprint 1 x 2 (deer, llama) or 1 x 3.
  e.g. for (let k = 0; k < 6; k++) B.animal('deer', 10 + 4 * k, 30, G, {turn: k % 2 ? 0 : 2}); B.animal('llama', 5, 8, G,
  {colour: 'reddishbrown', turn: 1}). Replaces hand-made brick 1x2 + 1x1-head animals.
  More options: rump: colour (deer: the rear cheese, e.g. 'white' for the pale sika rump), blanket: colour (camel: the
  body plate, like the horse's saddle), pose: 'lying' (deer, llama, sheep, camel; resting on the ground, no legs, a
  leg-colour plate under the body reads as folded legs, 4-6 pieces, still 0 weak joints). No B.clear-and-replace needed.
  e.g. B.animal('deer', 20, 30, G, {rump: 'white', turn: 2}); B.animal('camel', 8, 40, G, {pose: 'lying', blanket: 'red'}).
- B.bike(x, z, y, {colour: 'red', turn: 0..3, saddle, wheels, bars}): a parked bicycle, 5 pieces, 0 weak joints: two black
  round plate 1x1 wheels, a plate 1x3 frame in colour held by both, a tile 1x1 saddle at the back and a plate 1x1 clip
  handlebar at the front (counts as a prop). Footprint 1 x 3 from (x, z): along +x (turn 0/2) or +z (1/3); turn picks
  which end is the front. bars: false drops the clip (4 pieces). e.g. a rack: for (let k = 0; k < 6; k++) B.bike(40 + 2 * k,
  20, G, {turn: 1, colour: ['red', 'blue', 'black', 'white', 'darkgreen', 'yellow'][k]}). Replaces hand-made plate bikes.

Style helpers (make models lively; all seeded with {seed} so a design always compiles the same; see style notes below)
- B.options({coveredTiles: 'plate'}): model-wide, off by default. A tile-topped ground cell (paths, paving, B.box
  top: 'tile') with anything above it in its column (under a building, a hollow range, a tower) is laid as a plate
  instead of a tile: plates come up to 6x16, tiles only 2x6, so hidden paving costs ~2.5x fewer pieces. Cells open to
  the sky stay tiles. Paving under an arcade or overhang turns studded too. Use it on big campus or city models with
  tiled ground under the buildings, e.g. B.options({coveredTiles: 'plate'}) at the top of the design.
  {coveredTiles: 'plate2'} is the better choice for new work: it turns covered cells into plates only where that saves
  pieces (per paving region and per patch under a canopy, bridge or eave), and each layer is packed no worse than either
  all-tiles or 'plate', so a model can never gain pieces. Catalogue-wide: 'plate' saves 10,450 pieces but adds pieces on
  90 of 283 models; 'plate2' saves 13,400 and adds on none (compile ~10% slower). Nothing visible changes.
- B.studs(true): from here on, top:'tile' is ignored except in paths, paving and water, so roofs, terraces and grass show studs.
- B.bands(x, z, w, d, y0, y1, {every: 9, colours: ['reddishbrown','white','reddishbrown'], project}): contrast string
  courses on a rectangle's outer ring every N plates; project: true turns the middle plate into a projecting B.ledge.
- B.ribs(x0, z0, x1, z1, y, h, colour, {face: 'n'|'s'|'e'|'w', every: 2, cap}) (alias B.pilasters): 1-stud proud pilasters
  on an existing straight wall, tied into it every other course. Build the wall first; y = the wall's base.
  For tall ribs (30+ plates) pass tie: true: each rib is then a real 1x2 brick through the wall on alternate courses
  (neighbouring ribs alternate), instead of a chain of 1x1 bricks; on a 48-plate tower this cut weak joints 273 -> 10.
  e.g. B.ribs(7, 21, 24, 21, 0, 48, 'lightgray', {face: 's', every: 2, tie: true, cap: true}).
  {phase: 1} puts the ties on the other courses: use it on a second run that meets the first, so ties never line up.
- B.mullions(x, z, w, h, y, face, {every: 3, colour: 'darkgray', offset, cap}): proud vertical fins on a curtain wall that
  starts at (x, z) and runs w studs (along x for face 'n'/'s', along z for 'e'/'w'); B.ribs with tie: true, so 0 weak
  joints. Build the glass wall first. e.g. B.mullions(4, 20, 16, 45, 0, 's', {every: 3, colour: 'silver'}).
  On a tower with fins on all four faces pass {corners: false}: no fin on the first or last cell of each run (the other
  fins keep their places), so two faces' fins never collide or float at a corner. phase: 1 as B.ribs.
- B.recessWindows(x0, z0, x1, z1, y, {face, w: 1..4, h: 9, every, offset, back: 'black'|'transyellow' (lit), sill, head}):
  windows one stud deep with a dark or lit backing, in an existing 1-stud wall; y and h on brick courses (multiples of 3
  above the wall base). The cells one stud inside must be empty.
- B.weather(x, z, w, d, y, h, {colours: ['darktan'], density: 0.06}): ghost bricks, 1x2/1x3 brick-course runs repainted
  on exposed faces.
- B.scatter(x, z, w, d, y, {items: ['flower', {part:'figure', colours:[...], head:'nougat'}, ...], density: 1/40 | count, minDist}):
  Poisson scatter of props on free studded cells. B.figures(x, z, w, d, y, {count | density: 1/100}) scatters micro-figures.
  Tiles made by B.box/B.path at y-1 are fine (a plate goes under each prop); what refuses props is y not being the ground
  top, or tile/slope PARTS under the spot. When a call falls short for that reason the compile warns with the count
  ('People: 7 of 7 figures not placed ...'): fix y or the ground, never ignore it. It also warns when a call runs out of
  tries ('ran out of tries'): the region is mostly built over; give the open strips as separate calls or lower the count.
  Every placed item needs its full height free: a bush or plant is refused under a canopy or inside a trunk.
  The warning also names the y most of the call's cells would take ('... 97% of its cells have their first free stud at
  y = 6 (try y = 6, +1 from the asked y)'): usually the path or paving plate you laid at G, so its top is G + 1.
  y can be a function (x, z) => y: each spot stands at its own height, e.g. the top() that B.terrain returns, so one call
  plants a whole hill or a stepped terrace: const top = B.terrain(...); B.scatter(0, 0, 48, 48, top, {count: 60,
  items: ['flower', 'grass']}); B.figures(0, 0, 48, 48, (x, z) => top(x, z), {count: 12}). Return NaN to skip a cell.
  {sample: 'valid'} (B.scatter and B.figures): spots are drawn only from the cells that can take one (finite y, free, a
  stud under it), so a thin path or ledge across a big base no longer runs out of tries and needs no hand-made bands:
  B.figures(0, 0, 110, 110, (x, z) => onPath(x, z) ? G + 1 : NaN, {count: 40, sample: 'valid'}). Opt-in: without it the
  spots are drawn over the whole rectangle as before. {where: (x, z) => bool} keeps only the cells where it is true.
  engine10: a sample: 'valid' call that places fewer than asked now always gets the figures/scatter shortfall warning,
  with the number of valid cells it found ('found no valid cell at all' means y, y(x, z) or where rules out every cell:
  e.g. figures at G + 1 on a path laid at G - 1). Before, an empty pool placed nothing and said nothing.
  Consecutive B.scatter / B.figures / B.meadow / B.water calls share one occupancy index (it is caught up with new parts,
  not rebuilt), so many small calls are cheap now; no need to hand-roll B.part loops for speed.
- B.meadow(x, z, w, d, y, {base: 'green'|null, density: 0.45, colours: {white: .6, yellow: .2, ...}, grass, leaves}): flower carpet.
  {big: true}: a 2x2 carpet for big lawns ('flower 2x2' on density 0.35 of the 2x2 blocks, 'leaves' on 0.15, grass stalks),
  about a quarter of the pieces (48x48 lawn: 1430 -> 359). e.g. B.meadow(10, 10, 40, 24, 1, {base: null, big: true}).
  y can be a function (x, z) => y, as in B.scatter (NaN skips a cell): one call plants every terrace of a stepped hill; with
  big: true a 2x2 block is used only when its 4 cells agree on y. With a y function there is no base plate unless base
  names a colour (then one plate at each cell's y, plants on top). {where: (x, z) => bool}: only cells (big: all 4 cells
  of the block) where it is true, e.g. an irregular lawn or a round bed. {full: true}: a full bed, no grass and no gaps:
  every free cell (big: every free 2x2 block) gets a flower (share density / (density + leaves)) or a leaf; with big it is
  the cheapest plants lever, ~0.25 pieces per plant cell. e.g. B.meadow(0, 0, 60, 60, top, {base: null, big: true, full:
  true, where: (x, z) => Math.hypot(x - 30, z - 30) < 12, colours: {red: 1, white: 1}}).
- B.featureTree(x, z, y, {palette: 'autumn'|'blossom'|'summer'|'fruit', size: 4, trunk: 9}): big multi-colour canopy on a
  2x2 trunk at (x, z); needs about size+1 studs clear around it (~220 pieces at size 4). {light: true} makes a street tree
  for rows and avenues (size 3, trunk 7, ~45 pieces, ~70-100 at size 5, few weak joints; any size and trunk compile with no
  floating plates). B.lollipop(x, z, y, {tiers: 3, colours, trunk: 2, sturdy, leaf}): Lezi tree, 3x3 tiers.
  Weak joints in trees: a 1x1 trunk (lollipop, B.tree round) is a real one-stud joint and counts. Opt in to sturdy ones:
  B.lollipop {sturdy: true}: round 2x2 trunk bricks at (x, z) (x..x+1, z..z+1, so leave a 2x2 spot). The 3x3 tiers still
  hang on one centre stud each, as the real part does: 2 tiers + top leaf = 1 weak joint (3 with the 1x1 trunk), 3 tiers
  = 2 (was 4); {sturdy: true, tiers: 2, leaf: false} = 0. B.featureTree {sturdy: true}: one colour per canopy top layer
  (the light-tree rule) so the dome packs into big plates: 0 weak joints instead of 4-11 per tree, and about a third of
  the pieces (size 4: 220 -> 76); the dome reads as colour bands, and the sprinkles still mix it. e.g. B.lollipop(x, z, G, {sturdy: true, tiers: 2});
  B.featureTree(9, 20, G, {palette: 'autumn', size: 4, sturdy: true}).
  {sturdy: 'mottled'} (featureTree): the sturdy banded core, but the canopy cells open to the sky get mottled 1x1 plates of
  the top colours (mottle: 0..1, default 0.6), so big hero trees seen close up don't show contour stripes from above (the
  sides keep the bands). A mottled cell only sits inside a bigger plate below and never on another: 0 weak joints for
  most trees, ~0.3 per tree averaged over sizes 3-6 and seeds (sturdy: true ~0.2, the plain tree 4-30). Pieces sit
  between sturdy and plain (size 4: ~115 vs 98 sturdy vs ~240 plain). {sturdy: true, mottle: true} is the same.
  {sturdy: 'mottled2'} (featureTree, engine9): 'mottled' plus the canopy's SIDES mottled, so a hero oak seen from the
  ground doesn't show horizontal band stripes: rim cells of the crown layers above the widest one get 1x1 plates of
  another top colour (mottleSides: 0..1, default 0.5; never on or beside another mottle, never over a growth-rim
  overhang). After packing, compile undoes any side mottle next to a weak or floating part or a band-colour 1x1, re-packs,
  and finally keeps a tree's side mottles only when it has no more weak joints or floating parts than plain 'mottled'.
  Sweep of 192 trees (sizes 3-6, 4 palettes, light on/off, 6 seeds): weak joints 87 vs 100 for 'mottled', floating 0
  vs 4 (it can trade a floating trunk for a few weak joints); pieces ~+15% (size 5: ~180 vs ~155). The guard re-packs
  each tree's own box a few times (~50 ms a tree: 4 oaks on Humboldt 430 -> 680 ms), so keep it to the hero trees.
  A palette with one top colour gets no side mottles. e.g. B.featureTree(40, 30, G, {palette: 'summer', size: 5, sturdy:
  'mottled2'}).
  Trees and props that cut buildings (engine10): B.featureTree, B.lollipop, B.tree and B.palm (canopy, trunk and every
  part) and B.scatter / B.figures items that take the cells of building voxels delete those bricks. Compile now warns
  ('Trees/props: N building voxels were replaced ...', with the first cell and call), whichever came first. Ground-tagged
  cells and other trees don't count. Move the tree onto open ground; the parts are unchanged (warning only).
  {sturdy: 'slim'} (lollipop, B.tree round/bricks, featureTree): a slimmer trunk of round 1x1 bricks (round 1x1 plates
  for the remainder) on a plate 2x2 base at (x, z), threaded on a bar (the bar is added to the parts list), so the trunk's
  one-stud joints are pinned and not weak. The crown sits one plate higher than the 1x1 trunk (lollipop, round) and at the
  same height (featureTree). Weak joints: round 0 (1x1: 1), lollipop the tiers only (3 tiers + leaf = 2, 1x1 trunk 4;
  tiers: 2, leaf: false = 0), bricks 1 (its top, as before), featureTree 0. The base plate takes x..x+1, z..z+1 (baseColour:
  its colour, default the trunk's; base: false drops it). Combine: {sturdy: 'slim', mottle: true} on a featureTree.
  Custom featureTree palette: {base, under, top: ['green', 'lime', ...], sprinkle: [['leaf plate', 'lime'], ['flower',
  'white']], trunk}. A sprinkle entry may also be a plain colour ('lime' = a leaf plate of it) or {part, colour}; an unknown
  colour or part throws an error naming the key (palette.sprinkle[1], palette.top[0]...).
- B.palm(x, z, y, {height: 4, trunk: ['tan', 'darktan'], fronds: ['green', 'brightgreen'], tuft, coconuts: true|colour, turn: 0|1}):
  palm on a round 2x2 trunk at (x, z) (height = trunk bricks, 3 plates each), crossed 2x6 fronds that step down and out
  twice at each end; ~17 pieces, 0 weak joints. Needs 4 studs clear on each side of the trunk at the crown.
  {short: true}: crossed 2x4 fronds with one 2x2 drooping tip each, a 6x6 crown (2 studs clear each side), ~11 pieces,
  for courtyards and tight spots. e.g. B.palm(34, 30, 1, {short: true, height: 3, coconuts: true}).
- const top = B.water(x, z, w, d, y, {base, studs: 0.3, ripples: 0.1, lily: 0.05, rippleColours: ['white', 'translightblue']}):
  2-plate water, returns its top y. The white ripples read as snow or ice on a big pond; for large water use
  rippleColours: ['translightblue', 'mediumazure'] or ['translightblue', 'transclear']. About 1.5% of cells get a pink
  lotus flower: lotus: 'white' recolours them, lotus: false leaves them out (rivers, sea, city canals).
  keep: [[x, z, w, d], ...] (same coordinates as the pond): plain surface tiles there, no ripples, lily pads, lotus or
  open studs, so a fountain, boat or jetty can stand in the pond: put its part at y + 1 (the surface layer; the part
  replaces the tiles and sits on the base's studs). The rest of the pond is unchanged. e.g. B.water(20, 10, 16, 10, G,
  {keep: [[26, 13, 5, 4]]}); B.part('plate 2x4', 27, 13, G + 1, 'reddishbrown', 1) (a boat).
  where: (x, z) => bool (engine9, same coordinates as the pond): only cells where it is true get water (base and
  surface), for triangles, rings and other odd-shaped pools; the rectangle is just the bounding box. A cell in the pool
  looks the same as without where. e.g. a triangular pool B.water(10, 10, 20, 20, G, {where: (x, z) => (x - 10) + (z - 10)
  < 20}); a ring B.water(24, 24, 22, 22, G, {where: (x, z) => { const r = Math.hypot(x + 0.5 - 35, z + 0.5 - 35); return r > 6
  && r < 11; }}).
  preset: 'river' (engine10): a silty river or canal instead of a clear pond: a medium nougat base with 45% dark
  turquoise cells under a trans-black surface, clear and light-blue ripples, no lotus, few lily pads. It reads as brown-
  teal water (warmer and muddier than the plain teal darkturquoise + transblack). Options you pass still win, e.g.
  B.water(0, 40, 96, 12, G, {preset: 'river', lily: 0, keep: [[30, 44, 6, 3]]}). baseMix: [colour, share] (with or
  without a preset) gives that share of the base cells the second colour, from its own random stream (the surface is
  unchanged), e.g. {base: 'darkturquoise', colour: 'transblack', baseMix: ['mediumnougat', 0.4]} for a greener river.
- B.crowd(x, z, w, d, y, {face: 'n'|'s'|'e'|'w', rise: 0, step: 1, block: 2, aisles: 0, aisleWidth: 1, density: 0.75,
  colours, sections, mix: 0.15, extra, seed}): stadium fans as 2-stud plates (block 1 = round 1x1 dots, 3-4 = longer
  plates) along seat rows already built in the rectangle. face = the way the fans look; row 0 is the front row at height y
  and each row is step studs further back and rise plates higher. aisles = N clear gangways splitting the rows into
  N+1 sections; sections: ['red', 'white', ...] gives each section one colour (else colours are picked per block); mix =
  share of blocks in the extra (face/white) colours. Blocks go only where every cell is free and held, so the crowd never
  floats and adds no weak joints. e.g. a north stand whose front row top is y=2, 2 plates per row:
  B.crowd(12, 34, 24, 8, 2, {face: 'n', rise: 2, aisles: 2, colours: ['red', 'darkred', 'white']}).
- B.crowdBand(cells, {block: 2, aisles, aisleWidth, sections, colours, mix, density, centre, y}): the same fans over ANY
  set of seat cells: curved, round or irregular stands. cells = [[x, z, y], ...] (y = the seat top there), [[x, z], ...]
  with {y}, or rows (arrays of those). Or a ring spec {centre: [cx, cz], r0, r1, y, step: 1, rise: 0, from, to}: cells
  r0..r1 from the centre, each step studs out is a row rise plates higher; from/to = an arc in degrees (0 = east, 90 =
  south). Fans run along each tier (around the centre when one is given); aisles are spaced evenly around a full ring or
  between the sections of an arc or a straight band. 1x2 plates held by both studs: no weak joints. Returns the count.
  e.g. a round bowl, row j at radius 10+j and 2+2j plates high:
  B.crowdBand({centre: [24, 24], r0: 10, r1: 17, y: 2, rise: 2}, {aisles: 6, sections: ['red', 'white', 'blue']}).
  sectionOf: (x, z, y) => colour | index | null: your own sections in ONE call (one occupancy index, fans never cross a
  section): a colour name paints that section, a number indexes sections, null seats nobody (your stairs). e.g. stairs
  every 12 studs and a red visitors' corner: B.crowdBand(cells, {block: 3, density: 0.3, sectionOf: (x, z) => x % 12 === 0 ?
  null : x > 60 && z < 20 ? 'red' : ['navy', 'gold'][Math.floor(x / 12) % 2]}).
- B.kerb(x, z, w, d, y, {colour, sides: 'nsew', top}); B.checker(x, z, w, d, y, c1, c2, {size: 1|2}): paving.
- const top = B.terrain(x, z, w, d, y, {peaks: [[cx, cz, r, hPlates]], rock: ['lightgray','darkgray'], grass, rockAbove, snow}):
  height-field hill with two-tone rock; top(x, z) gives the surface y there. Or {height: (i, j) => plates} for any field.
  Piece savers for big terrain: {block: 2} = level 2x2 steps with one grass colour per block, {courses: true} = heights
  rounded UP to whole bricks (so the ground never drops below pads you build at height()), {topCourse: true} = the grass colour covers the whole top brick course, not one plate, so the
  columns stay bricks. Together on a 48x48 hill: 3217 -> 1132 pieces (Millau-style valleys: about a third fewer).
  e.g. B.terrain(0, 0, 96, 48, 0, {height: hf, block: 2, courses: true, topCourse: true, grass: ['green', 'olivegreen']}).
- B.lanterns(x0, z0, x1, z1, y, {every: 4, colour: 'red', trim: 'pearlgold'}): hang lanterns under cells whose underside is
  at y (an eave's overhang row, a ledge's outer ring). B.finials([[x, z, y], ...], {part: 'finial', colour, base}).
- const y2 = B.eaveBrackets(x, z, w, d, y, {colour: 'darkturquoise', accent: 'darkgreen'}): dougong row on a wall top ring
  (walls x, z, w, d end at y), projecting 1 stud; returns y + 3.
- B.chineseRoof(x, z, w, d, y, colour, {ridge: 'pearlgold', finial, upturn}): barrel-tile hip roof with upturned corners;
  even w, d. On brackets use (x-2, z-2, w+4, d+4, y2) so the front row overhangs and lanterns can hang from it.
- const g = B.skirt(0, 0, W, D, {colour, ground, h: 3, fill}): coloured bevelled base edge (+ ground platform); returns ground y.
- B.chainFence(x0, z0, x1, z1, y, {every: 3, post, chain}): posts with draped chains.

Colours (BrickLink): white, lightgray, darkgray, black, red, darkred, orange, darkorange, yellow, brightlightyellow,
tan, darktan, nougat, mediumnougat, reddishbrown, darkbrown, green, brightgreen, darkgreen, lime, olivegreen,
sandgreen, blue, darkblue, mediumblue, azure, mediumazure, sandblue, lavender, darkpurple, mediumlavender, pink, magenta, coral, pearlgold,
silver, transclear, transblack, translightblue, transblue, transred, transyellow, transorange, transgreen,
darkturquoise, brightlightorange, blossompink, lightnougat, warmcream, warmtan (golden stone tan; plain tan reads pale cream).
Ordering real bricks: Download > "Rebrickable CSV (for part suppliers)" (Compiler.toRebrickableCSV) writes Part,Color,Quantity
with Rebrickable ids: blossompink orders as Bright Pink (nearest real colour), brick 4x4 as 2 x brick 2x4, the lamp as round plate
1x1 + bar 3L, printed parts as plain ones and Wange roof tiles / eave corners as LEGO 45° slopes. The LDraw export keeps LDraw codes.

Style notes (docs/set-study/SYNTHESIS.md): landmark = building fills 75-90% of the base (margin 1-4 studs); scene =
building 30-50% with a landscape. A colour or material change every 4-6 studs and a band every storey; no facade runs
more than 4 studs without a depth change; one reserved accent colour (pearlgold) on every finial and ridge; brick houses: B.brickWalls('masonry') in the brick colour
(darkbrown, reddishbrown, tan...), B.weather ghost bricks in a second tone, light trim (white/tan) at sills, heads and fascia; studs on roofs,
grass and rock, tiles on paths; 1 prop per 30-40 stud² of ground; feature trees in seasonal colours; never any lettering.

What the checker enforces (errors must be fixed, warnings are advice)
- Every part must connect, through studs, to the baseplate or to parts that do. A part's bottom must sit exactly
  on the top of something with studs: tiles, slope faces, cheese slopes, flowers and trees offer no studs.
- No two parts may occupy the same cell. Parts over a gap must overlap a supported part (span, don't float).
- Weak joint warning: a part held by a single stud that carries a stack above it (a column of up to 12 pieces capped by
  a lintel or plate that is also held elsewhere counts as braced, not weak).
- A "parts not connected" error lists the first 4 parts as (x, z, y=plates): look there for a missing plate or a part
  that deleted the bricks under it.
