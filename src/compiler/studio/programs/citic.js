// BrickedUp M3 benchmark program 'citic' (studio engine). Source: studio/models/arch-citic.js (Brick Studio gallery, agent-designed),
// converted to the compiler's studio program module format: module.exports = { key, title, design(B, Math) }.
// CITIC Tower / China Zun, Beijing (KPF, 2018), 528 m. Scale: 1 plate = 2.5 m (a course = 7.5 m), plan widths
// about 1.15x true scale. A square plan with chamfered corners and the profile of the ancient zun wine vessel:
// 78 m at the base, drawing in to 54 m at the waist and flaring back to 69 m at the crown.
module.exports = {
  key: 'citic', studio_id: 'citic', section: 'architecture',
  title: 'CITIC Tower (China Zun)',
  description: 'KPF\'s 528 m CITIC Tower in Beijing, nicknamed China Zun: a chamfered square whose vase-like profile narrows at the waist and flares at the crown, in blue-silver glass between fine silver fins, with dark bands at the mechanical floors.',
  design: function (B, Math) {
    B.title('CITIC Tower (China Zun)');
    B.description('CITIC Tower, Beijing (KPF, 2018, 528 m), known as China Zun after the ritual wine vessel its profile recalls: a square plan with chamfered corners, 78 m wide at the base, drawing in to 54 m at the waist and flaring to 69 m at the crown. The curtain wall is modelled with depth: silver fins every 2 studs, blue glass a stud behind them over a dark core, and dark bands at the mechanical floors. Scale: 1 plate = 2.5 m.');
    B.base(48, 48, 'black');   // the 40x40 tower site, centred with B.at, in a ring of street pavement
    B.view([Math.PI / 4, 0.28]);
    B.at(4, 0, 4, () => {

    const SIZE = 40, CX = 20, CZ = 19, Y0 = 4;
    const K = 86;                               // 69 courses of 7.5 m = 518 m, plus the crown roof
    const S = 1.25 * 1.15 / 6.25;                      // studs per metre
    // (the waist is drawn at 50 m rather than 54 m so the vase reads at this scale)
    const PROFILE = [[0, 78], [0.08, 75], [0.25, 64.5], [0.45, 54.5], [0.6, 50], [0.72, 51.5], [0.84, 57.5], [0.94, 65], [1, 69]];
    const width = t => {                        // plan width in metres at height fraction t (smoothstep between points)
      for (let i = 1; i < PROFILE.length; i++) if (t <= PROFILE[i][0]) {
        const [t0, w0] = PROFILE[i - 1], [t1, w1] = PROFILE[i], u = (t - t0) / (t1 - t0);
        return w0 + (w1 - w0) * u * u * (3 - 2 * u);
      }
      return PROFILE[PROFILE.length - 1][1];
    };
    const ZONES = 8;
    const zone = k => Math.floor(k * ZONES / K);
    function plan(k) {
      const h = width(Math.min(1, (k + 0.5) / K)) * S / 2, c = h * 1.62;   // half width; chamfer line |x|+|z| <= c
      return (px, pz) => {
        const ax = Math.abs(px), az = Math.abs(pz);
        if (ax > h || az > h || ax + az > c) return null;
        return { ch: ax + az > c - 1.3 };       // on the chamfered corner
      };
    }
    // The curtain wall has real depth: silver fins every 2 studs stand on the outline, the translucent blue glass sits
    // one stud behind them over a black core, and the dark mechanical-floor bands at each zone run flush with the fins.
    const GLASS = 'translightblue', FIN = 'silver', BAND = 'darkgray', CORE = 'black';
    const isBand = k => k === K - 1 || (k > 0 && zone(k) !== zone(k - 1));
    const fin = q => (q.open[0][0] ? q.z : q.x) % 2 === 0;
    // ---------- Course engine ----------
    // cellMap(k): the cells of brick course k (thin spurs removed), with q.d = studs in from the outline (0 = face)
    // and q.inw = the inward neighbour of a straight face cell.
    const N4 = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    const memo = new Map();
    function cellMap(k) {
      if (memo.has(k)) return memo.get(k);
      const P = plan(k), m = new Map();
      for (let x = 0; x < SIZE; x++) for (let z = 0; z < SIZE; z++) {
        const q = P(x + 0.5 - CX, z + 0.5 - CZ);
        if (q) { q.x = x; q.z = z; q.key = x + ',' + z; m.set(q.key, q); }
      }
      for (let pass = 0; pass < 3; pass++) for (const key of [...m.keys()]) {
        const q = m.get(key);
        if (N4.filter(([dx, dz]) => m.has((q.x + dx) + ',' + (q.z + dz))).length < 2) m.delete(key);
      }
      const bfs = [];
      for (const q of m.values()) {
        q.open = N4.filter(([dx, dz]) => !m.has((q.x + dx) + ',' + (q.z + dz)));
        q.face = q.open.length > 0; q.d = q.face ? 0 : 99;
        if (q.face) bfs.push(q);
      }
      for (let i = 0; i < bfs.length; i++) for (const [dx, dz] of N4) {
        const n = m.get((bfs[i].x + dx) + ',' + (bfs[i].z + dz));
        if (n && n.d > bfs[i].d + 1) { n.d = bfs[i].d + 1; bfs.push(n); }
      }
      for (const q of m.values()) if (q.face && q.open.length === 1 && !q.ch) {
        const n = m.get((q.x - q.open[0][0]) + ',' + (q.z - q.open[0][1]));
        if (n && n.d === 1) q.inw = n;
      }
      memo.set(k, m);
      return m;
    }
    // a straight face cell between fins is left open (the glass sits a stud behind it), unless the course above
    // stands on it where the outline flares out
    const fmemo = new Map();
    function filled(k, key) {
      const q = cellMap(k).get(key);
      if (!q) return false;
      if (!q.inw || isBand(k) || fin(q)) return true;
      const mk = k + ',' + key;
      if (!fmemo.has(mk)) { const n = cellMap(k + 1).get(key); fmemo.set(mk, !!n && !(n.inw && isBand(k + 1)) && filled(k + 1, key)); }
      return fmemo.get(mk);
    }
    function colour(k, q) {
      if (q.d === 0) return isBand(k) ? BAND : q.inw && fin(q) ? FIN : GLASS;
      return q.d === 1 ? (isBand(k) ? CORE : GLASS) : CORE;
    }
    function course(k, y) {
      y = y === undefined ? Y0 + 3 * k : y;
      const cur = cellMap(k), prevF = key => k > 0 && filled(k - 1, key);
      const claimed = new Set();
      // fins: a brick 1x2 through the glass into the core on alternate courses (neighbouring fins alternate)
      if (!isBand(k)) for (const q of cur.values()) {
        if (!q.inw || !fin(q) || claimed.has(q.inw.key)) continue;
        const u = q.open[0][0] ? q.z : q.x;
        if ((k + u / 2) % 2 && prevF(q.key) && prevF(q.inw.key)) continue;
        claimed.add(q.key); claimed.add(q.inw.key);
        B.part('brick 1x2', Math.min(q.x, q.inw.x), Math.min(q.z, q.inw.z), y, FIN, q.x !== q.inw.x ? 0 : 1);
      }
      // band cells over an open recess: a brick 1x2 tied back into the course behind
      if (isBand(k)) for (const q of cur.values()) {
        if (!q.inw || prevF(q.key) || claimed.has(q.key) || claimed.has(q.inw.key) || !prevF(q.inw.key)) continue;
        claimed.add(q.key); claimed.add(q.inw.key);
        B.part('brick 1x2', Math.min(q.x, q.inw.x), Math.min(q.z, q.inw.z), y, BAND, q.x !== q.inw.x ? 0 : 1);
      }
      // lip keys: where the outline grows past the course below, a 1x2 clamps the overhanging cell to a held neighbour
      for (const [key, q] of cur) {
        if (prevF(key) || claimed.has(key) || !filled(k, key)) continue;
        for (const [dx, dz] of N4) {
          const nk = (q.x + dx) + ',' + (q.z + dz), n = cur.get(nk);
          if (!n || !prevF(nk) || claimed.has(nk) || !filled(k, nk)) continue;
          claimed.add(key); claimed.add(nk);
          const c = colour(k, q), r = dx ? 0 : 1;
          B.part(c === colour(k, n) ? 'brick 1x2' : 'plate 1x2', Math.min(q.x, n.x), Math.min(q.z, n.z), y, c, r);
          break;
        }
      }
      for (const q of cur.values()) if (filled(k, q.key)) B.box(q.x, q.z, 1, 1, y, 3, colour(k, q));
    }
    // Black stepped plinth with a smooth top, a white nameplate tile on the front, and the plaza inside.
    const LAWNS = [[3, 3], [29, 3], [3, 28], [29, 28]];   // 8x8 (8x7 at the front) corner gardens on the plinth
    const lawn = (x, z) => LAWNS.some(([a, b]) => x >= a && x < a + 8 && z >= b && z < b + (b > 20 ? 7 : 8));
    function plinth(plaza) {
      B.box(1, 1, SIZE - 2, SIZE - 2, 0, 3, 'black');
      const nx = SIZE / 2 - 4;
      for (let x = 1; x < SIZE - 1; x++) for (let z = 1; z < SIZE - 1; z++) {
        if (z === SIZE - 3 && x >= nx && x < nx + 8) continue;
        if (lawn(x, z)) B.box(x, z, 1, 1, 3, 1, 'green');
        else if (x >= 3 && x < SIZE - 3 && z >= 3 && z < SIZE - 4) B.box(x, z, 1, 1, 3, 1, plaza(x, z), { top: 'tile' });
        else B.box(x, z, 1, 1, 3, 1, 'black', { top: 'tile' });
      }
      B.part('tile 1x8', nx, SIZE - 3, 3, 'white');
    }

    B.sub('Base and nameplate', () => plinth((x, z) => {
      const r = Math.max(Math.abs(x + 0.5 - CX), Math.abs(z + 0.5 - CZ));
      return r > 13 && (x * 3 + z) % 5 !== 0 ? 'sandgreen' : 'lightgray';
    }));
    B.sub('Podium', () => {
      // low entrance pavilions on the four sides, glazed, with light grey roofs
      for (const [x, z, w, d] of [[6, 14, 3, 10], [31, 14, 3, 10], [15, 5, 10, 3], [15, 31, 10, 2]]) {
        B.box(x, z, w, d, 4, 5, 'transclear');
        B.box(x, z, w, d, 9, 1, 'lightgray', { top: 'tile' });
      }
    });
    const chapters = [['Tower: zones 1-3 (the flared base)', 0, 3], ['Tower: zones 4-6 (the waist)', 3, 6], ['Tower: zones 7-8 (the flaring top)', 6, 8]];
    for (const [name, a, b] of chapters) B.sub(name, () => { for (let k = 0; k < K; k++) if (zone(k) >= a && zone(k) < b) course(k); });
    B.sub('Crown', () => {
      // the vessel's lip: a banded parapet around a stepped light grey roof
      const y = Y0 + 3 * K, top = cellMap(K - 1);
      for (const q of top.values()) {
        if (q.d <= 1) { B.box(q.x, q.z, 1, 1, y, 1, BAND); B.box(q.x, q.z, 1, 1, y + 1, 3, q.face ? GLASS : 'black'); B.box(q.x, q.z, 1, 1, y + 4, 1, q.face ? FIN : 'lightgray', { top: 'tile' }); }
        else B.box(q.x, q.z, 1, 1, y, 3, 'lightgray');
      }
      const inner = [...top.values()].filter(q => q.d > 1);
      for (const q of inner) B.box(q.x, q.z, 1, 1, y + 3, 1, 'lightgray', { top: 'tile' });
      B.box(CX - 2, CZ - 2, 4, 4, y + 4, 3, 'lightgray');                   // rooftop plant room
      B.box(CX - 2, CZ - 2, 4, 4, y + 7, 1, 'darkgray', { top: 'tile' });
    });
    B.sub('Corner gardens', () => {
      LAWNS.forEach(([a, b], i) => {
        B.meadow(a, b, 8, b > 20 ? 7 : 8, 4, { base: null, big: true, seed: 5 + i, colours: { white: 0.4, blossompink: 0.3, yellow: 0.3 } });
        B.featureTree(a + (i % 2 ? 4 : 2), b + (i < 2 ? 2 : 3), 4, { light: true, palette: i === 1 || i === 2 ? 'blossom' : 'summer', seed: 21 + i });
      });
      B.figures(9, 3, 22, 3, 4, { count: 4, seed: 51 }); B.figures(9, 33, 22, 2, 4, { count: 4, seed: 52 });
      B.figures(3, 11, 3, 18, 4, { count: 3, seed: 53 }); B.figures(34, 11, 3, 18, 4, { count: 3, seed: 54 });
    });
    });   // end of B.at: the tower site

    // ---------- The street pavement round the plinth: studded granite paving, a kerb line, street trees, lamps, people ----------
    B.sub('Street pavement and trees', () => {
      for (const [x, z, w, d] of [[0, 0, 48, 5], [0, 43, 48, 5], [0, 5, 5, 38], [43, 5, 5, 38]]) B.box(x, z, w, d, 0, 1, 'lightgray', { tag: 'ground' });
      for (const [x, z, w, d] of [[0, 0, 48, 1], [0, 47, 48, 1], [0, 1, 1, 46], [47, 1, 1, 46]]) B.paint(x, z, w, d, 0, 1, 'darkgray');   // kerb
      for (const t of [6, 18, 27, 39]) for (const [x, z] of [[t, 0], [t, 44], [0, t], [44, t]]) B.tree(x + 1, z + 1, 1, { kind: 'pine', color: 'darkgreen' });
      for (const t of [12, 33]) for (const [x, z] of [[t, 1], [t, 46], [1, t], [46, t]]) B.lamp(x, z, 1);
      B.figures(0, 0, 48, 5, 1, { count: 4, seed: 41 }); B.figures(0, 43, 48, 5, 1, { count: 5, seed: 42 });
      B.figures(0, 5, 5, 38, 1, { count: 3, seed: 43 }); B.figures(43, 5, 5, 38, 1, { count: 3, seed: 44 });
    });
  },
};
