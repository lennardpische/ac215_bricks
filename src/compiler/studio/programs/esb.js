// BrickedUp M3 benchmark program 'esb' (studio engine). Source: studio/models/arch-empire-state.js (Brick Studio gallery, agent-designed),
// converted to the compiler's studio program module format: module.exports = { key, title, design(B, Math) }.
// Empire State Building (Shreve, Lamb & Harmon, New York, 1931). Scale: about 1 stud = 2.8 m across, 1 plate = 1.2 m up,
// with the mooring mast and antenna drawn about 1.3x so the crown reads. Hero framing after the ZHEGAO LZ8192 study
// (docs/set-study/SYNTHESIS.md): the five-storey podium fills the block, and every setback stage is a crisp shell of
// warm limestone piers standing one stud proud of recessed window strips. Each strip is real glass (trans light blue,
// a few panes lit trans-yellow) with an aluminium spandrel every storey and a black core one stud behind. The tower
// shaft (floors 30-72) carries the famous central channel on its broad faces; projecting tan cornices mark the setbacks
// at floors 6, 25, 30, 72, 81 and 86; the crown and mast glow at dusk. At street level: lit shopfronts, the gold
// Fifth Avenue marquee with flags, sidewalks with lamps, street trees and planters, people and yellow cabs on 34th Street.
module.exports = {
  key: 'esb', studio_id: 'empire-state', section: 'architecture',
  title: 'Empire State Building',
  description: 'The 1931 Art Deco skyscraper as the postcard sees it: warm limestone piers over recessed glass strips with aluminium spandrels, the central channel up the tower shaft, projecting cornices at every setback, the glowing crown and the stepped aluminium mooring mast with its antenna, over lit shopfronts, the gold Fifth Avenue marquee, street trees, lamps, people and yellow cabs on 34th Street.',
  design: function (B, Math) {
    B.title('Empire State Building');
    B.description('New York, 1931. The Art Deco icon at about 1 stud = 2.8 m: warm limestone piers one stud proud of recessed glass window strips with aluminium spandrels and a dark core, the central channel up the broad faces of the tower, projecting tan cornices at the setbacks of floors 6, 25, 30, 72, 81 and 86, the lit crown and observation deck, and the stepped aluminium mooring mast and antenna (drawn 1.3x). Around it: lit shopfronts, the gold Fifth Avenue marquee with flags, sidewalks with lamps, street trees, planters and people, and yellow cabs on 34th Street.');
    B.base(48, 32, 'darkgray');
    B.view([0.62, 0.2, 1.12, 0.48]);
    B.studs(true);

    const ST = 'warmtan', TRIM = 'tan', AL = 'lightgray', GLASS = 'transclear', LIT = 'transyellow', CORE = 'black', GOLD = 'pearlgold', G = 3;
    const hash = (a, b, c) => { let h = (a * 374761393 + b * 668265263 + c * 1442695041) | 0; h = (h ^ (h >>> 13)) * 1274126177; h ^= h >>> 16; return (h >>> 0) / 4294967296; };
    const DIRS = [[1, 0], [-1, 0], [0, 1], [0, -1]];

    // A setback stage: one solid shape (so its bricks bond), black core, warm-stone floor slab and head course,
    // limestone piers (face cell + the cell behind) and recessed glass strips between them.
    // notch(i, j) cuts cells out of the rectangle (the tower's central channel). lit: share of lit panes.
    function stage(X, Z, w, d, y, H, o = {}) {
      const notch = o.notch || (() => false), lit = o.lit || 0.05, seed = o.seed || 1;
      const inside = (x, z) => x >= X && x < X + w && z >= Z && z < Z + d && !notch(x - X, z - Z);
      B.box(X, Z, w, d, y, H, CORE);
      for (let i = 0; i < w; i++) for (let j = 0; j < d; j++) if (notch(i, j)) B.clear(X + i, Z + j, 1, 1, y, H);
      B.paint(X, Z, w, d, y, 1, ST);                            // floor slab
      B.paint(X, Z, w, d, y + H - 3, 3, ST);                    // head course and roof
      const normals = (x, z) => DIRS.filter(([dx, dz]) => inside(x, z) && !inside(x + dx, z + dz));
      const winTop = y + H - 3, rows = [];
      for (let x = X; x < X + w; x++) for (let z = Z; z < Z + d; z++) {
        const n = normals(x, z);
        if (!n.length) continue;
        if (n.length > 1) {                                                  // corner pier, bonded into the core
          B.paint(x, z, 1, 1, y, H, ST);
          for (const [dx, dz] of DIRS) if (inside(x + dx, z + dz)) B.paint(x + dx, z + dz, 1, 1, y, H, ST);
          continue;
        }
        const [nx, nz] = n[0], tx = Math.abs(nz), tz = Math.abs(nx);
        const same = (a, b) => { const m = normals(a, b); return m.length === 1 && m[0][0] === nx && m[0][1] === nz; };
        let s = 0; while (same(x - tx * (s + 1), z - tz * (s + 1))) s++;          // position in the run
        let e = 0; while (same(x + tx * (e + 1), z + tz * (e + 1))) e++;
        rows.push({ x, z, nx, nz, i: s, L: s + e + 1 });
      }
      for (const c of rows) {
        // piers at both run ends (when they meet a concave corner) or next to corners, then every ~3 studs
        const L = c.L, nb = Math.max(1, Math.round((L - 1) / 3));
        const piers = new Set(); for (let k = 0; k <= nb; k++) piers.add(Math.round(k * (L - 1) / nb));
        for (let k = 0; k < L; k++) if (!piers.has(k) && !piers.has(k - 1) && !piers.has(k + 1)) { /* 1-wide gap never happens */ }
        let pier = piers.has(c.i);
        if (!pier && piers.has(c.i - 1) && piers.has(c.i + 1)) pier = true;   // no 1-wide windows
        const bx = c.x - c.nx, bz = c.z - c.nz;                                 // the cell behind the face
        if (pier) {                                                            // run-end piers warm stone, the ribs between a lighter tan
          const end = c.i === 0 || c.i === L - 1, pc = end ? ST : TRIM;
          B.paint(c.x, c.z, 1, 1, y + 1, H - 4, pc); B.paint(bx, bz, 1, 1, y + 1, H - 4, pc);
          B.paint(c.x, c.z, 1, 1, y + H - 3, 3, ST); B.paint(bx, bz, 1, 1, y + H - 3, 3, ST);
          continue;
        }
        B.clear(c.x, c.z, 1, 1, y + 1, winTop - y - 1);
        // the glass strip: 3 plates of glass, 1 plate of aluminium spandrel, per storey; lit panes grouped by bay
        const bay = Math.floor(c.i / 3) + 97 * (c.nx + 3 * c.nz + 5);
        let y1 = y + 1;
        if (o.shop && (c.nz > 0 || c.nx > 0)) { B.paint(bx, bz, 1, 1, y + 1, 7, LIT); B.paint(bx, bz, 1, 1, y + 8, 1, GOLD); y1 = y + 9; }
        for (let yy = y1; yy < winTop; yy += 4) {
          const g = Math.min(3, winTop - yy);
          const on = hash(bay, yy, seed) < lit;
          B.paint(bx, bz, 1, 1, yy, g, on ? LIT : GLASS);
          if (yy + 3 < winTop) B.paint(bx, bz, 1, 1, yy + 3, 1, AL);
        }
      }
      return y + H;
    }

    function cap(X, Z, w, d, yy) { B.ledge(X, Z, w, d, yy, TRIM); B.box(X + 1, Z + 1, w - 2, d - 2, yy, 1, ST); }

    // ---------- site ----------
    const PX = 2, PZ = 2, PW = 42, PD = 22;                    // podium: the whole block
    const SW = PZ + PD, ST0 = SW + 2, ST1 = 30;                  // 34th St sidewalk z 24-25, street z 26-29
    B.sub('Base, sidewalks and 34th Street', () => {
      B.box(0, 0, 48, 32, 0, 1, 'black');
      B.box(1, 1, 46, 30, 1, 1, 'darkgray');
      B.box(18, 31, 12, 1, 1, 1, 'darkgray', { top: 'tile', keepTile: true });   // plain nameplate strip
      B.box(1, 1, 46, ST0 - 1, 2, 1, 'lightgray', { tag: 'ground' });             // sidewalk slab under everything
      B.path(PX + PW, 1, 47 - PX - PW, ST0 - 1, G - 1, 'lightgray');         // Fifth Avenue sidewalk (tiles)
      B.path(1, SW, PX + PW - 1, 2, G - 1, 'lightgray');
      for (let x = 1; x < 47; x += 4) B.path(x, SW + 1, 1, 1, G - 1, 'white');   // paving joints
      // the street: studded asphalt with lane dashes and a crosswalk at Fifth Avenue
      B.box(1, ST0, 46, ST1 - ST0, 2, 1, 'darkgray', { tag: 'ground' });
      B.path(1, 28, 46, 2, 2, 'darkgray');                                     // the resurfaced far lane
      for (let x = 2; x < 36; x += 5) B.paint(x, 27, 2, 1, 2, 1, 'white');
      for (let z = ST0; z < ST1; z++) if (z % 2 === 0) B.paint(PX + PW, z, 3, 1, 2, 1, 'white');
      // back and west edges: a strip of planted verge
      B.box(1, 1, 46, 1, G - 1, 1, 'green', { tag: 'ground' });
      B.box(1, 2, 1, SW - 2, G - 1, 1, 'green', { tag: 'ground' });
    });

    let y = G;
    B.sub('Podium, floors 1 to 5', () => {
      const Y0 = y;
      y = stage(PX, PZ, PW, PD, y, 27, { lit: 0.06, seed: 3, shop: true });
      // ground floor: lit shopfronts behind the glass, gold frames on the two street faces
      cap(PX, PZ, PW, PD, y);
    });
    B.sub('Fifth Avenue entrance and marquee', () => {
      const ex = PX + PW - 1, ez = PZ + 8;                    // entrance bay centred on the Fifth Avenue face
      B.clear(ex, ez, 1, 6, G + 1, 8);
      B.paint(ex - 1, ez, 1, 6, G + 1, 8, 'transclear');
      B.paint(ex - 1, ez + 2, 1, 2, G + 1, 6, GOLD);           // the bronze doors
      // the marquee: a gold canopy on two pillars, with flags over it
      for (const z of [ez, ez + 5]) { B.part('round brick 1x1', ex + 2, z, G, GOLD); B.part('round brick 1x1', ex + 2, z, G + 3, GOLD); B.part('round brick 1x1', ex + 2, z, G + 6, GOLD); }
      B.part('plate 2x6', ex + 1, ez, G + 9, GOLD, 1);
      B.part('plate 1x6', ex + 1, ez, G + 10, 'black', 1);
      B.part('tile 1x6', ex + 2, ez, G + 10, GOLD, 1);
      // the 34th Street entrance: a smaller gold canopy
      const sx = PX + 19, sz = PZ + PD - 1;
      B.clear(sx, sz, 4, 1, G + 1, 8); B.paint(sx, sz - 1, 4, 1, G + 1, 8, 'transclear'); B.paint(sx + 1, sz - 1, 2, 1, G + 1, 6, GOLD);
      B.part('plate 2x6', sx - 1, sz + 1, G + 9, GOLD);
      for (const x of [sx - 1, sx + 4]) for (let k = 0; k < 3; k++) B.part('round brick 1x1', x, sz + 2, G + 3 * k, GOLD);
    });
    B.sub('Floors 6 to 25', () => { y = stage(PX + 3, PZ + 2, 36, 18, y + 1, 60, { lit: 0.05, seed: 5 }); cap(PX + 3, PZ + 2, 36, 18, y); });
    B.sub('Floors 25 to 30', () => { y = stage(PX + 6, PZ + 4, 30, 14, y + 1, 15, { lit: 0.08, seed: 7 }); cap(PX + 6, PZ + 4, 30, 14, y); });
    // the tower shaft: 28 x 12 with the central channel (10 wide, 1 deep) up both broad faces
    const TX = PX + 8, TZ = PZ + 5, TW = 26, TD = 12;
    B.sub('Tower shaft, floors 30 to 72', () => {
      y = stage(TX, TZ, TW, TD, y + 1, 123, { lit: 0.07, seed: 9, notch: (i, j) => i >= 8 && i < 18 && (j <= 1 || j >= TD - 2) });
      cap(TX, TZ, TW, TD, y);
    });
    B.sub('Floors 72 to 81', () => { y = stage(TX + 4, TZ + 2, 18, 8, y + 1, 27, { lit: 0.3, seed: 11 }); cap(TX + 4, TZ + 2, 18, 8, y); });
    B.sub('Floors 81 to 86 and the observation deck', () => {
      y = stage(TX + 6, TZ + 2, 14, 8, y + 1, 15, { lit: 0.6, seed: 13 });
      cap(TX + 6, TZ + 2, 14, 8, y);
      y += 1;
      // the 86th-floor deck railing on the ledge
      for (const x of [TX + 5, TX + 9, TX + 13, TX + 17]) { B.part('fence 1x4', x, TZ + 1, y, AL); B.part('fence 1x4', x, TZ + 10, y, AL); }
      B.part('fence 1x4', TX + 5, TZ + 2, y, AL, 1); B.part('fence 1x4', TX + 5, TZ + 6, y, AL, 1);
      B.part('fence 1x4', TX + 20, TZ + 2, y, AL, 1); B.part('fence 1x4', TX + 20, TZ + 6, y, AL, 1);
    });
    const MX = TX + 13, MZ = TZ + 6;                          // mast axis between four cells
    B.sub('Crown', () => {
      // the lit crown: two limestone setbacks whose glass is all lit (the floodlit top at dusk)
      y = stage(MX - 5, MZ - 3, 10, 6, y, 12, { lit: 1, seed: 15 });
      cap(MX - 5, MZ - 3, 10, 6, y);
      y = stage(MX - 4, MZ - 2, 8, 4, y + 1, 12, { lit: 1, seed: 17 });
      B.box(MX - 4, MZ - 2, 8, 4, y, 1, TRIM);
      y += 1;
    });
    B.sub('Mooring mast', () => {
      // the stepped aluminium mast: four wings of fins around a square shaft
      const fins = (hw, yy, H) => {
        B.box(MX - hw, MZ - 1, 2 * hw, 2, yy, H, AL);
        B.box(MX - 1, MZ - hw, 2, 2 * hw, yy, H, AL);
        B.box(MX - hw + 1, MZ - hw + 1, 2 * hw - 2, 2 * hw - 2, yy, H, 'silver');
      };
      fins(3, y, 15); y += 15;
      B.box(MX - 3, MZ - 1, 6, 2, y, 1, AL); B.box(MX - 1, MZ - 3, 2, 6, y, 1, AL); y += 1;
      fins(2, y, 18); y += 18;
      B.box(MX - 2, MZ - 1, 4, 2, y, 1, AL); B.box(MX - 1, MZ - 2, 2, 4, y, 1, AL); y += 1;
      // the 102nd-floor observatory: a glowing glass drum
      B.box(MX - 1, MZ - 1, 2, 2, y, 6, LIT);
      y += 6;
      B.part('round plate 2x2', MX - 1, MZ - 1, y, AL); y += 1;
      for (let k = 0; k < 4; k++, y += 3) B.part('round brick 2x2', MX - 1, MZ - 1, y, k === 3 ? 'white' : AL);
      B.part('dish 2x2', MX - 1, MZ - 1, y, AL); y += 1;
      for (let k = 0; k < 5; k++, y += 3) B.part('round brick 1x1', MX - 1, MZ - 1, y, k % 2 ? 'white' : AL);
      B.part('bar 6', MX - 1, MZ - 1, y, 'white'); y += 15;
    });

    // ---------- street life ----------
    B.sub('Street trees, planters and lamps', () => {
      for (const x of [4, 10, 15, 31, 37]) B.box(x - 1, SW + 1, 3, 1, G - 1, 1, 'darkgreen', { tag: 'ground' });
      for (const z of [4, 11, 18]) B.box(PX + PW + 2, z - 1, 1, 3, G - 1, 1, 'darkgreen', { tag: 'ground' });
      for (const x of [4, 10, 15, 31, 37]) B.lollipop(x, SW + 1, G, { tiers: 2, trunk: 2, colours: x % 4 ? ['green', 'brightgreen'] : ['darkgreen', 'green'], top: 'lime' });
      for (const z of [4, 11, 18]) B.lollipop(PX + PW + 2, z, G, { tiers: 2, trunk: 2, colours: ['green', 'brightgreen'], top: 'lime' });
      for (const x of [7, 12, 29, 34, 41]) B.part('lamp', x, SW + 1, G, 'black');
      for (const z of [2, 8, 15, 21]) B.part('lamp', 46, z, G, 'black');
      // planters with flowers either side of the 34th Street door and along Fifth Avenue
      const planter = (x, z, w, d, seed) => { B.box(x, z, w, d, G, 1, 'darkgray'); B.box(x, z, w, d, G + 1, 1, 'reddishbrown', { tag: 'ground' }); B.meadow(x, z, w, d, G + 2, { base: null, seed, density: 0.8, colours: { red: 0.4, white: 0.3, yellow: 0.3 }, grass: 0.1, leaves: 0.1 }); };
      planter(17, SW, 2, 1, 4); planter(26, SW, 2, 1, 5);
      planter(45, 4, 1, 3, 6); planter(45, 13, 1, 3, 7); planter(45, 20, 1, 3, 10);
      B.meadow(1, 1, 46, 1, G, { base: null, seed: 8, density: 0.7, colours: { white: 0.5, yellow: 0.3, orange: 0.2 } });
      B.meadow(1, 2, 1, SW - 2, G, { base: null, seed: 9, density: 0.7, colours: { white: 0.5, red: 0.25, yellow: 0.25 } });
      for (const x of [4, 10, 15, 31, 37]) B.meadow(x - 1, SW + 1, 3, 1, G, { base: null, seed: x, density: 1, colours: { red: 0.4, white: 0.3, yellow: 0.3 } });
      for (const z of [4, 11, 18]) B.meadow(PX + PW + 2, z - 1, 1, 3, G, { base: null, seed: z, density: 1, colours: { white: 0.5, blossompink: 0.5 } });
      B.part('flag', PX + PW + 1, PZ + 6, G, 'red', 0, { pole: AL });
      B.part('flag', PX + PW + 1, PZ + 15, G, 'blue', 0, { pole: AL });
    });
    B.sub('Cabs and people', () => {
      const cab = (x, z) => { B.part('plate 2x4', x, z, G, 'black'); B.part('brick 2x4', x, z, G + 1, 'yellow'); B.part('brick 1x2', x + 1, z, G + 4, 'transblack', 1); B.part('brick 1x2', x + 2, z, G + 4, 'transblack', 1); B.part('plate 2x2', x + 1, z, G + 7, 'yellow'); B.part('tile 1x1', x + 1, z, G + 8, 'white'); };
      cab(3, 26); cab(12, 28); cab(22, 26); cab(31, 28);
      B.part('plate 2x6', 37, 26, G, 'blue'); B.box(37, 26, 6, 2, G + 1, 3, 'white'); B.paint(37, 26, 6, 2, G + 2, 1, 'transblack'); B.box(37, 26, 6, 2, G + 4, 1, 'blue', { top: 'tile' });
      B.figures(1, SW, 44, 2, G, { count: 5, seed: 21 });
      B.figures(PX + PW, 1, 3, 22, G, { count: 3, seed: 22 });
    });
  },
};
