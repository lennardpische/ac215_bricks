(function (root, factory) {
  const api = factory();
  if (typeof module === "object" && module.exports) module.exports = api;
  root.BrickedUp = Object.assign(root.BrickedUp || {}, api);
})(typeof globalThis !== "undefined" ? globalThis : this, function () {
  "use strict";

  // ---------------------------------------------------------------------------
  // Catalogue. Footprints in studs (a x b), heights in plates. `top` says what a
  // part offers to the part above: "studs" (anything can sit on it), "none"
  // (tiles, slopes: nothing may rest on it). `kind` selects which tiling pass may
  // use the part. All are common, cheaply available elements.
  // ---------------------------------------------------------------------------
  const P = (id, name, a, b, h, kind, top, extra) => Object.assign({ id, name, a, b, h, kind, top: top || "studs" }, extra || {});
  const PARTS = Object.freeze({
    // bricks (3 plates)
    "3005": P("3005", "Brick 1 x 1", 1, 1, 3, "brick"),
    "3004": P("3004", "Brick 1 x 2", 1, 2, 3, "brick"),
    "3622": P("3622", "Brick 1 x 3", 1, 3, 3, "brick"),
    "3010": P("3010", "Brick 1 x 4", 1, 4, 3, "brick"),
    "3009": P("3009", "Brick 1 x 6", 1, 6, 3, "brick"),
    "3008": P("3008", "Brick 1 x 8", 1, 8, 3, "brick"),
    "3003": P("3003", "Brick 2 x 2", 2, 2, 3, "brick"),
    "3002": P("3002", "Brick 2 x 3", 2, 3, 3, "brick"),
    "3001": P("3001", "Brick 2 x 4", 2, 4, 3, "brick"),
    "2456": P("2456", "Brick 2 x 6", 2, 6, 3, "brick"),
    "3007": P("3007", "Brick 2 x 8", 2, 8, 3, "brick"),
    // plates (1 plate)
    "3024": P("3024", "Plate 1 x 1", 1, 1, 1, "plate"),
    "3023": P("3023", "Plate 1 x 2", 1, 2, 1, "plate"),
    "3623": P("3623", "Plate 1 x 3", 1, 3, 1, "plate"),
    "3710": P("3710", "Plate 1 x 4", 1, 4, 1, "plate"),
    "3666": P("3666", "Plate 1 x 6", 1, 6, 1, "plate"),
    "3460": P("3460", "Plate 1 x 8", 1, 8, 1, "plate"),
    "3022": P("3022", "Plate 2 x 2", 2, 2, 1, "plate"),
    "3021": P("3021", "Plate 2 x 3", 2, 3, 1, "plate"),
    "3020": P("3020", "Plate 2 x 4", 2, 4, 1, "plate"),
    "3795": P("3795", "Plate 2 x 6", 2, 6, 1, "plate"),
    "3034": P("3034", "Plate 2 x 8", 2, 8, 1, "plate"),
    // tiles (1 plate, smooth top)
    "3070b": P("3070b", "Tile 1 x 1", 1, 1, 1, "tile", "none"),
    "3069b": P("3069b", "Tile 1 x 2", 1, 2, 1, "tile", "none"),
    "63864": P("63864", "Tile 1 x 3", 1, 3, 1, "tile", "none"),
    "2431": P("2431", "Tile 1 x 4", 1, 4, 1, "tile", "none"),
    "6636": P("6636", "Tile 1 x 6", 1, 6, 1, "tile", "none"),
    "4162": P("4162", "Tile 1 x 8", 1, 8, 1, "tile", "none"),
    "3068b": P("3068b", "Tile 2 x 2", 2, 2, 1, "tile", "none"),
    "87079": P("87079", "Tile 2 x 4", 2, 4, 1, "tile", "none"),
    // slopes (placed by the slope pass; `a` is across the ridge, `b` along it)
    // `offset` = [dx, dz] in LDU of the part body's footprint centre relative to its LDraw origin (before
    // rotation): 3040b's body is z in [-30, 10] (1 stud along X, 2 along Z; flat top on the +Z stud, sloping
    // down towards -Z), so its centre is 10 LDU in front of the origin. Parts without `offset` are centred.
    "3040b": P("3040b", "Slope 45 2 x 1", 2, 1, 3, "slope", "none", { rise: 3, offset: [0, -10] }),
    "54200": P("54200", "Slope 30 1 x 1 x 2/3 (cheese)", 1, 1, 2, "slope", "none", { rise: 2, origin: "bottom" }),  // 2 plates tall; LDraw origin at its base; high end at +Z
    // rounded corners
    "3062b": P("3062b", "Brick 1 x 1 Round", 1, 1, 3, "round"),
    "6141": P("6141", "Plate 1 x 1 Round", 1, 1, 1, "roundplate"),
    "3633": P("3633", "Fence Lattice 1 x 4 x 1", 1, 4, 3, "fence", "none"),
    // spire kit (Architecture-set spires: round bricks, a cone, a bar finial)
    "59900": P("59900", "Cone 1 x 1", 1, 1, 3, "cone"),
    "30374": P("30374", "Bar 4L", 1, 1, 10, "bar", "none"),
    // Technic (brick height, holes along `b`)
    "3700": P("3700", "Technic Brick 1 x 2 with Hole", 1, 2, 3, "technic"),
    "3701": P("3701", "Technic Brick 1 x 4 with Holes", 1, 4, 3, "technic"),
    "3894": P("3894", "Technic Brick 1 x 6 with Holes", 1, 6, 3, "technic"),
    "2780": P("2780", "Technic Pin with Friction Ridges", 0, 0, 0, "pin", "none"),
    // ---- model 1.0 module parts (docs/MODULES.md). Kinds outside brick/plate/tile/slope are never
    // chosen by the tiler passes; they only appear inside placed modules. Footprints/heights from
    // data/parts/partdb.json bounding boxes.
    "4073": P("4073", "Plate 1 x 1 Round", 1, 1, 1, "roundplate"),
    "98138": P("98138", "Tile 1 x 1 Round", 1, 1, 1, "roundtile", "none"),
    "3794b": P("3794b", "Plate 1 x 2 with 1 Centre Stud (jumper)", 1, 2, 1, "jumper"),
    "2412b": P("2412b", "Tile 1 x 2 Grille", 1, 2, 1, "grille", "none"),
    "2877": P("2877", "Brick 1 x 2 with Grille", 1, 2, 3, "grille"),
    "4070": P("4070", "Brick 1 x 1 with Headlight", 1, 1, 3, "snot"),
    "87087": P("87087", "Brick 1 x 1 with Stud on 1 Side", 1, 1, 3, "snot"),
    "6541": P("6541", "Technic Brick 1 x 1 with Hole", 1, 1, 3, "technic1"),
    "3941": P("3941", "Brick 2 x 2 Round", 2, 2, 3, "round2"),
    "4589": P("4589", "Cone 1 x 1", 1, 1, 3, "cone"),
    "87994": P("87994", "Bar 3L", 1, 1, 7, "bar", "none"),         // 60 LDU: 7.5 plates, rounded down
    "3245a": P("3245a", "Brick 1 x 2 x 2", 1, 2, 6, "tall"),
    "2453b": P("2453b", "Brick 1 x 1 x 5", 1, 1, 15, "tall"),
    "60592": P("60592", "Window 1 x 2 x 2", 1, 2, 6, "window"),
    "60593": P("60593", "Window 1 x 2 x 3", 1, 2, 9, "window"),
    "4865b": P("4865b", "Panel 1 x 2 x 1", 1, 2, 3, "panel", "none"),
    "6231": P("6231", "Panel 1 x 1 x 1 Corner", 1, 1, 3, "panel", "none"),
    "3039": P("3039", "Slope 45 2 x 2", 2, 2, 3, "slope2", "none"),
    "3665": P("3665", "Slope 45 2 x 1 Inverted", 1, 2, 3, "invslope"),
    "85984": P("85984", "Slope 30 1 x 2 x 2/3 (cheese)", 1, 2, 2, "cheese2", "none", { origin: "bottom" }),   // bottom-origin like 54200; high end at +Z
    // detail kit (scripts/author-detail-modules.py): pediment raking slope and round tree canopy. 4286 is 3 studs
    // along Z and 1 along X unrotated (partdb box x [-10,10], z [-50,10], 24 LDU tall, top-origin, off-centre origin).
    "4286": P("4286", "Slope 33 3 x 1", 3, 1, 3, "slope3", "none", { rise: 3, offset: [0, -20] }),   // body z [-50, 10]: centre 20 LDU in front of the origin; slopes down towards -Z
    "4032a": P("4032a", "Plate 2 x 2 Round", 2, 2, 1, "roundplate2"),
    "4740": P("4740", "Dish 2 x 2 Inverted", 2, 2, 1, "dish"),
    // large plates for the ground slab under a hollow shell (kind baseplate: only compose uses them)
    "3032": P("3032", "Plate 4 x 6", 4, 6, 1, "baseplate"),
    "3035": P("3035", "Plate 4 x 8", 4, 8, 1, "baseplate"),
    "3030": P("3030", "Plate 4 x 10", 4, 10, 1, "baseplate"),
    "3958": P("3958", "Plate 6 x 6", 6, 6, 1, "baseplate"),
    "3033": P("3033", "Plate 6 x 10", 6, 10, 1, "baseplate")
  });
  const PART_BY_ID = PARTS;
  const partsOfKind = kind => Object.values(PARTS).filter(p => p.kind === kind);

  const key = (x, z) => `${x},${z}`;

  // Candidate footprints for a pass, largest first; odd layers reverse the tie order
  // so vertical seams stagger.
  function candidateShapes(kind, parity) {
    const shapes = [];
    for (const p of partsOfKind(kind)) {
      shapes.push({ w: p.a, d: p.b, part: p, rotated: false });
      if (p.a !== p.b) shapes.push({ w: p.b, d: p.a, part: p, rotated: true });
    }
    shapes.sort((s, t) => (t.w * t.d - s.w * s.d) || (parity % 2 ? t.d - s.d : s.d - t.d));
    return shapes;
  }

  // ---------------------------------------------------------------------------
  // Tiler: cover `cells` (Set "x,z") at plate layer `p` with parts of `kind`.
  // Every part must overlap at least one studded cell in `support` (cells with
  // studs at layer p-1) unless p === 0. `paint(cell)` gives each exposed cell its
  // colour; interior cells are wildcards. Returns parts; unsupported lone cells
  // are dropped (reported by the caller as droppedCells).
  // ---------------------------------------------------------------------------
  function tileCells(cells, p, kind, paint, support, opts) {
    opts = opts || {};
    const remaining = new Set(cells);
    const parts = [];
    const cellColor = new Map();
    for (const k of cells) {
      const [x, z] = k.split(",").map(Number);
      // Cells surrounded on four sides are hidden wall fill (wildcard colour), except in passes whose
      // top face is always visible (tiles, caps): there every cell is painted.
      const interior = !opts.allExposed && cells.has(key(x + 1, z)) && cells.has(key(x - 1, z)) && cells.has(key(x, z + 1)) && cells.has(key(x, z - 1));
      cellColor.set(k, interior ? undefined : paint({ x, z, plate: p, layer: Math.floor(p / 3), interior: false }));
    }
    const coords = [...cells].map(v => v.split(",").map(Number));
    coords.sort((a, b) => {
      const au = p > 0 && !support.has(key(a[0], a[1])) ? 0 : 1;
      const bu = p > 0 && !support.has(key(b[0], b[1])) ? 0 : 1;
      return au - bu || a[1] - b[1] || (p % 2 ? b[0] - a[0] : a[0] - b[0]);
    });
    let shapes = candidateShapes(kind, Math.floor(p / 3));
    if (opts.axis) shapes = shapes.filter(s => (opts.axis === "x" ? s.w >= s.d : s.d >= s.w)); // technic: holes along axis

    // `remaining` only shrinks, so the first remaining cell in `coords` order only moves forward: a cursor keeps
    // the origin search linear overall (a fresh find() per part was quadratic in the layer's cell count).
    let cursor = 0;
    while (remaining.size) {
      while (cursor < coords.length && !remaining.has(key(coords[cursor][0], coords[cursor][1]))) cursor++;
      if (cursor >= coords.length) break;
      const origin = coords[cursor];
      const [ox, oz] = origin;
      let chosen = null;
      for (const shape of shapes) {
        for (let ax = 0; ax < shape.w && !chosen; ax++) for (let az = 0; az < shape.d && !chosen; az++) {
          const x = ox - ax, z = oz - az;
          let fits = true, supported = p === 0, want = cellColor.get(key(ox, oz));
          for (let dx = 0; dx < shape.w && fits; dx++) for (let dz = 0; dz < shape.d; dz++) {
            const k = key(x + dx, z + dz);
            if (!remaining.has(k)) { fits = false; break; }
            const cc = cellColor.get(k);
            if (cc !== undefined) { if (want === undefined) want = cc; else if (cc !== want) { fits = false; break; } }
            if (support.has(k)) supported = true;
          }
          if (fits && supported) chosen = { shape, x, z, color: want };
        }
      }
      if (!chosen) { remaining.delete(key(ox, oz)); continue; }
      const { shape, x, z } = chosen;
      for (let dx = 0; dx < shape.w; dx++) for (let dz = 0; dz < shape.d; dz++) remaining.delete(key(x + dx, z + dz));
      parts.push({
        id: `P${p}-X${x}-Z${z}`,
        partId: shape.part.id, partName: shape.part.name,
        x, y: p, z, w: shape.w, d: shape.d, h: shape.part.h,
        rotated: shape.rotated,
        color: chosen.color !== undefined ? chosen.color : paint({ x, z, plate: p, layer: Math.floor(p / 3), interior: true })
      });
    }
    return parts;
  }

  // ---------------------------------------------------------------------------
  // Validation. Works on any mix of part heights. Hard errors: unknown parts,
  // cell collisions, unsupported parts, parts disconnected from the ground.
  // ---------------------------------------------------------------------------
  const cellsOf = b => { const out = []; for (let dx = 0; dx < b.w; dx++) for (let dz = 0; dz < b.d; dz++) out.push([b.x + dx, b.z + dz]); return out; };
  function overlapArea(a, b) {
    const x = Math.max(0, Math.min(a.x + a.w, b.x + b.w) - Math.max(a.x, b.x));
    const z = Math.max(0, Math.min(a.z + a.d, b.z + b.d) - Math.max(a.z, b.z));
    return x * z;
  }
  function volumesIntersect(a, b) {
    return a.x < b.x + b.w && a.x + a.w > b.x && a.z < b.z + b.d && a.z + a.d > b.z && a.y < b.y + b.h && a.y + a.h > b.y;
  }

  function validateModel(model) {
    const errors = [], warnings = [];
    const bricks = model.bricks.filter(b => b.w > 0 && b.d > 0);      // pins carry no volume
    const invalidParts = model.bricks.filter(b => !PART_BY_ID[b.partId]);
    if (invalidParts.length) errors.push(`${invalidParts.length} part(s) are outside the catalogue.`);

    // collisions: each (x,z,plate) cell may be claimed once
    let collisions = 0;
    const occ = new Map();
    for (const b of bricks) for (const [x, z] of cellsOf(b)) for (let p = b.y; p < b.y + b.h; p++) {
      const k = `${x},${z},${p}`;
      if (occ.has(k)) collisions++; else occ.set(k, b.id);
    }

    // support: a part rests on parts whose top is exactly at its bottom, overlapping in plan,
    // and whose top offers studs (tiles and slopes offer none).
    const byTop = new Map();
    for (const b of bricks) { const t = b.y + b.h; if (!byTop.has(t)) byTop.set(t, []); byTop.get(t).push(b); }
    const supports = new Map(), floatingIds = [], weakIds = [];
    for (const b of bricks) {
      if (b.y === 0) { supports.set(b.id, []); continue; }
      const below = (byTop.get(b.y) || []).filter(o => overlapArea(b, o) > 0 && (PART_BY_ID[o.partId] || {}).top !== "none");
      supports.set(b.id, below.map(o => o.id));
      const area = below.reduce((s, o) => s + overlapArea(b, o), 0);
      if (!below.length) floatingIds.push(b.id);
      else if (area / (b.w * b.d) < 0.34) weakIds.push(b.id);
    }

    // connectivity to the ground through the support graph
    const reachable = new Set(bricks.filter(b => b.y === 0).map(b => b.id));
    let changed = true;
    while (changed) {
      changed = false;
      for (const b of bricks) if (!reachable.has(b.id) && (supports.get(b.id) || []).some(id => reachable.has(id))) { reachable.add(b.id); changed = true; }
    }
    const disconnected = bricks.length - reachable.size;

    if (collisions) errors.push(`${collisions} cell collision(s) detected.`);
    if (floatingIds.length) errors.push(`${floatingIds.length} unsupported part(s) detected.`);
    if (disconnected) errors.push(`${disconnected} part(s) are disconnected from the base.`);
    if (weakIds.length) warnings.push(`${weakIds.length} part(s) have less than 34% footprint support.`);
    else warnings.push("All elevated parts meet the minimum support threshold.");

    const complexityPenalty = Math.min(8, new Set(model.bricks.map(b => `${b.partId}:${b.color}`)).size * 0.2);
    const weakPenalty = Math.min(25, weakIds.length / Math.max(1, bricks.length) * 180);
    const fatalPenalty = Math.min(100, collisions * 8 + floatingIds.length * 6 + disconnected * 4 + invalidParts.length * 8);
    const score = Math.max(0, Math.round(100 - complexityPenalty - weakPenalty - fatalPenalty));
    return { valid: errors.length === 0, score, collisions, floating: floatingIds.length, disconnected, weak: weakIds.length,
      invalidParts: invalidParts.length, errors, warnings, supports };
  }

  // ---------------------------------------------------------------------------
  // Inventory and export
  // ---------------------------------------------------------------------------
  function inventory(model) {
    const grouped = new Map();
    for (const b of model.bricks) {
      const k = `${b.partId}:${b.color}`;
      const found = grouped.get(k) || { partId: b.partId, name: b.partName, color: b.color, quantity: 0 };
      found.quantity++; grouped.set(k, found);
    }
    return [...grouped.values()].sort((a, b) => a.partId.localeCompare(b.partId) || a.color - b.color);
  }

  // LDraw: -Y is up, 20 LDU per stud, 8 LDU per plate. Part origins sit on the top
  // surface, so a part is positioned by its top. A part named "a x b" is a studs deep (Z)
  // and b studs wide (X) when unrotated. Rotation about Y by 0/90/180/270.
  const ROT = {
    0: "1 0 0 0 1 0 0 0 1",
    90: "0 0 -1 0 1 0 1 0 0",
    180: "-1 0 0 0 1 0 0 0 -1",
    270: "0 0 1 0 1 0 -1 0 0"
  };
  // Rotate a catalogue `offset` ([dx, dz] LDU, part space) by the part's Y rotation: the LDraw matrix
  // maps part-space (x, z) to world (m0*x + m2*z, m6*x + m8*z).
  function rotateOffset(offset, rot) {
    if (!offset) return [0, 0];
    const m = ROT[rot].split(" ").map(Number);
    return [m[0] * offset[0] + m[2] * offset[1], m[6] * offset[0] + m[8] * offset[1]];
  }
  function toLDraw(model) {
    const validation = validateModel(model);
    if (!validation.valid) throw new Error("Cannot export an invalid model: " + validation.errors.join(" "));
    const lines = [
      "0 BrickedUp generated model", `0 Name: ${model.name}`, "0 Author: BrickedUp",
      "0 !LICENSE Redistributable under CCAL version 2.0 : see CAreadme.txt", "0 BFC CERTIFY CCW"
    ];
    const sorted = model.bricks.slice().sort((a, b) => a.y - b.y || a.z - b.z || a.x - b.x);
    for (const b of sorted) {
      const spec = PART_BY_ID[b.partId] || {};
      const y = Math.round(-(spec.origin === "bottom" ? b.y : b.y + b.h) * 8);   // most parts anchor at their top surface
      let rot = b.rotated ? 0 : 90;                          // LDraw: first catalogue number runs along Z, second along X
      if (b.slope) rot = b.slope.rot;                       // slope pass sets the facing rotation
      if (b.rot !== undefined) rot = b.rot;                 // module parts (model 1.0) carry their exact Y rotation
      if (b.partId === "2780") { lines.push(`1 ${b.color} ${Math.round(b.px * 20)} ${Math.round(-b.py * 8)} ${Math.round(b.pz * 20)} ${b.axis === "x" ? ROT[90] : ROT[0]} 2780.dat`); continue; }
      // the origin sits at the footprint centre minus the part's (rotated) body offset, so off-centre parts
      // (3040b, 4286) land on the cells the model claims
      const off = rotateOffset(spec.offset, rot);
      const x = Math.round((b.x + b.w / 2) * 20 - off[0]), z = Math.round((b.z + b.d / 2) * 20 - off[1]);
      lines.push(`1 ${b.color} ${x} ${y} ${z} ${ROT[rot]} ${b.partId}.dat`);
    }
    return lines.join("\n") + "\n";
  }
  function toCSV(model) {
    const rows = ["part_id,part_name,color_code,quantity"];
    for (const item of inventory(model)) rows.push(`${item.partId},"${item.name}",${item.color},${item.quantity}`);
    return rows.join("\n") + "\n";
  }

  return { PARTS, partsOfKind, tileCells, validateModel, inventory, toLDraw, toCSV, overlapArea, volumesIntersect, cellsOf, rotateOffset };
});
