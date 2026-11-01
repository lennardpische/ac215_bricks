// BrickedUp M3 benchmark program 'patneff' (studio engine). Source: studio/models/uni-baylor-pat-neff.js (Brick Studio gallery, agent-designed),
// converted to the compiler's studio program module format: module.exports = { key, title, design(B, Math) }.
// Pat Neff Hall, Baylor University, Waco, Texas (Birch D. Easterwood & Son, 1939) in LEGO Architecture style.
// Scale: 1 stud = 0.8 m, 1 plate = 0.32 m (1:100). Footprint from OpenStreetMap way 30655426: a 60 m range with
// 12 m end pavilions projecting 2.4 m front and back, the long axis running SW-NE and the front facing SE down
// Founders Mall. Three storeys of red brick on a stone plinth with a white string course and cornice, white
// stone quoins on the end pavilions, 6-over-6 windows in white frames. The front portico has four fluted
// Corinthian columns the full height of the building under a pediment with an oculus ("PAT NEFF HALL" on the
// frieze); each end pavilion has its own four-column portico. The raised centre block carries the staged tower:
// an octagonal stone stage with tall arched windows, a balustrade with urns, the octagonal belfry of the McLane
// Carillon, the gold-leafed dome (stainless steel until 2000) and the lantern. Heights are estimated from
// photographs (top of lantern about 45 m). In front: Founders Mall with its boxwood parterre, crape myrtles,
// Italian cypresses and live oaks, and the seated bronze Judge Baylor on his round brick plaza (moved closer
// than in reality, which is about 200 m down the mall).
module.exports = {
  key: 'patneff', studio_id: 'baylor-pat-neff', section: 'universities',
  title: 'Pat Neff Hall',
  description: 'Baylor\'s Georgian administration building: red brick wings with white trim, Corinthian porticos, the staged white tower with its carillon belfry and gold dome, above Founders Mall and the Judge Baylor statue.',
  design: function (B, Math) {
    B.title('Pat Neff Hall');
    B.description('Baylor University, Waco, 1939. Pat Neff Hall at 1:100: three storeys of red brick with white stone trim and quoins, the four-column Corinthian portico and the end porticos, the octagonal tower with the carillon belfry and the gold dome, facing Founders Mall, its parterre, crape myrtles, live oaks and the seated Judge Baylor.');

    const BRICK = 'darkred', STONE = 'white', SLATE = 'darkgray', GOLD = 'pearlgold', GLASS = 'transblack';
    const G = 3;                    // top of the lawn
    const Y = n => G + n;           // heights relative to the ground
    const CX = 48, CZ = 21;         // tower axis (grid lines); the model is symmetric about x = 48
    B.base(96, 80, 'black');

    // ---------------- helpers ----------------
    const run = (len, fn) => { let a = 0; while (a < len) { const n = len - a, s = n >= 4 ? 4 : n >= 2 ? 2 : 1; fn(a, s); a += s; } };
    const slopeName = s => s === 4 ? 'slope45 2x4' : s === 2 ? 'slope45 2x2' : 'slope45 2x1';
    // cell a (from the min corner) along face S/N/W/E of rect r
    function faceCell(r, f, a) {
      if (f === 'S') return [r.x + a, r.z + r.d - 1];
      if (f === 'N') return [r.x + a, r.z];
      if (f === 'W') return [r.x, r.z + a];
      return [r.x + r.w - 1, r.z + a];
    }
    const along = f => f === 'S' || f === 'N';
    function paintFace(r, f, a, len, y, h, c) {
      const [x, z] = faceCell(r, f, a);
      B.paint(x, z, along(f) ? len : 1, along(f) ? 1 : len, y, h, c);
    }
    // a 2-wide window (or door) set into a gap in the wall
    function win(r, f, a, y, size, door) {
      const [x, z] = faceCell(r, f, a), h = size === 3 ? 9 : 6;
      B.clear(x, z, along(f) ? 2 : 1, along(f) ? 1 : 2, y, h);
      if (door) B.door(x, z, y, along(f) ? 'z' : 'x', { small: true, color: STONE, leaf: 'darkbrown' });
      else B.window(x, z, y, along(f) ? 'z' : 'x', { size, color: STONE, glass: GLASS });
    }
    // Georgian storeys: tall sashes on floors 1-2 (stone lintel over floor 2), square sashes on floor 3
    function storeys(r, f, list, o = {}) {
      for (const a of list) {
        if (o.door === a) win(r, f, a, Y(3), 3, true); else win(r, f, a, Y(4), 3);
        paintFace(r, f, a - 1, 4, Y(26), 1, STONE);
        win(r, f, a, Y(17), 3);
        win(r, f, a, Y(31), 2);
      }
    }
    // hollow brick shell on a stone plinth, a white band between floors 1 and 2, floor plates tying the walls
    function shell(r, top, floors) {
      B.box(r.x, r.z, r.w, r.d, Y(0), top, BRICK, { hollow: true });
      for (const f of floors) B.box(r.x, r.z, r.w, r.d, Y(f), 1, BRICK);
      B.paint(r.x, r.z, r.w, r.d, Y(0), 3, STONE);
      B.paint(r.x, r.z, r.w, r.d, Y(13), 3, STONE);
    }
    // stone quoins up a corner (x, z); sx, sz point along the two faces
    function quoins(x, z, sx, sz, y0, y1) {
      for (let y = y0, k = 0; y + 3 <= y1; y += 3, k++) {
        const lx = k % 2 ? 1 : 2, lz = k % 2 ? 2 : 1;
        B.paint(sx > 0 ? x : x - lx + 1, z, lx, 1, y, 3, STONE);
        B.paint(x, sz > 0 ? z : z - lz + 1, 1, lz, y, 3, STONE);
      }
    }
    // low slate hip: two courses of 45° slopes on the chosen sides, then a flat tiled top
    function lowRoof(x, z, w, d, y, sd, n = 2) {
      for (let k = 0; k < n; k++) {
        const x0 = x + (sd.w ? k : 0), x1 = x + w - 1 - (sd.e ? k : 0), z0 = z + (sd.n ? k : 0), z1 = z + d - 1 - (sd.s ? k : 0), yy = y + 3 * k;
        const xa = x0 + (sd.w ? 2 : 0), xb = x1 - (sd.e ? 2 : 0), za = z0 + (sd.n ? 2 : 0), zb = z1 - (sd.s ? 2 : 0);
        if (sd.n) run(xb - xa + 1, (a, s) => B.part(slopeName(s), xa + a, z0, yy, SLATE, 2));
        if (sd.s) run(xb - xa + 1, (a, s) => B.part(slopeName(s), xa + a, z1 - 1, yy, SLATE, 0));
        if (sd.w) run(zb - za + 1, (a, s) => B.part(slopeName(s), x0, za + a, yy, SLATE, 3));
        if (sd.e) run(zb - za + 1, (a, s) => B.part(slopeName(s), x1 - 1, za + a, yy, SLATE, 1));
        if (sd.n && sd.w) B.part('slope45 corner', x0, z0, yy, SLATE, 2);
        if (sd.n && sd.e) B.part('slope45 corner', x1 - 1, z0, yy, SLATE, 1);
        if (sd.s && sd.e) B.part('slope45 corner', x1 - 1, z1 - 1, yy, SLATE, 0);
        if (sd.s && sd.w) B.part('slope45 corner', x0, z1 - 1, yy, SLATE, 3);
        B.box(xa, za, xb - xa + 1, zb - za + 1, yy, 3, SLATE);
      }
      const xa = x + (sd.w ? n : 0), xb = x + w - 1 - (sd.e ? n : 0), za = z + (sd.n ? n : 0), zb = z + d - 1 - (sd.s ? n : 0);
      B.box(xa, za, xb - xa + 1, zb - za + 1, y + 3 * n, 1, SLATE, { top: 'tile' });
    }
    // shallow classical pediment from 33° slopes (2 studs in per brick of rise). The ridge runs along `axis`
    // over rows r0..r1; b0..b1 is the span across it; the `front` row is white stone, the rest slate.
    function pediment(axis, r0, r1, b0, b1, y, front) {
      const at = (row, b) => axis === 'z' ? [b, row] : [row, b];
      const rLo = axis === 'z' ? 3 : 2, rHi = axis === 'z' ? 1 : 0;
      const put = (t, row, b, yy, c, r) => { const [x, z] = at(row, b); B.part(t, x, z, yy, c, r); };
      const fill = (row, b, yy, h, c) => { const [x, z] = at(row, b); B.box(x, z, 1, 1, yy, h, c); };
      for (let row = r0; row <= r1; row++) {
        const c = row === front ? STONE : SLATE;
        let lo = b0, hi = b1, yy = y;
        while (hi - lo + 1 >= 6) {
          put('slope45 3x1', row, lo, yy, c, rLo); put('slope45 3x1', row, hi - 2, yy, c, rHi);
          for (let b = lo + 3; b <= hi - 3; b++) fill(row, b, yy, 3, c);
          lo += 2; hi -= 2; yy += 3;
        }
        if (hi - lo + 1 === 4) {
          put('cheese', row, lo, yy, c, rLo); put('cheese', row, hi, yy, c, rHi);
          fill(row, lo + 1, yy, 2, c); fill(row, lo + 2, yy, 2, c);
          lo += 1; hi -= 1; yy += 2;
        }
        put('cheese', row, lo, yy, c, rLo); put('cheese', row, hi, yy, c, rHi);
      }
    }
    // a cornice slab that overhangs the walls; 2x2 plates at the corners reach back over the wall
    // (explicit 2-wide plates round the rim, each half over the wall; the middle is filled by the brickifier)
    function slab(x, z, w, d, y) {
      for (const [a, b] of [[x, z], [x + w - 2, z], [x, z + d - 2], [x + w - 2, z + d - 2]]) B.part('plate 2x2', a, b, y, STONE);
      const strip = (len, fn) => { let a = 0; while (a < len) { const n = len - a, L = [8, 6, 4, 3, 2, 1].find(v => v <= n && n - v !== 5 && n - v !== 7) || 1; fn(a, L); a += L; } };
      const pl = (L, alongX, px, pz) => L === 1 ? B.part('plate 1x2', px, pz, y, STONE, alongX ? 1 : 0) : B.part('plate 2x' + L, px, pz, y, STONE, alongX ? 0 : 1);
      strip(w - 4, (a, L) => { pl(L, true, x + 2 + a, z); pl(L, true, x + 2 + a, z + d - 2); });
      strip(d - 4, (a, L) => { pl(L, false, x, z + 2 + a); pl(L, false, x + w - 2, z + 2 + a); });
      B.box(x + 2, z + 2, w - 4, d - 4, y, 1, STONE);
    }
    // octagons centred on the tower axis: W wide (even), L = limit of |dx| + |dz| (cuts the corners)
    const oc = (x, z, W, L) => { const dx = Math.abs(x + 0.5 - CX), dz = Math.abs(z + 0.5 - CZ); return dx < W / 2 && dz < W / 2 && dx + dz <= L; };
    function oct(W, L, y, h, c, inner, o) {
      for (let x = CX - W / 2; x < CX + W / 2; x++) for (let z = CZ - W / 2; z < CZ + W / 2; z++)
        if (oc(x, z, W, L) && !(inner && oc(x, z, inner[0], inner[1]))) B.box(x, z, 1, 1, y, h, c, o || {});
    }
    // a round-arched window centred in each cardinal face of an octagon (wall t cells thick)
    function archWindows(W, y, t, glass, tall) {
      const h = W / 2;
      for (const [x, z, f] of [[CX - 1, CZ + h - 1, 'S'], [CX - 1, CZ - h, 'N'], [CX + h - 1, CZ - 1, 'E'], [CX - h, CZ - 1, 'W']]) {
        const ax = along(f), dz = f === 'S' ? -1 : f === 'N' ? 1 : 0, dx = f === 'E' ? -1 : f === 'W' ? 1 : 0;
        const H = tall ? 15 : 9;
        for (let k = 0; k < t; k++) B.clear(x + dx * k, z + dz * k, ax ? 2 : 1, ax ? 1 : 2, y, H);
        B.clear(ax ? x - 1 : x, ax ? z : z - 1, ax ? 4 : 1, ax ? 1 : 4, y + H, 3);
        B.window(x, z, y, ax ? 'z' : 'x', { size: 3, color: STONE, glass });
        if (tall) B.window(x, z, y + 9, ax ? 'z' : 'x', { size: 2, color: STONE, glass });
        B.part('arch 1x4', ax ? x - 1 : x, ax ? z : z - 1, y + H, STONE, ax ? 0 : 1);
      }
    }

    // ---------------- ground: base, lawn, walks, porches ----------------
    B.sub('Base and Founders Mall', () => {
      B.box(0, 0, 96, 80, 0, 2, 'black', { top: 'tile' });
      B.box(1, 1, 94, 75, 2, 1, 'green');                                       // lawn (studs for plants)
      const walk = (x, z, w, d, c = 'lightgray') => B.box(x, z, w, d, 2, 1, c, { top: 'tile' });
      walk(3, 40, 90, 2);                                                        // walk along the front
      walk(3, 2, 90, 2);                                                         // walk behind (towards the Quadrangle)
      walk(1, 2, 2, 40); walk(93, 2, 2, 40);                                     // walks to the end porticos
      walk(38, 42, 3, 34); walk(55, 42, 3, 34);                                  // the two walks of Founders Mall
      walk(41, 65, 14, 2);                                                       // cross walk to the statue plaza
      walk(36, 35, 24, 5, 'lightgray');                                          // terrace in front of the portico
      B.cylinder(CX, 66, 5.2, 2, 1, 'darkred', { top: 'tile' });           // Judge Baylor's round brick plaza
      B.box(28, 77, 40, 2, 2, 1, 'darkgray');                                    // nameplate
      B.box(28, 77, 40, 2, 3, 1, 'black', { top: 'tile' });
      B.box(40, 77, 16, 1, 3, 1, 'yellow', { top: 'tile' });                     // Baylor green and gold
      B.box(40, 78, 16, 1, 3, 1, 'darkgreen', { top: 'tile' });
      // porches: the front stylobate with its steps and the two end porticos
      B.box(39, 31, 18, 4, Y(0), 3, STONE, { top: 'tile' });
      B.box(41, 35, 14, 1, Y(0), 2, STONE, { top: 'tile' });
      B.box(41, 36, 14, 1, Y(0), 1, STONE, { top: 'tile' });
      B.symmetricX(CX, () => {
        B.box(5, 13, 5, 16, Y(0), 3, STONE, { top: 'tile' });
        B.box(4, 15, 1, 12, Y(0), 2, STONE, { top: 'tile' });
        B.box(3, 15, 1, 12, Y(0), 1, STONE, { top: 'tile' });
      });
      // terrace balustrade with a gap on the axis
      B.symmetricX(CX, () => {
        B.part('brick 1x1', 36, 39, Y(0), STONE); B.part('brick 1x1', 45, 39, Y(0), STONE);
        B.part('fence 1x4', 37, 39, Y(0), STONE); B.part('fence 1x4', 41, 39, Y(0), STONE);
        B.part('cone 1x1', 36, 39, Y(3), STONE); B.part('cone 1x1', 45, 39, Y(3), STONE);
      });
      // clipped hedges along the foot of the building
      B.symmetricX(CX, () => {
        B.box(24, 31, 13, 2, Y(0), 2, 'darkgreen', { top: 'tile' });
        B.box(37, 31, 2, 3, Y(0), 2, 'darkgreen', { top: 'tile' });
        B.box(10, 34, 14, 2, Y(0), 2, 'darkgreen', { top: 'tile' });
      });
    });

    // ---------------- the brick ranges ----------------
    const WP = { x: 10, z: 8, w: 14, d: 26 }, WW = { x: 24, z: 11, w: 13, d: 20 }, CP = { x: 37, z: 11, w: 22, d: 20 };
    function endPavilion() {
      shell(WP, 45, [16, 29]);
      B.paint(WP.x, WP.z, WP.w, WP.d, Y(42), 3, STONE);                          // frieze ("Wisdom is better than rubies")
      B.box(WP.x, WP.z, WP.w, WP.d, Y(44), 1, STONE);                            // ceiling ties the frieze
      quoins(10, 8, 1, 1, Y(3), Y(42)); quoins(10, 33, 1, -1, Y(3), Y(42));
      quoins(23, 8, -1, 1, Y(3), Y(42)); quoins(23, 33, -1, -1, Y(3), Y(42));
      storeys(WP, 'S', [2, 6, 10]); storeys(WP, 'N', [2, 6, 10]);
      storeys(WP, 'W', [2, 8, 12, 16, 22], { door: 12 });
      for (const x of [12, 16, 20]) {                                            // iron balconies on the second floor
        B.clear(x, 33, 2, 1, Y(16), 1);
        B.part('plate 2x2', x, 33, Y(16), STONE);
        B.part('tile 1x2 grille', x, 34, Y(17), 'black');
      }
      slab(9, 7, 15, 28, Y(45));                                                 // cornice
    }
    function wing() {
      shell(WW, 45, [16, 29]);
      B.paint(WW.x, WW.z, WW.w, WW.d, Y(42), 3, STONE);
      storeys(WW, 'S', [1, 4, 7, 10]); storeys(WW, 'N', [1, 4, 7, 10]);
      B.box(24, 10, 13, 22, Y(45), 1, STONE);                                    // cornice
    }
    B.sub('West pavilion', () => endPavilion());
    B.sub('West wing', () => wing());
    B.sub('Centre block', () => {
      shell(CP, 63, [16, 29, 45]);
      B.paint(CP.x, CP.z, CP.w, CP.d, Y(60), 3, STONE);                          // frieze under the top cornice
      B.box(CP.x, CP.z, CP.w, CP.d, Y(62), 1, STONE);                            // ceiling carries the roof deck
      B.paint(CP.x, CP.z, CP.w, CP.d, Y(42), 1, STONE);                          // cornice line of the wings carried round
      storeys(CP, 'S', [1, 6, 10, 14, 19], { door: 10 });
      storeys(CP, 'N', [1, 6, 10, 14, 19]);
      for (const a of [1, 19]) { win(CP, 'S', a, Y(48), 2); paintFace(CP, 'S', a - 1, 4, Y(54), 1, STONE); }
      for (const a of [1, 6, 10, 14, 19]) { win(CP, 'N', a, Y(48), 2); paintFace(CP, 'N', a - 1, 4, Y(54), 1, STONE); }
      for (const f of ['E', 'W']) for (const a of [3, 9, 15]) win(CP, f, a, Y(54), 2);
      // balconettes under the three tall windows behind the portico
      for (const x of [43, 47, 51]) {
        B.clear(x, 30, 2, 1, Y(16), 1);
        B.part('plate 2x2', x, 30, Y(16), STONE);
        B.part('tile 1x2 grille', x, 31, Y(17), 'black');
      }
      slab(36, 10, 24, 22, Y(63));                                               // top cornice and roof deck
    });
    B.sub('East wing', () => B.mirrorX(CX, wing));
    B.sub('East pavilion', () => B.mirrorX(CX, endPavilion));

    // ---------------- porticos ----------------
    const columns = [[41, 32], [45, 32], [49, 32], [53, 32], [6, 14], [6, 18], [6, 22], [6, 26], [88, 14], [88, 18], [88, 22], [88, 26]];
    for (const [x, z] of columns) B.sub('Corinthian column', () => {
      B.part('plate 2x2', x, z, Y(3), STONE);                                    // base
      for (let k = 0; k < 12; k++) B.part('round brick 2x2', x, z, Y(4 + 3 * k), STONE);   // fluted shaft
      B.part('plate 2x2', x, z, Y(40), STONE);                                   // capital
    }, { separate: true });
    B.sub('Front portico and pediment', () => {
      B.box(41, 31, 14, 3, Y(41), 4, STONE);                                     // entablature
      B.paint(43, 33, 10, 1, Y(42), 1, 'lightgray');                             // "PAT NEFF HALL"
      B.box(40, 30, 16, 5, Y(45), 1, STONE);                                     // cornice, tied into the wall
      pediment('z', 31, 34, 40, 55, Y(46), 34);
      B.paint(47, 34, 2, 1, Y(49), 3, 'sandblue');                               // oculus
    });
    function endPortico() {
      B.box(6, 14, 4, 14, Y(41), 4, STONE);
      B.box(5, 13, 6, 16, Y(45), 1, STONE);
      pediment('x', 5, 9, 13, 28, Y(46), 5);
      B.paint(5, 20, 1, 2, Y(49), 3, 'sandblue');
    }
    B.sub('West portico', () => endPortico());
    B.sub('East portico', () => B.mirrorX(CX, endPortico));

    // ---------------- roofs ----------------
    B.sub('Slate roofs', () => {
      B.symmetricX(CX, () => {
        lowRoof(10, 7, 14, 28, Y(46), { n: 1, s: 1, w: 1, e: 1 });
        lowRoof(24, 10, 13, 22, Y(46), { n: 1, s: 1 }, 1);
      });
    });
    B.sub('Centre balustrade', () => {
      B.box(38, 12, 20, 18, Y(64), 1, 'lightgray', { top: 'tile' });            // roof deck
      const posts = [];
      for (const z of [11, 30]) {
        for (const x of [37, 42, 47, 48, 53, 58]) posts.push([x, z]);
        for (const x of [38, 43, 49, 54]) B.part('fence 1x4', x, z, Y(64), STONE);
      }
      for (const x of [37, 58]) {
        for (const z of [16, 25]) posts.push([x, z]);
        for (const z of [12, 17, 21, 26]) B.part('fence 1x4', x, z, Y(64), STONE, 1);
      }
      for (const [x, z] of posts) { B.part('brick 1x1', x, z, Y(64), STONE); B.part('cone 1x1', x, z, Y(67), STONE); }
    });

    // ---------------- the tower ----------------
    B.sub('Octagonal stage', () => {
      oct(14, 10, Y(64), 22, STONE, [10, 7]);                                    // square stage with chamfered corners
      archWindows(14, Y(70), 2, 'transclear');
      oct(16, 11.5, Y(86), 1, STONE);                                            // cornice
      oct(16, 11.5, Y(87), 1, STONE);
    });
    B.sub('Belfry balustrade', () => {
      const urns = [[44, 28], [51, 28], [44, 13], [51, 13], [55, 17], [55, 24], [40, 17], [40, 24]];
      for (let x = CX - 8; x < CX + 8; x++) for (let z = CZ - 8; z < CZ + 8; z++) {
        if (!oc(x, z, 16, 11.5) || oc(x, z, 14, 10)) continue;
        B.part('round brick 1x1', x, z, Y(88), STONE);
        B.box(x, z, 1, 1, Y(91), 1, STONE, { top: 'tile' });
      }
      for (const [x, z] of urns) B.part('cone 1x1', x, z, Y(92), STONE);
      oct(14, 10, Y(88), 1, 'lightgray', [10, 6.5], { top: 'tile' });
    });
    B.sub('Carillon belfry', () => {
      oct(10, 6.5, Y(88), 3, STONE);                                             // podium
      oct(10, 6.5, Y(91), 20, STONE, [8, 4.5]);
      archWindows(10, Y(92), 1, GLASS, true);                                     // tall louvred arches of the carillon
      oct(10, 6.5, Y(111), 1, STONE);                                            // lid
      for (const [x, z, r] of [[46, 25, 0], [46, 15, 0], [52, 19, 1], [42, 19, 1]]) B.part('plate 2x4', x, z, Y(112), STONE, r);
      oct(12, 7.5, Y(112), 1, STONE);                                            // cornice
      oct(12, 7.5, Y(113), 1, STONE);
      oct(10, 6.5, Y(114), 4, STONE);                                            // attic
    });
    B.sub('Gold dome and lantern', () => {
      // the dome in 2-plate rings; the outermost cell of each exposed step is a cheese slope facing out
      const R = [4.4, 4.35, 4.2, 3.9, 3.4, 2.7, 1.6], y0 = Y(118);
      const inD = (x, z, r) => Math.hypot(x + 0.5 - CX, z + 0.5 - CZ) <= r;
      R.forEach((r, k) => {
        B.cylinder(CX, CZ, r, y0 + 2 * k, 2, GOLD, { top: 'tile' });
        for (let x = CX - 5; x < CX + 5; x++) for (let z = CZ - 5; z < CZ + 5; z++) {
          if (!inD(x, z, r) || (k + 1 < R.length && inD(x, z, R[k + 1])) || (k + 1 === R.length && x >= CX - 1 && x <= CX && z >= CZ - 1 && z <= CZ)) continue;
          const dx = x + 0.5 - CX, dz = z + 0.5 - CZ;
          const out = Math.abs(dx) >= Math.abs(dz) ? (dx > 0 ? [1, 0, 1] : [-1, 0, 3]) : (dz > 0 ? [0, 1, 0] : [0, -1, 2]);
          if (inD(x + out[0], z + out[1], r)) continue;
          B.part('cheese', x, z, y0 + 2 * k, GOLD, out[2]);
        }
      });
      const yl = y0 + 2 * R.length;
      B.part('round brick 2x2', CX - 1, CZ - 1, yl, STONE);
      B.part('round brick 2x2', CX - 1, CZ - 1, yl + 3, STONE);
      B.part('round plate 2x2', CX - 1, CZ - 1, yl + 6, GOLD);
      B.part('dome 2x2', CX - 1, CZ - 1, yl + 7, GOLD);
    });

    // ---------------- Founders Mall ----------------
    B.sub('Parterre and flowers', () => {
      B.box(44, 44, 8, 1, Y(0), 2, 'darkgreen', { top: 'tile' }); B.box(44, 58, 8, 1, Y(0), 2, 'darkgreen', { top: 'tile' });
      B.box(44, 45, 1, 13, Y(0), 2, 'darkgreen', { top: 'tile' }); B.box(51, 45, 1, 13, Y(0), 2, 'darkgreen', { top: 'tile' });
      B.box(45, 51, 6, 1, Y(0), 2, 'darkgreen', { top: 'tile' }); B.box(47, 45, 2, 13, Y(0), 2, 'darkgreen', { top: 'tile' });
      for (let z = 45; z < 58; z++) if (z !== 51) for (const x of [45, 46, 49, 50]) B.flower(x, z, Y(0), (x + z) % 2 ? 'yellow' : 'orange');
      for (let z = 43; z < 60; z += 2) if (z !== 45 && z !== 57) for (const x of [42, 53]) B.flower(x, z, Y(0), 'yellow');
    });
    B.sub('Judge Baylor statue', () => {
      B.box(46, 65, 4, 3, Y(0), 3, 'lightgray');
      B.box(47, 65, 2, 2, Y(3), 6, 'lightgray');
      B.part('plate 2x2', 47, 65, Y(9), 'darkbrown');
      B.part('brick 1x2', 47, 65, Y(10), 'darkbrown');
      B.part('cheese', 47, 66, Y(10), 'darkbrown'); B.part('cheese', 48, 66, Y(10), 'darkbrown');
      B.part('round brick 1x1', 47, 65, Y(13), 'darkbrown');
    });
    const oaks = [[15, 46], [27, 57], [13, 63], [24, 70], [79, 46], [67, 57], [81, 63], [70, 70]];
    for (const [x, z] of oaks) B.sub('Live oak', () => {
      for (let k = 0; k < 3; k++) B.part('round brick 2x2', x, z, Y(3 * k), 'reddishbrown');
      const cx = x + 1, cz = z + 1;
      // spreading live-oak crown: one plate per layer so every plate reaches back over the one below
      [[2.2, 'darkgreen'], [2.8, 'darkgreen'], [3.3, 'darkgreen'], [3.8, 'darkgreen'], [3.8, 'darkgreen'], [3.3, 'green'], [2.7, 'green'], [1.8, 'green']]
        .forEach(([r, c], k) => B.cylinder(cx, cz, r, Y(9 + k), 1, c, { top: 'tile' }));
    }, { separate: true });
    B.sub('Crape myrtles', () => {
      for (const z of [45, 53, 61, 70]) for (const x of [34, 61]) B.tree(x, z, Y(0), { kind: 'round', color: 'pink' });
    });
    for (const [x, z] of [[41, 44], [41, 56], [53, 44], [53, 56]]) B.sub('Italian cypress', () => {
      B.part('round plate 2x2', x, z, Y(0), 'reddishbrown');
      for (let k = 0; k < 4; k++) B.part('round brick 2x2', x, z, Y(1 + 3 * k), 'darkgreen');
      B.part('cone 2x2', x, z, Y(13), 'darkgreen');
    }, { separate: true });
    B.sub('Trees behind and lamps', () => {
      for (const [x, z] of [[5, 5], [89, 5], [5, 44], [89, 44]]) B.tree(x, z, Y(0), { kind: 'round', color: 'green' });
      for (const z of [44, 52, 60, 68, 74]) for (const x of [37, 58]) B.lamp(x, z, Y(0));
      for (const x of [16, 30, 65, 79]) B.lamp(x, 42, Y(0));
    });
  },
};
