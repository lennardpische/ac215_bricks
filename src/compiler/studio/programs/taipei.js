// BrickedUp M3 benchmark program 'taipei' (studio engine). Source: studio/models/arch-taipei101.js (Brick Studio gallery, agent-designed),
// converted to the compiler's studio program module format: module.exports = { key, title, design(B, Math) }.
// Taipei 101 (C.Y. Lee & Partners, Taipei, 2004), 508 m. Scale: 1 stud = 4 m, 1 plate = 1.6 m; the spire is drawn about
// 1.3x tall. A tapered 26-storey base in chamfered steps, eight flared eight-storey modules like stacked bamboo segments or
// pagoda tiers (inverted slopes make each flare), the pinnacle block and the ringed spire. Every stage is a real glazed skin:
// green-blue glass one stud proud of a dark core, with sand-green mullions every third stud and a light metal band on
// every module top; a few floors glow warm. The silver ruyi coin medallions with gold centres sit on all four faces above
// the base. At its foot: the six-storey Taipei 101 Mall to the east, the Xinyi plaza with its flower beds, cherry and
// banyan trees, lamps, flags and people, and Xinyi Road with traffic.
module.exports = {
  key: 'taipei', studio_id: 'taipei101', section: 'architecture',
  title: 'Taipei 101',
  description: 'The 508 m bamboo-like tower: a tapered base, eight flared eight-storey modules of green-blue glass over a dark core, the ruyi coin medallions, the pinnacle and spire, beside the Taipei 101 Mall and the Xinyi plaza gardens.',
  design: function (B, Math) {
    B.title('Taipei 101');
    B.description('Taipei, 2004. Taipei 101 at 1:500: a tapering 26-storey base, eight flared modules of eight floors each (the lucky number) built with inverted slopes, green-blue glass one stud proud of a dark core with sand-green mullions, notched corners, the silver ruyi coin medallions above the base, the pinnacle and the ringed spire; the Taipei 101 Mall, the Xinyi plaza with flower beds, cherry trees, lamps and flags, and Xinyi Road with traffic.');
    B.view([0.62, 0.16, 1.1, 0.5]);
    B.studs(true);

    const W = 40, D = 34, G = 3;
    const CX = 13, CZ = 15;                  // centre cell of the tower
    const GLASS = 'transclear', CORE = 'darkturquoise', MULL = 'sandgreen', TRIM = 'lightgray', FRAME = 'sandgreen';
    const hash = (a, b, c) => { let h = (a * 374761393 + b * 668265263 + c * 2147483647) | 0; h = (h ^ (h >>> 13)) * 1274126177; h ^= h >>> 16; return (h >>> 0) / 4294967296; };

    // --- explicit plate layers (tie the skins together between stages) ---
    const L2 = [16, 12, 10, 8, 6, 4, 3, 2], L1 = [12, 10, 8, 6, 4, 3, 2, 1];
    function rect(x, z, w, d, y, c) {
      if (w <= 0 || d <= 0) return;
      const alongX = w >= d, len = alongX ? w : d, dep = alongX ? d : w;
      const rows = [];
      for (let j = 0; j < Math.floor(dep / 2); j++) rows.push(2);
      if (dep % 2) rows.splice(Math.floor(rows.length / 2), 0, 1);
      let j = 0;
      for (const dd of rows) {
        let a = 0;
        while (a < len) {
          const n = len - a, list = dd === 2 ? L2 : L1;
          const L = list.find(v => v <= n && n - v !== 1) || list.find(v => v <= n) || 1;
          const name = L === 1 ? (dd === 2 ? 'plate 1x2' : 'plate 1x1') : 'plate ' + dd + 'x' + L;
          const rot = (L === 1) === alongX ? 1 : 0;
          B.part(name, alongX ? x + a : x + j, alongX ? z + j : z + a, y, c, dd === 1 && L === 1 ? 0 : rot);
          a += L;
        }
        j += dd;
      }
    }
    // square of odd width w centred on the tower, corners notched by n
    const sq = w => [CX - (w - 1) / 2, CZ - (w - 1) / 2];
    function slab(w, y, c, n = 1) {
      const [x, z] = sq(w);
      rect(x + n, z, w - 2 * n, w, y, c); rect(x, z + n, n, w - 2 * n, y, c); rect(x + w - n, z + n, n, w - 2 * n, y, c);
    }
    // a glazed body: a dark core with a skin of glass on the outer ring, sand-green mullions every third stud, notched corners
    let litSeed = 0;
    function body(w, y, h, n = 1) {
      const [x, z] = sq(w);
      B.box(x, z, w, w, y, h, CORE);
      for (const [cx, cz] of [[x, z], [x + w - n, z], [x, z + w - n], [x + w - n, z + w - n]]) B.clear(cx, cz, n, n, y, h);
      const face = (i, cx, cz) => {
        if (i < n || i >= w - n) return;
        const mull = (i - n) % 4 === 2 && i < w - n - 1;
        for (let q = 0; q + 3 <= h; q += 3) {
          const lit = !mull && hash(cx, cz, y + q + litSeed) < 0.025;
          B.paint(cx, cz, 1, 1, y + q, 3, mull ? MULL : (i === n || i === w - n - 1) ? CORE : lit ? 'transyellow' : GLASS);
        }
      };
      for (let i = 0; i < w; i++) { face(i, x + i, z); face(i, x + i, z + w - 1); face(i, x, z + i); face(i, x + w - 1, z + i); }
      litSeed += 7;
    }
    // flare: inverted slopes on the edge of a w-wide square, growing it to w + 2 (corners stay notched)
    function flare(w, y, c) {
      const [x, z] = sq(w);
      const side = (len, f) => { for (let a = 0; a < len; a += 2) f(a, a + 1 < len ? 'slope inverted 2x2' : 'slope inverted 2x1'); };
      side(w, (a, t) => { B.part(t, x + a, z - 1, y, c, 2); B.part(t, x + a, z + w - 1, y, c, 0); });       // north, south
      side(w - 2, (a, t) => { B.part(t, x + w - 1, z + 1 + a, y, c, 1); B.part(t, x - 1, z + 1 + a, y, c, 3); });   // east, west
      B.box(x + 1, z + 1, w - 2, w - 2, y, 3, CORE);
    }
    // cheese-slope chamfer on the step ring round a w-wide body standing on a (w + 2)-wide one
    function chamfer(w, y, c) {
      const [x, z] = sq(w);
      for (let a = 0; a < w; a++) {
        B.part('cheese', x + a, z - 1, y, c, 2); B.part('cheese', x + a, z + w, y, c, 0);
        B.part('cheese', x - 1, z + a, y, c, 3); B.part('cheese', x + w, z + a, y, c, 1);
      }
    }

    // ---------- site: Xinyi plaza, the mall, Xinyi Road ----------
    const ROAD0 = 28, ROAD1 = 31;
    B.sub('Base, plaza and Xinyi Road', () => {
      B.skirt(0, 0, W, D, { colour: 'darkgray', fill: false });
      for (let x = 1; x < W - 1; x++) for (let z = 1; z < D - 1; z++) {
        if (z >= ROAD0 && z <= ROAD1) { B.box(x, z, 1, 1, 0, G, z === 30 && x % 4 < 2 ? 'white' : 'darkgray', { tag: 'ground' }); continue; }
        const walk = z === ROAD0 - 1 || z === ROAD1 + 1 || (z >= 24 && x >= 10 && x <= 16);
        const plaza = x >= 3 && x < 23 && z >= 5 && z < 26 && !(z >= 21 && (x < 8 || x > 18));
        if (walk || plaza) { B.box(x, z, 1, 1, 0, G - 1, 'darkgray', { tag: 'ground' }); B.path(x, z, 1, 1, G - 1, (x + 2 * z) % 5 === 0 ? 'tan' : 'lightgray'); continue; }
        B.box(x, z, 1, 1, 0, G, (x * 5 + z * 3) % 7 === 0 ? 'brightgreen' : 'green', { tag: 'ground' });
      }
    });

    const y0 = G;
    let y = y0;
    // Tapered base: 64 m at the foot to about 44 m at floor 26, in chamfered steps.
    B.sub('Tapered base', () => {
      const steps = [[17, 2], [15, 3], [13, 3], [11, 2]];      // [width, storeys of 6 plates + a spandrel plate]
      steps.forEach(([w, n], k) => {
        for (let q = 0; q < n; q++) { body(w, y, 6); slab(w, y + 6, q === n - 1 ? TRIM : FRAME); y += 7; }
        if (k < steps.length - 1) chamfer(steps[k + 1][0], y, FRAME);
      });
      // the entrance portal on the south face: a dark recess under a light lintel
      B.paint(CX - 2, CZ + 8, 5, 1, y0, 6, 'transblack'); B.paint(CX - 1, CZ + 7, 3, 1, y0, 6, 'black');
      // ruyi coin medallions on the four faces of the last base storey: silver rings, pearl gold centres
      const ym = y - 7;
      for (const [dx, dy] of [[0, 0], [0, 1], [0, 4], [0, 5], [-1, 1], [-1, 2], [-1, 3], [-1, 4], [1, 1], [1, 2], [1, 3], [1, 4], [0, 2], [0, 3]]) {
        const c = dx === 0 && (dy === 2 || dy === 3) ? 'pearlgold' : 'silver';
        B.paint(CX + dx, CZ - 5, 1, 1, ym + dy, 1, c); B.paint(CX + dx, CZ + 5, 1, 1, ym + dy, 1, c);
        B.paint(CX - 5, CZ + dx, 1, 1, ym + dy, 1, c); B.paint(CX + 5, CZ + dx, 1, 1, ym + dy, 1, c);
      }
    });

    // Eight flared modules of eight floors: 9 -> 11 -> 13 studs, capped by a light metal band.
    for (let m = 0; m < 8; m++) {
      B.sub('Module ' + (m + 1) + ' of 8', () => {
        body(9, y, 3); y += 3;
        flare(9, y, CORE); y += 3;
        body(11, y, 6); y += 6;
        flare(11, y, CORE); y += 3;
        body(13, y, 6); y += 6;
        slab(13, y, TRIM); y += 1;
        // the small silver ornaments on the module corners
        const [x, z] = sq(13);
        for (const [a, b] of [[x + 1, z], [x + 11, z], [x + 1, z + 12], [x + 11, z + 12]]) B.part('round plate 1x1', a, b, y, 'silver');
      });
    }

    B.sub('Pinnacle', () => {
      body(9, y, 6); slab(9, y + 6, FRAME); body(9, y + 7, 3); slab(9, y + 10, TRIM); y += 11;
      body(7, y, 6); slab(7, y + 6, FRAME); body(7, y + 7, 3); slab(7, y + 10, TRIM); y += 11;
      body(5, y, 6, 0); B.box(CX - 2, CZ - 2, 5, 5, y + 6, 1, TRIM); y += 7;
      B.box(CX - 1, CZ - 1, 3, 3, y, 9, 'lightgray'); B.box(CX - 1, CZ - 1, 3, 3, y + 9, 1, 'white'); y += 10;
    });

    B.sub('Spire', () => {
      B.part('round brick 2x2', CX, CZ, y, 'lightgray'); B.part('round plate 2x2', CX, CZ, y + 3, 'white');
      for (let q = 0; q < 6; q++) B.part('round brick 1x1', CX, CZ, y + 4 + 3 * q, q % 2 ? 'white' : 'lightgray');
      B.part('round plate 1x1', CX, CZ, y + 22, 'pearlgold');
      B.part('bar 6', CX, CZ, y + 23, 'lightgray');
    });

    B.sub('Taipei 101 Mall', () => {
      // the six-storey shopping podium east of the tower: warm cream stone bands over glass, stepped back at the top
      const X = 24, Z = 5, MW = 14, MD = 16;
      B.box(X, Z, MW, MD, y0, 18, 'darkgray');
      for (let f = 0; f < 3; f++) {
        const yy = y0 + 6 * f;
        B.bands(X, Z, MW, MD, yy, yy + 6, { every: 6, colours: ['warmtan'] });
      }
      // glazed storeys on the two show faces: glass one stud proud of the dark core, stone piers every 3 studs
      for (let i = 0; i < MW; i++) for (const f of [0, 1, 2]) if (i % 3) B.paint(X + i, Z + MD - 1, 1, 1, y0 + 6 * f + 1, 5, 'translightblue');
      for (let j = 0; j < MD; j++) for (const f of [0, 1, 2]) if (j % 3) B.paint(X + MW - 1, Z + j, 1, 1, y0 + 6 * f + 1, 5, 'translightblue');
      for (let i = 1; i < MW; i += 3) B.paint(X + i, Z + MD - 1, 2, 1, y0, 6, 'transyellow');   // lit shop fronts
      B.weather(X, Z, MW, 1, y0, 18, { colours: ['darktan'], density: 0.05, seed: 4 });
      B.ledge(X, Z, MW, MD, y0 + 18, 'white');
      B.box(X + 2, Z + 2, MW - 4, MD - 4, y0 + 18, 1, 'white');
      B.box(X + 2, Z + 2, MW - 4, MD - 4, y0 + 19, 6, 'darkgray');
      for (let i = 0; i < MW - 4; i++) if (i % 3) B.paint(X + 2 + i, Z + MD - 3, 1, 1, y0 + 19, 6, 'transclear');
      B.box(X + 2, Z + 2, MW - 4, MD - 4, y0 + 25, 1, 'lightgray');
      B.box(X + 4, Z + 4, 4, 4, y0 + 26, 3, 'green');                         // roof garden
      B.lollipop(X + 10, Z + 9, y0 + 26, { tiers: 2, trunk: 1 });
      B.part('flag', X + 1, Z + MD - 1, y0 + 19, 'red', 0, { pole: 'lightgray' });
    });

    B.sub('Xinyi Road traffic', () => {
      const car = (x, z, c) => { B.part('plate 2x4', x, z, G, 'black'); B.box(x, z, 4, 2, G + 1, 2, c); B.box(x + 1, z, 2, 2, G + 3, 1, 'transblack'); B.box(x + 1, z, 2, 2, G + 4, 1, c, { top: 'tile' }); };
      car(3, 28, 'yellow'); car(15, 28, 'white'); car(28, 28, 'yellow'); car(9, 30, 'red'); car(22, 30, 'blue'); car(34, 30, 'yellow');
      for (let x = 3; x < 39; x += 8) B.part('lamp', x, ROAD1 + 1, G, 'black');
      for (let x = 4; x < 39; x += 7) B.part('lamp', x, ROAD0 - 1, G, 'black');
      B.figures(1, ROAD1 + 1, 38, 1, G, { count: 4, seed: 21 });
      B.figures(1, ROAD0 - 1, 38, 1, G, { count: 3, seed: 22 });
    });

    B.sub('Plaza gardens, trees and people', () => {
      B.featureTree(2, 1, G, { palette: 'blossom', size: 2, trunk: 6, seed: 5 });
      B.featureTree(35, 23, G, { palette: 'summer', size: 2, trunk: 6, seed: 9 });
      const T = { tiers: 2, trunk: 2, colours: ['green', 'brightgreen'], top: 'lime' };
      for (const [x, z] of [[9, 2], [14, 2], [19, 2], [2, 9], [2, 15], [2, 21], [26, 25], [30, 25], [37, 2], [25, 2]]) B.lollipop(x, z, G, Object.assign({}, T, { colours: (x + z) % 2 ? ['darkgreen', 'green'] : ['green', 'brightgreen'] }));
      const FL = { red: 0.3, yellow: 0.3, white: 0.2, blossompink: 0.2 };
      B.meadow(1, 1, 22, 4, G, { base: null, seed: 3, density: 0.35, colours: FL });
      B.meadow(1, 5, 2, 20, G, { base: null, seed: 4, density: 0.35, colours: FL });
      B.meadow(24, 24, 15, 3, G, { base: null, seed: 7, density: 0.35, colours: FL });
      B.meadow(23, 1, 16, 4, G, { base: null, seed: 8, density: 0.35, colours: FL });
      for (const x of [9, 17]) B.part('flag', x, 25, G, x === 9 ? 'red' : 'blue', 0, { pole: 'lightgray' });
      B.figures(4, 5, 18, 21, G, { count: 7, seed: 5 });
      B.scatter(4, 5, 18, 21, G, { seed: 17, count: 3, items: [{ part: 'lamp', colours: ['black'] }] });
    });
  },
};
