// BrickedUp M3 benchmark program 'burj' (studio engine). Source: studio/models/arch-burj.js (Brick Studio gallery, agent-designed),
// converted to the compiler's studio program module format: module.exports = { key, title, design(B, Math) }.
// Burj Khalifa (Dubai, SOM / Adrian Smith, 2010), 828 m. Scale: 1 plate = 2.5 m in height, plan about 1.4x true so the
// Y reads; the spire is drawn about 1.3x tall.
// The Y-shaped plan (three wings on a hexagonal core, after the Hymenocallis flower) steps back one wing at a time, so
// the setbacks spiral up the tower. Every wing is a real curtain wall: proud silver fins every third stud with the
// trans-light-blue glass recessed one stud between them, a dark core one stud behind the glass, and a projecting
// light-grey floor band every 7 plates that ties fins, glass and core together. A few rooms are lit (trans-yellow), and
// the At the Top observation levels glow as a full band. The glazed lobby wings reach out at the foot of each wing.
// Site: the tower plaza with the entrance court and date palms, Burj Park lawns and flower beds, and Burj Lake with the
// Dubai Fountain along the front edge.
module.exports = {
  key: 'burj', studio_id: 'burj', section: 'architecture',
  title: 'Burj Khalifa',
  description: 'The world\'s tallest building: a Y-shaped curtain-wall tower of silver fins and blue glass over a dark core, stepping back wing by wing in a spiral to a tall steel spire, above date palms, Burj Park and the Dubai Fountain in Burj Lake.',
  design: function (B, Math) {
    B.title('Burj Khalifa');
    B.description('Dubai, 2010, 828 m. Three wings on a hexagonal core step back one after another, so the setbacks spiral up the tower. The skin is a real curtain wall: silver fins stand one stud proud, trans-light-blue glass sits between them over a dark core, and a light-grey floor band every 7 plates ties it together. Scattered rooms and the At the Top observation levels glow warm. At the foot: glazed lobby wings, the palm-lined entrance court, Burj Park and the Dubai Fountain in Burj Lake. Scale: 1 plate = 2.5 m.');
    B.view([0.62, 0.14, 1.05, 0.5]);
    B.studs(true);

    const SIZE = 34, G = 3;
    const CX = 16.5, CZ = 12.5;                          // centre of cell (16, 12)
    const TIER = 7;                                      // 6 plates of curtain wall + 1 floor band
    const HW = 3.4, RC0 = 4.2, L0 = 11.2, STEP = 0.95;   // wing half width, core radius, wing length, setback per step
    const NT = 27;                                       // tiers with wings (the last wings die into the core)
    const NC = 6;                                        // core-only tiers above them
    const TOP = (NT + NC) * TIER;                        // top of the glazed tower, in plates above the ground
    const DIRS = [90, 210, 330].map(a => [Math.cos(a * Math.PI / 180), Math.sin(a * Math.PI / 180)]);   // front, back-left, back-right
    const hash = (a, b, c) => { let h = (a * 374761393 + b * 668265263 + c * 2147483647) | 0; h = (h ^ (h >>> 13)) * 1274126177; h ^= h >>> 16; return (h >>> 0) / 4294967296; };
    const N4 = [[1, 0], [-1, 0], [0, 1], [0, -1]];

    // ---------- plan of tier s: the set of cells inside the Y ----------
    const memo = new Map();
    function plan(s) {
      if (memo.has(s)) return memo.get(s);
      let rc = RC0, L = [0, 1, 2].map(k => L0 - STEP * Math.floor((s + 2 - k) / 3));
      if (s === 0) L = L.map((v, k) => v + (k ? 2.4 : 1.6));             // lobby wings reach out at the foot
      if (s >= NT) { rc = Math.max(1.6, RC0 - 0.45 * (s - NT + 1)); L = [0, 0, 0]; }
      const cells = new Set();
      const R = Math.ceil(Math.max(rc, ...L)) + 2;
      for (let x = Math.floor(CX - R); x <= CX + R; x++) for (let z = Math.floor(CZ - R); z <= CZ + R; z++) {
        const px = x + 0.5 - CX, pz = z + 0.5 - CZ;
        let inside = Math.hypot(px, pz) <= rc;
        for (let k = 0; k < 3 && !inside; k++) {
          if (L[k] <= rc) continue;
          const [dx, dz] = DIRS[k], u = px * dx + pz * dz, v = -px * dz + pz * dx, e = L[k] - HW;
          if (u >= 0 && u <= e && Math.abs(v) <= HW) inside = true;
          else if (u > e && Math.hypot(u - e, v) <= HW) inside = true;   // rounded wing nose
        }
        if (inside) cells.add(x + ',' + z);
      }
      for (let pass = 0; pass < 3; pass++) for (const key of [...cells]) {
        const [x, z] = key.split(',').map(Number);
        if (N4.filter(([a, b]) => cells.has((x + a) + ',' + (z + b))).length < 2) cells.delete(key);
      }
      // classify: outline cells (an open side) are glass, flush; the cells behind them are the dark core. Every third
      // outline cell grows a silver fin one stud proud into the open side; a fin only stands where the tier below
      // offers support (a fin of its own, or floor).
      const info = new Map(), fins = new Map();
      for (const key of cells) {
        const [x, z] = key.split(',').map(Number);
        const open = N4.filter(([a, b]) => !cells.has((x + a) + ',' + (z + b)));
        const open8 = [[1, 1], [1, -1], [-1, 1], [-1, -1]].some(([a, b]) => !cells.has((x + a) + ',' + (z + b)));
        info.set(key, { x, z, outline: open.length > 0 || open8 });
        if (open.length === 1 && (x + z) % 3 === 0) {
          const [a, b] = open[0], fk = (x + a) + ',' + (z + b);
          const below = s > 0 ? plan(s - 1) : null;
          if (!fins.has(fk) && (!below || below.info.has(fk) || below.fins.has(fk))) fins.set(fk, { x: x + a, z: z + b, ix: x, iz: z });
        }
      }
      const res = { info, fins };
      memo.set(s, res);
      return res;
    }
    const LIT = new Set([19, 23]);                       // At the Top (levels 124-125 and 148), lit all round
    function tower(x, y, z, band) {
      if (y < 0 || y >= TOP) return null;
      const s = Math.floor(y / TIER), p = y % TIER, P = plan(s), key = x + ',' + z, q = P.info.get(key);
      if (p === TIER - 1) return band && (q || P.fins.has(key)) ? 'band' : null;  // floor bands are laid as explicit plates
      if (!q) return P.fins.has(key) ? (s === 0 ? 'white' : 'silver') : null;
      if (q.outline) {
        if (s === 0) return 'transclear';                                         // the glazed lobby
        if (LIT.has(s)) return 'transyellow';
        return hash(Math.floor(x / 2) * 7 + Math.floor(z / 2), s * 2 + Math.floor(p / 3), 3) < 0.04 ? 'transyellow' : 'translightblue';
      }
      return s === 0 ? 'black' : 'darkgray';                                    // the dark core behind the glass
    }
    // Floor band of tier s: each fin's cell is a 1x2 plate reaching back over the glass behind it (so the fin is tied in),
    // and the rest of the floor is covered by a layout of 2-deep plates that leaves as few loose 1x1s as possible.
    // Cover a set of cells with one layer of explicit plates: 2-deep runs first, then 1-deep runs, lone cells
    // paired with a neighbour. Tries both row parities and both directions and keeps the layout with fewest 1x1s.
    function layout(cells, par, tr) {
      const K2 = (i, j) => tr ? j + ',' + i : i + ',' + j;
      const has = (i, j) => cells.has(K2(i, j));
      const pts = [...cells].map(k => k.split(',').map(Number)).map(([i, j]) => tr ? [j, i] : [i, j]);
      const zmin = Math.min(...pts.map(p => p[1])), zmax = Math.max(...pts.map(p => p[1])), xmin = Math.min(...pts.map(p => p[0])), xmax = Math.max(...pts.map(p => p[0]));
      const done = new Set(), out = [];
      const put = (L, dd, i, j) => out.push({ L, dd, i, j });            // L along the run, dd across
      const split = (len, list, f) => { let a = 0; while (a < len) { const n = len - a; const L = list.find(v => v <= n && n - v !== 1) || list.find(v => v <= n); f(a, L); a += L; } };
      for (let j = zmin + par; j <= zmax; j += 2) {
        let i = xmin;
        while (i <= xmax) {
          if (!(has(i, j) && has(i, j + 1))) { i++; continue; }
          let e = i; while (e + 1 <= xmax && has(e + 1, j) && has(e + 1, j + 1)) e++;
          split(e - i + 1, [16, 12, 10, 8, 6, 4, 3, 2, 1], (a, L) => { put(L, 2, i + a, j); for (let q = 0; q < L; q++) { done.add((i + a + q) + ',' + j); done.add((i + a + q) + ',' + (j + 1)); } });
          i = e + 1;
        }
      }
      const free = (a, b) => has(a, b) && !done.has(a + ',' + b);
      for (let j = zmin; j <= zmax; j++) {
        let i = xmin;
        while (i <= xmax) {
          if (!free(i, j)) { i++; continue; }
          let e = i; while (e + 1 <= xmax && free(e + 1, j)) e++;
          if (e === i) {
            if (free(i, j + 1)) { put(1, 2, i, j); done.add(i + ',' + j); done.add(i + ',' + (j + 1)); i++; continue; }
            if (free(i, j - 1)) { put(1, 2, i, j - 1); done.add(i + ',' + j); done.add(i + ',' + (j - 1)); i++; continue; }
          }
          split(e - i + 1, [12, 10, 8, 6, 4, 3, 2, 1], (a, L) => { put(L, 1, i + a, j); for (let q = 0; q < L; q++) done.add((i + a + q) + ',' + j); });
          i = e + 1;
        }
      }
      return { out, ones: out.filter(p => p.L === 1 && p.dd === 1).length, tr };
    }
    function plates(cells, y, c) {
      let best = null;
      for (const tr of [false, true]) for (const par of [0, 1]) { const l = layout(cells, par, tr); if (!best || l.ones < best.ones || (l.ones === best.ones && l.out.length < best.out.length)) best = l; }
      for (const { L, dd, i, j } of best.out) {
        // in layout space the plate is L along x, dd along z; transpose swaps them
        const [x, z] = best.tr ? [j, i] : [i, j];
        const alongX = !best.tr;                                        // run direction in world space
        if (dd === 1 && L === 1) B.part('plate 1x1', x, z, y, c);
        else if (L === 1) B.part('plate 1x2', x, z, y, c, alongX ? 1 : 0);      // 1 along the run, 2 across
        else B.part('plate ' + dd + 'x' + L, x, z, y, c, alongX ? 0 : 1);
      }
    }

    function bands(s0, s1) {
      for (let s = s0; s < s1; s++) {
        const P = plan(s), y = G + s * TIER + TIER - 1, c = s === 0 ? 'white' : 'lightgray', cells = new Set(P.info.keys());
        for (const f of P.fins.values()) {
          B.part('plate 1x2', Math.min(f.x, f.ix), Math.min(f.z, f.iz), y, c, f.ix !== f.x ? 0 : 1);
          cells.delete(f.ix + ',' + f.iz);
        }
        if (cells.size) plates(cells, y, c);
      }
    }

    // Emit a colour field as column runs: each run is its own box split into whole bricks from the run start, so a
    // 6-plate glass run between bands becomes two brick courses. Overhanging cells get a 1x2 plate lip key.
    function emit(fn, X0, Z0, X1, Z1, y0, y1, Yo) {
      for (let y = Math.max(1, y0); y < y1; y++) {
        const claimed = new Set();
        for (let x = X0; x < X1; x++) for (let z = Z0; z < Z1; z++) {
          const c = fn(x, y, z);
          if (!c || fn(x, y - 1, z, true) || claimed.has(x + ',' + z)) continue;
          for (const [dx, dz] of N4) {
            const ex = x + dx, ez = z + dz;
            if (claimed.has(ex + ',' + ez) || fn(ex, y, ez) !== c || !fn(ex, y - 1, ez, true)) continue;
            claimed.add(x + ',' + z); claimed.add(ex + ',' + ez);
            B.part('plate 1x2', Math.min(x, ex), Math.min(z, ez), Yo + y, c, dx ? 0 : 1);
            break;
          }
        }
      }
      for (let x = X0; x < X1; x++) for (let z = Z0; z < Z1; z++) {
        let run = null;
        const flush = y => { if (run) { B.box(x, z, 1, 1, Yo + run.y, y - run.y, run.c); run = null; } };
        for (let y = y0; y < y1; y++) {
          const c = fn(x, y, z);
          if (run && (c !== run.c || y - run.y === 3)) flush(y);
          if (c && !run) run = { y, c };
        }
        flush(y1);
      }
    }

    // ---------- site ----------
    const LAKE0 = 28, PROM = 26;
    const inPark = (x, z) => (x <= 10 || x >= 23) && z >= 14 && z < PROM - 1;
    B.sub('Base, plaza and Burj Park', () => {
      B.skirt(0, 0, SIZE, SIZE, { colour: 'darkgray', fill: false });
      const base0 = plan(0).info;
      for (let x = 1; x < SIZE - 1; x++) for (let z = 1; z < LAKE0; z++) {
        if (z >= PROM) { B.box(x, z, 1, 1, 0, G - 1, 'darkgray', { tag: 'ground' }); B.path(x, z, 1, 1, G - 1, z === PROM + 1 && x % 4 === 0 ? 'white' : z === PROM + 1 ? 'lightgray' : 'tan'); continue; }   // lakeside promenade
        if (base0.has(x + ',' + z)) { B.box(x, z, 1, 1, 0, G, 'darkgray'); continue; }
        if (inPark(x, z)) { B.box(x, z, 1, 1, 0, G, (x * 5 + z * 3) % 7 === 0 ? 'brightgreen' : 'green', { tag: 'ground' }); continue; }
        const px = x + 0.5 - CX, pz = z + 0.5 - CZ, r = Math.hypot(px, pz);
        const court = Math.abs(px) < 4 && pz > 0;                                   // entrance court toward the lake
        B.box(x, z, 1, 1, 0, G - 1, 'darkgray', { tag: 'ground' });
        if (court) B.path(x, z, 1, 1, G - 1, (x + z) % 2 ? 'white' : 'darkgray');
        else B.box(x, z, 1, 1, G - 1, 1, Math.floor(r) % 4 === 0 ? 'tan' : 'warmtan', { tag: 'ground' });
      }
      B.box(12, SIZE - 1, 10, 1, G - 1, 1, 'black', { top: 'tile' });               // plain nameplate strip on the skirt
    });
    const JETS = [[6, 30, 1], [9, 29, 2], [12, 30, 1], [15, 29, 3], [17, 30, 2], [19, 29, 3], [22, 30, 1], [25, 29, 2], [28, 30, 1]];
    B.sub('Burj Lake and the Dubai Fountain', () => {
      const jet = new Set(JETS.map(([x, z]) => x + ',' + z));
      for (let z = LAKE0; z < SIZE - 1; z++) {
        let x = 1;
        for (let xx = 1; xx < SIZE - 1; xx++) if (jet.has(xx + ',' + z)) {
          if (xx > x) B.water(x, z, xx - x, 1, 0, { studs: 0.3, ripples: 0.15, lily: 0, seed: z * 7 + x });
          B.box(xx, z, 1, 1, 0, 1, 'blue', { tag: 'ground' }); x = xx + 1;
        }
        if (x < SIZE - 1) B.water(x, z, SIZE - 1 - x, 1, 0, { studs: 0.3, ripples: 0.15, lily: 0, seed: z * 7 + x });
      }
      for (const [x, z, h] of JETS) {                                              // fountain jets: trans-clear columns
        B.part('round plate 1x1', x, z, 1, 'white');
        B.part(h === 3 ? 'bar 6' : h === 2 ? 'bar 4' : 'bar 3', x, z, 2, 'transclear');
      }
    });

    const chapters = [['Lobby wings', 0, TIER], ['Lower wings', TIER, 9 * TIER], ['Middle wings', 9 * TIER, 18 * TIER], ['Upper wings', 18 * TIER, NT * TIER], ['Crown', NT * TIER, TOP]];
    for (const [name, a, b] of chapters) B.sub(name, () => { emit(tower, 0, 0, SIZE, SIZE, a, b, G); bands(a / TIER, b / TIER); });

    B.sub('Spire', () => {
      // a steel spire of stacked round bricks, silver courses every third, tipped with the one gold beacon
      const X = Math.floor(CX) - 1, Z = Math.floor(CZ) - 1;
      let y = G + TOP;
      for (let i = 0; i < 13; i++, y += 3) B.part('round brick 2x2', X, Z, y, i % 3 === 2 ? 'silver' : 'lightgray');
      B.part('round plate 2x2', X, Z, y, 'silver'); y += 1;
      for (let i = 0; i < 10; i++, y += 3) B.part('round brick 1x1', X, Z, y, i % 3 === 2 ? 'silver' : 'lightgray');
      B.part('round plate 1x1', X, Z, y, 'pearlgold'); y += 1;
      B.part('bar 6', X, Z, y, 'silver');
    });

    B.sub('Palms, lawns, flowers and lamps', () => {
      const palm = (x, z, c, tall) => {
        const n = tall ? 3 : 2;
        for (let i = 0; i < n; i++) B.part('round brick 1x1', x, z, G + 3 * i, i === n - 1 ? 'darktan' : 'reddishbrown');
        B.part('leaves', x, z, G + 3 * n, c);
      };
      // date palms along the promenade and flanking the entrance court
      let k = 0;
      for (const x of [2, 6, 10, 23, 27, 31]) palm(x, PROM, ['green', 'darkgreen', 'brightgreen'][k++ % 3], k % 2);
      for (const [x, z] of [[11, 22], [21, 22], [2, 12], [31, 12]]) palm(x, z, 'green', true);
      // Burj Park: feature tree, lollipops and flower carpets
      B.featureTree(4, 18, G, { palette: 'summer', size: 3, seed: 4 });
      B.featureTree(27, 18, G, { palette: 'blossom', size: 3, seed: 7 });
      for (const [x, z] of [[2, 2], [7, 2], [26, 2], [31, 2], [9, 16], [24, 16], [2, 23], [31, 23]]) B.lollipop(x, z, G, { tiers: 2, trunk: 1, colours: x % 2 ? ['green', 'brightgreen'] : ['darkgreen', 'green'], top: 'lime' });
      const FL = { white: 0.45, yellow: 0.2, coral: 0.15, blossompink: 0.2 };
      B.meadow(1, 14, 10, 11, G, { base: null, seed: 3, density: 0.4, colours: FL });
      B.meadow(23, 14, 10, 11, G, { base: null, seed: 5, density: 0.4, colours: FL });
      for (const [x, z] of [[12, 24], [20, 24], [4, 4], [29, 4]]) B.part('lamp', x, z, G, 'black');
      for (const x of [4, 12, 20, 29]) B.part('lamp', x, PROM + 1, G, 'black');
      B.figures(8, PROM, 18, 2, G, { count: 5, seed: 21 });
      B.figures(11, 20, 11, 5, G, { count: 3, seed: 9 });
      B.part('flag', 7, 25, G, 'green', 0, { pole: 'lightgray' });
    });
  },
};
