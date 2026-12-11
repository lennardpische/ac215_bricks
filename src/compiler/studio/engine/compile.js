// Brick Studio compiler: runs a design script (the DSL Claude writes), turns voxels into real bricks,
// checks that every part connects, and plans sub-builds and steps for the manual.
//
// Design coordinates: x → east, z → south, both in studs; y in PLATES (a brick is 3 plates). y = 0 is the top
// of the baseplate. A cell (x, z) is the 1x1 stud square whose min corner is (x, z).
(function (root) {
  'use strict';
  const P = root.Parts;
  const K = (x, y, z) => x + ',' + y + ',' + z;

  // ---------- Brick sizes the brickifier may use (w along run, d across) ----------
  const BRICKS = [[2, 8], [2, 6], [2, 4], [2, 3], [2, 2], [1, 8], [1, 6], [1, 4], [1, 3], [1, 2], [1, 1]];
  const PLATES = [[6, 12], [6, 10], [6, 8], [4, 12], [6, 6], [4, 10], [4, 8], [2, 12], [4, 6], [2, 10], [4, 4], [2, 8], [1, 12], [2, 6], [1, 10], [2, 4], [1, 8], [2, 3], [1, 6], [2, 2], [1, 4], [1, 3], [1, 2], [1, 1]];
  const STYLE_SIZES = { masonry: [[1, 4], [1, 2], [1, 1]], log: [[1, 2], [1, 1]] };   // real textured bricks only
  const TILES = [[2, 4], [2, 2], [1, 8], [1, 6], [1, 4], [1, 3], [1, 2], [1, 1]];
  const kindKey = (kind, a, b) => `${kind} ${Math.min(a, b)}x${Math.max(a, b)}`;
  // B.options({ avoid: ['brick 1x8 darkred', 'plate 4x12 tan', ...] }): sizes the brickifier must not use in that colour
  // (e.g. parts a supplier such as LEGO Pick a Brick does not stock). Set per compile by brickify; 1x1 is never avoided.
  let AVOID = null;
  function parseAvoid(entry) {
    const m = /^\s*(brick|plate|tile)\s+(\d+)\s*x\s*(\d+)\s+([a-z]+)\s*$/i.exec(String(entry));
    if (!m) throw new DesignError(`B.options: avoid entries look like 'brick 1x8 darkred' (kind, size, colour); got "${entry}"`);
    const c = P.colorKey(m[4]);
    if (!c) throw new DesignError(`B.options: avoid "${entry}": unknown colour "${m[4]}"`);
    return `${kindKey(m[1].toLowerCase(), +m[2], +m[3])} ${c}`;
  }
  const avoided = (sizes, a, b, c) => !!AVOID && Math.max(a, b) > 1 &&
    AVOID.has(`${kindKey(sizes === BRICKS ? 'brick' : sizes === TILES ? 'tile' : 'plate', a, b)} ${c}`);

  class DesignError extends Error {}

  // ---------- The builder the design script receives as `B` ----------
  const OPT_KEYS = { coveredTiles: 1, kit: 1, avoid: 1 };
  function makeBuilder() {
    const vox = new Map();          // "x,y,z" → { c, g, top, style }
    const parts = [];               // explicit parts: { t, c, x0, z0, y, r, g }
    const groups = [{ name: 'Main build', separate: false }];
    const notes = [];
    const domes = [];               // B.dome calls: base ring cells (world) for the drum-width check
    const thinCones = [];           // B.cone calls with r < 1
    const skips = [];               // B.scatter / B.figures calls that fell short because cells had no stud at y
    const mot2 = [];                // featureTree sturdy: 'mottled2' side mottles (engine9), checked by mottleGuard after brickify
    // engine10: trees and scatter items that replace building voxels (warning only). While B.featureTree, B.lollipop,
    // B.tree, B.palm, B.scatter or B.figures runs, vegCall names the outermost call; the voxels it sets are vegKeys (a
    // building voxel set there later removes the key again) and the parts it places are vegParts (part → call).
    let vegCall = null;
    const vegKeys = new Set(), vegParts = new Map(), vegHits = { n: 0, first: null };
    const VEG_TAGS = { ground: 1, veg: 1, trunk0: 1 };
    function vegHit(call, k, v) { vegHits.n++; if (!vegHits.first) vegHits.first = { call, at: k, tag: v.tag, c: v.c, g: v.g }; }
    let baseReq = null;             // B.base(w, d) as asked, before rounding up to whole 16-stud baseplates
    let g = 0, shape = 0;         // shape: id of the primitive that made a voxel (bricks never span two shapes)
    const meta = { title: 'Untitled build', description: '', view: null };
    let base = null;
    const xf = [];                  // transform stack: { dx, dy, dz, mx, mz } applied innermost-last
    let studMode = false;
    const opts = {};                // B.options (engine7)
    let wallStyle = null;          // B.brickWalls('masonry'|'log'): default texture for B.walls / B.wall

    // Slim tree trunk (engine7, sturdy: 'slim'): a plate 2x2 base at (x, z) (o.baseColour, default the trunk colour; tag
    // trunk0) and h - 1 plates of round 1x1 bricks (round 1x1 plates for the remainder) at (x, z), all threaded on one bar
    // (o.pin: the one-stud joints are pinned, not weak; the bottom piece carries o.bar so the parts list counts the bar).
    // o.base === false → no base plate (the trunk's bottom joint is pinned into the ground stud). Returns the trunk top y.
    function slimTrunk(x, z, y, h, c, o) {
      let yy = y;
      if (o.base !== false) { B.part('plate 2x2', x, z, y, o.baseColour || c, 0, { tag: 'trunk0' }); yy++; }
      const n = y + h - yy, nb = Math.floor(n / 3), bar = n <= 8 ? 'bar 3' : n <= 11 ? 'bar 4' : 'bar 6';
      for (let k = 0; k < n; ) {
        const brick = k < 3 * nb, t = brick ? 'round brick 1x1' : 'round plate 1x1';
        const po = { pin: true, tag: yy === y ? 'trunk0' : 'veg' }; if (!k) po.bar = bar;
        B.part(t, x, z, yy, c, 0, po); yy += brick ? 3 : 1; k += brick ? 3 : 1;
      }
      return yy;
    }
    function col(c) {
      const k = P.colorKey(c);
      if (!k) throw new DesignError(`Unknown colour "${c}". Use one of: ${Object.keys(P.COLORS).join(', ')}`);
      return k;
    }
    // featureTree custom palette check (engine8): clear errors naming the palette key. sprinkle entries are [part, colour]
    // pairs, { part, colour } or a plain colour (→ a leaf plate of that colour). Returns the palette with sprinkle as pairs.
    function treePalette(p, noSprinkle) {
      if (!p || Array.isArray(p)) throw new DesignError(`featureTree: palette must be 'autumn', 'blossom', 'summer', 'fruit' or { base, under, top: [...], sprinkle: [...], trunk }`);
      const chk = (c, where) => { if (!P.colorKey(c)) throw new DesignError(`featureTree palette.${where}: unknown colour "${c}". Use one of: ${Object.keys(P.COLORS).join(', ')}`); };
      if (p.base) chk(p.base, 'base'); if (p.under) chk(p.under, 'under'); if (p.trunk) chk(p.trunk, 'trunk');
      if (!Array.isArray(p.top) || !p.top.length) throw new DesignError(`featureTree palette.top must be a non-empty list of colours`);
      p.top.forEach((c, i) => chk(c, `top[${i}]`));
      if (noSprinkle && !p.sprinkle) return p;
      if (!Array.isArray(p.sprinkle) || !p.sprinkle.length) throw new DesignError(`featureTree palette.sprinkle must be a non-empty list of [part, colour] pairs, e.g. [['leaf plate', 'lime'], ['flower', 'white']] (a plain colour means a leaf plate)`);
      let conv = false;
      const sp = p.sprinkle.map((e, i) => {
        let pair = e;
        if (typeof e === 'string') { pair = ['leaf plate', e]; conv = true; }
        else if (e && !Array.isArray(e) && typeof e === 'object') { pair = [e.part || 'leaf plate', e.colour || e.color]; conv = true; }
        if (!Array.isArray(pair) || pair.length !== 2) throw new DesignError(`featureTree palette.sprinkle[${i}] must be a [part, colour] pair, e.g. ['leaf plate', 'lime'] (got ${JSON.stringify(e)})`);
        if (!P.typeKey(pair[0])) throw new DesignError(`featureTree palette.sprinkle[${i}]: unknown part "${pair[0]}" (e.g. 'leaf plate', 'flower', 'round plate 1x1'; entries are [part, colour])`);
        chk(pair[1], `sprinkle[${i}]`);
        return pair;
      });
      return conv ? Object.assign({}, p, { sprinkle: sp }) : p;
    }
    function tf(x, z) {            // local cell → world cell (cells are unit squares; mirror maps x → 2c-1-x)
      for (let i = xf.length - 1; i >= 0; i--) {
        const t = xf[i];
        if (t.mx !== undefined) x = 2 * t.mx - 1 - x;
        if (t.mz !== undefined) z = 2 * t.mz - 1 - z;
        if (t.dx) x += t.dx; if (t.dz) z += t.dz;
      }
      return [x, z];
    }
    const ty = y => xf.reduce((s, t) => s + (t.dy || 0), y);
    function flips() { let fx = false, fz = false; for (const t of xf) { if (t.mx !== undefined) fx = !fx; if (t.mz !== undefined) fz = !fz; } return [fx, fz]; }
    function set(x, y, z, c, o = {}) {
      if (!Number.isFinite(x + y + z)) throw new DesignError('Non-numeric coordinate in a shape');
      const [wx, wz] = tf(Math.round(x), Math.round(z));
      const wy = ty(Math.round(y));
      if (wy < 0) return;
      // B.studs(true): smooth tops are only kept where a helper insists (paths, paving, water); roofs and ground show studs
      const top = studMode && o.top === 'tile' && !o.keepTile ? 'studs' : (o.top || 'studs');
      const key = K(wx, wy, wz);
      if (vegCall) { const v = vox.get(key); if (v && wy > vegCall.floor && !vegKeys.has(key) && !VEG_TAGS[v.tag]) vegHit(vegCall, key, v); vegKeys.add(key); }
      else if (vegKeys.size) vegKeys.delete(key);
      vox.set(key, { c, g, s: shape, top, style: o.style || null, tag: o.tag || null });
    }
    function del(x, y, z) { const [wx, wz] = tf(Math.round(x), Math.round(z)), key = K(wx, ty(Math.round(y)), wz); vox.delete(key); if (vegKeys.size) vegKeys.delete(key); }
    function need(v, name) { if (!Number.isFinite(v)) throw new DesignError(`${name} must be a number (got ${v})`); return v; }


    // ---- internals for the style helpers ----
    const GT = { tag: 'ground' };
    const FACE = { n: [0, -1], s: [0, 1], e: [1, 0], w: [-1, 0] };
    const TREE_PALETTES = {
      autumn: { trunk: 'reddishbrown', base: 'darkorange', under: 'orange', top: ['yellow', 'brightlightorange', 'orange', 'yellow', 'brightlightorange'], sprinkle: [['leaf plate', 'yellow'], ['leaf plate', 'brightlightorange'], ['leaf plate', 'orange']] },
      blossom: { trunk: 'darkbrown', base: 'pink', under: 'blossompink', top: ['blossompink', 'pink', 'white', 'blossompink', 'blossompink'], sprinkle: [['flower', 'white'], ['flower', 'pink'], ['flower', 'blossompink'], ['leaf plate', 'brightgreen']] },
      summer: { trunk: 'reddishbrown', base: 'darkgreen', under: 'green', top: ['green', 'brightgreen', 'green', 'lime', 'brightgreen'], sprinkle: [['leaf plate', 'lime'], ['leaf plate', 'brightgreen'], ['leaf plate', 'green']] },
      fruit: { trunk: 'reddishbrown', base: 'darkgreen', under: 'green', top: ['green', 'brightgreen', 'green'], sprinkle: [['round plate 1x1', 'orange'], ['round plate 1x1', 'orange'], ['leaf plate', 'brightgreen']] },
    };
    function rng(seed) { let a = (seed * 2654435761) >>> 0 || 1; return () => { a = (a + 0x6D2B79F5) | 0; let t = Math.imul(a ^ (a >>> 15), 1 | a); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; }; }
    // featureTree sturdy: 'mottled2' (engine9): after the 'mottled' crown is laid out (same draws, so undoing every side
    // mottle gives the 'mottled' tree exactly), rim cells of the crown layers above the widest one (the canopy's sides,
    // which 'mottled' leaves in horizontal band stripes) are recoloured with another top colour from their own random
    // stream. A side mottle never sits on another mottle, never next to one in its layer, and only on a cell below that
    // is itself held from below (not a growth-rim overhang, which the ring above clamps). compile's mottleGuard then
    // undoes the ones the packer punishes. o.mottleSides: 0..1, share of candidate rim cells (default 0.5).
    function mottleSides(o, x, z, y, th, grow, cells, bands, mots, pal) {
      const R2 = rng(((o.seed || (x * 31 + z * 7 + 1)) * 7919 + 17) >>> 0), ps = typeof o.mottleSides === 'number' ? o.mottleSides : 0.5;
      const R0 = Math.max(...[...cells[grow]].map(kk => { const [i, j] = kk.split(',').map(Number); return Math.max(Math.abs(i - x), Math.abs(j - z)); })) + 3;
      const [ax, az] = tf(x - R0, z - R0), [bx, bz] = tf(x + 1 + R0, z + 1 + R0);
      const tree = { cells: [], x0: Math.min(ax, bx), x1: Math.max(ax, bx), z0: Math.min(az, bz), z1: Math.max(az, bz), y0: ty(y), y1: ty(y + th + cells.length) + 3 };
      let side = new Set();
      const N4 = [[1, 0], [-1, 0], [0, 1], [0, -1]];
      for (let k = grow + 1; k < cells.length; k++) {
        const cur = new Set(), yy = y + th + k, band = bands[k];
        const alt = pal.top.filter(c => col(c) !== col(band)); if (!alt.length || k < 2) { side = cur; continue; }
        for (const kk of [...cells[k]].sort()) {
          const [i, j] = kk.split(',').map(Number);
          if (N4.every(([a, b]) => cells[k].has((i + a) + ',' + (j + b)))) continue;          // not on the rim
          if (!cells[k - 1].has(kk) || !cells[k - 2].has(kk) || mots[k - 1].has(kk) || side.has(kk) || mots[k].has(kk)) continue;
          if (N4.some(([a, b]) => cur.has((i + a) + ',' + (j + b)) || mots[k].has((i + a) + ',' + (j + b)))) continue;
          if (R2() >= ps) continue;
          const v = getV(i, yy, j); if (!v) continue;
          const c = col(alt[Math.floor(R2() * alt.length)]), [wx, wz] = tf(i, j);
          v.c = c; cur.add(kk);
          tree.cells.push({ key: K(wx, ty(yy), wz), ref: v, band: col(band) });
        }
        side = cur;
      }
      if (tree.cells.length) mot2.push(tree);
    }
    function getV(x, y, z) { const [wx, wz] = tf(Math.round(x), Math.round(z)); return vox.get(K(wx, ty(Math.round(y)), wz)); }
    function ringCells(x, z, w, d) {
      const out = [];
      for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) {
        let s = ''; if (j === 0) s += 'n'; if (j === d - 1) s += 's'; if (i === 0) s += 'w'; if (i === w - 1) s += 'e';
        if (s) out.push([x + i, z + j, s]);
      }
      return out;
    }
    function markPart(idx, t, x, z, y, r = 0) {
      t = P.typeKey(t); const T = P.TYPES[t], rw = (r & 1) ? T.d : T.w, rd = (r & 1) ? T.w : T.d;
      const [ax, az] = tf(x, z), [bx, bz] = tf(x + rw - 1, z + rd - 1), wy = ty(y);
      const q = { t, r: wrOf(T, r), x0: Math.min(ax, bx), z0: Math.min(az, bz), rw, rd, y: wy };
      // the cached index stays valid only while every part pushed since it was built was marked into it, in order, with
      // the same footprint (engine6); anything else poisons it and the next occIndex() rebuilds from scratch
      if (idx === idxCache && idx.upTo >= 0) {
        const l = parts[idx.upTo];
        if (idx.upTo === parts.length - 1 && l.t === q.t && l.r === q.r && l.x0 === q.x0 && l.z0 === q.z0 && l.rw === q.rw && l.rd === q.rd && l.y === q.y) idx.upTo++;
        else idx.upTo = -1;
      }
      addIdx(idx, q);
    }
    function wrOf(T, r) { const [fx, fz] = flips(); const corner = T.kind === 'corner' || T.kind === 'eavecorner'; let wr = r; if (fx) wr = (corner ? [3, 2, 1, 0] : [0, 3, 2, 1])[wr]; if (fz) wr = (corner ? [1, 0, 3, 2] : [2, 1, 0, 3])[wr]; return wr; }
    function addIdx(idx, p) {
      const T = P.TYPES[p.t], h = Math.max(1, Math.ceil(T.h));
      for (const c of P.placedCells({ t: p.t, r: p.r, x: p.x0 + p.rw / 2, z: p.z0 + p.rd / 2 })) {
        if (!T.soft) for (let k = 0; k < h; k++) idx.occ.add(K(c.x, p.y + k, c.z));
        if (c.top) idx.top.add(K(c.x, p.y + Math.round(T.h), c.z));
        if (c.bot) idx.bot.add(K(c.x, p.y, c.z));
      }
    }
    // Occupancy index of the explicit parts (world cells). Cached between calls (engine6): B.meadow, B.scatter,
    // B.figures, B.water... used to rebuild it from every part on each call. The cache is caught up with the parts pushed
    // since (addIdx of each, exactly what a rebuild does), and rebuilt when a part was removed (B.clear) or a helper marked
    // something that is not the next pushed part. Sets, so the contents are identical to a rebuild.
    let idxCache = null, partsGen = 0;
    function occIndex() {
      const c = idxCache;
      if (c && c.gen === partsGen && c.upTo >= 0 && c.upTo <= parts.length) {
        for (let i = c.upTo; i < parts.length; i++) addIdx(c, parts[i]);
        c.upTo = parts.length; return c;
      }
      const idx = { occ: new Set(), top: new Set(), bot: new Set(), gen: partsGen, upTo: parts.length }; for (const p of parts) addIdx(idx, p);
      idxCache = idx; return idx;
    }
    function freeCell(idx, x, y, z) { const [wx, wz] = tf(Math.round(x), Math.round(z)), k = K(wx, ty(Math.round(y)), wz); return !vox.has(k) && !idx.occ.has(k); }
    function supportAt(idx, x, y, z) {
      const [wx, wz] = tf(Math.round(x), Math.round(z)), wy = ty(Math.round(y));
      if (wy === 0) return !base || (wx >= 0 && wz >= 0 && wx < base.w && wz < base.d);
      return vox.has(K(wx, wy - 1, wz)) || idx.top.has(K(wx, wy, wz));
    }
    // Warning hint (engine6): for a scatter or figures call that fell short, the y most of the region's cells would take:
    // per cell (up to ~600 sampled) the lowest y from 0 with a free cell and a stud under it; returns the most common one
    // when it differs from the asked y and holds at least a third of the cells: { y, share }.
    function openY(idx, x, z, w, d, y0) {
      const hist = new Map(), step = Math.max(1, Math.round(Math.sqrt(w * d / 600))), ymax = Math.max(0, Math.round(y0)) + 60;
      let n = 0;
      for (let i = 0; i < w; i += step) for (let j = 0; j < d; j += step) {
        n++;
        for (let yy = 0; yy <= ymax; yy++) if (freeCell(idx, x + i, yy, z + j) && supportAt(idx, x + i, yy, z + j)) { hist.set(yy, (hist.get(yy) || 0) + 1); break; }
      }
      let best = null; for (const [yy, c] of hist) if (!best || c > best[1] || (c === best[1] && yy < best[0])) best = [yy, c];
      if (!best || best[0] === Math.round(y0) || best[1] * 3 < n) return null;
      return { y: best[0], share: Math.round(100 * best[1] / n) };
    }
    // Place part t with its min corner at (x, z) if every cell is free and every bottom cell has a stud under it.
    // miss (optional): counts why a free spot was refused: .tile = a stud-less part top (tile) under it, .empty = nothing
    // under it (y above the ground, or off the base).
    function tryPlace(idx, t, x, z, y, c, opts = {}, miss) {
      const key = P.typeKey(t); if (!key) throw new DesignError(`Unknown part "${t}"`);
      const T = P.TYPES[key], h = Math.max(1, Math.ceil(T.h));
      const cells = P.placedCells({ t: key, r: 0, x: x + T.w / 2, z: z + T.d / 2 });
      let held = false;
      for (const cc of cells) {
        // every cell of the part's full height must be free. Soft parts (leaves, foliage) may share cells with other soft
        // parts but not with voxels: an explicit part deletes the voxels it overlaps, so a bush placed into a tree trunk
        // used to cut the trunk and float the canopy (uni7 Columbia: 31 parts). engine5 fix.
        for (let k = 0; k < h; k++) if (!freeCell(idx, cc.x, y + k, cc.z)) return false;
        if (cc.bot) {
          if (!supportAt(idx, cc.x, y, cc.z)) {
            if (miss) { const [wx, wz] = tf(Math.round(cc.x), Math.round(cc.z)), wy = ty(Math.round(y)); if (wy > 0 && idx.occ.has(K(wx, wy - 1, wz))) miss.tile++; else miss.empty++; }
            return false;
          }
          held = true;
        }
      }
      if (!held) return false;
      B.part(key, x, z, y, c, 0, opts); markPart(idx, key, x, z, y);
      return true;
    }

    const B = {
      BRICK: 3, PLATE: 1,
      title(t) { meta.title = String(t); return B; },
      description(t) { meta.description = String(t); return B; },
      meta(o) { if (o.title) meta.title = String(o.title); if (o.description) meta.description = String(o.description); return B; },
      note(t) { notes.push(String(t)); },
      // Default camera when the model opens: '3/4', 'front', 'top', or [azimuth, elevation] in radians.
      view(v, o) { meta.view = v; if (o && o.fit) meta.viewFit = String(o.fit); return B; },   // {fit: 'box'}: fit the camera to the projected box
      // Metric hint only (engine9, tools/test.js --lively): a backdrop rectangle (a mountain, cliff or skyline relief behind
      // the site) whose cells are left out of the lively ratios: occ, hero, props/40, plants and studs are measured over
      // the rest of the base, so adding scenery behind a site doesn't lower its scores. Repeatable. Builds nothing.
      backdrop(x, z, w, d) {
        const [ax, az] = tf(need(x, 'x'), need(z, 'z')), [bx, bz] = tf(x + need(w, 'w') - 1, z + need(d, 'd') - 1);
        (meta.backdrop = meta.backdrop || []).push([Math.min(ax, bx), Math.min(az, bz), Math.max(ax, bx), Math.max(az, bz)]);
        return B;
      },
      // Metric hint only (tools/test.js --lively): the hero building's footprint, for pit, valley or hillside scenes where
      // the automatic hero (the largest cluster above the edge ground) is wrong. Builds nothing.
      hero(x, z, w, d) {
        const [ax, az] = tf(need(x, 'x'), need(z, 'z')), [bx, bz] = tf(x + need(w, 'w') - 1, z + need(d, 'd') - 1);
        meta.hero = { x: Math.min(ax, bx), z: Math.min(az, bz), w: Math.abs(bx - ax) + 1, d: Math.abs(bz - az) + 1 };
        return B;
      },
      base(w, d, c = 'green') { baseReq = [w, d]; base = { w: Math.ceil(need(w, 'base width') / 16) * 16, d: Math.ceil(need(d, 'base depth') / 16) * 16, c: col(c) }; return B; },
      // Group everything created inside fn into a named sub-build. separate: built on its own then attached.
      sub(name, fn, o = {}) {
        const prev = g;
        groups.push({ name: String(name), separate: !!o.separate });
        g = groups.length - 1;
        try { fn(B); } finally { g = prev; }
        return B;
      },
      at(dx, dy, dz, fn) { xf.push({ dx: Math.round(dx), dy: Math.round(dy), dz: Math.round(dz) }); try { fn(B); } finally { xf.pop(); } return B; },
      // Mirror everything made in fn across the line between cells cx-1 and cx (so cells x ↔ 2cx-1-x).
      mirrorX(cx, fn) { xf.push({ mx: cx }); try { fn(B); } finally { xf.pop(); } return B; },
      mirrorZ(cz, fn) { xf.push({ mz: cz }); try { fn(B); } finally { xf.pop(); } return B; },
      // Draw fn, then the same thing mirrored (for symmetric designs).
      symmetricX(cx, fn) { fn(B); B.mirrorX(cx, fn); return B; },
      symmetricZ(cz, fn) { fn(B); B.mirrorZ(cz, fn); return B; },

      box(x, z, w, d, y, h, c, o = {}) {
        shape++; o = o || {};
        c = col(c); need(x, 'x'); need(z, 'z'); need(w, 'w'); need(d, 'd'); need(y, 'y'); need(h, 'h');
        for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) {
          if (o.hollow && i > 0 && j > 0 && i < w - 1 && j < d - 1) continue;
          for (let k = 0; k < h; k++) set(x + i, y + k, z + j, c, o);
        }
        return B;
      },
      walls(x, z, w, d, y, h, c, o = {}) { return B.box(x, z, w, d, y, h, c, Object.assign({ style: wallStyle }, o || {}, { hollow: true })); },
      wall(x0, z0, x1, z1, y, h, c, o = {}) {
        shape++; o = Object.assign({ style: wallStyle }, o || {});
        c = col(c);
        const n = Math.max(Math.abs(x1 - x0), Math.abs(z1 - z0));
        for (let s = 0; s <= n; s++) {
          const x = Math.round(x0 + (x1 - x0) * (n ? s / n : 0)), z = Math.round(z0 + (z1 - z0) * (n ? s / n : 0));
          for (let k = 0; k < h; k++) set(x, y + k, z, c, o);
        }
        return B;
      },
      cylinder(cx, cz, r, y, h, c, o = {}) {
        shape++; o = o || {};
        c = col(c);
        for (let i = Math.floor(cx - r) - 1; i <= Math.ceil(cx + r); i++) for (let j = Math.floor(cz - r) - 1; j <= Math.ceil(cz + r); j++) {
          const dd = Math.hypot(i + 0.5 - cx, j + 0.5 - cz);
          if (dd > r) continue;
          // hollow: a ring `wall` studs thick (default 1.05, which touches itself only at the corners where it steps
          // diagonally, so it packs as 1x1 stacks; wall: 1.6 or more gives a tied masonry drum)
          if ((o.hollow || o.wall > 0) && dd < r - (o.wall > 0 ? o.wall : 1.05)) continue;
          for (let k = 0; k < h; k++) set(i, y + k, j, c, o);
        }
        return B;
      },
      cone(cx, cz, r, y, h, c, o = {}) {
        shape++; o = o || {};
        c = col(c);
        if (r < 1) thinCones.push([cx, cz, r, ty(Math.round(y))]);   // r < 1 is only ever the centre cell(s): a stub, not a cone
        for (let k = 0; k < h; k++) {
          const rr = Math.max(0.72, r * (1 - k / h) + 0.35);   // never vanish: keep the centre cell(s)
          for (let i = Math.floor(cx - rr) - 1; i <= Math.ceil(cx + rr); i++) for (let j = Math.floor(cz - rr) - 1; j <= Math.ceil(cz + rr); j++)
            if (Math.hypot(i + 0.5 - cx, j + 0.5 - cz) <= rr) set(i, y + k, j, c, o);
        }
        return B;
      },
      sphere(cx, cy, cz, r, c, o = {}) {
        shape++; o = o || {};
        c = col(c);
        const ry = r * 2.5;   // plates are 0.4 studs tall
        for (let k = Math.floor(cy - ry); k <= Math.ceil(cy + ry); k++) for (let i = Math.floor(cx - r) - 1; i <= Math.ceil(cx + r); i++) for (let j = Math.floor(cz - r) - 1; j <= Math.ceil(cz + r); j++) {
          const dy = (k + 0.5 - cy) / 2.5;
          if (Math.hypot(i + 0.5 - cx, dy, j + 0.5 - cz) <= r) set(i, k, j, c, o);
        }
        return B;
      },
      dome(cx, cz, r, y, c, o = {}) {
        shape++; o = o || {};
        c = col(c);
        const hh = Math.round(r * 2.5);
        { const rr = r + 0.2, cells = [];
          for (let i = Math.floor(cx - rr) - 1; i <= Math.ceil(cx + rr); i++) for (let j = Math.floor(cz - rr) - 1; j <= Math.ceil(cz + rr); j++)
            if (Math.hypot(i + 0.5 - cx, j + 0.5 - cz) <= rr) cells.push(tf(i, j));
          domes.push({ cx, cz, r, y: ty(Math.round(y)), cells }); }
        for (let k = 0; k < hh; k++) {
          const rr = Math.sqrt(Math.max(0, 1 - (k / hh) ** 2)) * r + 0.2;
          for (let i = Math.floor(cx - rr) - 1; i <= Math.ceil(cx + rr); i++) for (let j = Math.floor(cz - rr) - 1; j <= Math.ceil(cz + rr); j++)
            if (Math.hypot(i + 0.5 - cx, j + 0.5 - cz) <= rr) set(i, y + k, j, c, o);
        }
        return B;
      },
      clear(x, z, w, d, y, h) {
        for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) for (let k = 0; k < h; k++) del(x + i, y + k, z + j);
        for (let n = parts.length - 1; n >= 0; n--) {                     // explicit parts fully inside go too
          const p = parts[n], [ax, az] = tf(x, z), [bx, bz] = tf(x + w - 1, z + d - 1), wy = ty(y);
          const lx = Math.min(ax, bx), hx = Math.max(ax, bx), lz = Math.min(az, bz), hz = Math.max(az, bz);
          if (p.x0 >= lx && p.x0 + p.rw - 1 <= hx && p.z0 >= lz && p.z0 + p.rd - 1 <= hz && p.y >= wy && p.y < wy + h) { parts.splice(n, 1); partsGen++; }
        }
        return B;
      },
      paint(x, z, w, d, y, h, c) {
        c = col(c);
        for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) for (let k = 0; k < h; k++) {
          const [wx, wz] = tf(x + i, z + j), key = K(wx, ty(y + k), wz);
          const v = vox.get(key); if (v) v.c = c;
        }
        return B;
      },
      // Explicit part. (x, z) is the min corner cell of its footprint after rotation; r = quarter turns.
      // Slopes face +z (south) at r=0, +x at r=1, -z at r=2, -x at r=3.
      part(type, x, z, y, c, r = 0, o = {}) {
        const t = P.typeKey(type);
        if (!t) throw new DesignError(`Unknown part "${type}". Known parts: ${Object.keys(P.TYPES).filter(k => !/^(plate|brick|tile) \d/.test(k)).join(', ')}, and brick/plate/tile AxB`);
        c = col(c); r = ((Math.round(r) % 4) + 4) % 4;
        need(x, 'x'); need(z, 'z'); need(y, 'y');
        const T = P.TYPES[t], rw = (r & 1) ? T.d : T.w, rd = (r & 1) ? T.w : T.d;
        const [ax, az] = tf(x, z), [bx, bz] = tf(x + rw - 1, z + rd - 1);
        const [fx, fz] = flips();
        let wr = r;
        // Corner slopes face two ways at once (r=0: +x and +z), so a mirror swaps them to a different quarter turn.
        const corner = T.kind === 'corner' || T.kind === 'eavecorner';
        if (fx) wr = (corner ? [3, 2, 1, 0] : [0, 3, 2, 1])[wr];
        if (fz) wr = (corner ? [1, 0, 3, 2] : [2, 1, 0, 3])[wr];
        parts.push({ t, c, x0: Math.min(ax, bx), z0: Math.min(az, bz), y: ty(Math.round(y)), r: wr, rw, rd, g, o });
        return B;
      },
      // ---- Architecture helpers ----
      // 45° roof built from real slope bricks. axis 'x': ridge runs east-west (slopes face north and south).
      gable(x, z, w, d, y, c, o = {}) {
        c = col(c); const wc = o.wall ? col(o.wall) : c, ov = o.overhang || 0;
        const alongX = (o.axis || 'x') === 'x';
        const L = alongX ? w : d, D = alongX ? d : w;   // L along ridge, D across
        const cell = (a, b) => alongX ? [x + a, z + b] : [x + b, z + a];
        // gaps: [[gx, gz, gw, gd], ...] rectangles (same coordinates as x, z) left open through every layer of the roof,
        // for chimneys, cupolas and dormers to rise through. A slope column is dropped when any of its cells is in a gap.
        const gaps = (o.gaps || []).map(q => q.map(Number));
        const inGap = (a, b) => { if (!gaps.length) return false; const [cx, cz] = cell(a, b); return gaps.some(([gx, gz, gw, gd]) => cx >= gx && cx < gx + gw && cz >= gz && cz < gz + gd); };
        let k = 0;
        for (; 2 * k < D; k++) {
          const yy = y + 3 * k, rows = D - 2 * k; shape++;
          if (rows >= 4) {
            for (const side of [0, 1]) {
              const b = side ? D - 2 - k : k;       // min row of this 2-deep slope strip
              const r = alongX ? (side ? 0 : 2) : (side ? 1 : 3);
              // runs of open columns (one run from -ov to L + ov when there are no gaps)
              const runs = [];
              for (let a = -ov; a < L + ov; a++) {
                if (inGap(a, b) || inGap(a, b + 1)) continue;
                if (runs.length && runs[runs.length - 1][1] === a) runs[runs.length - 1][1] = a + 1; else runs.push([a, a + 1]);
              }
              for (const [a0, a1] of runs) {
                let a = a0;
                while (a < a1) {
                  const n = Math.min(4, a1 - a); const sz = n >= 4 ? 4 : n >= 2 ? 2 : 1;
                  const [cx, cz] = cell(a, b);
                  B.part(sz === 4 ? 'slope45 2x4' : sz === 2 ? 'slope45 2x2' : 'slope45 2x1', cx, cz, yy, c, r);
                  a += sz;
                }
              }
            }
            for (let a = 0; a < L; a++) for (let b = k + 2; b < D - 2 - k; b++) {
              if (inGap(a, b)) continue;
              const [cx, cz] = cell(a, b); const end = a === 0 || a === L - 1;
              for (let q = 0; q < 3; q++) set(cx, yy + q, cz, end ? wc : (o.fill ? col(o.fill) : wc));
            }
          } else if (rows >= 2) {
            for (let a = -ov; a < L + ov; a++) {
              if (inGap(a, k) || inGap(a, k + 1) || (rows > 2 && inGap(a, k + 2))) continue;
              const [cx, cz] = cell(a, k);
              if (rows === 2) B.part('slope45 2x1 double', cx, cz, yy, c, alongX ? 0 : 1);
              else { B.part('slope45 2x1 double', cx, cz, yy, c, alongX ? 0 : 1); const [ex, ez] = cell(a, k + 2); B.part('cheese', ex, ez, yy, c, alongX ? 0 : 1); }
            }
            k++; break;
          } else {
            for (let a = -ov; a < L + ov; a++) { if (inGap(a, k)) continue; const [cx, cz] = cell(a, k); B.part('brick 1x1', cx, cz, yy, c); B.part('tile 1x1', cx, cz, yy + 3, c); }
            k++; break;
          }
        }
        return y + 3 * k;
      },
      // Hipped roof: slopes on all four sides, shrinking by one stud per brick.
      hip(x, z, w, d, y, c, o = {}) {
        c = col(c);
        let k = 0;
        for (; ; k++) {
          const W = w - 2 * k, D = d - 2 * k, yy = y + 3 * k, x0 = x + k, z0 = z + k;
          if (W < 4 || D < 4) {
            if (W >= 2 && D >= 2) {
              if (W <= D) for (let b = 0; b < D; b++) B.part(W >= 2 ? 'slope45 2x1 double' : 'tile 1x1', x0, z0 + b, yy, c, 1);
              else for (let a = 0; a < W; a++) B.part('slope45 2x1 double', x0 + a, z0, yy, c, 0);
              if (W % 2 || D % 2) { /* odd leftovers are covered below */ }
            }
            return yy + 3;
          }
          // corners
          B.part('slope45 corner', x0, z0, yy, c, 2); B.part('slope45 corner', x0 + W - 2, z0, yy, c, 1);
          B.part('slope45 corner', x0 + W - 2, z0 + D - 2, yy, c, 0); B.part('slope45 corner', x0, z0 + D - 2, yy, c, 3);
          const run = (len, fn) => { let a = 0; while (a < len) { const n = len - a, sz = n >= 4 ? 4 : n >= 2 ? 2 : 1; fn(a, sz); a += sz; } };
          run(W - 4, (a, sz) => { const t = sz === 4 ? 'slope45 2x4' : sz === 2 ? 'slope45 2x2' : 'slope45 2x1';
            B.part(t, x0 + 2 + a, z0, yy, c, 2); B.part(t, x0 + 2 + a, z0 + D - 2, yy, c, 0); });
          run(D - 4, (b, sz) => { const t = sz === 4 ? 'slope45 2x4' : sz === 2 ? 'slope45 2x2' : 'slope45 2x1';
            B.part(t, x0, z0 + 2 + b, yy, c, 3); B.part(t, x0 + W - 2, z0 + 2 + b, yy, c, 1); });
          for (let a = 2; a < W - 2; a++) for (let b = 2; b < D - 2; b++) for (let q = 0; q < 3; q++) set(x0 + a, yy + q, z0 + b, o.fill ? col(o.fill) : 'lightgray');
        }
      },
      // Cornice / eave: a one-plate course projecting one stud beyond the rectangle x,z,w,d at height y. Built from
      // explicit 2-wide plates that straddle the wall edge (one row on the wall, one row out), so no rim piece floats.
      // The wall top at y must offer studs along its outer ring. Returns y + 1.
      ledge(x, z, w, d, y, c, o = {}) {
        // split so no run ends in a lone 1-stud piece (it would land on an unsupported corner)
        const pick = n => n >= 10 ? 8 : n === 9 ? 6 : n === 7 ? 4 : n === 5 ? 3 : Math.min(n, 8);
        const run = (len, fn) => { let a = 0; while (a < len) { const sz = pick(len - a); fn(a, sz); a += sz; } };
        const t = sz => sz === 1 ? 'plate 1x2' : 'plate 2x' + sz;
        // north and south strips run the full width including the corners
        run(w + 2, (a, sz) => { if (sz === 1) { B.part('plate 1x2', x - 1 + a, z - 1, y, c, 1); B.part('plate 1x2', x - 1 + a, z + d - 1, y, c, 1); return; }
          B.part(t(sz), x - 1 + a, z - 1, y, c, 0); B.part(t(sz), x - 1 + a, z + d - 1, y, c, 0); });
        // west and east strips between them
        run(d - 2, (b, sz) => { if (sz === 1) { B.part('plate 1x2', x - 1, z + 1 + b, y, c, 0); B.part('plate 1x2', x + w - 1, z + 1 + b, y, c, 0); return; }
          B.part(t(sz), x - 1, z + 1 + b, y, c, 1); B.part(t(sz), x + w - 1, z + 1 + b, y, c, 1); });
        return y + 1;
      },
      window(x, z, y, facing = 'z', o = {}) {   // facing 'x' → window in a wall running along z
        const type = o.size === 3 ? 'window 1x2x3' : o.wide ? 'window 1x4x3' : 'window 1x2x2';
        B.part(type, x, z, y, o.color || 'white', facing === 'x' ? 1 : 0, { glass: o.glass || 'transclear' });
        return B;
      },
      door(x, z, y, facing = 'z', o = {}) {
        B.part(o.small ? 'door 1x2x3' : 'door 1x4x6', x, z, y, o.color || 'white', facing === 'x' ? 1 : 0, { leaf: o.leaf || 'reddishbrown' });
        return B;
      },
      // Trees. (x, z) is the trunk cell. pine: 2x2 pine on a round 2x2 plate (min corner x, z);
      // round: 4x4 leafy tree on a two-brick trunk; bricks: stacked-brick evergreen of `size` tiers.
      tree(x, z, y, o = {}) {
        const kind = o.kind || 'pine';
        if (kind === 'pine') {
          B.part('round plate 2x2', x, z, y, 'reddishbrown');
          B.part('pine 2x2', x, z, y + 1, o.color || 'darkgreen');
        } else if (kind === 'round') {
          // sturdy: true (engine6) → a trunk of two round 2x2 bricks (min corner x, z: centred under the 4x4 crown), so no
          // one-stud joint carries the tree (0 weak joints instead of 1 when the tree stands on anything but the baseplate)
          // sturdy: 'slim' (engine7) → a plate 2x2 base at (x, z) and two round 1x1 bricks threaded on a bar (pinned, and
          // the bar is in the parts list): a slim trunk with 0 weak joints; the crown sits one plate higher.
          if (o.sturdy === 'slim') { B.part('tree 4x4', x - 1, z - 1, slimTrunk(x, z, y, 7, 'reddishbrown', o), o.color || 'green'); return B; }
          const tk = o.sturdy ? 'round brick 2x2' : 'round brick 1x1';
          B.part(tk, x, z, y, 'reddishbrown'); B.part(tk, x, z, y + 3, 'reddishbrown');
          B.part('tree 4x4', x - 1, z - 1, y + 6, o.color || 'green');
        } else {
          const s = o.size || 3, cc = o.color || 'darkgreen', tk = o.sturdy ? 'round brick 2x2' : 'round brick 1x1';
          let yy = y + 6;
          if (o.sturdy === 'slim') yy = slimTrunk(x, z, y, 7, 'reddishbrown', o);
          else { B.part(tk, x, z, y, 'reddishbrown'); B.part(tk, x, z, y + 3, 'reddishbrown'); }
          for (let r = s; r >= 1; r--) { B.box(x - (r - 1), z - (r - 1), 2 * r - 1, 2 * r - 1, yy, 2, cc); yy += 2; }
          B.part('cone 1x1', x, z, yy, cc);
        }
        return B;
      },
      flower(x, z, y, c = 'red') { B.part('flower', x, z, y, c); return B; },
      fence(x0, z0, x1, z1, y, c = 'white') {
        const alongX = z0 === z1; const n = alongX ? Math.abs(x1 - x0) + 1 : Math.abs(z1 - z0) + 1;
        const sx = Math.min(x0, x1), sz = Math.min(z0, z1);
        let a = 0;
        while (a + 4 <= n) { B.part('fence 1x4', alongX ? sx + a : sx, alongX ? sz : sz + a, y, c, alongX ? 0 : 1); a += 4; }
        for (; a < n; a++) B.part('plate 1x1', alongX ? sx + a : sx, alongX ? sz : sz + a, y, c);
        return B;
      },
      lamp(x, z, y, c = 'black') { B.part('lamp', x, z, y, c); return B; },
      // Quick rectangular tile path (smooth top)
      path(x, z, w, d, y, c = 'tan') { return B.box(x, z, w, d, y, 1, c, { top: 'tile', keepTile: true }); },
      // ======================= Style helpers (docs/set-study/SYNTHESIS.md) =======================
      // All opt-in. Each builds only supported, connected parts. Random choices use a seeded RNG (o.seed), so a design
      // compiles to the same model every time.
      studs(on = true) { studMode = !!on; return B; },
      // Model-wide brickifier options (engine7), all off by default: B.options({ coveredTiles: 'plate' }) → a tile-topped
      // cell (B.path, paving, B.box top: 'tile') with anything above it anywhere in its column (a building's floor, the
      // ground under a hollow range or a tower) is packed as a plate instead of a tile: plates come up to 6x16 and tiles
      // only to 2x6, so hidden paving costs ~2.5x fewer pieces. Open-sky cells stay tiles. Call once, anywhere.
      // B.options({ kit: 'shantou' }) (engine11): after the normal compile, re-express the model with only that supplier
      // kit's moulds and colours (src/kits.js; see kitify below). Off by default.
      options(o = {}) {
        for (const k of Object.keys(o)) if (!(k in OPT_KEYS)) throw new DesignError(`B.options: unknown option "${k}" (use ${Object.keys(OPT_KEYS).join(', ')})`);
        if (o.coveredTiles !== undefined && ![false, null, 'tile', 'plate', 'plate2'].includes(o.coveredTiles)) throw new DesignError(`B.options: coveredTiles must be 'plate2', 'plate' or 'tile'`);
        if (o.avoid !== undefined) { if (!Array.isArray(o.avoid)) throw new DesignError(`B.options: avoid must be a list like ['brick 1x8 darkred']`); o.avoid.forEach(parseAvoid); }
        if (o.kit && !kitDef(o.kit)) throw new DesignError(`B.options: unknown kit "${o.kit}" (kits: ${Object.keys((kits() || {}).KITS || {}).join(', ') || 'none loaded (src/kits.js)'})`);
        Object.assign(opts, o); return B;
      },
      // Brick walls: from here on B.walls and B.wall build in textured bricks ('masonry' = brick 1x2 / 1x4 with masonry
      // profile, 'log' = log bricks) unless a call passes its own style. B.brickWalls(false) turns it off.
      brickWalls(style = 'masonry') { wallStyle = style === true ? 'masonry' : style || null; if (wallStyle && !STYLE_SIZES[wallStyle]) throw new DesignError(`brickWalls: unknown style "${style}" (use 'masonry' or 'log')`); return B; },

      // Contrast string courses: 1..n plates of colour every `every` plates on the outer ring of a rectangle, from y0 to y1.
      // colours: ['reddishbrown','white','reddishbrown'] gives a sandwich; project: true makes the middle plate a B.ledge.
      bands(x, z, w, d, y0, y1, o = {}) {
        const every = o.every || 9, cols = (o.colours || [o.colour || 'white']).map(col);
        for (let yb = y0 + (o.start !== undefined ? o.start : every); yb + cols.length <= y1; yb += every) {
          cols.forEach((c, k) => {
            if (o.project && k === Math.floor(cols.length / 2)) { B.ledge(x, z, w, d, yb + k, c); return; }
            for (const [cx, cz] of ringCells(x, z, w, d)) B.paint(cx, cz, 1, 1, yb + k, 1, c);
          });
        }
        return B;
      },

      // Proud pilasters: a 1-stud rib every `every` studs on one face of an existing straight wall (x0,z0)-(x1,z1).
      // face: 'n'|'s'|'e'|'w' = the side the ribs stand on. Ribs are tied into the wall every other brick course
      // (a 1x2 brick through the wall), so they are never loose 1x1 stacks. Build the wall first; start at its base y.
      // tie: true (or 'brick') lays that tie as an explicit 1x2 brick through the rib and the wall cell behind it on every
      // other course (neighbouring ribs alternate courses; a 1x2 plate ties the first leftover plate when h is not a whole
      // number of courses), so tall ribs are not chains of 1x1 bricks. The default (a repaint the brickifier may or may not
      // bond) is unchanged.
      ribs(x0, z0, x1, z1, y, h, c, o = {}) {
        c = col(c);
        const face = o.face || 's', every = o.every || 2, off = o.offset || 0, alongX = z0 === z1;
        const brickTie = o.tie === true || o.tie === 'brick', ph = o.phase ? 1 : 0;   // phase: 1 → ties on the other courses (engine5)
        const [dx, dz] = FACE[face]; const n = alongX ? Math.abs(x1 - x0) + 1 : Math.abs(z1 - z0) + 1;
        for (let i = off; i < n; i += every) {
          const wx = alongX ? Math.min(x0, x1) + i : x0, wz = alongX ? z0 : Math.min(z0, z1) + i;
          for (let k = 0; k < h; k++) {
            const behind = getV(wx, y + k, wz); if (!behind) continue;
            const [rx, rz] = tf(wx + dx, wz + dz), key = K(rx, ty(y + k), rz);
            vox.set(key, { c, g, s: behind.s, top: 'studs', style: behind.style });
            if (!brickTie && o.tie !== false && (Math.floor(k / 3) + ph) % 2 === 0) behind.c = c;
          }
          if (brickTie) {
            const full = Math.floor(h / 3), rest = h - 3 * full, ax = Math.min(wx, wx + dx), az = Math.min(wz, wz + dz), r = dx ? 0 : 1;
            const tie = (k, n, t) => {                    // replace n plates of rib + wall at y+k with one explicit part
              const bs = []; for (let q = 0; q < n; q++) { const b = getV(wx, y + k + q, wz); if (!b || !getV(wx + dx, y + k + q, wz + dz)) return; bs.push(b); }
              for (let q = 0; q < n; q++) { del(wx, y + k + q, wz); del(wx + dx, y + k + q, wz + dz); }
              const pg = g; g = bs[0].g; try { B.part(t, ax, az, y + k, c, r); } finally { g = pg; }
            };
            const m = Math.round((i - off) / every);      // neighbouring ribs tie on alternate courses, so no wall cell is left alone
            for (let j = 0; j < full; j++) if ((j + m + ph) % 2 === 0) tie(3 * j, 3, 'brick 1x2');
            if (rest) tie(3 * full, 1, 'plate 1x2');
          }
          if (o.cap) B.part(o.cap === true ? 'tile 1x1' : o.cap, wx + dx, wz + dz, y + h, o.capColour || c);
        }
        return B;
      },
      pilasters(...a) { return B.ribs(...a); },

      // Windows set one stud back with a dark backing, in an existing 1-stud wall (x0,z0)-(x1,z1) facing `face`.
      // Each window: a sill plate and a head plate running through the wall, a hole h-2 plates tall, and a dark (or lit:
      // back 'transyellow') panel one stud inside. The cells one stud inside the wall must be empty at those heights.
      recessWindows(x0, z0, x1, z1, y, o = {}) {
        const face = o.face || 's', ww = o.w || 1, h = o.h || 9, every = o.every || (ww + 1), off = o.offset || 0, alongX = z0 === z1;
        const [dx, dz] = FACE[face], n = alongX ? Math.abs(x1 - x0) + 1 : Math.abs(z1 - z0) + 1;
        const back = col(o.back || 'black');
        for (let i = off; i + ww <= n; i += every) {
          const wx = alongX ? Math.min(x0, x1) + i : x0, wz = alongX ? z0 : Math.min(z0, z1) + i;
          const wv = getV(wx, y, wz), wallC = wv ? wv.c : 'lightgray';
          const sill = o.sill ? col(o.sill) : wallC, head = o.head ? col(o.head) : wallC;
          B.clear(wx, wz, alongX ? ww : 1, alongX ? 1 : ww, y, h);
          const px = alongX ? wx : Math.min(wx, wx - dx), pz = alongX ? Math.min(wz, wz - dz) : wz;   // plate min corner (wall + inside cell)
          const pt = ww === 1 ? 'plate 1x2' : 'plate 2x' + ww, pr = alongX ? (ww === 1 ? 1 : 0) : (ww === 1 ? 0 : 1);
          B.part(pt, px, pz, y, sill, pr); B.part(pt, px, pz, y + h - 1, head, pr);
          shape++;
          for (let a = 0; a < ww; a++) for (let k = 1; k < h - 1; k++) set(alongX ? wx + a : wx - dx, y + k, alongX ? wz - dz : wz + a, back);
        }
        return B;
      },

      // Ghost bricks: seeded random 1x2/1x3 runs, one brick course tall, repainted darker/lighter over the exposed faces of
      // existing voxels in the region. density: ghosts per stud² of wall face (0.06 = ZHEGAO ghosts, 0.15 = weathering).
      weather(x, z, w, d, y, h, o = {}) {
        const cols = (o.colours || [o.colour || 'darktan']).map(col), dens = o.density || 0.06, R = rng(o.seed || 7);
        const [ax, az] = tf(x, z), [bx, bz] = tf(x + w - 1, z + d - 1);
        const lx = Math.min(ax, bx), hx = Math.max(ax, bx), lz = Math.min(az, bz), hz = Math.max(az, bz);
        const Y0 = ty(y);
        for (let yy = Y0; yy + 3 <= Y0 + h; yy += 3) {
          const cand = [];
          for (let cx = lx; cx <= hx; cx++) for (let cz = lz; cz <= hz; cz++) {
            const v = vox.get(K(cx, yy, cz)); if (!v || cols.includes(v.c)) continue;
            const ez = !vox.has(K(cx, yy, cz - 1)) || !vox.has(K(cx, yy, cz + 1)), ex = !vox.has(K(cx - 1, yy, cz)) || !vox.has(K(cx + 1, yy, cz));
            if (ez || ex) cand.push([cx, cz, v.c, ez]);
          }
          let n = cand.length * 1.2 * dens; const count = Math.floor(n) + (R() < n % 1 ? 1 : 0);
          for (let q = 0; q < count && cand.length; q++) {
            const [cx, cz, base, ez] = cand[Math.floor(R() * cand.length)], len = R() < 0.5 ? 2 : 3, c = cols[Math.floor(R() * cols.length)];
            const run = [];
            for (let t = 0; t < len; t++) {
              const kx = ez ? cx + t : cx, kz = ez ? cz : cz + t;
              let ok = true;
              for (let k = 0; k < 3; k++) { const v = vox.get(K(kx, yy + k, kz)); if (!v || v.c !== base) ok = false; }
              if (!ok) break; run.push([kx, kz]);
            }
            if (run.length < 2) continue;
            for (const [kx, kz] of run) for (let k = 0; k < 3; k++) vox.get(K(kx, yy + k, kz)).c = c;
          }
        }
        return B;
      },

      // Seeded Poisson scatter of props over a region at height y, only on free cells that offer a stud.
      // items: part names or { part, colours, weight, head, trim }. density: items per stud² (default 1/40) or count.
      scatter(x, z, w, d, y, o = {}) {
        const items = (o.items || ['flower']).map(it => typeof it === 'string' ? { part: it } : it);
        const R = rng(o.seed || 11), area = w * d, target = o.count !== undefined ? o.count : Math.round(area * (o.density || 1 / 40));
        const minD = o.minDist !== undefined ? o.minDist : 1.6, idx = occIndex(), placed = [], yf = typeof y === 'function';
        const wsum = items.reduce((s, it) => s + (it.weight || 1), 0), miss = { tile: 0, empty: 0 };
        const maxTries = target * 40 + 50; let tries = 0;
        // sample: 'valid' (engine8) → draw spots only from the cells that can take a prop: y(x, z) finite, o.where(x, z)
        // true, the cell free at its y with a stud under it. A thin path across a big base then no longer runs out of tries.
        // Without it the spots are drawn over the whole rectangle as before (o.where still filters them).
        if (o.sample !== undefined && o.sample !== 'valid' && o.sample !== 'box') throw new DesignError(`${o._fn || 'B.scatter'}: sample must be 'valid' or 'box'`);
        let pool = null;
        if (o.sample === 'valid') {
          pool = [];
          for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) {
            const px = x + i, pz = z + j, py = yf ? Math.round(y(px, pz)) : y;
            if (!Number.isFinite(py) || (o.where && !o.where(px, pz)) || !freeCell(idx, px, py, pz) || !supportAt(idx, px, py, pz)) continue;
            pool.push([px, pz]);
          }
        }
        for (; placed.length < target && tries < maxTries && (!pool || pool.length); tries++) {
          let cx, cz;
          if (pool) [cx, cz] = pool[Math.floor(R() * pool.length)];
          else { cx = x + Math.floor(R() * w); cz = z + Math.floor(R() * d); }
          if (!pool && o.where && !o.where(cx, cz)) continue;
          if (placed.some(([px, pz]) => Math.hypot(px - cx, pz - cz) < minD)) continue;
          let r = R() * wsum, it = items[0]; for (const q of items) { r -= q.weight || 1; if (r <= 0) { it = q; break; } }
          const cs = it.colours || [it.colour || 'red'], c = cs[Math.floor(R() * cs.length)];
          const opts = {}; if (it.head) opts.head = Array.isArray(it.head) ? it.head[Math.floor(R() * it.head.length)] : it.head; if (it.trim) opts.trim = it.trim;
          // y may be a function (x, z) → y (engine6), e.g. the top() that B.terrain returns: each spot stands at its own y
          const yy = yf ? Math.round(y(cx, cz)) : y;
          if (yf && !Number.isFinite(yy)) continue;
          if (tryPlace(idx, it.part, cx, cz, yy, c, opts, miss)) placed.push([cx, cz]);
        }
        // fell short, and at least as many tries found no stud at y as items are missing, or the try limit ran out (a mostly
        // taken region; engine5): remember it for the compile warning (warning only). engine10: with sample: 'valid' every
        // shortfall is remembered (an empty or small pool used to end the loop with no miss counted, so no warning)
        if (placed.length < target && (pool || miss.tile + miss.empty >= target - placed.length || tries >= maxTries))
          skips.push({ fn: o._fn || 'B.scatter', people: o._fn === 'B.figures' || items.some(it => P.TYPES[P.typeKey(it.part)] && P.TYPES[P.typeKey(it.part)].kind === 'figure'),
            args: [x, z, w, d, yf ? 'y(x, z)' : y], placed: placed.length, target, tile: miss.tile, empty: miss.empty, cap: tries >= maxTries, valid: pool ? pool.length : null,
            hint: yf ? null : openY(idx, x, z, w, d, y) });
        return B;
      },

      // Flower carpet (PZX): optional base plate layer, then flowers on ~45% of cells plus grass stalks and leaf plates.
      meadow(x, z, w, d, y, o = {}) {
        // engine8: y may be a function (x, z) → y (as B.scatter; NaN skips a cell). A 2x2 block of big: true is used only
        // when its 4 cells agree on y. With a y function the base plate is off unless o.base names a colour (then a plate
        // is laid at each cell's y and the plants stand on it). where: (x, z) → bool keeps only the cells (2x2 blocks:
        // all 4) where it is true. full: true → no grass and no gaps: every free cell (big: every free 2x2 block) gets a
        // flower (share density / (density + leaves)) or a leaf (leaf plate; big: 'leaves').
        const yf = typeof y === 'function', where = o.where, full = !!o.full;
        if (where !== undefined && typeof where !== 'function') throw new DesignError('B.meadow: where must be a function (x, z) => true/false');
        let yy = y;
        if (yf) {
          const ok = (px, pz) => { const v = Math.round(y(px, pz)); return Number.isFinite(v) && (!where || where(px, pz)) ? v : NaN; };
          if (o.base) for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) { const v = ok(x + i, z + j); if (Number.isFinite(v)) B.box(x + i, z + j, 1, 1, v, 1, o.base, { tag: 'ground' }); }
          const off = o.base ? 1 : 0;
          yy = (px, pz) => ok(px, pz) + off;
        } else if (o.base !== null && o.base !== false) { B.box(x, z, w, d, y, 1, o.base || 'green', { tag: 'ground' }); yy = y + 1; }
        const at = (px, pz) => yf ? yy(px, pz) : where && !where(px, pz) ? NaN : yy;
        const R = rng(o.seed || 5), idx = occIndex(), dens = o.density !== undefined ? o.density : 0.45;
        const fc = o.colours || { white: 0.6, yellow: 0.2, orange: 0.1, red: 0.1 };
        const keys = Object.keys(fc), tot = keys.reduce((s, k) => s + fc[k], 0);
        const grass = full ? 0 : o.grass !== undefined ? o.grass : 0.08, leaves = o.leaves !== undefined ? o.leaves : 0.06;
        if (o.big) {
          // big: true → a 2x2 carpet for big lawns: per 2x2 block a 'flower 2x2' (density, default 0.35), 'leaves'
          // (leaves, default 0.15) or a grass stalk (grass), about a quarter of the pieces of the 1x1 carpet
          const bd = o.density !== undefined ? o.density : 0.35, bl = o.leaves !== undefined ? o.leaves : 0.15;
          const fb = full ? bd / Math.max(1e-9, bd + bl) : bd, fl = full ? 1 - fb : bl;
          for (let i = 0; i + 1 < w; i += 2) for (let j = 0; j + 1 < d; j += 2) {
            const r = R();
            let by = yy;
            if (yf || where) { by = at(x + i, z + j); if (!Number.isFinite(by) || at(x + i + 1, z + j) !== by || at(x + i, z + j + 1) !== by || at(x + i + 1, z + j + 1) !== by) continue; }
            if (r < fb) { let q = R() * tot, c = keys[0]; for (const k of keys) { q -= fc[k]; if (q <= 0) { c = k; break; } } tryPlace(idx, 'flower 2x2', x + i, z + j, by, c); }
            else if (r < fb + fl || full) tryPlace(idx, 'leaves', x + i, z + j, by, R() < 0.5 ? 'green' : 'brightgreen');
            else if (r < bd + bl + grass) tryPlace(idx, 'grass', x + i + (R() < 0.5 ? 0 : 1), z + j + (R() < 0.5 ? 0 : 1), by, R() < 0.5 ? 'green' : 'lime');
          }
          return B;
        }
        const fd = full ? dens / Math.max(1e-9, dens + leaves) : dens;
        for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) {
          const r = R();
          let cy = yy;
          if (yf || where) { cy = at(x + i, z + j); if (!Number.isFinite(cy)) continue; }
          if (r < fd) { let q = R() * tot, c = keys[0]; for (const k of keys) { q -= fc[k]; if (q <= 0) { c = k; break; } } tryPlace(idx, 'flower', x + i, z + j, cy, c); }
          else if (full) tryPlace(idx, 'leaf plate', x + i, z + j, cy, R() < 0.5 ? 'brightgreen' : 'green');
          else if (r < dens + grass) tryPlace(idx, 'grass', x + i, z + j, cy, R() < 0.5 ? 'green' : 'lime');
          else if (r < dens + grass + leaves) tryPlace(idx, 'leaf plate', x + i, z + j, cy, R() < 0.5 ? 'brightgreen' : 'green');
        }
        return B;
      },

      // Big feature tree (Wange): a 2x2 trunk at (x, z) and a canopy of plate layers that widen one stud per plate
      // (always reaching back to support), then a domed top of mixed seasonal colours with leaf/flower/fruit sprinkles.
      // palette: 'autumn' | 'blossom' | 'summer' | 'fruit' or { base, under, top: [...], sprinkle: [...], trunk }.
      // light: true → a street-tree version for rows (~50-80 pieces, few weak joints): size 3, trunk 7, one plate per
      // growth step, one colour per top layer (so the brickifier can use big plates) and fewer sprinkles.
      // engine7: sturdy: 'mottled' (or sturdy: true + mottle: true) → the sturdy banded core, but the dome cells open to the
      // sky (not on their layer's rim) are re-mottled with 1x1 plates of mixed top colours, each sitting inside a bigger
      // plate below and never on another mottled one, so big hero trees don't show contour stripes and keep ~0 weak joints.
      // mottle: 0..1 → the share of shell cells mottled (default 0.6). sturdy: 'slim' → a slim trunk of round 1x1 bricks on a
      // plate 2x2 base at (x, z), threaded on a bar (listed in the parts list) so its joints are pinned; the canopy's one-stud
      // seat on the trunk top is braced by the canopy's second layer, so it adds no weak joint (as sturdy: true).
      featureTree(x, z, y, o = {}) {
        const pal = typeof o.palette === 'object' ? treePalette(o.palette, o.sprinkle === 0) : TREE_PALETTES[o.palette || 'summer'] || TREE_PALETTES.summer;
        const L = !!o.light, Rr = o.size || (L ? 3 : 4), th = o.trunk || (L ? 7 : 9), R = rng(o.seed || (x * 31 + z * 7 + 1));
        const MOT2 = o.sturdy === 'mottled2', MOT = MOT2 || o.sturdy === 'mottled' || (!!o.sturdy && !!o.mottle), pm = typeof o.mottle === 'number' ? o.mottle : 0.6;
        if (o.sturdy === 'slim') slimTrunk(x, z, y, th, pal.trunk || 'reddishbrown', o);
        else { B.box(x, z, 2, 2, y, 1, pal.trunk || 'reddishbrown', { tag: 'trunk0' }); B.box(x, z, 2, 2, y + 1, th - 1, pal.trunk || 'reddishbrown', { tag: 'veg' }); }
        const cx = x + 1, cz = z + 1, radii = [];
        const puff = o.puff || (L ? 1 : 2);
        for (let r = 1.6; r < Rr + 0.6; r += 1.4 / puff) radii.push(r);
        for (let k = 0; k < Math.max(2, Math.round(Rr / 1.5)); k++) radii.push(Rr + 0.6);
        for (let r = Rr - 0.4; r > 0.9; r -= L ? 0.8 : 1.1) for (let q = 0; q < puff; q++) radii.push(r);
        const grow = radii.findIndex(r => r >= Rr + 0.6);
        shape++;
        const top = new Map();
        if (MOT) {
          // mottled sturdy dome (engine7): lay out every layer's cells first, then colour
          const cells = radii.map(r => { const a = new Set(); for (let i = Math.floor(cx - r) - 1; i <= Math.ceil(cx + r); i++) for (let j = Math.floor(cz - r) - 1; j <= Math.ceil(cz + r); j++) if (Math.hypot(i + 0.5 - cx, j + 0.5 - cz) <= r) a.add(i + ',' + j); return a; });
          // a mottled 1x1 only sits on a cell inside the layer below (all four neighbours there, so that cell is part of a
          // bigger plate) and never on another mottled cell: no one-stud stacks
          const inner = (q, i, j) => cells[q].has(i + ',' + j) && [[1, 0], [-1, 0], [0, 1], [0, -1]].every(([a, b]) => cells[q].has((i + a) + ',' + (j + b)));
          let prevM = new Set(), band = null;
          const bands = [], mots = [];
          radii.forEach((r, k) => {
            const yy = y + th + k;
            if (k <= grow + 1) shape++;
            if (k > grow) band = pal.top[Math.floor(R() * pal.top.length)];
            const curM = new Set(), nxt = cells[k + 1];
            for (const kk of cells[k]) {
              const [i, j] = kk.split(',').map(Number);
              let c;
              if (k <= grow) c = Math.floor(k / puff) % 2 ? pal.under || pal.base : pal.base;
              else {
                c = band;
                if ((!nxt || !nxt.has(kk)) && k && inner(k, i, j) && inner(k - 1, i, j) && !prevM.has(kk) && R() < pm) { c = pal.top[Math.floor(R() * pal.top.length)]; curM.add(kk); }
              }
              set(i, yy, j, col(c), { tag: 'veg' }); top.set(kk, yy);
            }
            prevM = curM; bands[k] = band; mots[k] = curM;
          });
          if (MOT2) mottleSides(o, x, z, y, th, grow, cells, bands, mots, pal);
        } else radii.forEach((r, k) => {
          const yy = y + th + k;
          if (k <= grow + 1) shape++;          // growing layers are plates only (a brick would stand on an overhang)
          const layerTop = (L || o.sturdy) && k > grow ? pal.top[Math.floor(R() * pal.top.length)] : null;
          for (let i = Math.floor(cx - r) - 1; i <= Math.ceil(cx + r); i++) for (let j = Math.floor(cz - r) - 1; j <= Math.ceil(cz + r); j++) {
            if (Math.hypot(i + 0.5 - cx, j + 0.5 - cz) > r) continue;
            const c = k <= grow ? (Math.floor(k / puff) % 2 ? pal.under || pal.base : pal.base) : layerTop || pal.top[Math.floor(R() * pal.top.length)];
            set(i, yy, j, col(c), { tag: 'veg' }); top.set(i + ',' + j, yy);
          }
        });
        // sprinkles on exposed top cells
        const idx = occIndex();
        for (const [kk, yy] of top) {
          if (R() > (o.sprinkle !== undefined ? o.sprinkle : L ? 0.12 : 0.35)) continue;
          const [i, j] = kk.split(',').map(Number), s = pal.sprinkle[Math.floor(R() * pal.sprinkle.length)];
          tryPlace(idx, s[0], i, j, yy + 1, s[1], { tag: 'veg' });
        }
        return B;
      },
      // Lezi lollipop tree: round 1x1 trunk and stacked 3x3 leaf tiers in alternating greens, topped with a leaf plate.
      // sturdy: true (engine6) → the trunk is round 2x2 bricks (min corner x, z; four studs per joint) instead of round
      // 1x1s. The foliage tiers still hang on one centre stud each, as the real part does, so the weak joints left are the
      // tiers carrying two or more pieces: 2 tiers + top leaf → 1, 3 tiers → 2 (1x1 trunk: 3 and 4 off the baseplate).
      // leaf: false → no top leaf plate (sturdy 2 tiers without it: 0 weak joints).
      // sturdy: 'slim' (engine7) → round 1x1 bricks threaded on a bar (see B.tree) on a plate 2x2 base at (x, z): the trunk
      // joints are pinned, so the weak joints left are the tiers' (as sturdy: true); the crown sits one plate higher.
      lollipop(x, z, y, o = {}) {
        const tiers = o.tiers || 3, cols = o.colours || ['green', 'brightgreen'], tr = o.trunk || 2;
        let yy;
        if (o.sturdy === 'slim') yy = slimTrunk(x, z, y, 1 + 3 * tr, o.trunkColour || 'reddishbrown', o);
        else {
          for (let k = 0; k < tr; k++) B.part(o.sturdy ? 'round brick 2x2' : 'round brick 1x1', x, z, y + 3 * k, o.trunkColour || 'reddishbrown', 0, { tag: k ? 'veg' : 'trunk0' });
          yy = y + 3 * tr;
        }
        for (let k = 0; k < tiers; k++) { B.part('foliage 3x3', x - 1, z - 1, yy, cols[k % cols.length], 0, { tag: 'veg' }); yy += 2; }
        if (o.leaf !== false) B.part('leaf plate', x, z, yy, o.top || 'lime', 0, { tag: 'veg' });
        return B;
      },

      // Palm: a trunk of round 2x2 bricks (two alternating tones read as the ringed bark), then a crown of crossed 2x6
      // frond plates with 2x2 plates hung under each frond end so the tips droop, a 2x2 round tuft and optional
      // coconuts. (x, z) is the trunk's min corner. Every joint is a four-stud one (0 weak joints), ~14-20 pieces.
      // o: height (trunk bricks, 4), trunk: [colour, colour], fronds: [colour, colour], tuft, coconuts (true/colour),
      // turn (0/1: which frond crosses on top).
      palm(x, z, y, o = {}) {
        const n = Math.max(1, o.height || 4), tc = o.trunk ? [].concat(o.trunk) : ['tan', 'darktan'];
        const fc = o.fronds ? [].concat(o.fronds) : ['green', 'brightgreen'], f2 = fc[1] || fc[0];
        for (let k = 0; k < n; k++) B.part('round brick 2x2', x, z, y + 3 * k, tc[k % tc.length], 0, { tag: k ? 'veg' : 'trunk0' });
        const yt = y + 3 * n, tag = { tag: 'veg' }, t = o.turn ? 1 : 0;
        // lower frond (on the trunk's four studs) and upper frond crossing it; which runs along x depends on turn
        const lowX = !t;
        if (o.short) {
          // short: true → crossed 2x4 fronds with one 2x2 drooping tip under each end: a 6x6 crown instead of 10x10
          B.part('plate 2x4', lowX ? x - 1 : x, lowX ? z : z - 1, yt, fc[0], lowX ? 0 : 1, tag);
          B.part('plate 2x4', lowX ? x : x - 1, lowX ? z - 1 : z, yt + 1, f2, lowX ? 1 : 0, tag);
          for (const [dl, lo] of [[0, lowX], [1, !lowX]]) {
            const yy = yt + dl, cA = dl ? fc[0] : f2;
            for (const e of [-2, 2]) B.part('plate 2x2', lo ? x + e : x, lo ? z : z + e, yy - 1, cA, 0, tag);
          }
          B.part('round plate 2x2', x, z, yt + 2, o.tuft || f2, 0, tag);
          if (o.coconuts) {
            const cc = o.coconuts === true ? 'reddishbrown' : o.coconuts;
            for (const [a, b] of lowX ? [[0, -1], [1, 2]] : [[-1, 0], [2, 1]]) B.part('round plate 1x1', x + a, z + b, yt - 1, cc, 0, tag);
          }
          return B;
        }
        B.part('plate 2x6', lowX ? x - 2 : x, lowX ? z : z - 2, yt, fc[0], lowX ? 0 : 1, tag);
        B.part('plate 2x6', lowX ? x : x - 2, lowX ? z - 2 : z, yt + 1, f2, lowX ? 1 : 0, tag);
        // drooping tips: under each frond end a 2x3 plate reaching one stud further out, and under that tip a 1x2
        // one plate lower again, so every frond steps down and out in two steps
        for (const [dl, lo] of [[0, lowX], [1, !lowX]]) {      // dl: 0 = lower frond (at yt), 1 = upper (at yt + 1)
          const yy = yt + dl, cA = dl ? fc[0] : f2, cB = dl ? f2 : fc[0];
          for (const e of [-1, 1]) {
            const o1 = e < 0 ? -3 : 2, o2 = e < 0 ? -3 : 4;       // along-frond offsets of the 2x3 and the 1x2 tip
            B.part('plate 2x3', lo ? x + o1 : x, lo ? z : z + o1, yy - 1, cA, lo ? 0 : 1, tag);
            B.part('plate 1x2', lo ? x + o2 : x, lo ? z : z + o2, yy - 2, cB, lo ? 1 : 0, tag);
          }
        }
        B.part('round plate 2x2', x, z, yt + 2, o.tuft || f2, 0, tag);
        if (o.coconuts) {
          const cc = o.coconuts === true ? 'reddishbrown' : o.coconuts;
          // hung beside the trunk under the upper frond's drooping tips (studs up into them)
          for (const [a, b] of lowX ? [[0, -1], [1, 2]] : [[-1, 0], [2, 1]]) B.part('round plate 1x1', x + a, z + b, yt - 1, cc, 0, tag);
        }
        return B;
      },
      // Small animal prop (engine6): kind 'deer' | 'llama' | 'sheep' | 'camel' | 'horse', standing on the stud at (x, z)
      // (the rear leg) at y, the head toward +x (turn 0), +z (1), -x (2) or -z (3). Thin legs of round 1x1 plates carry a
      // plate body, so every one-stud joint carries at most one more piece: 0 weak joints. 6-10 pieces, 3-4 studs long.
      // o: colour (body), legs, head (colours), turn. Footprint (turn 0): x .. x + 2 (deer, llama: x .. x + 1 plus the head
      // over x + 1), z. Returns B.
      // engine7: rump (deer: the rear cheese, e.g. 'white' for the pale sika/white-tailed rump), blanket (camel: the body
      // plate, like the horse's saddle tile; saddle works too), pose: 'lying' (deer, llama, sheep, camel): no legs, the
      // body plates rest on the ground (a leg-colour plate under it reads as folded legs), neck up: 4-6 pieces, 0 weak joints.
      animal(kind, x, z, y, o = {}) {
        const DEF = { deer: ['mediumnougat', 'mediumnougat', 'reddishbrown'], llama: ['white', 'white', 'white'], sheep: ['white', 'black', 'black'],
          camel: ['tan', 'tan', 'tan'], horse: ['reddishbrown', 'reddishbrown', 'darkbrown'] };
        const d = DEF[kind]; if (!d) throw new DesignError(`B.animal: unknown kind "${kind}" (use ${Object.keys(DEF).join(', ')})`);
        need(x, 'x'); need(z, 'z'); need(y, 'y');
        const c = o.colour || o.color || d[0], lc = o.legs || d[1], hc = o.head || d[2], turn = ((Math.round(o.turn || 0) % 4) + 4) % 4, L = kind === 'deer' || kind === 'llama' ? 2 : 3;
        const at = u => turn === 0 ? [x + u, z] : turn === 1 ? [x, z + u] : turn === 2 ? [x + L - 1 - u, z] : [x, z + L - 1 - u];
        const one = (t, u, yy, cc, r = 0) => { const [a, b] = at(u); B.part(t, a, b, yy, cc, r); };
        const run = (t, u0, u1, yy, cc, r = turn & 1) => { const [a, b] = at(u0), [e, f] = at(u1); B.part(t, Math.min(a, e), Math.min(b, f), yy, cc, r); };
        const fwd = [1, 0, 3, 2][turn];                          // slope facing the head's way (slopes face +z at r = 0, +x at 1)
        const legs = (us, n) => { for (const u of us) for (let k = 0; k < n; k++) one('round plate 1x1', u, y + k, lc); };
        if (o.pose !== undefined && o.pose !== 'standing' && o.pose !== 'lying') throw new DesignError(`B.animal: unknown pose "${o.pose}" (use 'standing' or 'lying')`);
        if (o.pose === 'lying') {
          if (kind === 'deer') {
            run('plate 1x2', 0, 1, y, lc); run('plate 1x2', 0, 1, y + 1, c);
            one('cheese', 0, y + 2, o.rump || c, (fwd + 2) % 4); one('round brick 1x1', 1, y + 2, c); one('cheese', 1, y + 5, hc, fwd);
          } else if (kind === 'llama') {
            run('plate 1x2', 0, 1, y, lc); run('plate 1x2', 0, 1, y + 1, c); run('plate 1x2', 0, 1, y + 2, c);
            one('round brick 1x1', 1, y + 3, c); one('cheese', 1, y + 6, hc, fwd);
          } else if (kind === 'sheep') {
            run('plate 1x3', 0, 2, y, c); run('plate 1x2', 0, 1, y + 1, c); one('cheese', 2, y + 1, hc, fwd);
          } else if (kind === 'camel') {
            run('plate 1x3', 0, 2, y, lc); run('plate 1x3', 0, 2, y + 1, o.blanket || o.saddle || c); run('curve 2x1', 0, 1, y + 2, c, fwd);
            one('round brick 1x1', 2, y + 2, c); one('cheese', 2, y + 5, hc, fwd);
          } else throw new DesignError(`B.animal: pose 'lying' is for deer, llama, sheep and camel (not ${kind})`);
          return B;
        }
        if (kind === 'deer') {
          legs([0, 1], 2); run('plate 1x2', 0, 1, y + 2, c);
          one('cheese', 0, y + 3, o.rump || c, (fwd + 2) % 4); one('round brick 1x1', 1, y + 3, c); one('cheese', 1, y + 6, hc, fwd);
        } else if (kind === 'llama') {
          legs([0, 1], 2); run('plate 1x2', 0, 1, y + 2, c); run('plate 1x2', 0, 1, y + 3, c);
          one('round brick 1x1', 1, y + 4, c); one('cheese', 1, y + 7, hc, fwd);
        } else if (kind === 'sheep') {
          legs([0, 2], 1); run('plate 1x3', 0, 2, y + 1, c); run('plate 1x2', 0, 1, y + 2, c); one('cheese', 2, y + 2, hc, fwd);
        } else if (kind === 'camel') {
          legs([0, 2], 3); run('plate 1x3', 0, 2, y + 3, o.blanket || o.saddle || c); run('curve 2x1', 0, 1, y + 4, c, fwd);
          one('round brick 1x1', 2, y + 4, c); one('cheese', 2, y + 7, hc, fwd);
        } else {
          legs([0, 2], 2); run('plate 1x3', 0, 2, y + 2, c); run('tile 1x2', 0, 1, y + 3, o.saddle || c);
          one('round brick 1x1', 2, y + 3, c); one('cheese', 2, y + 6, hc, fwd);
        }
        return B;
      },
      // Bike (engine9): a parked bicycle, 3 studs long: two black round plate 1x1 wheels, a plate 1x3 frame in colour on
      // them, a tile 1x1 saddle at the back and a plate 1x1 clip handlebar at the front. 5 pieces, 0 weak joints (the frame
      // is held by both wheels). turn 0..3 as B.animal: 0 = front to +x from (x, z), 1 = +z, 2 = -x, 3 = -z; (x, z) is the
      // min corner of the 1x3 footprint either way. o.saddle, o.wheels: colours; o.bars: false drops the handlebar (4 pieces).
      bike(x, z, y, o = {}) {
        need(x, 'x'); need(z, 'z'); need(y, 'y');
        const c = o.colour || o.color || 'red', turn = ((Math.round(o.turn || 0) % 4) + 4) % 4, wc = o.wheels || 'black';
        const at = u => turn === 0 ? [x + u, z] : turn === 1 ? [x, z + u] : turn === 2 ? [x + 2 - u, z] : [x, z + 2 - u];
        const one = (t, u, yy, cc, r = 0) => { const [a, b] = at(u); B.part(t, a, b, yy, cc, r); };
        one('round plate 1x1', 0, y, wc); one('round plate 1x1', 2, y, wc);
        B.part('plate 1x3', x, z, y + 1, c, turn & 1);
        one('tile 1x1', 0, y + 2, o.saddle || 'black');
        if (o.bars !== false) one('plate 1x1 clip', 2, y + 2, o.barColour || 'black', [1, 0, 3, 2][turn]);
        return B;
      },
      // Water (Wange/PZX): a studded base layer, then trans-light-blue tiles with ~30% open studs, ripples and lily pads.
      // Returns y + 2 (the water surface top).
      water(x, z, w, d, y, o = {}) {
        // preset: 'river' (engine10) → a silty river: a base of medium nougat mixed with 45% dark turquoise cells under a
        // trans-black surface, clear/light-blue ripples, no lotus and few lily pads. It only fills in the options not given,
        // so { preset: 'river', lily: 0 } works. baseMix: [colour, share] (any preset or none) → that share of the base cells
        // (own random stream, so the surface draws are unchanged) takes the second colour.
        if (o.preset !== undefined) {
          const PRE = { river: { base: 'mediumnougat', baseMix: ['darkturquoise', 0.45], colour: 'transblack', rippleColours: ['transclear', 'translightblue'], lotus: false, lily: 0.01 } };
          if (!PRE[o.preset]) throw new DesignError(`B.water: unknown preset "${o.preset}" (use 'river')`);
          o = Object.assign({}, PRE[o.preset], o);
        }
        if (o.baseMix !== undefined && !(Array.isArray(o.baseMix) && o.baseMix.length === 2 && typeof o.baseMix[1] === 'number')) throw new DesignError(`B.water: baseMix must be [colour, share 0..1], e.g. ['darkturquoise', 0.45]`);
        const R = rng(o.seed || 3);
        // where: (x, z) => bool (engine9), same coordinates as x, z: only cells where it is true get water (base and
        // surface), for triangles, rings and other odd-shaped pools. The random draws are the same as for the full
        // rectangle, so a cell that is in the pool looks the same with or without where.
        if (o.where !== undefined && typeof o.where !== 'function') throw new DesignError('water where must be a function (x, z) => true/false');
        const inPool = typeof o.where === 'function' ? (i, j) => !!o.where(i, j) : null;
        if (o.baseMix) {
          shape++; const bc = col(o.base || 'blue'), mc = col(o.baseMix[0]), share = o.baseMix[1], Rm = rng((o.seed || 3) * 7919 + 17);
          for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) { const m = Rm() < share; if (!inPool || inPool(x + i, z + j)) set(x + i, y, z + j, m ? mc : bc, GT); }
        } else if (inPool) { shape++; const bc = col(o.base || 'blue'); for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) if (inPool(x + i, z + j)) set(x + i, y, z + j, bc, GT); }
        else B.box(x, z, w, d, y, 1, o.base || 'blue', { tag: 'ground' });
        const open = o.studs !== undefined ? o.studs : 0.3, rip = o.ripples !== undefined ? o.ripples : 0.1, lily = o.lily !== undefined ? o.lily : 0.05;
        const surf = col(o.colour || 'translightblue'), idx = occIndex();
        // rippleColours: the round 1x1 ripple tiles pick from this list (default white/trans-light-blue, which reads as
        // snow on a big pond; try ['translightblue', 'transclear'] or ['translightblue', 'mediumazure'])
        const ripC = Array.isArray(o.rippleColours) && o.rippleColours.length ? o.rippleColours : ['white', 'translightblue'];
        shape++; const sh = shape;
        // keep: [[kx, kz, kw, kd], ...] (engine6): rectangles (same coordinates as x, z) that get plain surface tiles only,
        // no open studs, ripples, lily pads or lotus, so a fountain, boat or pier can stand there at y + 1 (its part
        // replaces the tiles and sits on the base's studs). The random draws are the same, so the rest of the pond is
        // unchanged.
        const keep = Array.isArray(o.keep) ? o.keep.filter(k => Array.isArray(k) && k.length >= 4) : [];
        const kept = (i, j) => keep.some(([kx, kz, kw, kd]) => i >= kx && i < kx + kw && j >= kz && j < kz + kd);
        for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) {
          const r = R();
          if (inPool && !inPool(x + i, z + j)) { if (r >= open + lily + 0.015 && r < open + lily + 0.015 + rip) R(); continue; }
          if (keep.length && kept(x + i, z + j)) {
            if (r >= open + lily + 0.015 && r < open + lily + 0.015 + rip) R();     // the ripple colour draw
            if (freeCell(idx, x + i, y + 1, z + j)) { shape = sh; set(x + i, y + 1, z + j, surf, { top: 'tile', keepTile: true, tag: 'ground' }); }
            continue;
          }
          if (r < open) continue;
          if (r < open + lily) { if (tryPlace(idx, 'lily pad', x + i, z + j, y + 1, o.lilyColour || 'green')) continue; }
          else if (r < open + lily + 0.015) { if (o.lotus !== false && tryPlace(idx, 'flower', x + i, z + j, y + 1, o.lotus || 'pink')) continue; }   // lotus: false → no flowers (engine5)
          else if (r < open + lily + 0.015 + rip) { if (tryPlace(idx, 'round tile 1x1', x + i, z + j, y + 1, ripC[Math.min(ripC.length - 1, Math.floor(R() * ripC.length))])) continue; }
          if (freeCell(idx, x + i, y + 1, z + j)) { shape = sh; set(x + i, y + 1, z + j, surf, { top: 'tile', keepTile: true, tag: 'ground' }); }
        }
        return y + 2;
      },

      // Kerb: a 1-stud ring (or chosen sides 'nsew') around a rectangle, smooth tile top by default.
      kerb(x, z, w, d, y, o = {}) {
        const c = col(o.colour || 'darkgray'), sides = o.sides || 'nsew', hh = o.h || 1; shape++;
        for (const [cx, cz, s] of ringCells(x, z, w, d, true)) if (s.split('').some(q => sides.includes(q))) for (let k = 0; k < hh; k++) set(cx, y + k, cz, c, { top: o.top || 'tile', keepTile: true, tag: 'ground' });
        return B;
      },
      // Checkerboard paving of size x size squares (1 = 1x1 tiles, 2 = 2x2 tiles).
      checker(x, z, w, d, y, c1 = 'white', c2 = 'darkgray', o = {}) {
        const a = col(c1), b = col(c2), sz = o.size || 1; shape++;
        for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) set(x + i, y, z + j, (Math.floor(i / sz) + Math.floor(j / sz)) % 2 ? b : a, { top: o.top || 'tile', keepTile: true, tag: 'ground' });
        return B;
      },

      // Height-field rock and grass (PZX Potala): peaks [[cx, cz, radius, heightInPlates], ...] or height(i, j) → plates.
      // Steep or high cells are two-tone rock (rock[1] painted in brick-course runs on ~rockShare of faces); flat cells get
      // a grass top in mixed greens. snow: plates above which rock tops turn white. Returns top(x, z): the y of the surface.
      terrain(x, z, w, d, y, o = {}) {
        const R = rng(o.seed || 9), rock = (o.rock || ['lightgray', 'darkgray']).map(col), grass = (o.grass || ['green', 'brightgreen']).map(col);
        const H = (i, j) => {
          if (o.height) return Math.max(0, Math.round(o.height(i, j)));
          let hh = 0; for (const [px, pz, pr, ph] of o.peaks || []) { const t = 1 - Math.hypot(x + i + 0.5 - px, z + j + 0.5 - pz) / pr; if (t > 0) hh = Math.max(hh, ph * Math.pow(t, o.power || 0.8)); }
          return Math.round(hh + (hh > 1 ? (R() - 0.5) * 1.2 : 0));
        };
        // Opt-in piece savers (arch5 Millau: 10.6k → 7.0k pieces): block: N → level NxN steps (the height of each block is
        // the height at its min corner) with one grass colour per block; courses: true → heights rounded to whole bricks
        // (multiples of 3 plates); topCourse: true → the grass colour covers the whole top brick course (from the highest
        // multiple of 3 plates below the top), or topCourse: n → the top n plates, so a grass column stays whole bricks
        // instead of splitting into plates. Best together: { block: 2, courses: true, topCourse: true }.
        // courses rounds UP (engine5 fix): rounding to the nearest brick could drop a custom height() 1 plate below the
        // pads and footings the design builds at that height (Millau: 6 floating pier footings and a 2.4 s compile).
        const blk = Math.max(1, Math.round(o.block || 1)), tc = o.topCourse === true ? 'course' : Math.max(1, Math.round(o.topCourse || 1));
        const Hq = (i, j) => { let v = H(i, j); if (o.courses) v = 3 * Math.ceil(v / 3); return v; };
        const hm = []; for (let i = 0; i < w; i++) { hm.push([]); for (let j = 0; j < d; j++) hm[i].push(blk > 1 ? (i % blk || j % blk ? null : Hq(i, j)) : Hq(i, j)); }
        if (blk > 1) for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) if (hm[i][j] === null) hm[i][j] = hm[i - i % blk][j - j % blk];
        const hAt = (i, j) => (i < 0 || j < 0 || i >= w || j >= d) ? 0 : hm[i][j];
        const rockAbove = o.rockAbove !== undefined ? o.rockAbove : 6;
        const blockGrass = new Map();          // block: one grass colour per NxN block
        shape++;
        for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) {
          const hh = hm[i][j]; if (!hh) continue;
          const steep = Math.max(...[[1, 0], [-1, 0], [0, 1], [0, -1]].map(([a, b]) => hh - hAt(i + a, j + b)));
          const isGrass = steep <= (o.grassSlope || 2) && hh <= rockAbove;
          let gc = null;
          if (isGrass && blk > 1) { const bk = (i - i % blk) + ',' + (j - j % blk); if (!blockGrass.has(bk)) blockGrass.set(bk, grass[Math.floor(R() * grass.length)]); gc = blockGrass.get(bk); }
          for (let k = 0; k < hh; k++) {
            let c = rock[0];
            if (tc !== 1 && isGrass && k >= (tc === 'course' ? 3 * Math.floor((hh - 1) / 3) : hh - tc)) c = gc || (gc = grass[Math.floor(R() * grass.length)]);
            else if (k === hh - 1 && isGrass) c = gc || grass[Math.floor(R() * grass.length)];
            else if (k === hh - 1 && o.snow !== undefined && hh >= o.snow) c = col('white');
            set(x + i, y + k, z + j, c, { tag: 'ground' });
          }
        }
        if (rock[1]) B.weather(x, z, w, d, y, Math.max(3, ...hm.map(r => Math.max(...r))), { colours: [rock[1]], density: o.rockShare || 0.3, seed: (o.seed || 9) + 1 });
        return (i, j) => y + hAt(i - x, j - z);
      },

      // Red lanterns hung every `every` studs along a line whose cells have a part or brick BOTTOM at height y (an eave
      // overhang, a ledge's outer ring). Each lantern is 4 plates tall and its top plugs into that underside.
      lanterns(x0, z0, x1, z1, y, o = {}) {
        const alongX = z0 === z1, n = alongX ? Math.abs(x1 - x0) + 1 : Math.abs(z1 - z0) + 1, every = o.every || 4, idx = occIndex();
        let skipped = 0;
        for (let i = o.offset || 0; i < n; i += every) {
          const cx = alongX ? Math.min(x0, x1) + i : x0, cz = alongX ? z0 : Math.min(z0, z1) + i;
          const [wx, wz] = tf(cx, cz), wy = ty(y);
          const held = vox.has(K(wx, wy, wz)) || idx.bot.has(K(wx, wy, wz));
          let free = true; for (let k = 1; k <= 4; k++) if (!freeCell(idx, cx, y - k, cz)) free = false;
          if (!held || !free) { skipped++; continue; }
          B.part('lantern', cx, cz, y - 4, o.colour || 'red', 0, { trim: o.trim || 'pearlgold' }); markPart(idx, 'lantern', cx, cz, y - 4);
        }
        if (skipped) notes.push(`B.lanterns: ${skipped} lantern${skipped > 1 ? 's' : ''} skipped (nothing to hang from at y=${y}, or the space below was taken)`);
        return B;
      },
      // Accents at every vertical terminus: list of [x, z, y]. part 'finial' (default) | 'cone 1x1' | 'round plate 1x1' ...
      finials(list, o = {}) {
        for (const [x, z, y] of list) {
          let yy = y;
          if (o.base) { B.part(o.base === true ? 'round plate 1x1' : o.base, x, z, yy, o.baseColour || o.colour || 'pearlgold'); yy += P.TYPES[P.typeKey(o.base === true ? 'round plate 1x1' : o.base)].h; }
          B.part(o.part || 'finial', x, z, yy, o.colour || 'pearlgold');
        }
        return B;
      },
      // Dougong bracket row: inverted slopes on the wall top ring of rectangle (x, z, w, d) at y, projecting one stud out,
      // alternating two colours. The row is 3 plates tall and offers studs on both rows, so a roof one stud wider on each
      // side (x-1, z-1, w+2, d+2) sits on it at y+3. Returns y + 3.
      eaveBrackets(x, z, w, d, y, o = {}) {
        const cs = [o.colour || 'darkturquoise', o.accent || 'darkgreen'];
        for (let i = 0; i < w; i++) { B.part('slope inverted 2x1', x + i, z - 1, y, cs[i % 2], 2); B.part('slope inverted 2x1', x + i, z + d - 1, y, cs[i % 2], 0); }
        for (let j = 1; j < d - 1; j++) { B.part('slope inverted 2x1', x + w - 1, z + j, y, cs[j % 2], 1); B.part('slope inverted 2x1', x - 1, z + j, y, cs[j % 2], 3); }
        return y + 3;
      },
      // Chinese hip roof from ribbed barrel roof tiles, upturned eave corners on the lowest tier, a ridge in `ridge` colour
      // with a finial at each end. The lowest tier's back row must sit on studs (walls, B.eaveBrackets or a ledge). Even w, d.
      chineseRoof(x, z, w, d, y, c, o = {}) {
        c = col(c); const rc = col(o.ridge || c), fin = o.finial === false ? null : col(o.finial || 'pearlgold');
        const T4 = 'roof tile 2x4', T2 = 'roof tile 2x2', T1 = 'roof tile 2x1';
        for (let k = 0; ; k++) {
          const W = w - 2 * k, D = d - 2 * k, yy = y + 3 * k, x0 = x + k, z0 = z + k;
          if (W < 4 || D < 4) {
            if (W < 2 || D < 2) return yy;
            const alongZ = W <= D, L = alongZ ? D : W;
            for (let a = 0; a < L; a++) {
              const end = a === 0 || a === L - 1, px = alongZ ? x0 : x0 + a, pz = alongZ ? z0 + a : z0;
              if (end && L > 1) {
                B.part('brick 1x2', px, pz, yy, rc, alongZ ? 0 : 1);
                if (fin) B.part('finial', px, pz, yy + 3, fin); else B.part('tile 1x1', px, pz, yy + 3, rc);
                B.part('tile 1x1', alongZ ? px + 1 : px, alongZ ? pz : pz + 1, yy + 3, rc);
              } else B.part('slope45 2x1 double', px, pz, yy, rc, alongZ ? 1 : 0);
            }
            return yy + 3;
          }
          const corner = k === 0 && o.upturn !== false ? 'eave corner' : 'slope45 corner';
          B.part(corner, x0, z0, yy, c, 2); B.part(corner, x0 + W - 2, z0, yy, c, 1);
          B.part(corner, x0 + W - 2, z0 + D - 2, yy, c, 0); B.part(corner, x0, z0 + D - 2, yy, c, 3);
          const run = (len, fn) => { let a = 0; while (a < len) { const n = len - a, sz = n >= 4 ? 4 : n >= 2 ? 2 : 1; fn(a, sz); a += sz; } };
          const tt = sz => sz === 4 ? T4 : sz === 2 ? T2 : T1;
          run(W - 4, (a, sz) => { B.part(tt(sz), x0 + 2 + a, z0, yy, c, 2); B.part(tt(sz), x0 + 2 + a, z0 + D - 2, yy, c, 0); });
          run(D - 4, (b, sz) => { B.part(tt(sz), x0, z0 + 2 + b, yy, c, 3); B.part(tt(sz), x0 + W - 2, z0 + 2 + b, yy, c, 1); });
        }
      },
      // Coloured bevelled base skirt (PZX): a ring of 30° slopes facing out on a plate ring, and (fill: true, default)
      // a solid ground platform inside in `ground` colour. h: platform height in plates (>= 3). Returns the ground top y.
      skirt(x, z, w, d, o = {}) {
        const h = Math.max(3, o.h || 3), c = col(o.colour || 'darkgreen');
        if (o.fill !== false) B.box(x + 1, z + 1, w - 2, d - 2, 0, h, o.ground || 'green', { tag: 'ground' });
        shape++;
        for (const [cx, cz] of ringCells(x, z, w, d)) for (let k = 0; k < h - 2; k++) set(cx, k, cz, c, { tag: 'ground' });
        const yy = h - 2;
        const edge = (len, fn) => { let a = 1; while (a < len - 1) { if (len - 1 - a >= 2) { fn(a, 2); a += 2; } else { fn(a, 1); a += 1; } } };
        edge(w, (a, n) => { B.part(n === 2 ? 'slope30 1x2' : 'cheese', x + a, z, yy, c, 2, GT); B.part(n === 2 ? 'slope30 1x2' : 'cheese', x + a, z + d - 1, yy, c, 0, GT); });
        edge(d, (b, n) => { B.part(n === 2 ? 'slope30 1x2' : 'cheese', x + w - 1, z + b, yy, c, 1, GT); B.part(n === 2 ? 'slope30 1x2' : 'cheese', x, z + b, yy, c, 3, GT); });
        B.part('cheese', x, z, yy, c, 2, GT); B.part('cheese', x + w - 1, z, yy, c, 2, GT); B.part('cheese', x, z + d - 1, yy, c, 0, GT); B.part('cheese', x + w - 1, z + d - 1, yy, c, 0, GT);
        return h;
      },
      // Chain fence: posts every `every` studs (2..5) along a straight line on studs at y, chains draped between post tops.
      chainFence(x0, z0, x1, z1, y, o = {}) {
        const every = Math.max(2, Math.min(5, o.every || 3)), alongX = z0 === z1, n = alongX ? Math.abs(x1 - x0) : Math.abs(z1 - z0);
        const sx = Math.min(x0, x1), sz = Math.min(z0, z1), pc = o.post || 'lightgray', cc = o.chain || 'darkgray';
        for (let a = 0; a <= n; a += every) {
          B.part('post', alongX ? sx + a : sx, alongX ? sz : sz + a, y, pc);
          if (a + every <= n) B.part('chain 1x' + (every + 1), alongX ? sx + a : sx, alongX ? sz : sz + a, y + 3, cc, alongX ? 0 : 1);
        }
        return B;
      },
      // Micro-figures scattered over free studded cells: density per stud² (default 1/100) or count.
      figures(x, z, w, d, y, o = {}) {
        return B.scatter(x, z, w, d, y, { _fn: 'B.figures', seed: o.seed || 13, count: o.count, density: o.density || 1 / 100, minDist: o.minDist || 2, sample: o.sample, where: o.where,
          items: [{ part: 'figure', colours: o.colours || ['red', 'blue', 'darkblue', 'white', 'yellow', 'darkturquoise', 'coral', 'black', 'darkred'], head: o.heads || ['lightnougat', 'nougat', 'mediumnougat'] }] });
      },
      // Stadium crowd: fans as `block`-stud plates (1x2 by default; block 1 = round 1x1) laid along seat rows on the tops
      // already built in the rectangle (x, z, w, d). face: the way the crowd looks ('n'|'s'|'e'|'w'); row 0 is the front
      // row on that side, each row `step` studs further back and `rise` plates higher (rise 0 = a flat terrace, one row
      // per stud). aisles: N clear gangways (aisleWidth studs, default 1) evenly spaced, splitting the rows into N+1
      // sections. colours: shirt colours picked per block; sections: one colour per section instead (cycled); mix: share of
      // blocks in the extra colours (faces, white shirts). density: share of blocks occupied. Only blocks whose every cell
      // is free and has a stud under it are placed, so the crowd never floats; each block is held by all its studs.
      crowd(x, z, w, d, y, o = {}) {
        const face = o.face || 'n', along = face === 'n' || face === 's', rise = o.rise || 0, step = Math.max(1, Math.round(o.step || 1));
        const blk = Math.max(1, Math.min(4, Math.round(o.block || 2))), dens = o.density === undefined ? 0.75 : o.density;
        const L = along ? w : d, R = Math.floor((along ? d : w) / step), R0 = rng(o.seed || 29);
        const cols = (o.colours || ['red', 'blue', 'white', 'yellow', 'darkblue', 'black']).map(col);
        const secCols = o.sections ? o.sections.map(col) : null, extra = (o.extra || ['lightnougat', 'nougat', 'white']).map(col);
        const mix = o.mix === undefined ? 0.15 : o.mix, nA = Math.max(0, Math.round(o.aisles || 0)), aw = Math.max(1, Math.round(o.aisleWidth || 1));
        const seg = (L - nA * aw) / (nA + 1), secs = [];
        for (let k = 0; k <= nA; k++) secs.push([Math.round(k * (seg + aw)), Math.round(k * (seg + aw) + seg)]);
        const cell = (u, v) => face === 'n' ? [x + u, z + v] : face === 's' ? [x + u, z + d - 1 - v] : face === 'w' ? [x + v, z + u] : [x + w - 1 - v, z + u];
        const idx = occIndex();
        for (let j = 0; j < R; j++) {
          const yy = y + j * rise, v = j * step;
          secs.forEach(([a, b], si) => {
            for (let u = a; u < b; u += blk) {
              const n = Math.min(blk, b - u); if (R0() >= dens) continue;
              let cc = secCols ? secCols[si % secCols.length] : cols[Math.floor(R0() * cols.length)];
              if (R0() < mix) cc = extra[Math.floor(R0() * extra.length)];
              // the longest run from u (down to one cell) whose cells are all free and held
              let m = n; const cs = [];
              for (let q = 0; q < n; q++) cs.push(cell(u + q, v));
              while (m > 0 && !cs.slice(0, m).every(([cx, cz]) => freeCell(idx, cx, yy, cz) && supportAt(idx, cx, yy, cz))) m--;
              if (!m) continue;
              const t = m === 1 ? 'round plate 1x1' : 'plate 1x' + m;
              const ex = cs.slice(0, m), mx = Math.min(...ex.map(e => e[0])), mz = Math.min(...ex.map(e => e[1])), r = m > 1 && !along ? 1 : 0;
              B.part(t, mx, mz, yy, cc, r); markPart(idx, t, mx, mz, yy, r);
            }
          });
        }
        return B;
      },
      // Crowd over ANY set of seat cells (engine5): curved, ring, stepped or irregular stands where B.crowd's rectangle
      // does not fit. cells: [[x, z, y], ...] (y = the seat top the fan stands on), or [[x, z], ...] with o.y, or rows
      // (an array of such arrays, flattened). Or a ring spec { centre: [cx, cz], r0, r1, y, step: 1, rise: 0, from, to }:
      // every cell whose centre is r0 <= dist < r1 from the centre, row j = floor((dist - r0) / step) at y + j * rise;
      // from/to: an optional arc in degrees (0 = east (+x), 90 = south (+z)). Fans are 1x2 plates (block: 2, default; up
      // to 4 along straight runs; 1 = round 1x1) laid along each tier: around the centre when o.centre (or a ring spec) is
      // given, else along the longer side of the cells' box. aisles: N clear gangways (aisleWidth studs) evenly spaced
      // (around a full ring, or between N + 1 sections of an arc or a straight band); sections: one colour per section
      // (cycled); colours, mix, extra, density, seed as B.crowd. Only free cells with a stud under them are used, and each
      // plate is held by all its studs with nothing above it, so the crowd adds no weak joints. Returns the fans placed.
      crowdBand(cells, o = {}) {
        let list = [], ctr = o.centre || o.center || null;
        if (cells && !Array.isArray(cells) && typeof cells === 'object') {          // ring spec
          const q = cells, c = q.centre || q.center; need(q.r0, 'r0'); need(q.r1, 'r1'); need(q.y, 'y');
          if (!Array.isArray(c)) throw new DesignError('B.crowdBand ring spec needs centre: [cx, cz]');
          ctr = c; const st = q.step || 1, ri = q.rise || 0, a0 = q.from, a1 = q.to;
          for (let i = Math.floor(c[0] - q.r1) - 1; i <= Math.ceil(c[0] + q.r1); i++) for (let j = Math.floor(c[1] - q.r1) - 1; j <= Math.ceil(c[1] + q.r1); j++) {
            const dd = Math.hypot(i + 0.5 - c[0], j + 0.5 - c[1]); if (dd < q.r0 || dd >= q.r1) continue;
            if (a0 !== undefined && a1 !== undefined) { const a = ((Math.atan2(j + 0.5 - c[1], i + 0.5 - c[0]) * 180 / Math.PI) + 360) % 360, lo = ((a0 % 360) + 360) % 360, span = ((a1 - a0) % 360 + 360) % 360 || 360; if ((a - lo + 360) % 360 > span) continue; }
            list.push([i, j, q.y + Math.floor((dd - q.r0) / st) * ri]);
          }
        } else {
          const flat = []; (function walk(a) { for (const e of a || []) { if (Array.isArray(e) && Array.isArray(e[0])) walk(e); else if (Array.isArray(e)) flat.push(e); } })(cells);
          for (const e of flat) list.push([need(e[0], 'x'), need(e[1], 'z'), need(e[2] !== undefined ? e[2] : o.y, 'y')].map(Math.round));
        }
        const blk = Math.max(1, Math.min(4, Math.round(o.block || 2))), dens = o.density === undefined ? 0.75 : o.density, R0 = rng(o.seed || 31);
        const cols = (o.colours || ['red', 'blue', 'white', 'yellow', 'darkblue', 'black']).map(col);
        const secCols = o.sections ? o.sections.map(col) : null, extra = (o.extra || ['lightnougat', 'nougat', 'white']).map(col);
        const mix = o.mix === undefined ? 0.15 : o.mix, nA = Math.max(0, Math.round(o.aisles || 0)), aw = Math.max(1, Math.round(o.aisleWidth || 1));
        if (!list.length) return 0;
        // position along the band: an angle around the centre, or a coordinate along the longer side
        let xs = list.map(e => e[0]), zs = list.map(e => e[1]);
        const alongX = !ctr && Math.max(...xs) - Math.min(...xs) >= Math.max(...zs) - Math.min(...zs);
        const info = new Map();           // "x,z,y" → { sec, dir }
        // sectionOf(x, z, y) (engine6): the model's own sections in one call. It returns a colour name (that section's
        // shirt colour), a number (an index into sections, or a section id with the random colours), or null/false for a
        // cell that seats nobody. Fans never span two sections. Aisles still apply when aisles is given.
        const SO = typeof o.sectionOf === 'function' ? o.sectionOf : null, soMemo = new Map();
        const secOf = (e, sec) => {
          if (!SO) return { n: sec };
          const k = e.join(','); if (soMemo.has(k)) return soMemo.get(k);
          const v = SO(e[0], e[1], e[2]); let r = null;
          if (typeof v === 'string') r = { n: 'c:' + col(v), c: col(v) };
          else if (typeof v === 'number' && Number.isFinite(v)) r = { n: Math.round(v) };
          soMemo.set(k, r); return r;
        };
        if (ctr) {
          const TAU = 2 * Math.PI, ang = e => (Math.atan2(e[1] + 0.5 - ctr[1], e[0] + 0.5 - ctr[0]) + TAU) % TAU;
          const as = [...new Set(list.map(e => ang(e)))].sort((a, b) => a - b);
          let gap = as.length ? as[0] + TAU - as[as.length - 1] : TAU, start = as[0] || 0;
          for (let k = 1; k < as.length; k++) if (as[k] - as[k - 1] > gap) { gap = as[k] - as[k - 1]; start = as[k]; }
          const full = gap < 0.35, span = full ? TAU : (as.length ? (as[as.length - 1] - start + TAU) % TAU : 0) + 1e-9;
          for (const e of list) {
            const a = (ang(e) - (full ? 0 : start) + TAU) % TAU, r = Math.max(0.5, Math.hypot(e[0] + 0.5 - ctr[0], e[1] + 0.5 - ctr[1]));
            // full ring: nA aisles at angles k/nA of the turn, nA sections between; arc: nA aisles between nA + 1 sections
            const n = full ? nA : nA + 1, t = n ? a / span * n : 0; let sec = n ? Math.min(n - 1, Math.floor(t)) : 0, inAisle = false;
            if (nA) { const bnd = full ? Math.round(t) : Math.min(n - 1, Math.max(1, Math.round(t))); if ((full || (t > 0.5 && t < n - 0.5)) && Math.abs(t - bnd) * span / n * r < aw / 2) inAisle = true; }
            if (full && nA) sec = Math.floor(t) % nA;
            const dx = Math.abs(e[0] + 0.5 - ctr[0]), dz = Math.abs(e[1] + 0.5 - ctr[1]);
            if (!inAisle && secOf(e, sec)) info.set(e.join(','), { sec: secOf(e, sec), dirX: dx <= dz, key: a * 1e3 + r });
          }
        } else {
          const lo = Math.min(...(alongX ? xs : zs)), L = Math.max(...(alongX ? xs : zs)) - lo + 1, seg = (L - nA * aw) / (nA + 1);
          for (const e of list) {
            const u = (alongX ? e[0] : e[1]) - lo; let sec = -1;
            for (let k = 0; k <= nA; k++) if (u >= Math.round(k * (seg + aw)) && u < Math.round(k * (seg + aw) + seg)) sec = k;
            if (sec >= 0 && secOf(e, sec)) info.set(e.join(','), { sec: secOf(e, sec), dirX: alongX, key: u });
          }
        }
        const idx = occIndex(), taken = new Set(), miss = { tile: 0, empty: 0 };
        const ok = (x, z, y) => { if (taken.has(x + ',' + z + ',' + y) || !freeCell(idx, x, y, z)) return false; if (supportAt(idx, x, y, z)) return true;
          const [wx, wz] = tf(x, z), wy = ty(y); if (wy > 0 && idx.occ.has(K(wx, wy - 1, wz))) miss.tile++; else miss.empty++; return false; };
        const order = [...info.entries()].map(([k, v]) => [k.split(',').map(Number), v]).sort((a, b) => a[0][2] - b[0][2] || a[1].key - b[1].key || a[0][0] - b[0][0] || a[0][1] - b[0][1]);
        let placed = 0;
        for (const [[x, z, y], v] of order) {
          if (taken.has(x + ',' + z + ',' + y) || R0() >= dens) continue;
          if (!ok(x, z, y)) continue;
          let cc = v.sec.c ? v.sec.c : secCols ? secCols[((v.sec.n % secCols.length) + secCols.length) % secCols.length] : cols[Math.floor(R0() * cols.length)];
          if (R0() < mix) cc = extra[Math.floor(R0() * extra.length)];
          // grow the block along the tier (preferred direction first), only over band cells of the same section
          let best = [[x, z]], bdx = true;
          for (const dx of v.dirX ? [true, false] : [false, true]) {
            const run = [[x, z]];
            for (let s = 1; s < blk; s++) {
              const nx = dx ? x + s : x, nz = dx ? z : z + s, w = info.get(nx + ',' + nz + ',' + y);
              if (!w || w.sec.n !== v.sec.n || !ok(nx, nz, y)) break;
              run.push([nx, nz]);
            }
            if (run.length > best.length) { best = run; bdx = dx; }
            if (best.length === blk) break;
          }
          const m = best.length, t = m === 1 ? 'round plate 1x1' : 'plate 1x' + m, r = m > 1 && !bdx ? 1 : 0;
          for (const [a, b] of best) taken.add(a + ',' + b + ',' + y);
          B.part(t, x, z, y, cc, r); markPart(idx, t, x, z, y, r); placed++;
        }
        // nothing could stand anywhere: most likely y is not the seat top (warning, like B.figures)
        if (!placed && dens > 0 && info.size) skips.push({ fn: 'B.crowdBand', people: true, args: [info.size + ' cells'], placed: 0, target: Math.max(1, Math.round(info.size * dens / blk)), tile: miss.tile, empty: miss.empty });
        return placed;
      },
      // Curtain-wall mullions: 1-stud proud vertical fins every `every` studs on an existing straight wall that starts at
      // (x, z) and runs w studs (along x for face 'n'/'s', along z for 'e'/'w'), h plates tall from y. Built as B.ribs
      // with tie: true, so each fin is a 1x2 brick through the wall on alternate courses: no 1x1 towers.
      // corners: false → no fin on the first or last cell of the run (so the fins of two faces never meet at a corner);
      // the other fins keep their places. phase: 1 → the ties go on the other courses (as B.ribs).
      mullions(x, z, w, h, y, face = 's', o = {}) {
        const along = face === 'n' || face === 's', every = o.every || 3;
        if (o.corners === false) {
          if (w < 3) return B;
          const off = (((o.offset || 0) - 1) % every + every) % every;
          return B.ribs(along ? x + 1 : x, along ? z : z + 1, along ? x + w - 2 : x, along ? z : z + w - 2, y, h, o.colour || o.color || 'darkgray',
            { face, every, offset: off, tie: true, cap: o.cap, capColour: o.capColour, phase: o.phase });
        }
        return B.ribs(x, z, along ? x + w - 1 : x, along ? z : z + w - 1, y, h, o.colour || o.color || 'darkgray',
          { face, every, offset: o.offset || 0, tie: true, cap: o.cap, capColour: o.capColour, phase: o.phase });
      },
    };
    // engine10: wrap the tree and scatter helpers so the voxels and parts they make are known (see vegCall above)
    for (const fn of ['featureTree', 'lollipop', 'tree', 'palm', 'scatter', 'figures']) {
      const f = B[fn];
      B[fn] = function (...a) {
        if (vegCall) return f.apply(this, a);
        const n0 = parts.length, ya = fn === 'scatter' || fn === 'figures' ? 4 : 2;
        // floor: for trees, the world y they stand at; a hit at or below it is the trunk sunk into its own ground slab
        // (an untagged lawn or base box), not a building, so it is not counted
        vegCall = { fn: 'B.' + fn, args: a.slice(0, ya + 1).map(v => typeof v === 'function' ? 'y(x, z)' : v), floor: ya === 2 && Number.isFinite(a[2]) ? ty(Math.round(a[2])) : -1 };
        try { return f.apply(this, a); }
        finally { for (let i = n0; i < parts.length; i++) vegParts.set(parts[i], vegCall); vegCall = null; }
      };
    }
    return { B, vox, parts, groups, meta, notes, domes, thinCones, skips, mot2, opts, vegKeys, vegParts, vegHits, getBase: () => base, getBaseReq: () => baseReq };
  }

  // ---------- Run a design script ----------
  function runDesign(code) {
    const ctx = makeBuilder();
    let fn;
    if (typeof code === 'function') fn = code;
    else {
      try { fn = new Function('B', 'Math', '"use strict";\n' + code); }
      catch (e) { throw new DesignError('Syntax error in design: ' + e.message); }
    }
    try { fn(ctx.B, Math); }
    catch (e) { if (e instanceof DesignError) throw e; throw new DesignError('Design script failed: ' + e.message); }
    return ctx;
  }

  // ---------- Voxels → bricks ----------
  function brickify(ctx, mode = ctx.opts && ctx.opts.coveredTiles) {
    const { vox, groups } = ctx;
    AVOID = ctx.opts && ctx.opts.avoid && ctx.opts.avoid.length ? new Set(ctx.opts.avoid.map(parseAvoid)) : null;
    const out = [];
    // reserve cells of explicit parts
    const reserved = new Set();
    for (const p of ctx.parts) {
      const T = P.TYPES[p.t], h = Math.max(1, Math.ceil(T.h));
      for (let i = 0; i < p.rw; i++) for (let j = 0; j < p.rd; j++) for (let k = 0; k < h; k++) reserved.add(K(p.x0 + i, p.y + k, p.z0 + j));
    }
    // A part placed over another sub-build's voxels deletes them; say so, since it often explains floating pieces.
    const clobbered = new Map();
    for (const p of ctx.parts) {
      const T = P.TYPES[p.t], h = Math.max(1, Math.ceil(T.h));
      for (let i = 0; i < p.rw; i++) for (let j = 0; j < p.rd; j++) for (let k = 0; k < h; k++) {
        const v = vox.get(K(p.x0 + i, p.y + k, p.z0 + j));
        if (v && v.g !== p.g) { const key = p.t + '|' + p.g + '|' + v.g; clobbered.set(key, (clobbered.get(key) || 0) + 1); }
      }
    }
    for (const [key, n] of clobbered) {
      const [t, pg, vg] = key.split('|');
      ctx.notes.push(`${n} voxel${n > 1 ? 's' : ''} of "${groups[+vg].name}" were replaced by ${t} parts from "${groups[+pg].name}" (parts delete the bricks they overlap)`);
    }
    for (const k of reserved) vox.delete(k);
    // studs available on top of already-placed parts, so each layer can prefer pieces that are held from below
    const studTop = new Set();
    for (const p of ctx.parts) {
      const T = P.TYPES[p.t];
      for (const c of P.placedCells({ t: p.t, r: p.r, x: p.x0 + p.rw / 2, z: p.z0 + p.rd / 2 })) if (c.top) studTop.add(K(c.x, p.y + Math.round(T.h), c.z));
    }
    const addTop = (x0, z0, sx, sz, yTop) => { for (let i = 0; i < sx; i++) for (let j = 0; j < sz; j++) studTop.add(K(x0 + i, yTop, z0 + j)); };
    const byY = new Map();
    let maxY = 0;
    for (const [k, v] of vox) {
      const y = +k.split(',')[1];
      if (!byY.has(y)) byY.set(y, []);
      byY.get(y).push(k);
      if (y > maxY) maxY = y;
    }
    const used = new Set();
    // B.options({ coveredTiles: 'plate' }) (engine7): the highest occupied cell of every (x, z) column, voxels and parts
    let colTop = null;
    if (mode === 'plate' || mode === 'plate2') {
      colTop = new Map();
      const up = k => { const a = k.split(','), xz = a[0] + ',' + a[2], y = +a[1]; if (!(colTop.get(xz) >= y)) colTop.set(xz, y); };
      for (const k of vox.keys()) up(k); for (const k of reserved) up(k);
    }
    const same = (a, b) => a && b && a.c === b.c && a.g === b.g && a.style === b.style && a.s === b.s;
    for (let y = 0; y <= maxY; y++) {
      const keys = (byY.get(y) || []).filter(k => !used.has(k));
      if (!keys.length) continue;
      // cells able to host a full brick (3 plates of the same colour and group, none used)
      const brickable = new Set(), plateCells = new Set();
      for (const k of keys) {
        const [x, , z] = k.split(',').map(Number);
        const v = vox.get(k), a = vox.get(K(x, y + 1, z)), b = vox.get(K(x, y + 2, z));
        if (same(v, a) && same(v, b) && !used.has(K(x, y + 1, z)) && !used.has(K(x, y + 2, z))) brickable.add(x + ',' + z);
        else plateCells.add(x + ',' + z);
      }
      const course = Math.floor(y / 3);
      const sup = (x, z) => y === 0 || studTop.has(K(x, y, z));
      const cellInfo = xz => vox.get(K(...xz.split(',').map(Number).flatMap((n, i) => i === 0 ? [n, y] : [n])));
      // pack bricks
      pack(brickable, BRICKS, course % 2 === 0, course, cellInfo, sup, (x0, z0, sx, sz, v) => {
        const t = v.style === 'masonry' && Math.min(sx, sz) === 1 && (Math.max(sx, sz) === 2 || Math.max(sx, sz) === 4) ? `brick 1x${Math.max(sx, sz)} masonry`
          : v.style === 'log' && Math.min(sx, sz) === 1 && Math.max(sx, sz) === 2 ? 'brick 1x2 log' : kindKey('brick', sx, sz);
        out.push(mk(t, x0, z0, y, sx, sz, v));
        for (let i = 0; i < sx; i++) for (let j = 0; j < sz; j++) for (let q = 0; q < 3; q++) used.add(K(x0 + i, y + q, z0 + j));
        addTop(x0, z0, sx, sz, y + 3);
      });
      // leftover cells: plate, or tile when the top is open and the design asked for a smooth top
      const tileCells = new Set(), plates = new Set(), covered = new Set(), cov2 = new Set();
      for (const xz of plateCells) {
        const [x, z] = xz.split(',').map(Number), v = vox.get(K(x, y, z));
        const above = vox.get(K(x, y + 1, z)) || reservedAbove(reserved, x, y + 1, z);
        if (!above && v.top === 'tile') (colTop && colTop.get(xz) > y ? covered : tileCells).add(xz); else plates.add(xz);
      }
      // coveredTiles: a covered cell stays a tile when it touches an open tile cell with nothing under it (that tile may
      // hang on its neighbours through one long tile, as on a ledge over a void)
      for (const xz of covered) {
        const [x, z] = xz.split(',').map(Number);
        const loose = [[1, 0], [-1, 0], [0, 1], [0, -1]].some(([a, b]) => { const n = (x + a) + ',' + (z + b); return tileCells.has(n) && y > 0 && !vox.has(K(x + a, y - 1, z + b)) && !reserved.has(K(x + a, y - 1, z + b)); });
        (loose ? tileCells : mode === 'plate2' ? cov2 : plates).add(xz);
      }
      covered.clear();
      // coveredTiles: 'plate2' (engine8): choose which covered cells become plates, then keep that only when this layer
      // really packs into no more pieces than with every covered cell a tile ('off'). A covered cell has nothing directly
      // above it, so a plate's extra studs there never change how the layers above pack: the model can't gain pieces.
      let tileCells2 = null, plates2 = null;
      if (cov2.size) {
        const P1 = new Set(plates), T1 = new Set(tileCells), memo = new Map();
        const ci = xz => { let v = memo.get(xz); if (v === undefined) { v = cellInfo(xz); memo.set(xz, v); } return v; };
        chooseCovered(cov2, P1, T1, y, course, ci, sup);
        const cnt = (A, Bs) => { let n = 0; pack(A, PLATES, course % 2 === 1, y, ci, sup, () => n++); pack(Bs, TILES, true, y, ci, sup, () => n++); return n; };
        // candidates: the choice, every covered cell a plate (as 'plate'), every covered cell a tile (as 'off'); the
        // first with the fewest pieces wins, so plate2 never packs a layer worse than either
        const P2 = new Set([...plates, ...cov2]);
        let best = cnt(P1, T1), nAll = T1.size > tileCells.size ? cnt(P2, tileCells) : best;
        if (nAll < best) { best = nAll; plates2 = P2; tileCells2 = new Set(tileCells); } else { plates2 = P1; tileCells2 = T1; }
        for (const k of cov2) tileCells.add(k);
        if (cnt(plates, tileCells) < best) plates2 = tileCells2 = null;
      }
      cov2.clear();
      pack(plates2 || plates, PLATES, course % 2 === 1, y, cellInfo, sup, (x0, z0, sx, sz, v) => {
        out.push(mk(kindKey('plate', sx, sz), x0, z0, y, sx, sz, v));
        for (let i = 0; i < sx; i++) for (let j = 0; j < sz; j++) used.add(K(x0 + i, y, z0 + j));
        addTop(x0, z0, sx, sz, y + 1);
      });
      pack(tileCells2 || tileCells, TILES, true, y, cellInfo, sup, (x0, z0, sx, sz, v) => {
        out.push(mk(kindKey('tile', sx, sz), x0, z0, y, sx, sz, v));
        for (let i = 0; i < sx; i++) for (let j = 0; j < sz; j++) used.add(K(x0 + i, y, z0 + j));
      });
    }
    return out;
    function reservedAbove(res, x, y, z) { return res.has(K(x, y, z)); }
    // coveredTiles: 'plate2' (engine8): 'plate' turns every covered cell into a plate, which cuts the tiles of a path
    // under a tree canopy, a bridge or an eave into short strips beside short plate strips (83 catalogue models went up).
    // Here, per same-colour region of the layer that holds covered cells: all covered cells as plates vs all as tiles
    // (whole-region counts), then each connected patch of covered cells (largest first, up to 64) is flipped when a
    // count in a window around it (the patch's box + 12 studs) does not rise. P and T are updated in place.
    function chooseCovered(cov, P, T, y, course, cellInfo, sup) {
      const attr = xz => { const v = cellInfo(xz); return v.c + '|' + v.g + '|' + v.style; };
      const XZ = xz => xz.split(',').map(Number);
      const N4 = xz => { const [x, z] = XZ(xz); return [(x + 1) + ',' + z, (x - 1) + ',' + z, x + ',' + (z + 1), x + ',' + (z - 1)]; };
      const count = (A, Bs) => { let n = 0; pack(A, PLATES, course % 2 === 1, y, cellInfo, sup, () => n++); pack(Bs, TILES, true, y, cellInfo, sup, () => n++); return n; };
      const seen = new Set();
      for (const s0 of [...cov].sort()) {
        if (seen.has(s0)) continue;
        const a = attr(s0), region = [s0]; seen.add(s0);
        for (let h = 0; h < region.length; h++) for (const n of N4(region[h]))
          if (!seen.has(n) && (cov.has(n) || P.has(n) || T.has(n)) && attr(n) === a) { seen.add(n); region.push(n); }
        const C = region.filter(k => cov.has(k)), inC = new Set(C), P0 = region.filter(k => P.has(k)), T0 = region.filter(k => T.has(k));
        const toP = new Set();
        if (count(new Set([...P0, ...C]), new Set(T0)) <= count(new Set(P0), new Set([...T0, ...C]))) for (const k of C) toP.add(k);
        const done = new Set(), patches = [];
        for (const c0 of C) {
          if (done.has(c0)) continue;
          const pt = [c0]; done.add(c0);
          for (let h = 0; h < pt.length; h++) for (const n of N4(pt[h])) if (inC.has(n) && !done.has(n)) { done.add(n); pt.push(n); }
          patches.push(pt);
        }
        if (patches.length > 1) {
          patches.sort((p, q) => q.length - p.length);
          const RC = region.map(k => [k, ...XZ(k)]);
          for (const pt of patches.slice(0, 64)) {
            let x0 = Infinity, z0 = Infinity, x1 = -Infinity, z1 = -Infinity;
            const ptS = new Set(pt);
            for (const k of pt) { const [x, z] = XZ(k); x0 = Math.min(x0, x); z0 = Math.min(z0, z); x1 = Math.max(x1, x); z1 = Math.max(z1, z); }
            const win = RC.filter(([, x, z]) => x >= x0 - 12 && x <= x1 + 12 && z >= z0 - 12 && z <= z1 + 12).map(r => r[0]);
            const side = flip => { const A = new Set(), Bs = new Set(); for (const k of win) { const pl = P.has(k) || (inC.has(k) && (flip && ptS.has(k) ? !toP.has(k) : toP.has(k))); (pl ? A : Bs).add(k); } return count(A, Bs); };
            const now = side(false), alt = side(true), toPl = !toP.has(pt[0]);
            if (alt < now || (alt === now && toPl)) for (const k of pt) toPl ? toP.add(k) : toP.delete(k);
          }
        }
        for (const k of C) (toP.has(k) ? P : T).add(k);
      }
    }
    function mk(t, x0, z0, y, sx, sz, v) {
      const T = P.TYPES[t];
      const r = (T.w === sx && T.d === sz) ? 0 : 1;
      const b = { t, c: v.c, x0, z0, y, r, rw: sx, rd: sz, g: v.g, s: v.s, st: v.style, bk: true }; if (v.tag) b.tag = v.tag; return b;
    }
  }
  // Greedy rectangle packing within one colour+group, alternating orientation for a running bond.
  // Pass 1 only places pieces that land on at least one stud below (largest first); pass 2 fills the rest.
  // This keeps lids and floors over hollow shells from splitting into strips that touch nothing.
  function pack(cells, sizes, preferX, phase, info, sup, emit) {
    if (!cells.size) return;
    const used = new Set();
    const list = [...cells].map(k => k.split(',').map(Number)).sort((a, b) => preferX ? (a[1] - b[1] || a[0] - b[0]) : (a[0] - b[0] || a[1] - b[1]));
    const inf = new Map(); for (const k of cells) inf.set(k, info(k));
    const fits = (x, z, sx, sz, v) => {
      for (let i = 0; i < sx; i++) for (let j = 0; j < sz; j++) {
        const k = (x + i) + ',' + (z + j);
        if (!cells.has(k) || used.has(k)) return false;
        const u = inf.get(k); if (u.c !== v.c || u.g !== v.g || u.style !== v.style) return false;
      }
      return true;
    };
    // Summed-area table of supported cells over the layer's bounding box: "does this rectangle touch
    // support?" becomes O(1), and it is checked before the costlier fit test.
    let bx0 = Infinity, bz0 = Infinity, bx1 = -Infinity, bz1 = -Infinity;
    for (const [x, z] of list) { if (x < bx0) bx0 = x; if (z < bz0) bz0 = z; if (x > bx1) bx1 = x; if (z > bz1) bz1 = z; }
    const SW = bx1 - bx0 + 2, SH = bz1 - bz0 + 2, sat = new Int32Array(SW * SH);
    let anySup = false;
    for (const [x, z] of list) if (sup(x, z)) { sat[(z - bz0 + 1) * SW + (x - bx0 + 1)] = 1; anySup = true; }
    if (anySup) for (let j = 1; j < SH; j++) { let row = 0; for (let i = 1; i < SW; i++) { row += sat[j * SW + i]; sat[j * SW + i] = row + sat[(j - 1) * SW + i]; } }
    const held = (x, z, sx, sz) => {
      const i0 = Math.max(0, x - bx0), j0 = Math.max(0, z - bz0), i1 = Math.min(SW - 1, x - bx0 + sx), j1 = Math.min(SH - 1, z - bz0 + sz);
      if (i1 <= i0 || j1 <= j0) return false;
      return sat[j1 * SW + i1] - sat[j0 * SW + i1] - sat[j1 * SW + i0] + sat[j0 * SW + i0] > 0;
    };
    for (const pass of (anySup ? [1, 2] : [2])) {
      for (const [x, z] of list) {
        const k0 = x + ',' + z; if (used.has(k0)) continue;
        const v = inf.get(k0);
        // Running bond: on odd phases, a run that starts here begins with a shorter piece so seams stagger.
        // (only in one-stud-thick walls; floors and lids want the biggest plates)
        const runStart = preferX ? !cells.has((x - 1) + ',' + z) : !cells.has(x + ',' + (z - 1));
        const thin = preferX ? !cells.has(x + ',' + (z - 1)) && !cells.has(x + ',' + (z + 1)) : !cells.has((x - 1) + ',' + z) && !cells.has((x + 1) + ',' + z);
        const cap = (phase % 2 === 1 && runStart && thin) ? 2 : 99;
        const styled = STYLE_SIZES[v.style];
        let done = false;
        const overhang = pass === 1 && !sup(x, z);
        // textured styles try their real sizes first; a held plain brick beats a floating textured one
        const tries = styled && pass === 1 && sizes === BRICKS ? sizes.filter(([a, b]) => styled.some(([p, q]) => p === a && q === b)).concat(sizes) : sizes;
        for (const [a, b] of tries) {
          if (avoided(sizes, a, b, v.c)) continue;
          if (b > cap && b > 2) continue;
          const opts = preferX ? [[b, a], [a, b]] : [[a, b], [b, a]];
          // An unsupported cell (an overhang) may sit anywhere in its piece, so the piece can reach back over support.
          const anchors = overhang;
          for (const [sx, sz] of opts) {
            const offs = anchors ? [] : [[0, 0]];
            if (anchors) for (let i = 0; i < sx; i++) for (let j = 0; j < sz; j++) offs.push([i, j]);
            for (const [i0, j0] of offs) {
              const ax = x - i0, az = z - j0;
              if ((pass === 1 && !held(ax, az, sx, sz)) || !fits(ax, az, sx, sz, v)) continue;
              for (let i = 0; i < sx; i++) for (let j = 0; j < sz; j++) used.add((ax + i) + ',' + (az + j));
              emit(ax, az, sx, sz, v);
              done = true; break;
            }
            if (done) break;
          }
          if (done) break;
        }
      }
    }
  }

  // ---------- Validation: every part must connect to the base through real stud joints ----------
  function validate(parts, base) {
    const occ = new Map(), topS = new Map(), errors = [], warnings = [];
    const pc = parts.map(p => P.placedCells(p));
    parts.forEach((p, i) => {
      const T = P.TYPES[p.t]; if (p.m) return;
      const h = Math.max(1, Math.ceil(T.h));
      for (const c of pc[i]) {
        for (let k = 0; k < h; k++) {
          const key = K(c.x, p.y + k, c.z);
          if (occ.has(key) && !T.soft && !P.TYPES[parts[occ.get(key)].t].soft) {
            if (errors.length < 50) errors.push({ kind: 'collision', part: i, other: occ.get(key), msg: `${P.TYPES[p.t].name} overlaps ${P.TYPES[parts[occ.get(key)].t].name} at (${c.x}, ${p.y + k}, ${c.z})` });
          } else occ.set(key, i);
        }
        if (c.top) topS.set(K(c.x, p.y + Math.round(T.h), c.z), i);
      }
    });
    const adj = parts.map(() => []);
    let joints = 0;
    const grounded = new Uint8Array(parts.length);
    parts.forEach((p, i) => {
      if (p.m) { grounded[i] = 1; return; }
      for (const c of pc[i]) {
        if (!c.bot) continue;
        if (p.y === 0) {
          if (!base || (c.x >= 0 && c.z >= 0 && c.x < base.w && c.z < base.d)) { grounded[i] = 1; joints++; }
          continue;
        }
        const q = topS.get(K(c.x, p.y, c.z));
        if (q !== undefined && q !== i) { adj[i].push(q); adj[q].push(i); joints++; }
      }
    });
    // BFS from grounded parts
    const seen = new Uint8Array(parts.length), queue = [];
    for (let i = 0; i < parts.length; i++) if (grounded[i]) { seen[i] = 1; queue.push(i); }
    for (let h = 0; h < queue.length; h++) for (const j of adj[queue[h]]) if (!seen[j]) { seen[j] = 1; queue.push(j); }
    const floating = [];
    for (let i = 0; i < parts.length; i++) if (!seen[i]) floating.push(i);
    // the first few floating parts with their (x, z, y) min corner, so the cause can be found without the viewer; `parts`
    // holds every index (the Design panel's "show" button highlights them)
    if (floating.length) {
      const where = floating.slice(0, 4).map(i => `${P.TYPES[parts[i].t].name} at (${parts[i].x0}, ${parts[i].z0}, y=${parts[i].y})`).join('; ');
      errors.push({ kind: 'floating', parts: floating, msg: `${floating.length} part${floating.length > 1 ? 's' : ''} not connected to the model (${floating.length > 4 ? 'first 4' : 'x, z, y'}: ${where})` });
    }
    // Weak joints: a part held by a single stud that carries a stack depending on it alone
    // (every part in the stack is held only by parts of the stack), like a tower of 1x1 bricks.
    const down = parts.map(() => []), up = parts.map(() => []);
    parts.forEach((p, i) => { if (p.m) return; for (const c of pc[i]) { if (!c.bot || p.y === 0) continue; const q = topS.get(K(c.x, p.y, c.z)); if (q !== undefined && q !== i) { down[i].push(q); up[q].push(i); } } });
    const weak = [];
    // A stack of 1x1 pieces boxed in on all four sides at every layer (a cell inside a solid course, as the brickifier
    // leaves in voxel fields) cannot tip or be knocked off, so it is not reported.
    const embedded = chain => [...chain].every(j => {
      const q = parts[j], c = pc[j]; if (q.m || c.length !== 1) return false;
      const h = Math.max(1, Math.ceil(P.TYPES[q.t].h)), x = c[0].x, z = c[0].z;
      for (let k = 0; k < h; k++) for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) if (!occ.has(K(x + a, q.y + k, z + b))) return false;
      return true;
    });
    parts.forEach((p, i) => {
      if (p.m || p.y === 0 || down[i].length !== 1 || P.TYPES[p.t].top === 'none' || (p.o && p.o.pin && /^round (brick|plate) 1x1$/.test(p.t))) return;   // pin (engine7): a slim trunk threaded on a bar
      const chain = new Set([i]); let grew = true;
      // the chain may grow to 12 parts (was 6, engine5), so a column of up to 12 pieces capped by a lintel or plate that is
      // also held elsewhere is found braced instead of weak
      while (grew && chain.size < 12) {
        grew = false;
        for (const j of [...chain]) for (const u of up[j]) if (!chain.has(u) && down[u].every(d => chain.has(d))) { chain.add(u); grew = true; }
      }
      // A stack capped by a part that is also held elsewhere (a lintel across columns) is braced, not weak.
      const braced = [...chain].some(j => up[j].some(u => !chain.has(u) && down[u].some(d => !chain.has(d))));
      if (chain.size >= 3 && !braced && !embedded(chain)) weak.push(i);
    });
    if (weak.length) warnings.push({ kind: 'weak', parts: weak, msg: `${weak.length} weak joint${weak.length > 1 ? 's' : ''}: a part held by one stud carries a stack above it` });
    return { errors, warnings, joints, floating, weak, adj };
  }

  // ---------- Plan sub-builds and steps ----------
  function plan(parts, groups, adj) {
    // group instances: separate groups with identical shapes are built once ×N
    const byG = groups.map(() => []);
    parts.forEach((p, i) => byG[p.g].push(i));
    const sig = gi => {
      const ids = byG[gi]; if (!ids.length) return '';
      let mx = Infinity, my = Infinity, mz = Infinity;
      for (const i of ids) { const p = parts[i]; mx = Math.min(mx, p.x0); my = Math.min(my, p.y); mz = Math.min(mz, p.z0); }
      return ids.map(i => { const p = parts[i]; return [p.t, p.c, p.x0 - mx, p.y - my, p.z0 - mz, p.r].join(':'); }).sort().join('|');
    };
    const uniq = new Map();      // signature → first group index
    const info = groups.map((gr, gi) => ({ ...gr, index: gi, size: byG[gi].length, count: 1, copyOf: null }));
    groups.forEach((gr, gi) => {
      if (!gr.separate || !byG[gi].length) return;
      const s = gr.name + '#' + sig(gi);
      if (uniq.has(s)) { const f = uniq.get(s); info[f].count++; info[gi].copyOf = f; } else uniq.set(s, gi);
    });
    // Bigger models take a few more parts per step so manuals stay a sensible length.
    const perStep = Math.max(8, Math.min(20, Math.round(parts.length / 600)));
    const steps = [];
    const layerSteps = (ids, label, group, sub, focus) => {
      const sorted = ids.slice().sort((a, b) => parts[a].y - parts[b].y || parts[a].z0 - parts[b].z0 || parts[a].x0 - parts[b].x0);
      let cur = null;
      for (const i of sorted) {
        const p = parts[i];
        if (!cur || cur.y !== p.y || cur.parts.length >= perStep || (new Set(cur.parts.map(j => parts[j].t + parts[j].c)).size >= 4 && !cur.parts.some(j => parts[j].t === p.t && parts[j].c === p.c))) {
          cur = { y: p.y, parts: [], label, group, sub, focus: focus || ids };
          steps.push(cur);
        }
        cur.parts.push(i);
      }
    };
    const T = i => P.TYPES[parts[i].t];
    const cx = ids => ids.reduce((s, i) => s + parts[i].x0 + parts[i].rw / 2, 0) / ids.length;
    const cz = ids => ids.reduce((s, i) => s + parts[i].z0 + parts[i].rd / 2, 0) / ids.length;
    // Modular order inside an inline sub-build:
    //   1. ground: flat clusters (at most two plates tall), laid down tile by tile (16x16 studs, row by row)
    //   2. buildings: each connected cluster of the group, finished bottom-up before the next one starts,
    //      in reading order (north to south, west to east)
    //   3. details: small loose clusters (fences, lamps, flowers), tile by tile
    // Clusters are connected components of the stud-joint graph restricted to the group.
    const moduleSteps = (ids, gi) => {
      const name = info[gi].name;
      if (ids.length <= perStep * 3) { layerSteps(ids, name, gi, false); return; }
      const inG = new Set(ids), par = new Map(ids.map(i => [i, i]));
      const find = i => { while (par.get(i) !== i) { par.set(i, par.get(par.get(i))); i = par.get(i); } return i; };
      for (const i of ids) for (const j of adj[i] || []) if (inG.has(j)) { const a = find(i), b = find(j); if (a !== b) par.set(a, b); }
      const comp = new Map();
      for (const i of ids) { const r = find(i); if (!comp.has(r)) comp.set(r, []); comp.get(r).push(i); }
      const ground = [], buildings = [], details = [];
      for (const c of comp.values()) {
        let lo = Infinity, hi = -Infinity;
        for (const i of c) { lo = Math.min(lo, parts[i].y); hi = Math.max(hi, parts[i].y + T(i).h); }
        if (hi - lo <= 2) ground.push(...c); else if (c.length >= Math.max(6, perStep * 1.5)) buildings.push(c); else details.push(...c);
      }
      const tiles = list => {
        const m = new Map();
        for (const i of list) { const k = Math.floor((parts[i].z0 + parts[i].rd / 2) / 16) * 1000 + Math.floor((parts[i].x0 + parts[i].rw / 2) / 16); if (!m.has(k)) m.set(k, []); m.get(k).push(i); }
        return [...m.entries()].sort((a, b) => a[0] - b[0]).map(e => e[1]);
      };
      const gt = tiles(ground), dt = tiles(details);
      gt.forEach((t, k) => layerSteps(t, gt.length > 1 ? `${name} · area ${k + 1} of ${gt.length}` : name, gi, false));
      buildings.sort((a, b) => Math.floor(cz(a) / 12) - Math.floor(cz(b) / 12) || cx(a) - cx(b));
      buildings.forEach((b, k) => layerSteps(b, buildings.length > 1 ? `${name} · section ${k + 1} of ${buildings.length}` : name, gi, false));
      dt.forEach((t, k) => layerSteps(t, dt.length > 1 ? `${name} · small pieces, area ${k + 1} of ${dt.length}` : `${name} · small pieces`, gi, false));
    };
    // Main sequence follows the order sub-builds were defined (the design's chapters); ungrouped parts come
    // first. Inside an inline group, parts go bottom-up by layer. Separate groups get their own sub-build
    // section (once per unique shape) followed by an attach step in the main build.
    const builtSub = new Set();
    const order = [0, ...groups.map((_, gi) => gi).filter(gi => gi > 0)];
    for (const gi of order) {
      if (!byG[gi].length) continue;
      if (!groups[gi].separate) { moduleSteps(byG[gi], gi); continue; }
      const src = info[gi].copyOf ?? gi;
      if (builtSub.has(src)) continue;
      builtSub.add(src);
      layerSteps(byG[src], info[src].name, src, true);
      const copies = info.filter(q => (q.copyOf ?? q.index) === src).map(q => q.index);
      { const all = copies.flatMap(q => byG[q]); steps.push({ y: 0, parts: all, label: info[src].name, group: src, attach: true, count: copies.length, focus: all }); }
    }
    const ordered = buildOrder(parts, steps, adj);
    // number steps
    ordered.forEach((s, i) => { s.n = i + 1; });
    return { steps: ordered, groups: info };
  }

  // Physical build order (engine12): the chapter/cluster plan above can put a part after something that sits on it or
  // just above it (a tree's foot plate after its trunk, a wall's foundation plate after its coping, a figure under an
  // overhang), which cannot be built: a part must go on before anything it supports or that covers it closely.
  // Reorder the main-build parts with a topological sort that keeps the plan's order wherever it can:
  //   a before b  when a joins b by studs and sits lower (a supports b), or when b covers a's footprint from above
  //               with less than two bricks (6 plates) of room between them.
  // Sub-build sections and their attach steps stay whole and keep their place. Consecutive parts from one planned step
  // stay one step; a part that moved becomes its own step with its original label.
  function buildOrder(parts, steps, adj) {
    const H = i => Math.max(1, Math.ceil(P.TYPES[parts[i].t].h));
    const stepOf = new Map();                 // part -> index of its planned step (main steps only)
    steps.forEach((s, k) => { if (!s.sub && !s.attach) for (const i of s.parts) stepOf.set(i, k); });
    const main = [...stepOf.keys()];
    if (!main.length) return steps;
    const pos = new Map(); steps.forEach(s => { if (!s.sub && !s.attach) s.parts.forEach((i, j) => pos.set(i, j)); });
    const before = new Map(main.map(i => [i, new Set()]));   // i -> parts that must come before i
    const need = (a, b) => { if (a !== b && stepOf.has(a) && stepOf.has(b)) before.get(b).add(a); };
    for (const i of main) for (const j of adj[i] || []) if (parts[j].y < parts[i].y) need(j, i);
    // cover: index parts by cell; for each part, every part above it in the same cell within 6 plates must come later
    const byCell = new Map();
    for (const i of main) { if (parts[i].m) continue; for (const c of P.placedCells(parts[i])) { const k = c.x + ',' + c.z; if (!byCell.has(k)) byCell.set(k, []); byCell.get(k).push(i); } }
    for (const list of byCell.values()) {
      if (list.length < 2) continue;
      for (const a of list) { const top = parts[a].y + H(a); for (const b of list) { if (a === b) continue; const gap = parts[b].y - top; if (gap >= 0 && gap < 6) need(a, b); } }
    }
    // Kahn with a priority: planned step, then position inside it
    const indeg = new Map(main.map(i => [i, before.get(i).size]));
    const after = new Map(main.map(i => [i, []]));
    for (const [b, s] of before) for (const a of s) after.get(a).push(b);
    const key = i => stepOf.get(i) * 100000 + pos.get(i);
    const ready = main.filter(i => indeg.get(i) === 0).sort((x, y) => key(x) - key(y));
    const seq = [];
    while (ready.length) {
      const i = ready.shift(); seq.push(i);
      for (const b of after.get(i)) { indeg.set(b, indeg.get(b) - 1); if (indeg.get(b) === 0) { let lo = 0, hi = ready.length; const kb = key(b); while (lo < hi) { const mid = (lo + hi) >> 1; if (key(ready[mid]) < kb) lo = mid + 1; else hi = mid; } ready.splice(lo, 0, b); } }
    }
    if (seq.length < main.length) return steps;              // a cycle (should not happen): keep the plan as it was
    // rebuild: main parts in the new order, regrouped by planned step; sub/attach steps slotted back by planned index
    const out = [], blocks = steps.map((s, k) => [k, s]).filter(([, s]) => s.sub || s.attach);
    let bi = 0, cur = null, curK = -1;
    for (const i of seq) {
      const k = stepOf.get(i);
      while (bi < blocks.length && blocks[bi][0] < k) { out.push(blocks[bi][1]); bi++; cur = null; }
      if (!cur || curK !== k) { const s = steps[k]; cur = { ...s, parts: [] }; curK = k; out.push(cur); }
      cur.parts.push(i);
    }
    while (bi < blocks.length) out.push(blocks[bi++][1]);
    return out;
  }

  // A B.dome whose base ring overhangs what is under it (usually a drum cylinder of a smaller radius) reads as a
  // lid perched on a stick: warn with the cells that overhang, so the design can shrink r or widen the drum.
  function domeCheck(domes, parts, warnings) {
    if (!domes || !domes.length) return;
    // the layer under each dome, and the dome's own base layer: base cells that are empty in the finished model
    // (a later B.clear cut the dome into a half-dome or apse) are not counted
    const ys = new Set(domes.filter(d => d.y > 0).flatMap(d => [d.y - 1, d.y]));
    if (!ys.size) return;
    const below = new Set();
    for (const p of parts) {
      const T = P.TYPES[p.t], h = Math.max(1, Math.ceil(T.h));
      let hit = false; for (const yy of ys) if (yy >= p.y && yy < p.y + h) { hit = true; break; }
      if (!hit) continue;
      for (const c of P.placedCells(p)) for (let k = 0; k < h; k++) if (ys.has(p.y + k)) below.add(K(c.x, p.y + k, c.z));
    }
    for (const d of domes) {
      if (d.y <= 0) continue;
      const cells = d.cells.filter(([x, z]) => below.has(K(x, d.y, z)));
      const out = cells.filter(([x, z]) => !below.has(K(x, d.y - 1, z))).length;
      d.over = out; d.n = cells.length;
      if (out >= Math.max(3, cells.length * 0.15))
        warnings.push({ kind: 'dome', msg: `B.dome(${d.cx}, ${d.cz}, r=${d.r}) at y=${d.y} is wider than what is under it: ${out} of its ${cells.length} base cells overhang (make the drum wider or r smaller)` });
    }
  }

  // ---------- Compile: design → model ----------
  function compile(code, opts = {}) {
    const t0 = (typeof performance !== 'undefined' ? performance : Date).now();
    const ctx = runDesign(code);
    const base = ctx.getBase();
    if (ctx.mot2.length) mottleGuard(ctx);
    // engine10: tree / scatter parts over building voxels (the voxels are deleted in brickify). Warning only.
    if (ctx.vegParts.size) for (const p of ctx.parts) {
      const call = ctx.vegParts.get(p); if (!call) continue;
      const h = Math.max(1, Math.ceil(P.TYPES[p.t].h));
      for (let i = 0; i < p.rw; i++) for (let j = 0; j < p.rd; j++) for (let k = 0; k < h; k++) {
        if (p.y + k <= call.floor) continue;
        const key = K(p.x0 + i, p.y + k, p.z0 + j), v = ctx.vox.get(key);
        if (v && !ctx.vegKeys.has(key) && !(v.tag === 'ground' || v.tag === 'veg' || v.tag === 'trunk0')) { ctx.vegHits.n++; if (!ctx.vegHits.first) ctx.vegHits.first = { call, at: key, tag: v.tag, c: v.c, g: v.g, part: p.t }; }
      }
    }
    const bricks = brickify(ctx);
    const parts = [];
    for (const p of ctx.parts) parts.push({ t: p.t, c: p.c, x0: p.x0, z0: p.z0, y: p.y, r: p.r, rw: p.rw, rd: p.rd, g: p.g, o: p.o });
    for (const b of bricks) parts.push(b);
    finalize(parts);
    let val = validate(parts, base);
    if (val.floating.length) val = repair(parts, base, val);
    if (val.floating.length) val = repairEach(parts, base, val);
    domeCheck(ctx.domes, parts, val.warnings);
    if (ctx.thinCones.length) {
      const [cx, cz, r, y] = ctx.thinCones[0], n = ctx.thinCones.length;
      val.warnings.push({ kind: 'cone', msg: `B.cone with r < 1 (${n} call${n > 1 ? 's' : ''}, first B.cone(${cx}, ${cz}, r=${r}) at y=${y}) is only a 1-2 stud stub: use r >= 1, or a 'cone 1x1' / 'cone 2x2' part` });
    }
    // B.base rounds up to whole 16-stud baseplates; say so, because the design's W/D constants no longer match the base
    const bq = ctx.getBaseReq();
    if (bq && base && (base.w !== bq[0] || base.d !== bq[1]))
      val.warnings.push({ kind: 'base', msg: `B.base(${bq[0]}, ${bq[1]}) was rounded up to ${base.w}x${base.d} (baseplates come in 16-stud steps): the extra ${base.w - bq[0]}x${base.d - bq[1]} studs are empty base, use multiples of 16 or B.at to centre the model` });
    // B.figures / B.scatter calls that fell short because the spots had no stud at y (tile-topped parts, or empty space)
    for (const people of [true, false]) {
      const list = ctx.skips.filter(s => s.people === people); if (!list.length) continue;
      const miss = list.reduce((a, s) => a + s.target - s.placed, 0), tile = list.reduce((a, s) => a + s.tile, 0), empty = list.reduce((a, s) => a + s.empty, 0);
      const f = list[0], why = [tile ? `${tile} on tile, slope or other stud-less part tops` : '', empty ? `${empty} over empty space (is y the ground top?)` : ''].filter(Boolean).join(', ');
      const capped = list.filter(s => s.cap).length;
      const tail = why ? `; tries found no stud: ${why}. Stand them on B.box/B.path ground (tile tops are fine there) at y = its top, not on tile or slope parts` : '';
      const h = list.find(s => s.hint), hintMsg = h ? `; ${h.fn}(${h.args.join(', ')}): ${h.hint.share}% of its cells have their first free stud at y = ${h.hint.y} (try y = ${h.hint.y}, ${h.hint.y > h.args[4] ? '+' : ''}${h.hint.y - h.args[4]} from the asked y)` : '';
      const capMsg = capped ? `; ${capped} call${capped > 1 ? 's' : ''} ran out of tries (the region is mostly taken or too small for the count and minDist: split it into the open strips, or lower the count)` : '';
      // engine10: sample: 'valid' calls that fell short (their pool of valid cells was empty or too small)
      const vl = list.filter(s => s.valid !== null && s.valid !== undefined), v0 = vl.filter(s => !s.valid).length;
      const validMsg = vl.length ? `; ${vl.length} sample: 'valid' call${vl.length > 1 ? 's' : ''} fell short${v0 ? ` (${v0} found no valid cell at all: no free cell at y with a stud under it${list.some(s => s.valid === 0 && s.args[4] === 'y(x, z)') ? ', or y(x, z) not finite' : ''}, or where() false everywhere)` : ''} (valid cells: ${vl.map(s => s.valid).slice(0, 5).join(', ')}${vl.length > 5 ? ', ...' : ''})` : '';
      val.warnings.push({ kind: people ? 'figures' : 'scatter', msg: `${people ? 'People' : 'B.scatter'}: ${miss} of ${list.reduce((a, s) => a + s.target, 0)} ${people ? 'figures' : 'items'} not placed in ${list.length} call${list.length > 1 ? 's' : ''} (first ${f.fn}(${f.args.join(', ')}): ${f.placed} of ${f.target})${tail}${capMsg}${validMsg}${hintMsg}` });
    }
    // engine10: trees / scatter items that replaced building voxels (warning only; the parts are what they were)
    if (ctx.vegHits.n) {
      const f = ctx.vegHits.first, [fx, fy, fz] = f.at.split(',').map(Number), grp = ctx.groups[f.g] ? ctx.groups[f.g].name : 'Main build';
      val.warnings.push({ kind: 'vegclobber', msg: `Trees/props: ${ctx.vegHits.n} building voxel${ctx.vegHits.n > 1 ? 's were' : ' was'} replaced by B.featureTree / B.lollipop / B.tree / B.palm / B.scatter / B.figures (first at x=${fx}, y=${fy}, z=${fz}: ${f.part ? 'a ' + f.part + ' part' : 'a canopy or trunk voxel'} of ${f.call.fn}(${f.call.args.join(', ')}) over a ${P.COLORS[f.c] ? f.c : ''}${f.tag ? ' "' + f.tag + '"' : ''} voxel of "${grp}"). The tree or item cuts into the building there: move it onto open ground, or tag the building box {tag: 'ground'} if it is ground` });
    }
    // B.options({ kit }) (engine11): the finished, checked model re-expressed in one supplier kit's moulds and colours, then
    // checked again (validate + repair with the kit's sizes). The baseplate becomes the kit's base plates (model 1 plate up).
    let mbase = base, kit = null;
    if (ctx.opts.kit) {
      const before = parts.length + parts.filter(p => p.glass).length, weakBefore = val.weak.length;
      kit = kitify(parts, base, kitDef(ctx.opts.kit), ctx.opts.kit);
      const keep = val.warnings.filter(w => !['weak', 'dome', 'base'].includes(w.kind));
      parts.length = 0; parts.push(...kit.parts); finalize(parts);
      val = validate(parts, null);
      if (val.floating.length) val = repair(parts, null, val, kit.sizes);
      if (val.floating.length) val = repairEach(parts, null, val, kit.sizes);
      val.warnings.push(...keep);
      Object.assign(kit.report, { sourceParts: before, weakBefore, weak: val.weak.length });
      ctx.notes.push(kit.note);
      mbase = null;
    }
    const pl = plan(parts, ctx.groups, val.adj);
    const model = assemble({ meta: ctx.meta, base: mbase, parts, plan: pl, val, notes: ctx.notes, code: typeof code === 'function' ? fnBody(code) : code, t0 });
    if (kit) model.kit = kit.report;
    // dome drum fit, per B.dome: over = base cells with nothing under them, n = base cells (tools/test.js --lively)
    if (ctx.meta.hero) model.hero = ctx.meta.hero;        // B.hero: metric hint for tools/test.js --lively
    if (ctx.meta.backdrop) model.backdrop = ctx.meta.backdrop;   // B.backdrop (engine9): [x0, z0, x1, z1] world rects, same
    model.stats.domes = ctx.domes.filter(d => d.n).map(d => ({ cx: d.cx, cz: d.cz, r: d.r, y: d.y, over: d.over, n: d.n }));
    return model;
  }
  // featureTree sturdy: 'mottled2' (engine9): a side mottle cuts its layer's band-colour ring, and the greedy packer
  // may then leave band 1x1s that carry sprinkles (weak joints) or lose the ring plate that clamps a growth-rim overhang
  // (floating). So, per tree, on a local copy of its box (its voxels and parts, from the trunk foot up, which stands in
  // for the ground): pack, validate (with repair, as compile does), undo every side mottle within one cell (x, z and
  // y +-1) of a weak or floating part or next to a band-colour 1x1 plate in its layer, re-pack, until clean (up to 6
  // rounds). Last, the tree is compared with all its side mottles undone (the 'mottled' tree) and keeps them only when
  // it has no more floating parts and weak joints. Runs before the model's one brickify, so it costs a few small packs.
  function mottleGuard(ctx) {
    const N4 = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    for (const t of ctx.mot2) {
      // the local copy is shifted down by a multiple of 6 plates (so every layer packs with the same brick-course and plate
      // phase as in the model) and stands on a filler ground layer under the whole box, as the tree stands on terrain
      const Y0 = t.y0 - (t.y0 % 6), inBox = (x, y, z) => x >= t.x0 && x <= t.x1 && z >= t.z0 && z <= t.z1 && y >= t.y0 && y <= t.y1;
      const vox = new Map();
      for (const [k, v] of ctx.vox) { const [x, y, z] = k.split(',').map(Number); if (inBox(x, y, z)) vox.set(K(x, y - Y0, z), v); }
      const fill = { c: '__fill', g: -1, s: -1, top: 'studs', style: null, tag: null };
      for (let y = 0; y < t.y0 - Y0; y++) for (let x = t.x0; x <= t.x1; x++) for (let z = t.z0; z <= t.z1; z++) vox.set(K(x, y, z), fill);
      const parts = ctx.parts.filter(p => p.y >= t.y0 && p.y <= t.y1 && p.x0 + p.rw - 1 >= t.x0 && p.x0 <= t.x1 && p.z0 + p.rd - 1 >= t.z0 && p.z0 <= t.z1).map(p => Object.assign({}, p, { y: p.y - Y0 }));
      const sub = { vox, parts, groups: ctx.groups, notes: [], opts: ctx.opts };
      const cells = t.cells.map(m => { const [x, y, z] = m.key.split(',').map(Number); return Object.assign(m, { lx: x, ly: y - Y0, lz: z }); });
      const live = m => ctx.vox.get(m.key) === m.ref && m.ref.c !== m.band;
      const check = () => {
        const bricks = brickify(sub, ctx.opts && ctx.opts.coveredTiles);
        const all = parts.map(p => ({ t: p.t, c: p.c, x0: p.x0, z0: p.z0, y: p.y, r: p.r, rw: p.rw, rd: p.rd, g: p.g, o: p.o })).concat(bricks.map(b => Object.assign({}, b)));
        finalize(all);
        let val = validate(all, null);
        if (val.floating.length) val = repair(all, null, val);
        if (val.floating.length) val = repairEach(all, null, val);
        const bad = new Set(), one = new Map();
        for (const i of [...val.floating, ...val.weak]) { const p = all[i], h = Math.max(1, Math.ceil(P.TYPES[p.t].h)); for (const c of P.placedCells(p)) for (let k = 0; k < h; k++) bad.add(K(c.x, p.y + k, c.z)); }
        for (const p of all) if (p.bk && p.rw * p.rd === 1 && P.TYPES[p.t].kind === 'block') one.set(K(p.x0, p.y, p.z0), p.c);
        return { bad, one, score: 1000 * val.floating.length + val.weak.length };
      };
      const near = (m, bad, one) => {
        for (let a = -1; a <= 1; a++) for (let b = -1; b <= 1; b++) for (let d = -1; d <= 1; d++) if (bad.has(K(m.lx + a, m.ly + d, m.lz + b))) return true;
        return N4.some(([a, b]) => one.get(K(m.lx + a, m.ly, m.lz + b)) === m.band);
      };
      let res = check();
      for (let round = 0; round < 6; round++) {
        let n = 0;
        for (const m of cells) if (live(m) && near(m, res.bad, res.one)) { m.ref.c = m.band; n++; }
        if (!n) break;
        res = check();
      }
      const keep = cells.filter(live).map(m => [m, m.ref.c]);
      if (!keep.length) continue;
      for (const [m] of keep) m.ref.c = m.band;
      if (res.score <= check().score) for (const [m, c] of keep) m.ref.c = c;
    }
  }
  // Local repair: a brickified piece that floats (typically an overhang whose supported neighbours were
  // used up earlier in the scan) is re-packed together with its same-layer, same-colour neighbours, with the
  // overhanging cells placed first so each claims a piece that reaches support. A repair is kept only if it
  // reduces the number of floating parts. kitSz (engine11, kits only): { P: plate sizes, T: tile sizes } to re-pack with.
  function repair(parts, base, val, kitSz) {
    for (let round = 0; round < 3 && val.floating.length; round++) {
      const topS = new Set();
      for (const p of parts) { if (p.m) continue; const T = P.TYPES[p.t]; for (const c of P.placedCells(p)) if (c.top) topS.add(K(c.x, p.y + Math.round(T.h), c.z)); }
      const kindOf = p => /^brick /.test(p.t) ? 'B' : /^plate /.test(p.t) ? 'P' : /^tile /.test(p.t) ? 'T' : null;
      const layer = new Map();                       // "y|kind|c|g|s|st" → cell → part index
      parts.forEach((p, i) => { if (!p.bk || !kindOf(p)) return; const lk = [p.y, kindOf(p), p.c, p.g, p.s, p.st].join('|'); if (!layer.has(lk)) layer.set(lk, new Map()); for (let a = 0; a < p.rw; a++) for (let b = 0; b < p.rd; b++) layer.get(lk).set((p.x0 + a) + ',' + (p.z0 + b), i); });
      const drop = new Set(), add = [];
      for (const f of val.floating) {
        const p = parts[f]; if (!p.bk || !kindOf(p) || drop.has(f)) continue;
        const lk = [p.y, kindOf(p), p.c, p.g, p.s, p.st].join('|'), cellsOf = layer.get(lk);
        // region: the floating piece plus every piece touching it (edge-adjacent) in the same layer group
        const region = new Set([f]);
        for (let ring = 0; ring < 2; ring++) for (const r0 of [...region]) {
          const r = parts[r0];
          for (let a = -1; a <= r.rw; a++) for (let b = -1; b <= r.rd; b++) { const q = cellsOf.get((r.x0 + a) + ',' + (r.z0 + b)); if (q !== undefined && !drop.has(q)) region.add(q); }
        }
        if (region.size < 2) continue;
        const cells = new Set();
        for (const q of region) { const r = parts[q]; for (let a = 0; a < r.rw; a++) for (let b = 0; b < r.rd; b++) cells.add((r.x0 + a) + ',' + (r.z0 + b)); }
        const kind = kindOf(p), sizes = kitSz ? kitSz[kind] : kind === 'B' ? BRICKS : kind === 'P' ? PLATES : TILES, name = kind === 'B' ? 'brick' : kind === 'P' ? 'plate' : 'tile';
        const sup = (x, z) => p.y === 0 || topS.has(K(x, p.y, z));
        const v = { c: p.c, g: p.g, style: p.st, s: p.s };
        const out = [];
        packOverhangFirst(cells, sizes, sup, (x0, z0, sx, sz) => {
          const t = kindKey(name, sx, sz), T = P.TYPES[t];
          out.push({ t, c: p.c, x0, z0, y: p.y, r: (T.w === sx && T.d === sz) ? 0 : 1, rw: sx, rd: sz, g: p.g, s: p.s, st: p.st, bk: true });
        });
        if (!out.length) continue;
        for (const q of region) drop.add(q);
        add.push(...out);
      }
      if (!drop.size) break;
      const before = val.floating.length;
      const kept = parts.filter((_, i) => !drop.has(i)), trial = kept.concat(add);
      finalize(trial);
      const v2 = validate(trial, base);
      if (v2.floating.length >= before) break;
      parts.length = 0; parts.push(...trial); val = v2;
    }
    return val;
  }
  // Second chance, only when repair() left floating pieces: fix one region at a time, lowest floating piece first
  // (pieces stacked on it usually hang from it), keeping each re-pack that lowers the floating count. repair() is
  // all-or-nothing per round, so one region that gets worse there (a canopy rim where three one-colour layers
  // stack the same loose 1x2) blocks every other fix.
  function repairEach(parts, base, val, kitSz) {
    const kindOf = p => /^brick /.test(p.t) ? 'B' : /^plate /.test(p.t) ? 'P' : /^tile /.test(p.t) ? 'T' : null;
    const tried = new Set();
    for (let attempt = 0; attempt < 40 && val.floating.length; attempt++) {
      let f = -1;
      for (const i of val.floating) { const p = parts[i], key = [p.t, p.x0, p.z0, p.y].join('|'); if (!p.bk || !kindOf(p) || tried.has(key)) continue; if (f < 0 || p.y < parts[f].y) f = i; }
      if (f < 0) break;
      const p = parts[f]; tried.add([p.t, p.x0, p.z0, p.y].join('|'));
      const lk = [p.y, kindOf(p), p.c, p.g, p.s, p.st].join('|'), cellsOf = new Map();
      parts.forEach((q, i) => { if (!q.bk || !kindOf(q) || [q.y, kindOf(q), q.c, q.g, q.s, q.st].join('|') !== lk) return; for (let a = 0; a < q.rw; a++) for (let b = 0; b < q.rd; b++) cellsOf.set((q.x0 + a) + ',' + (q.z0 + b), i); });
      const topS = new Set(), fl = new Set(val.floating);    // only studs of pieces that are themselves held count
      parts.forEach((q, i) => { if (q.m || fl.has(i)) return; const T = P.TYPES[q.t]; for (const c of P.placedCells(q)) if (c.top) topS.add(K(c.x, q.y + Math.round(T.h), c.z)); });
      const kind = kindOf(p), sizes = kitSz ? kitSz[kind] : kind === 'B' ? BRICKS : kind === 'P' ? PLATES : TILES, name = kind === 'B' ? 'brick' : kind === 'P' ? 'plate' : 'tile';
      // region: the floating piece plus its same-layer, same-colour neighbours, two rings out; wider if that fails
      const region = new Set([f]); let best = null;
      for (let ring = 0; ring < 4; ring++) {
        for (const r0 of [...region]) {
          const r = parts[r0];
          for (let a = -1; a <= r.rw; a++) for (let b = -1; b <= r.rd; b++) { const q = cellsOf.get((r.x0 + a) + ',' + (r.z0 + b)); if (q !== undefined) region.add(q); }
        }
        if (ring < 1 || region.size < 2) continue;
        const cells = new Set();
        for (const q of region) { const r = parts[q]; for (let a = 0; a < r.rw; a++) for (let b = 0; b < r.rd; b++) cells.add((r.x0 + a) + ',' + (r.z0 + b)); }
        const out = [];
        packOverhangFirst(cells, sizes, (x, z) => p.y === 0 || topS.has(K(x, p.y, z)), (x0, z0, sx, sz) => {
          const t = kindKey(name, sx, sz), T = P.TYPES[t];
          const n = { t, c: p.c, x0, z0, y: p.y, r: (T.w === sx && T.d === sz) ? 0 : 1, rw: sx, rd: sz, g: p.g, s: p.s, st: p.st, bk: true }; if (p.tag) n.tag = p.tag; out.push(n);
        }, true);
        if (!out.length) continue;
        const trial = parts.filter((_, i) => !region.has(i)).concat(out);
        finalize(trial);
        const v2 = validate(trial, base);
        if (v2.floating.length >= (best ? best.v.floating.length : val.floating.length) || v2.errors.length > val.errors.length) continue;
        best = { trial, v: v2 };
        if (!v2.floating.length) break;
      }
      if (best) { parts.length = 0; parts.push(...best.trial); val = best.v; }
    }
    return val;
  }
  // deep: order the overhanging cells farthest-from-support first (repairEach only), so a rim cell two studs out is
  // not left alone after its inner neighbour took the short piece.
  function packOverhangFirst(cells, sizes, sup, emit, deep) {
    const used = new Set();
    let depth = null;
    if (deep) {
      depth = new Map(); const q = [];
      for (const k of cells) { const [x, z] = k.split(',').map(Number); if (sup(x, z)) { depth.set(k, 0); q.push([x, z]); } }
      for (let h = 0; h < q.length; h++) { const [x, z] = q[h], d = depth.get(x + ',' + z); for (const [a, b] of [[1, 0], [-1, 0], [0, 1], [0, -1]]) { const k = (x + a) + ',' + (z + b); if (cells.has(k) && !depth.has(k)) { depth.set(k, d + 1); q.push([x + a, z + b]); } } }
    }
    const dOf = c => depth ? (depth.has(c[0] + ',' + c[1]) ? depth.get(c[0] + ',' + c[1]) : 99) : 0;
    const list = [...cells].map(k => k.split(',').map(Number)).sort((a, b) => (sup(a[0], a[1]) - sup(b[0], b[1])) || dOf(b) - dOf(a) || a[1] - b[1] || a[0] - b[0]);
    const fits = (x, z, sx, sz) => { for (let i = 0; i < sx; i++) for (let j = 0; j < sz; j++) { const k = (x + i) + ',' + (z + j); if (!cells.has(k) || used.has(k)) return false; } return true; };
    const held = (x, z, sx, sz) => { for (let i = 0; i < sx; i++) for (let j = 0; j < sz; j++) if (sup(x + i, z + j)) return true; return false; };
    for (const pass of [1, 2]) for (const [x, z] of list) {
      if (used.has(x + ',' + z)) continue;
      const over = !sup(x, z);
      const order = over && pass === 1 ? sizes.slice().reverse() : sizes;    // overhangs: smallest piece that reaches support
      let done = false;
      for (const [a, b] of order) {
        for (const [sx, sz] of [[b, a], [a, b]]) {
          for (let i0 = 0; i0 < sx && !done; i0++) for (let j0 = 0; j0 < sz && !done; j0++) {
            const ax = x - i0, az = z - j0;
            if (!fits(ax, az, sx, sz) || (pass === 1 && !held(ax, az, sx, sz))) continue;
            for (let i = 0; i < sx; i++) for (let j = 0; j < sz; j++) used.add((ax + i) + ',' + (az + j));
            emit(ax, az, sx, sz); done = true;
          }
          if (done) break;
        }
        if (done) break;
      }
    }
  }
  function finalize(parts) {
    for (const p of parts) {
      p.x = p.x0 + p.rw / 2; p.z = p.z0 + p.rd / 2;
      const T = P.TYPES[p.t];
      if (T.kind === 'window' && p.o && p.o.glass) p.glass = P.colorKey(p.o.glass);
      if (T.kind === 'door') p.glass = P.colorKey((p.o && p.o.leaf) || 'reddishbrown');
      if (p.o && p.o.tag) p.tag = p.o.tag;          // metrics only: 'ground' | 'veg' | 'trunk0'
      if (T.trim) p.glass = P.colorKey((p.o && p.o[T.trim.opt]) || T.trim.def) || T.trim.def;   // second element (lantern caps, figure head, flagpole)
    }
  }
  // ---------- Kits (engine11): a compiled model re-expressed in one supplier's moulds and colours ----------
  // The kit is data (src/kits.js: shapes, palette, colour map). kitify turns every part into cells of a plate grid, each
  // cell one plate high: 'P' plate (studs on top), 'T' tile (smooth top), 'O' round plate 1x1, 'o' round tile 1x1, 'R' a
  // round tile 2x2 candidate. Rules per part kind:
  //   bricks and other blocks   a column of plates the part's height (a brick = 3 plates); tile tops stay tiles
  //   slopes, curves, cheese    stepped: the high row full height with studs, lower rows lower and tile-topped
  //   hip corners               stepped from the high corner
  //   arches, dishes, inverted  solid plates (an arch's opening is lost)
  //   round 1x1, posts, lamps,  a stack of round plates 1x1 (round tile 1x1 on top when the part had no stud on top);
  //   bars, finials, figures    a figure's head is the round tile, in the head colour
  //   round 2x2 and larger,     plates; a smooth round 2x2 top becomes a round tile 2x2; cones and pines taper to a
  //   cones, domes, trees       round-plate spike on the cell their topper stands on
  //   plants                    flowers, leaf plates and grass: one round plate 1x1; 2x2 flowers: round tile 2x2;
  //                             foliage tiers: a plate layer and a plus-shaped layer
  //   fences                    round-plate posts at both ends under a plate rail (solid plates when an end has nothing under it)
  //   windows and doors         kept when the kit has that mould (or one of the same size), else plates in the glass colour
  //   chains, flags, pin bars   dropped (listed in the report)
  // A tile cell with anything right above it becomes a plate (the part above needs studs). Then every layer is packed
  // into the kit's plate and tile sizes per colour and sub-build, in a running bond that alternates direction and phase
  // every plate, so the three plates of a former brick course have staggered seams. With a base, the baseplate area is
  // laid in the kit's base plates (kit.base) and the model stands one plate higher. Colours: the kit's code for the
  // engine colour (kit.colours, else the nearest palette code), registered as Parts.COLORS['<kit>_<code>'] with the
  // supplier's approximate hex and the name '<code> <description>', so the viewer and every export show the kit colour.
  let kitsLib = null;
  function kits() {
    if (kitsLib) return kitsLib;
    if (root.Kits) return (kitsLib = root.Kits);
    try { if (typeof require === 'function') kitsLib = require('./kits.js'); } catch (e) { kitsLib = null; }
    return kitsLib;
  }
  function kitDef(name) { const L = kits(); return L ? L.get(name) : null; }
  function kitColour(kit, id, c) {
    const E = P.COLORS[c] || P.COLORS.lightgray;
    let code = kit.colours[c];
    if (!code) {
      const rgb = h => [1, 3, 5].map(i => parseInt(h.slice(i, i + 2), 16)), a = rgb(E.hex);
      let best = Infinity;
      for (const [k, hex] of kit.palette) {
        if ((k[0] === 'T') !== !!E.trans) continue;
        const b = rgb(hex), dd = (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2 + (a[2] - b[2]) ** 2;
        if (dd < best) { best = dd; code = k; }
      }
    }
    const key = id + '_' + code;
    if (!P.COLORS[key]) {
      const [, hex, desc] = kit.palette.find(e => e[0] === code);
      P.COLORS[key] = { name: code + ' ' + desc, hex, ld: E.ld, kit: id, code, desc };
      if (code[0] === 'T') P.COLORS[key].trans = E.trans || 0.6;
    }
    return key;
  }
  function kitSizes(kit) {
    const S = { P: [], T: [] };
    for (const s of kit.shapes) {
      const m = /^(plate|tile) (\d+)x(\d+)$/.exec(s.key);
      if (m && s.key !== kit.base) S[m[1] === 'plate' ? 'P' : 'T'].push([Math.min(+m[2], +m[3]), Math.max(+m[2], +m[3])]);
    }
    for (const k of ['P', 'T']) S[k].sort((a, b) => b[0] * b[1] - a[0] * a[1] || b[0] - a[0]);
    return S;
  }
  const KIT_HOW = {
    brick: 'brick -> 3 plates of the same size (seams staggered)', plate: 'plate size the kit lacks -> cut into kit plates',
    tile: 'tile size the kit lacks -> cut into kit tiles', masonry: 'masonry brick -> 3 plain plates', log: 'log brick -> 3 plain plates',
    headlight: 'headlight brick -> 3 plain plates', grille: 'grille tile -> plain tile', jumper: 'jumper plate -> plain plate',
    clip: 'clip plate -> plain plate', invslope: 'inverted slope -> solid plates', arch: 'arch -> solid plates (the opening is lost)',
    dish: 'dish -> plates', deco: 'printed part -> plain plates (the print is lost)',
    slope: 'slope -> stepped plates with a tile step', rooftile: 'roof tile -> stepped plates with a tile step', curve: 'curved slope -> stepped plates and tiles',
    slope30: 'low slope -> tile', cheese: 'cheese slope -> tile', ridge: 'ridge slope -> plates under tiles', corner: 'hip corner -> stepped plates and tiles',
    eavecorner: 'eave corner -> stepped plates and tiles', round: 'round part -> round plates 1x1 / plates', studonly: 'round stud -> round plate 1x1',
    post: 'post -> 3 round plates 1x1', lamp: 'lamp post -> 9 round plates 1x1 + round tile 1x1', bar: 'bar -> round plates 1x1 + round tile 1x1',
    finial: 'finial -> 2 round plates 1x1 + round tile 1x1', cone: 'cone -> plates tapering to a round-plate spike', dome: 'dome -> plates under a round tile 2x2',
    lantern: 'lantern -> round plates 1x1 (cap in the trim colour)', figure: 'micro-figure -> 2 round plates 1x1 (body) + round tile 1x1 (head)',
    flower: 'flower -> round plate 1x1', leafplate: 'leaf plate -> round plate 1x1', grass: 'grass stalk -> round plate 1x1', lily: 'lily pad -> round tile 1x1',
    flower2: 'flower 2x2 -> round tile 2x2', leaves: 'leaves -> plates', foliage: 'foliage tier -> plate layer + plus-shaped layer',
    bush: 'round tree -> round-plate trunk + plate canopy', pine: 'pine -> plates tapering to a round-plate spike',
    fence: 'fence -> round-plate posts under a plate rail', spindle: 'spindled fence -> round-plate posts under a plate rail',
    window: 'window the kit lacks -> plates in the glass colour', door: 'door the kit lacks -> plates in the door colour',
  };
  function kitify(src, base, kit, id) {
    const KT = new Set(kit.shapes.map(s => s.key)), sizes = kitSizes(kit);
    const cells = new Map(), fixed = [], fixedOcc = new Set(), approx = new Map(), dropped = new Map(), later = [];
    const tally = (m, k, n = 1) => m.set(k, (m.get(k) || 0) + n);
    const col = c => kitColour(kit, id, c);
    const put = (x, y, z, kind, c, p, grp) => { const k = K(x, y, z); if (cells.has(k)) return; cells.set(k, { kind, c: col(c), g: p.g, tag: p.tag || null, grp }); };
    const occupied = (x, y, z) => cells.has(K(x, y, z)) || fixedOcc.has(K(x, y, z));
    const addFixed = (q, h) => { fixed.push(q); for (const c of P.placedCells(q)) for (let k = 0; k < h; k++) fixedOcc.add(K(c.x, q.y + k, c.z)); };
    // solid parts first, so a soft canopy that overlaps them gives way
    const order = src.filter(p => !p.m && !P.TYPES[p.t].soft).concat(src.filter(p => !p.m && P.TYPES[p.t].soft));
    for (const p of order) {
      const T = P.TYPES[p.t], d = T.d, W = T.w, h = Math.max(1, Math.round(T.h)), pc = P.placedCells(p);
      const at = (i, j) => pc[i * d + j];
      // a column of n cells at local (i, j) from level y0: plates, the last one `top`
      const column = (i, j, n, top, c = p.c, y0 = 0, under = 'P', grp) => { const q = at(i, j); for (let k = 0; k < n; k++) put(q.x, p.y + y0 + k, q.z, k === n - 1 ? top : under, c, p, grp); };
      const all = (n, top, y0 = 0) => { const grp = top === 'R' && W === 2 && d === 2 ? {} : undefined; for (let i = 0; i < W; i++) for (let j = 0; j < d; j++) column(i, j, n - y0, top, p.c, y0, 'P', grp); };
      const how = KIT_HOW[T.deco ? 'deco' : /^brick /.test(p.t) && T.kind === 'block' ? 'brick' : /^(plate|tile) /.test(p.t) && T.kind === 'block' ? p.t.split(' ')[0] : T.kind];
      let note = true;
      if (p.o && p.o.bar && P.TYPES[p.o.bar]) tally(dropped, P.TYPES[p.o.bar].name + ' (pin through a slim trunk; the kit has no bars)');
      switch (T.kind) {
        case 'block': case 'masonry': case 'log': case 'headlight': case 'grille': case 'jumper': case 'clip': case 'invslope': case 'arch': case 'dish':
          all(h, T.top === 'none' ? 'T' : 'P'); note = !KT.has(p.t); break;
        case 'slope': case 'rooftile': case 'curve': case 'slope30': case 'cheese': case 'ridge':
          for (let j = 0; j < d; j++) {
            const n = T.top === 'back' ? (j === 0 ? h : h * (1 - (j - 0.5) / (d - 1))) : T.kind === 'ridge' ? h * (1 - Math.abs(j + 0.5 - d / 2) / (d / 2)) : h * (1 - (j + 0.5) / d);
            for (let i = 0; i < W; i++) column(i, j, Math.max(1, Math.round(n)), T.top === 'back' && j === 0 ? 'P' : 'T');
          }
          break;
        case 'corner': case 'eavecorner':
          for (let i = 0; i < W; i++) for (let j = 0; j < d; j++) { const m = Math.max(i, j); column(i, j, m ? Math.max(1, Math.round(h * (1 - (m - 0.5) / (W - 1)))) : h, m ? 'T' : 'P'); }
          break;
        case 'round': case 'studonly': case 'post': case 'lamp': case 'bar': case 'finial': case 'lantern': case 'figure':
        case 'flower': case 'leafplate': case 'grass': case 'lily':
          if (W === 1 && d === 1) {
            const plant = /^(flower|leafplate|grass)$/.test(T.kind), n = plant || T.kind === 'lily' ? 1 : h;
            const top = plant ? 'O' : T.kind === 'figure' || T.top === 'none' ? 'o' : 'O';
            column(0, 0, n, top, p.c, 0, 'O');
            if ((T.kind === 'figure' || T.kind === 'lantern') && p.glass) { const q = at(0, 0); cells.get(K(q.x, p.y + n - 1, q.z)).c = col(p.glass); }
            note = p.t !== 'round plate 1x1' && p.t !== 'round tile 1x1' || !KT.has(p.t);
          } else all(h, T.top === 'none' ? 'R' : 'P');
          break;
        case 'flower2': all(1, 'R'); break;
        case 'dome': all(h - 1, 'P'); all(h, 'R', h - 1); break;
        case 'leaves': all(1, 'P'); break;
        case 'foliage': {
          // a 3x3 tier as fixed pieces, so its layers lock together: plate 2x3 + plate 1x3, a plate 1x3 across that seam
          // through the centre (where the trunk or the tier below holds it, and the next tier stands), round plates on the
          // two other arms. Cells of the tier that are taken already: plate cells as for other parts.
          const free = W === 3 && d === 3 && pc.every(q => !occupied(q.x, p.y, q.z) && !occupied(q.x, p.y + 1, q.z));
          if (!free) { all(1, 'P'); for (const [i, j] of [[1, 1], [0, 1], [2, 1], [1, 0], [1, 2]]) if (i < W && j < d) column(i, j, 1, i === 1 && j === 1 ? 'P' : 'T', p.c, 1); break; }
          const rect = (list, y0) => {
            const xs = list.map(([i, j]) => at(i, j).x), zs = list.map(([i, j]) => at(i, j).z), x0 = Math.min(...xs), z0 = Math.min(...zs);
            const rw = Math.max(...xs) - x0 + 1, rd = Math.max(...zs) - z0 + 1, t = rw * rd === 1 ? 'round plate 1x1' : kindKey('plate', rw, rd), Q = P.TYPES[t];
            addFixed({ t, c: col(p.c), x0, z0, y: p.y + y0, r: Q.w === rw && Q.d === rd ? 0 : 1, rw, rd, g: p.g, ...(p.tag ? { tag: p.tag } : {}) }, 1);
          };
          rect([[0, 0], [1, 2]], 0); rect([[2, 0], [2, 2]], 0); rect([[0, 1], [2, 1]], 1); rect([[1, 0]], 1); rect([[1, 2]], 1);
          break;
        }
        case 'bush':
          column(1, 1, 3, 'O', p.c, 0, 'O');
          for (let i = 0; i < W; i++) for (let j = 0; j < d; j++) column(i, j, 3, 'P', p.c, 3);
          for (let i = 1; i < W - 1; i++) for (let j = 1; j < d - 1; j++) column(i, j, 1, 'P', p.c, 6);
          break;
        case 'cone': case 'pine': {
          if (W === 1 && d === 1) { column(0, 0, h, 'O', p.c, 0, 'O'); break; }
          const low = T.kind === 'pine' ? Math.ceil(h * 2 / 3) : Math.ceil(h / 2);
          all(low, 'P');
          // the spike (or inner square) goes where the part on top stands; decided once every part has its cells
          later.push(() => {
            const s = Math.ceil(W / 2), off = Math.floor((W - s) / 2);
            let ii = off, jj = off;
            if (s === 1) for (let i = 0; i < W; i++) for (let j = 0; j < d; j++) { const q = at(i, j); if (occupied(q.x, p.y + h, q.z)) { ii = i; jj = j; } }
            for (let i = ii; i < ii + s; i++) for (let j = jj; j < jj + s; j++) column(i, j, h - low, s === 1 ? 'O' : 'P', p.c, low, s === 1 ? 'O' : 'P');
          });
          break;
        }
        case 'fence': case 'spindle':
          // posts at both ends under a rail, when both ends stand on something; else solid
          later.push(() => {
            const held = [0, W - 1].every(i => { const q = at(i, 0); return p.y === 0 || occupied(q.x, p.y - 1, q.z); });
            if (held) { for (const i of [0, W - 1]) column(i, 0, h - 1, 'O', p.c, 0, 'O'); for (let i = 0; i < W; i++) column(i, 0, 1, 'P', p.c, h - 1); }
            else all(h, 'P');
          });
          break;
        case 'window': case 'door': {
          const same = KT.has(p.t) ? p.t : [...KT].find(k => { const Q = P.TYPES[k]; return Q && (Q.kind === 'window' || Q.kind === 'door') && Q.w === W && Q.d === d && Q.h === T.h; });
          if (same) {
            const o = Object.assign({}, p.o || {});
            const g2 = p.glass ? col(p.glass) : null;
            if (P.TYPES[same].kind === 'door') o.leaf = g2 || col('reddishbrown'); else if (g2) o.glass = g2;
            addFixed({ t: same, c: col(p.c), x0: p.x0, z0: p.z0, y: p.y, r: p.r, rw: p.rw, rd: p.rd, g: p.g, o }, h);
            note = same !== p.t;
            if (note) tally(approx, p.t + '|' + T.kind + ' -> kit ' + same + ' (same size)');
            continue;
          }
          for (let i = 0; i < W; i++) for (let j = 0; j < d; j++) column(i, j, h, 'P', p.glass || p.c);
          break;
        }
        case 'chain': case 'flag':
          tally(dropped, T.name + (T.kind === 'flag' ? ' (cloth and pole)' : '')); continue;
        default:
          all(h, T.top === 'none' ? 'T' : 'P');
      }
      if (note && how) tally(approx, p.t + '|' + how);
    }
    for (const f of later) f();
    // smooth tops with something right above them become plates (the part above needs studs)
    for (const [k, v] of cells) {
      if (v.kind !== 'T' && v.kind !== 'o' && v.kind !== 'R') continue;
      const [x, y, z] = k.split(',').map(Number);
      if (occupied(x, y + 1, z)) v.kind = v.kind === 'o' ? 'O' : 'P';
    }
    // round tile 2x2: all four cells still smooth and still this part's; otherwise plain tiles
    const out = [], rtile = KT.has('round tile 2x2'), rp1 = KT.has('round plate 1x1'), rt1 = KT.has('round tile 1x1');
    const groupsR = new Map();
    for (const [k, v] of cells) if (v.kind === 'R') { if (v.grp) { if (!groupsR.has(v.grp)) groupsR.set(v.grp, []); groupsR.get(v.grp).push(k); } else v.kind = 'T'; }
    for (const [, ks] of groupsR) {
      if (!rtile || ks.length !== 4) { for (const k of ks) cells.get(k).kind = 'T'; continue; }
      const xyz = ks.map(k => k.split(',').map(Number)), v = cells.get(ks[0]);
      const x0 = Math.min(...xyz.map(a => a[0])), z0 = Math.min(...xyz.map(a => a[2]));
      out.push({ t: 'round tile 2x2', c: v.c, x0, z0, y: xyz[0][1], r: 0, rw: 2, rd: 2, g: v.g, ...(v.tag ? { tag: v.tag } : {}) });
      for (const k of ks) cells.delete(k);
    }
    // round 1x1 cells are their own parts; plate and tile cells are packed layer by layer
    const studTop = new Set(), byY = new Map();
    for (const [k, v] of cells) {
      const [x, y, z] = k.split(',').map(Number);
      if (v.kind === 'O' || v.kind === 'o') {
        if ((v.kind === 'O' && rp1) || (v.kind === 'o' && rt1)) {
          out.push({ t: v.kind === 'O' ? 'round plate 1x1' : 'round tile 1x1', c: v.c, x0: x, z0: z, y, r: 0, rw: 1, rd: 1, g: v.g, ...(v.tag ? { tag: v.tag } : {}) });
          if (v.kind === 'O') studTop.add(K(x, y + 1, z));
          continue;
        }
        v.kind = v.kind === 'O' ? 'P' : 'T';
      }
      if (v.kind === 'P') studTop.add(K(x, y + 1, z));
      if (!byY.has(y)) byY.set(y, []);
      byY.get(y).push([x, z, v]);
    }
    for (const q of fixed) { const Th = Math.round(P.TYPES[q.t].h); for (const c of P.placedCells(Object.assign({ x: q.x0 + q.rw / 2, z: q.z0 + q.rd / 2 }, q))) if (c.top) studTop.add(K(c.x, q.y + Th, c.z)); }
    const emitter = (kind, y) => (x0, z0, sx, sz, v) => {
      const t = kindKey(kind, sx, sz), T = P.TYPES[t];
      const b = { t, c: v.c, x0, z0, y, r: (T.w === sx && T.d === sz) ? 0 : 1, rw: sx, rd: sz, g: v.g, st: v.style, bk: true }; if (v.style) b.tag = v.style; out.push(b);
    };
    for (const y of [...byY.keys()].sort((a, b) => a - b)) {
      const PC = new Set(), TC = new Set(), info = new Map();
      for (const [x, z, v] of byY.get(y)) { const xz = x + ',' + z; (v.kind === 'P' ? PC : TC).add(xz); info.set(xz, { c: v.c, g: v.g, style: v.tag }); }
      const sup = (x, z) => y === 0 || studTop.has(K(x, y, z)), inf = xz => info.get(xz);
      pack(PC, sizes.P, y % 2 === 0, y, inf, sup, emitter('plate', y));
      pack(TC, sizes.T, y % 2 === 0, y, inf, sup, emitter('tile', y));
    }
    out.push(...fixed);
    // the baseplate area in the kit's base plates; the model stands on them, one plate up
    let baseN = 0;
    if (base && kit.base && KT.has(kit.base)) {
      for (const q of out) q.y += 1;
      const bc = new Set(), bi = { c: col(base.c), g: 0, style: 'ground' };
      for (let x = 0; x < base.w; x++) for (let z = 0; z < base.d; z++) bc.add(x + ',' + z);
      const m = /(\d+)x(\d+)$/.exec(kit.base), big = [+m[1], +m[2]], n0 = out.length;
      pack(bc, [big].concat(sizes.P), true, 0, () => bi, () => true, emitter('plate', 0));
      baseN = out.length - n0;
      tally(approx, 'baseplate|baseplate -> ' + kit.base + ' plates, model raised one plate');
    } else if (base) tally(dropped, 'baseplate (the kit has no base plate)');
    const report = { kit: id, name: kit.name, supplier: kit.supplier, baseParts: baseN,
      approx: [...approx].map(([k, n]) => { const i = k.indexOf('|'); return { t: k.slice(0, i), how: k.slice(i + 1), n }; }).sort((a, b) => b.n - a.n),
      dropped: [...dropped].map(([what, n]) => ({ what, n })) };
    const nd = report.dropped.reduce((a, e) => a + e.n, 0);
    return { parts: out, sizes, report,
      note: `Kit "${id}" (${kit.name}): ${src.length} parts re-expressed in ${out.length} kit parts${baseN ? `, ${baseN} of them ${kit.base} base plates (the model stands one plate higher)` : ''}; ${nd ? 'dropped: ' + report.dropped.map(e => e.n + ' ' + e.what).join(', ') : 'nothing dropped'}` };
  }
  function fnBody(fn) {
    const s = fn.toString(); const a = s.indexOf('{'), b = s.lastIndexOf('}');
    return s.slice(a + 1, b).replace(/^\n/, '').split('\n').map(l => l.replace(/^ {4}/, '')).join('\n').trimEnd();
  }
  // Parts whose top is a single stud in the middle of an even footprint (2x2 dome, 2x2/4x4 cones, dishes, 2x2 flowers).
  // On the stud grid a smaller part on top can only sit on one of the corner cells, half a stud off the axis; the real
  // piece sits on the centre stud. Slide such parts (and anything stacked on them) onto the hub's centre. Display and
  // export position only: connectivity was already checked on the grid.
  const HUB_KINDS = new Set(['dome', 'cone', 'dish', 'flower2']);
  // Round 2x2 plates and bricks are NOT hubs: they have four studs, so a 1x1 part cannot really sit on their centre
  // (it would not be buildable, and the LDraw export would show it between studs). To centre a finial, stand it on a
  // single-stud part instead (dome 2x2, cone 2x2, dish 2x2). The set stays so the option is easy to find.
  const ROUND_HUBS = new Set([]);
  function centerOnHubs(parts) {
    const byY = new Map();
    for (const p of parts) { if (!byY.has(p.y)) byY.set(p.y, []); byY.get(p.y).push(p); }
    const within = (p, q) => p.x0 >= q.x0 && p.z0 >= q.z0 && p.x0 + p.rw <= q.x0 + q.rw && p.z0 + p.rd <= q.z0 + q.rd;
    const touches = (p, q) => p.x0 < q.x0 + q.rw && q.x0 < p.x0 + p.rw && p.z0 < q.z0 + q.rd && q.z0 < p.z0 + p.rd;
    const moved = [];    // {q (support footprint), top, dx, dz}
    for (const q of parts) {
      const T = P.TYPES[q.t];
      if (!T || q.m || (q.rw % 2 && q.rd % 2)) continue;
      const round = ROUND_HUBS.has(q.t);
      if (!HUB_KINDS.has(T.kind) && !round) continue;
      const top = q.y + T.h;
      if (round && (byY.get(top) || []).filter(p => !p.m && touches(p, q)).length !== 1) continue;
      for (const p of byY.get(top) || []) {
        if (p === q || p.m || !within(p, q) || (p.rw === q.rw && p.rd === q.rd) || (round && (p.rw > 1 || p.rd > 1))) continue;
        const dx = q.rw % 2 ? 0 : q.x - p.x, dz = q.rd % 2 ? 0 : q.z - p.z;
        if (!dx && !dz) continue;
        p.x += dx; p.z += dz; moved.push({ p, dx, dz });
      }
    }
    // carry the shift up through anything stacked squarely on a moved part (a finial on a round plate on a dome)
    for (let k = 0; k < moved.length; k++) {
      const { p, dx, dz } = moved[k]; const top = p.y + P.TYPES[p.t].h;
      for (const u of byY.get(top) || []) {
        if (u.m || u._hubMoved || !within(u, p)) continue;
        u._hubMoved = true; u.x += dx; u.z += dz; moved.push({ p: u, dx, dz });
      }
    }
    for (const { p } of moved) delete p._hubMoved;
    return moved.length;
  }
  function assemble({ meta, base, parts, plan: pl, val, notes, code, t0 }) {
    centerOnHubs(parts);
    // Baseplate pieces go first in the part list for the BOM; they are drawn separately.
    const baseplates = [];
    if (base) {
      const sizes = [[48, 48], [32, 32], [16, 32], [32, 16], [16, 16]];
      const used = new Set();
      for (let z = 0; z < base.d; z += 16) for (let x = 0; x < base.w; x += 16) {
        if (used.has(x + ',' + z)) continue;
        for (const [sw, sd] of sizes) {
          if (x + sw > base.w || z + sd > base.d) continue;
          let ok = true; for (let i = 0; i < sw; i += 16) for (let j = 0; j < sd; j += 16) if (used.has((x + i) + ',' + (z + j))) ok = false;
          if (!ok) continue;
          for (let i = 0; i < sw; i += 16) for (let j = 0; j < sd; j += 16) used.add((x + i) + ',' + (z + j));
          baseplates.push({ w: sw, d: sd, x: x + sw / 2, z: z + sd / 2, c: base.c, id: P.BASEPLATE_ID[Math.min(sw, sd) + 'x' + Math.max(sw, sd)] || '3811' });
          break;
        }
      }
    }
    const colors = new Set(parts.map(p => p.c)); if (base) colors.add(base.c);
    let maxY = 0, minX = 0, minZ = 0, maxX = base ? base.w : 0, maxZ = base ? base.d : 0;
    for (const p of parts) {
      maxY = Math.max(maxY, p.y + P.TYPES[p.t].h);
      minX = Math.min(minX, p.x0); minZ = Math.min(minZ, p.z0); maxX = Math.max(maxX, p.x0 + p.rw); maxZ = Math.max(maxZ, p.z0 + p.rd);
    }
    const subBuilds = pl.groups.filter(g => g.index > 0 && g.size > 0).length;
    const pieces = parts.length + baseplates.length + parts.filter(p => p.glass).length;
    const t1 = (typeof performance !== 'undefined' ? performance : Date).now();
    return {
      title: meta.title, description: meta.description, view: meta.view, code, notes, ...(meta.viewFit ? { viewFit: meta.viewFit } : {}),
      base, baseplates, parts, steps: pl.steps, groups: pl.groups,
      bounds: { minX, minZ, maxX, maxZ, maxY },
      stats: {
        pieces, steps: pl.steps.length, subBuilds, colors: colors.size, joints: val.joints,
        studs: base ? `${base.w}×${base.d}` : `${maxX - minX}×${maxZ - minZ}`,
        size: [((maxX - minX) * 0.8).toFixed(1), ((maxZ - minZ) * 0.8).toFixed(1), (maxY * 0.32 + 0.3).toFixed(1)],
        compileMs: Math.round(t1 - t0), errors: val.errors, warnings: val.warnings,
      },
      colorList: [...colors],
    };
  }

  // ---------- Imported piece lists (e.g. the Harvard houses): arbitrary matrices, no voxels ----------
  function fromPieces(data) {
    const t0 = Date.now();
    const parts = [];
    const colorMap = {};
    for (const [k, v] of Object.entries(data.colors || {})) {
      const known = P.colorKey(v.name) || Object.keys(P.COLORS).find(q => P.COLORS[q].name === v.name);
      if (known) colorMap[k] = known;
      else { const nk = 'x_' + k; P.COLORS[nk] = { name: v.name, hex: v.hex, trans: v.trans ? 0.6 : 0, metal: v.metal || 0 }; colorMap[k] = nk; }
    }
    let maxY = 0, minX = 1e9, minZ = 1e9, maxX = -1e9, maxZ = -1e9;
    for (const q of data.pieces) {
      const imp = P.importKey(q.k);
      const t = imp ? imp[0] : null;
      if (!t || !P.TYPES[t]) continue;
      const m = q.m.slice();
      if (imp[1]) {                       // post-multiply by a local rotation fix about y
        const c = Math.cos(imp[1]), s = Math.sin(imp[1]);
        const c0 = [m[0], m[1], m[2]], c2 = [m[8], m[9], m[10]];
        for (let i = 0; i < 3; i++) { m[i] = c0[i] * c - c2[i] * s; m[8 + i] = c0[i] * s + c2[i] * c; }
      }
      const y = m[13];
      parts.push({ t, c: colorMap[q.c] || P.colorKey(q.c) || 'lightgray', m, y: Math.round(y / P.PLATE), g: 0, x: m[12], z: m[14], cls: q.cls });
      maxY = Math.max(maxY, y + P.TYPES[t].h * P.PLATE); minX = Math.min(minX, m[12]); maxX = Math.max(maxX, m[12]); minZ = Math.min(minZ, m[14]); maxZ = Math.max(maxZ, m[14]);
    }
    // Modular steps: the ground (lawns, streets, one-plate stuff) area by area, then the buildings area by area
    // (24x24-stud blocks in reading order), each block bottom-up, so a builder finishes one part of the site at a time.
    const per = Math.max(12, Math.min(24, Math.round(parts.length / 500)));
    const steps = [];
    const blocks = (ids, size) => {
      const m = new Map();
      for (const i of ids) { const k = Math.floor(parts[i].z / size) * 1000 + Math.floor(parts[i].x / size); if (!m.has(k)) m.set(k, []); m.get(k).push(i); }
      return [...m.entries()].sort((a, b) => a[0] - b[0]).map(e => e[1]);
    };
    const emit = (ids, label) => {
      ids.sort((a, b) => parts[a].y - parts[b].y || parts[a].z - parts[b].z || parts[a].x - parts[b].x);
      let cur = null;
      for (const i of ids) {
        if (!cur || cur.parts.length >= per || cur.y !== parts[i].y) { cur = { y: parts[i].y, parts: [], label, group: 0, focus: ids }; steps.push(cur); }
        cur.parts.push(i);
      }
    };
    const all = parts.map((_, i) => i), gy = Math.min(...parts.map(p => p.y)) + 1;
    const ground = all.filter(i => parts[i].y <= gy), rest = all.filter(i => parts[i].y > gy);
    const gb = blocks(ground, 32), rb = blocks(rest, 24);
    gb.forEach((ids, k) => emit(ids, `Ground · area ${k + 1} of ${gb.length}`));
    rb.forEach((ids, k) => emit(ids, `Buildings · block ${k + 1} of ${rb.length}`));
    steps.forEach((s, i) => { s.n = i + 1; });
    const colors = new Set(parts.map(p => p.c));
    return {
      title: data.title, description: data.subtitle || data.description || '', code: data.code || null, imported: true, notes: [],
      base: null, baseplates: [], parts, steps, groups: [{ name: 'Main build', index: 0, size: parts.length, count: 1 }],
      bounds: { minX, minZ, maxX, maxZ, maxY: maxY / P.PLATE },
      stats: { pieces: parts.length, steps: steps.length, subBuilds: 0, colors: colors.size, joints: null,
        studs: `${Math.round(maxX - minX)}×${Math.round(maxZ - minZ)}`, size: [((maxX - minX) * 0.8).toFixed(1), ((maxZ - minZ) * 0.8).toFixed(1), (maxY * 0.8).toFixed(1)],
        compileMs: Date.now() - t0, errors: [], warnings: [] },
      colorList: [...colors],
    };
  }

  // ---------- Exports ----------
  function toLDraw(model) {
    const L = ['0 ' + model.title, '0 Name: ' + model.title.replace(/\s+/g, '_') + '.ldr', '0 Author: Brick Studio', '0 !LDRAW_ORG Unofficial_Model', ''];
    const ldc = c => (P.COLORS[c] && P.COLORS[c].ld !== undefined) ? P.COLORS[c].ld : 71;
    for (const b of model.baseplates) L.push(`1 ${ldc(b.c)} ${b.x * 20} 0 ${b.z * 20} 1 0 0 0 1 0 0 0 1 ${b.id}.dat`);
    let lastStep = -1;
    const order = [];
    model.steps.forEach((s, si) => { if (!s.sub) for (const i of s.parts) order.push([i, si]); });
    for (const [i, si] of order) {
      const p = model.parts[i], T = P.TYPES[p.t];
      if (si !== lastStep && lastStep >= 0) L.push('0 STEP');
      lastStep = si;
      let a, b, c, d, x, y, z;
      if (p.m) { const m = p.m; a = m[0]; b = m[4]; c = m[8]; d = [m[1], m[5], m[9], m[2], m[6], m[10]]; x = m[12]; y = m[13]; z = m[14]; }
      const ang = -(p.r || 0) * Math.PI / 2 + (/slope|cheese|curve|ridge/.test(T.kind) ? Math.PI : 0);
      const cs = Math.round(Math.cos(ang)), sn = Math.round(Math.sin(ang));
      const X = (p.m ? x : p.x) * 20, Z = (p.m ? z : p.z) * 20, Y = -((p.m ? y : p.y * P.PLATE) + T.h * P.PLATE) * 20;
      const rot = T.kind === 'block' && T.d > T.w ? `${sn} 0 ${cs} 0 1 0 ${-cs} 0 ${sn}` : `${cs} 0 ${sn} 0 1 0 ${-sn} 0 ${cs}`;
      L.push(`1 ${ldc(p.c)} ${X.toFixed(0)} ${Y.toFixed(0)} ${Z.toFixed(0)} ${rot} ${String(T.id).split('+')[0]}.dat`);
      if (p.glass && (T.kind === 'window' || T.kind === 'door')) L.push(`1 ${ldc(p.glass)} ${X.toFixed(0)} ${Y.toFixed(0)} ${Z.toFixed(0)} ${rot} ${T.kind === 'door' ? (p.t === 'door 1x2x3' ? '60614' : '60623') : ({ 'window 1x2x2': '60601', 'window 1x2x3': '60602', 'window 1x4x3': '60603' })[p.t] || '60601'}.dat`);
    }
    return L.join('\n') + '\n';
  }
  function bom(model) {
    const m = new Map();
    const addp = (key, t, name, id, c) => { const k = key + '|' + c; if (!m.has(k)) m.set(k, { t, name, id, c, n: 0 }); m.get(k).n++; };
    for (const b of model.baseplates) addp('baseplate' + b.w + 'x' + b.d, 'baseplate', `Baseplate ${b.w} x ${b.d}`, b.id, b.c);
    for (const p of model.parts) {
      const T = P.TYPES[p.t];
      addp(p.t, p.t, T.name, T.id, p.c);
      if (p.glass && T.kind === 'window') addp('glass' + p.t, p.t, 'Glass for ' + T.name, ({ 'window 1x2x2': '60601', 'window 1x2x3': '60602', 'window 1x4x3': '60603' })[p.t] || '60601', p.glass);
      if (p.glass && T.trim) addp('trim' + p.t, p.t, T.trim.name, T.trim.id, p.glass);
      if (p.o && p.o.bar && P.TYPES[p.o.bar]) addp('pinbar' + p.o.bar, p.o.bar, P.TYPES[p.o.bar].name + ' (through a slim trunk)', P.TYPES[p.o.bar].id, 'black');
      if (p.glass && T.kind === 'door') addp('leaf' + p.t, p.t, p.t === 'door 1x2x3' ? 'Door 1 x 2 x 3' : 'Door 1 x 4 x 6', p.t === 'door 1x2x3' ? '60614' : '60623', p.glass);
    }
    return [...m.values()].sort((a, b) => b.n - a.n);
  }
  function toCSV(model) {
    const rows = [['BrickLink ID', 'Part', 'Colour', 'Quantity']];
    for (const r of bom(model)) rows.push([r.id, r.name, P.COLORS[r.c] ? P.COLORS[r.c].name : r.c, r.n]);
    return rows.map(r => r.map(v => /[,"]/.test(String(v)) ? '"' + String(v).replace(/"/g, '""') + '"' : v).join(',')).join('\n') + '\n';
  }

  // Rebrickable lots for part suppliers: BOM rows mapped through Parts.rbParts / rbColor (composites split, BrickLink-only
  // and non-LEGO ids replaced), then aggregated by (part, Rebrickable colour). Rows whose colour has no id are listed in `skipped`.
  function rebrickableLots(model) {
    const agg = new Map(), skipped = [];
    for (const r of bom(model)) {
      const col = P.rbColor(r.c);
      if (!col) { skipped.push(r); continue; }
      for (const e of P.rbParts(r.id, r.t, r.name)) {
        const k = e.part + '|' + col.id;
        if (!agg.has(k)) agg.set(k, { part: e.part, name: e.name, colour: col.name, color: col.id, n: 0, from: new Set() });
        const a = agg.get(k); a.n += r.n * e.qty; a.from.add(String(r.id));
      }
    }
    const lots = [...agg.values()].map(a => Object.assign(a, { from: [...a.from] }))
      .sort((a, b) => b.n - a.n || String(a.part).localeCompare(String(b.part)) || a.color - b.color);
    return { lots, skipped };
  }
  // Rebrickable CSV (Part,Color,Quantity), the format part suppliers import. opts.readable adds part and colour names.
  function toRebrickableCSV(model, opts = {}) {
    const q = v => /[,"]/.test(String(v)) ? '"' + String(v).replace(/"/g, '""') + '"' : v;
    const { lots } = rebrickableLots(model);
    if (opts.readable) return 'Part,Part name,Colour,Rebrickable colour id,Quantity\n' + lots.map(e => [e.part, q(e.name), q(e.colour), e.color, e.n].join(',')).join('\n') + '\n';
    return 'Part,Color,Quantity\n' + lots.map(e => [e.part, e.color, e.n].join(',')).join('\n') + '\n';
  }

  root.Compiler = { compile, fromPieces, toLDraw, toCSV, toRebrickableCSV, rebrickableLots, bom, validate, DesignError, runDesign };
})(typeof window !== 'undefined' ? window : globalThis);
