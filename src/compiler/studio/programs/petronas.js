// BrickedUp M3 benchmark program 'petronas' (studio engine). Source: studio/models/arch-petronas.js (Brick Studio gallery, agent-designed),
// converted to the compiler's studio program module format: module.exports = { key, title, design(B, Math) }.
// Petronas Towers (César Pelli, Kuala Lumpur, 1998), 452 m. Scale: 1 plate = 1.8 m, 1 stud = 4 m.
// Twin towers on a sixteen-lobed plan (an eight-point star of two turned squares with round lobes in its inner corners).
// The skin is a real glazed skin: a stainless-steel spandrel plate every floor band, three plates of glass, and a dark
// core one stud behind the glass, so the towers read as silver ribbons over dark glass, not grey blocks. Six setback
// tiers ringed with crowns of steel fins climb to the ringed spire and the pinnacle mast (drawn about 1.3x tall).
// The double-decker skybridge at levels 41-42 rests on its inverted-V legs. Beside each tower its round bustle. In front:
// the glazed entrance lobby, the plaza and KLCC Park with the fountain pool, palms, flowers, flags and people.
module.exports = {
  key: 'petronas', studio_id: 'petronas', section: 'architecture',
  title: 'Petronas Towers',
  description: 'The twin stainless-steel towers of Kuala Lumpur: sixteen-lobed star plans with steel ribbons over dark glass, stepped tiers with crowns of fins, ringed spires and pinnacles, the glazed skybridge on its inverted-V legs, and the KLCC Park fountain pool with palms.',
  design: function (B, Math) {
    B.title('Petronas Towers');
    B.description('Kuala Lumpur, 1998. The Petronas Twin Towers: sixteen-lobed star plans wrapped in stainless-steel spandrels and ribbon glazing over a dark core, stepping back in six tiers each ringed with a crown of fins to the ringed spires and pinnacles, joined by the glazed double-decker skybridge at levels 41-42 on its inverted-V legs; the round bustles, the glazed entrance lobby, the Suria KLCC mall behind, and KLCC Park with its fountain pool, palms, flowers and flags. Scale: 1 plate = 1.8 m.');
    B.view([Math.PI * 0.12, 0.14, 1.05, 0.5]);
    B.studs(true);

    const W = 58, D = 40, G = 3;
    const XS = [16, 42], CZ = 17;
    const STEEL = 'silver', GLASS = 'transclear', DARK = 'black', CORE = 'darkgray';
    const hash = (a, b, c) => { let h = (a * 374761393 + b * 668265263 + c * 2147483647) | 0; h = (h ^ (h >>> 13)) * 1274126177; h ^= h >>> 16; return (h >>> 0) / 4294967296; };

    // Emit a colour field fn(x, y, z) as 1x1 column runs (the brickifier merges them sideways). Runs break at a colour
    // change or after 3 plates, so a steel plate + 3-plate glass brick rhythm stays whole bricks. Cells that overhang
    // the layer below are clamped to a supported neighbour with a 1x2/1x3 plate.
    const N4 = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    function emit(fn, X0, Z0, X1, Z1, y0, y1, Yo) {
      for (let y = Math.max(1, y0); y < y1; y++) {
        const claimed = new Set();
        for (let x = X0; x < X1; x++) for (let z = Z0; z < Z1; z++) {
          const c = fn(x, y, z);
          if (!c || fn(x, y - 1, z) || claimed.has(x + ',' + z)) continue;
          let done = false;
          for (const len of [2, 3]) {
            for (const [dx, dz] of N4) {
              const cells = []; for (let i = 1; i < len; i++) cells.push([x + dx * i, z + dz * i]);
              const [ex, ez] = cells[cells.length - 1];
              if (cells.some(([a, b]) => claimed.has(a + ',' + b) || !fn(a, y, b)) || !fn(ex, y - 1, ez)) continue;
              claimed.add(x + ',' + z); for (const [a, b] of cells) claimed.add(a + ',' + b);
              B.part('plate 1x' + len, Math.min(x, ex), Math.min(z, ez), Yo + y, c, dx ? 0 : 1);
              done = true; break;
            }
            if (done) break;
          }
        }
      }
      for (let x = X0; x < X1; x++) for (let z = Z0; z < Z1; z++) {
        let run = null;
        const flush = y => { if (run) { B.box(x, z, 1, 1, Yo + run.y, y - run.y, run.c); run = null; } };
        for (let y = y0; y < y1; y++) {
          const c = fn(x, y, z);
          if (run && (c !== run.c || y - run.y >= 3)) flush(y);
          if (c && !run) run = { y, c };
        }
        flush(y1);
      }
    }

    // ---------- the towers ----------
    // tiers: [top (plates above G), half-size s of the star]; every top is a multiple of 4 (a steel floor band)
    const TIERS = [[128, 5.8], [148, 5.1], [168, 4.4], [180, 3.7], [188, 3.1], [196, 2.5]];
    const SPIRE = 218;
    function inStar(px, pz, s) {
      const a = Math.abs(px), b = Math.abs(pz);
      return (a <= s && b <= s) || (a + b <= s * 1.414) || Math.hypot(px, pz) <= s * 1.1;
    }
    function tower(cx, dx) {
      const ax = cx + dx * 6.0, az = CZ - 6.0;                        // the round bustle, set to the outer back corner
      return (x, y, z) => {
        const k = y; if (k < 0) return null;
        const px = x + 0.5 - cx, pz = z + 0.5 - CZ, r = Math.hypot(px, pz);
        const ra = Math.hypot(x + 0.5 - ax, z + 0.5 - az);
        let s = null, top = 0;
        for (let i = 0; i < TIERS.length; i++) if (k < TIERS[i][0]) { s = TIERS[i][1]; top = TIERS[i][0]; break; }
        if (s === null) {                                              // ringed spire
          if (k < SPIRE) return r <= 2.0 ? (Math.floor(k / 3) % 3 === 2 ? 'white' : STEEL) : null;
          return null;
        }
        const inT = inStar(px, pz, s);
        if (!inT) {
          if (ra > 3.0 || k >= 84) return null;                       // the bustle, 44 storeys, capped in steel
          if (k >= 80) return ra <= 2.0 ? STEEL : null;
          if (k >= 76) return STEEL;
          const outer = ra > 2.0, m = k % 4;
          if (k < 8) return outer ? (m === 0 ? STEEL : 'transblack') : DARK;
          if (outer) return m === 0 ? STEEL : GLASS;
          return ra > 1.0 ? (m === 0 ? STEEL : DARK) : null;
        }
        if (top - k <= 4) return (top - k === 4) ? STEEL : (r <= s - 1.2 ? 'lightgray' : STEEL);   // setback slab
        if (r <= 2.0) return CORE;                                     // lift core
        const out1 = N4.some(([a, b]) => !inStar(px + a, pz + b, s));
        const out2 = !out1 && N4.some(([a, b]) => !inStar(px + 2 * a, pz + 2 * b, s));
        if (!out1 && !out2) return null;
        const m = k % 4;
        if (k < 8) {                                                   // the lobby: dark glass between steel piers
          if (!out1) return DARK;
          return m === 0 || (x + z) % 3 === 0 ? STEEL : 'transblack';
        }
        if (m === 0) return STEEL;                                     // the stainless spandrel band, two studs deep (it ties glass and core)
        if (!out1) return DARK;                                        // the dark core one stud behind the glass
        const lit = hash(Math.floor(k / 4), Math.floor(Math.atan2(pz, px) * 2.2 + 9), cx) < 0.02;
        return lit ? 'transyellow' : GLASS;
      };
    }

    B.sub('Base, plaza and KLCC Park', () => {
      B.skirt(0, 0, W, D, { colour: 'darkgray', fill: false });
      for (let x = 1; x < W - 1; x++) for (let z = 1; z < D - 1; z++) {
        if (x >= 20 && x < 38 && z >= 31 && z < 37) { B.box(x, z, 1, 1, 0, 1, 'darkgray', { tag: 'ground' }); continue; }   // pool pit
        const plaza = (z >= 26 && z < 30 && x >= 6 && x < 52) || (z >= 20 && x >= 23 && x < 35 && z < 30);
        const walk = z >= 30 && (x === 18 || x === 19 || x === 38 || x === 39 || (z === 37 && x >= 18 && x < 40));
        if (plaza || walk) { B.box(x, z, 1, 1, 0, G - 1, 'darkgray', { tag: 'ground' }); B.path(x, z, 1, 1, G - 1, (x + z) % 4 === 0 ? 'white' : 'lightgray'); continue; }
        const hard = z < 26 && x >= 5 && x < 53;                                         // under the towers and the mall
        B.box(x, z, 1, 1, 0, G, hard ? 'lightgray' : ((x * 5 + z * 3) % 7 === 0 ? 'brightgreen' : 'green'), { tag: 'ground' });
      }
    });
    B.sub('KLCC fountain pool', () => {
      B.water(20, 31, 18, 6, 1, { studs: 0.3, ripples: 0.12, lily: 0, seed: 4 });
      B.kerb(19, 30, 20, 8, G - 1, { colour: 'white', sides: 'nsew', top: 'tile' });
      // fountain jets: trans-clear stacks in two rows
      for (let x = 22; x < 37; x += 3) for (const z of [32, 35]) { B.part('round brick 1x1', x, z, 1, 'white'); B.part('round brick 1x1', x, z, 4, 'transclear'); }
    });

    XS.forEach((cx, n) => {
      const f = tower(cx, n ? 1 : -1), X0 = cx - 12, X1 = cx + 12, Z0 = CZ - 13, Z1 = CZ + 10;
      const name = n ? 'Tower Two' : 'Tower One';
      B.sub(name + ': lobby, bustle and lower shaft', () => emit(f, X0, Z0, X1, Z1, 0, 84, G));
      B.sub(name + ': upper shaft', () => emit(f, X0, Z0, X1, Z1, 84, 128, G));
      B.sub(name + ': setbacks and spire', () => {
        emit(f, cx - 9, CZ - 9, cx + 9, CZ + 9, 128, SPIRE, G);
        for (let t = 0; t < TIERS.length - 1; t++) {                 // crowns of steel fins round each setback
          const [top, s] = TIERS[t], s2 = TIERS[t + 1][1];
          const seen = new Set();
          for (let i = 0; i < 32; i++) {
            const a = i / 32 * Math.PI * 2, x = Math.floor(cx + s * 1.05 * Math.cos(a)), z = Math.floor(CZ + s * 1.05 * Math.sin(a));
            if (seen.has(x + ',' + z)) continue; seen.add(x + ',' + z);
            const px = x + 0.5 - cx, pz = z + 0.5 - CZ;
            if (inStar(px, pz, s2) || !inStar(px, pz, s)) continue;
            B.part('round brick 1x1', x, z, G + top, STEEL); B.part('cone 1x1', x, z, G + top + 3, (x + z) % 2 ? STEEL : 'lightgray');
          }
        }
        // the pinnacle: rings, a ball and the mast, tipped in the reserved gold
        let y = G + SPIRE;
        const P = (t, c, h) => { B.part(t, cx - 1, CZ - 1, y, c); y += h; };
        P('round brick 2x2', STEEL, 3); P('round plate 2x2', 'white', 1); P('round brick 2x2', STEEL, 3); P('round plate 2x2', 'white', 1);
        P('round brick 1x1', STEEL, 3); P('round plate 1x1', 'white', 1); P('round brick 1x1', STEEL, 3);
        P('round plate 1x1', 'white', 1); P('round brick 1x1', STEEL, 3); P('round plate 1x1', 'white', 1);
        P('round brick 1x1', 'pearlgold', 3); P('cone 1x1', STEEL, 3);
        B.part('bar 6', cx - 1, CZ - 1, y, STEEL);
      });
    });

    B.sub('Skybridge', () => {
      const y = G + 88, mid = 29;
      const f0 = tower(XS[0], -1), f1 = tower(XS[1], 1);
      let e0 = XS[0]; while (f0(e0 + 1, 88, CZ)) e0++;            // last shell cell of tower one on the axis row
      let e1 = XS[1]; while (f1(e1 - 1, 88, CZ)) e1--;            // first shell cell of tower two
      const xa = e0 - 1, len = e1 + 2 - xa;                        // deck plates run 2 studs into each tower's shell
      const g0 = e0 + 1, gl = e1 - g0;                             // the open gap between the towers
            const run = (x0, z, n, yy, w, first) => { let a = 0; while (a < n) { let L = [12, 10, 8, 6, 4, 3, 2].find(v => v <= n - a && (n - a - v !== 1)) || 1; if (a === 0 && first && n > 6) L = w === 2 ? 4 : 3; if (w === 2 && L === 3) L = 2; B.part(L === 1 ? (w === 2 ? 'plate 1x2' : 'plate 1x1') : 'plate ' + w + 'x' + L, x0 + a, z, yy, STEEL, L === 1 && w === 2 ? 1 : 0); a += L; } };
      run(xa, CZ - 1, len, y, 2, false); run(xa, CZ + 1, len, y, 1, true);
      run(xa, CZ - 1, len, y + 1, 1, true); run(xa, CZ, len, y + 1, 2, false);
      // two glazed decks between steel bands, the dark corridor behind the glass, lit on the upper deck
      B.box(g0, CZ - 1, gl, 3, y + 2, 3, GLASS); B.paint(g0, CZ, gl, 1, y + 2, 3, DARK);
      B.box(g0, CZ - 1, gl, 3, y + 5, 1, STEEL);
      B.box(g0, CZ - 1, gl, 3, y + 6, 3, GLASS); B.paint(g0, CZ, gl, 1, y + 6, 3, 'transyellow');
      B.box(g0, CZ - 1, gl, 3, y + 9, 1, STEEL);
      B.box(mid - 2, CZ - 1, 4, 3, y + 10, 1, 'lightgray', { top: 'tile' });   // the central pod roof
      // inverted-V legs from the deck down to the towers' 29th floor
      for (const dir of [-1, 1]) {
        const n = dir < 0 ? mid - 2 - e0 : e1 - mid - 1;              // steps until the leg reaches the tower face
        for (let q = 0; q < n; q++) B.part('brick 1x2', dir < 0 ? mid - 2 - q : mid + q, CZ, y - 3 - 3 * q, STEEL);
        const yb = y - 3 * n - 1;                                 // the anchor plate replaces two shell cells of the tower
        B.part('plate 1x4', dir < 0 ? mid - 2 - n - 1 : mid + n - 1, CZ, yb, STEEL);
      }
    });

    B.sub('Glazed entrance lobby', () => {
      const lob = (x, y, z) => {
        if (y < 0 || y > 12) return null;
        const r = Math.hypot((x + 0.5 - 29) / 1.0, (z + 0.5 - 20) / 1.0);
        if (x < 23 || x > 34 || z < 18 || r > 6.3) return null;
        if (y === 12) return r <= 4.5 ? STEEL : null;
        if (y >= 9) return r <= 5.4 ? (y === 9 ? STEEL : 'white') : null;
        if (r > 5.3) return y % 4 === 0 ? STEEL : GLASS;
        if (r > 4.3) return y % 4 === 0 ? STEEL : DARK;
        return null;
      };
      emit(lob, 22, 17, 36, 27, 0, 13, G);
      B.part('round plate 2x2', 28, 19, G + 13, STEEL); B.part('round brick 1x1', 28, 19, G + 14, 'pearlgold');
    });

    B.sub('Suria KLCC mall', () => {
      // the curved mall behind the towers: warm cream bands over dark glass
      B.box(24, 2, 10, 8, G, 12, CORE);
      for (let x = 24; x < 34; x++) for (const k of [0, 1, 2, 3]) {
        const yy = G + 3 * k;
        B.paint(x, 9, 1, 1, yy, 3, k % 2 ? 'warmcream' : (x % 2 ? GLASS : STEEL));
      }
      B.ledge(24, 2, 10, 8, G + 12, 'white');
      B.box(24, 2, 10, 8, G + 12, 1, 'white');
      B.weather(24, 2, 10, 8, G, 12, { colours: ['lightgray'], density: 0.05, seed: 3 });
    });

    B.sub('Palms, trees and flowers', () => {
      const palm = (x, z, n, c) => {
        for (let k = 0; k < n; k++) B.part('round brick 1x1', x, z, G + 3 * k, k % 2 ? 'darktan' : 'reddishbrown');
        B.part('foliage 3x3', x - 1, z - 1, G + 3 * n, 'darkgreen');
        B.part('leaves', x, z, G + 3 * n + 2, c);
      };
      for (const [x, z, n] of [[2, 35, 4], [7, 37, 3], [12, 35, 3], [16, 37, 3], [44, 31, 3], [49, 34, 4], [54, 31, 3], [54, 37, 3], [44, 37, 3]]) palm(x, z, n, (x + z) % 2 ? 'green' : 'brightgreen');
      B.featureTree(8, 27, G, { palette: 'blossom', size: 3, trunk: 6, seed: 3 });
      for (const [x, z] of [[2, 22], [2, 16], [2, 10], [55, 22], [55, 16], [55, 10], [2, 4], [55, 4], [16, 2], [41, 2]]) B.lollipop(x, z, G, { tiers: 2, trunk: 2, colours: (x + z) % 2 ? ['green', 'brightgreen'] : ['darkgreen', 'green'], top: 'lime' });
      const FL = { red: 0.35, yellow: 0.25, white: 0.2, coral: 0.2 };
      B.meadow(1, 30, 17, 9, G, { base: null, seed: 5, density: 0.3, colours: FL });
      B.meadow(40, 30, 17, 9, G, { base: null, seed: 6, density: 0.3, colours: FL });
      B.meadow(19, 38, 20, 1, G, { base: null, seed: 8, density: 0.5, colours: { red: 0.5, yellow: 0.5 } });
    });

    B.sub('Flags, lamps and people', () => {
      for (const x of [24, 27, 31, 34]) B.part('flag', x, 28, G, x === 27 ? 'blue' : 'red', 0, { pole: 'lightgray' });
      for (const x of [12, 17, 41, 46]) B.part('lamp', x, 27, G, 'black');
      for (const z of [31, 35]) { B.part('lamp', 18, z, G, 'black'); B.part('lamp', 39, z, G, 'black'); }
      B.figures(6, 26, 46, 4, G, { count: 9, seed: 11 });
      B.figures(18, 30, 2, 8, G, { count: 2, seed: 12 });
      B.figures(38, 30, 2, 8, G, { count: 2, seed: 13 });
    });
  },
};
