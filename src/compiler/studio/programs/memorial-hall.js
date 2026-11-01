// Brick Studio program (engine studio). Ported from studio/models/uni-harvard-memorial-hall.js on 2026-11-01:
// only the registration changed (window.SHOWCASE.push -> module.exports, id -> key). Compile with
//   compiler pipeline --engine studio --buildings memorial-hall
// Memorial Hall, Harvard (Ware & Van Brunt, 1870-78): Annenberg Hall (the dining nave), the Memorial Transept
// under the tower, and the Sanders Theatre apse. High Victorian Gothic in red brick with pale sandstone bands, tall
// lancet windows, rose windows in the transept gables and the famous banded polychrome slate roofs with iron cresting.
// Scale: 1 stud = 1 m, 1 plate = 0.4 m (about 1:125). Grid: x east, z south. Plan from OpenStreetMap: the 50 m nave,
// the 52 m transept and the Sanders apse, with Quincy Street on the east and the Cambridge Street walk on the south.
// Landmark framing after the ZHEGAO LZ8332 study (docs/set-study/): the base is cropped to the building, the tower is
// exaggerated about 1.45x (58 m real, about 83 m here) and slimmed to 12 studs, and the life comes from stone bands,
// buttresses, recessed lancets, stained glass, gold finials, lamps, autumn trees and flower beds on studded lawns.
module.exports = {
  key: 'memorial-hall', studioId: 'uni-harvard-memorial-hall', section: 'harvard',
  title: 'Memorial Hall',
  description: 'Memorial Hall: the red-brick Victorian Gothic nave of Annenberg with its buttresses and lancets, the Memorial Transept with its stained-glass rose window and turrets under the clock tower, the Sanders Theatre apse, and the banded polychrome slate roofs with iron cresting, on Harvard lawns with autumn trees, brick walks and Quincy Street.',
  design: function (B, Math) {
    B.title('Memorial Hall');
    B.description('Harvard, 1878, at 1:125. Annenberg Hall\'s long nave with stepped buttresses and tall lancets, the Memorial Transept with a stained-glass rose window over the pointed portal between two pinnacled turrets, the tower with clock dials, an arcaded belfry, four corner pinnacles and a steep banded roof crowned with iron cresting, and the half-round Sanders Theatre, all under banded polychrome slate. Around it: brick walks, lawns with autumn trees and flower beds, lamps and Quincy Street.');
    B.view([-0.42, 0.34, 1.25, 0.4]);
    B.studs(true);

    // ---------- helpers ----------
    const P2 = [16, 12, 10, 8, 6, 4, 3, 2, 1], P1 = [12, 10, 8, 6, 4, 3, 2, 1];
    function runs(a0, a1, sizes, fn) { let a = a0; while (a < a1) { const n = a1 - a; let L = sizes.find(v => v <= n && n - v !== 1); if (L === undefined) L = sizes.find(v => v <= n); fn(a, L); a += L; } }
    function strip(x, z, len, dep, y, c, alongZ) {
      runs(alongZ ? z : x, (alongZ ? z : x) + len, dep === 2 ? P2 : P1, (a, L) => {
        const px = alongZ ? x : a, pz = alongZ ? a : z;
        if (dep === 2) { if (L === 1) B.part('plate 1x2', px, pz, y, c, alongZ ? 0 : 1); else B.part('plate 2x' + L, px, pz, y, c, alongZ ? 1 : 0); }
        else B.part('plate 1x' + L, px, pz, y, c, alongZ ? 1 : 0);
      });
    }
    function fill(x, z, w, d, y, c, alongZ) {
      const dep = alongZ ? w : d; let j = 0;
      while (j < dep) { const dd = dep - j >= 2 ? 2 : 1; if (alongZ) strip(x + j, z, d, dd, y, c, true); else strip(x, z + j, w, dd, y, c, false); j += dd; }
    }
    function lid(x, z, w, d, y, c) { fill(x, z, w, d, y, c, false); fill(x, z, w, d, y + 1, c, true); }
    function slopeRing(x, z, w, d, y, c) {
      B.part('slope45 corner', x, z, y, c, 2); B.part('slope45 corner', x + w - 2, z, y, c, 1);
      B.part('slope45 corner', x + w - 2, z + d - 2, y, c, 0); B.part('slope45 corner', x, z + d - 2, y, c, 3);
      const rn = (len, fn) => { let a = 0; while (a < len) { const n = len - a, sz = n >= 4 ? 4 : n >= 2 ? 2 : 1; fn(a, sz); a += sz; } };
      const sl = sz => sz === 4 ? 'slope45 2x4' : sz === 2 ? 'slope45 2x2' : 'slope45 2x1';
      rn(w - 4, (a, sz) => { B.part(sl(sz), x + 2 + a, z, y, c, 2); B.part(sl(sz), x + 2 + a, z + d - 2, y, c, 0); });
      rn(d - 4, (b, sz) => { B.part(sl(sz), x, z + 2 + b, y, c, 3); B.part(sl(sz), x + w - 2, z + 2 + b, y, c, 1); });
    }
    // banded polychrome slate: mostly dark grey, with sage-green and purple-red courses
    const SLATE = ['darkgray', 'darkgray', 'sandgreen', 'darkgray', 'darkgray', 'darkred'];
    const slate = i => SLATE[((i % SLATE.length) + SLATE.length) % SLATE.length];
    // hollow polychrome gable from 45-degree slopes (one band colour per course), stone coping on exposed ends,
    // a flat ridge and iron cresting along it. Ridge along axis; D (across) must be even.
    function pgable(x, z, w, d, y, axis, endC, o) {
      o = o || {};
      const alongX = axis === 'x', L = alongX ? w : d, D = alongX ? d : w, ends = o.ends || [];
      const cell = (a, b) => alongX ? [x + a, z + b] : [x + b, z + a];
      let k = 0;
      for (; D - 2 * k >= 4; k++) {
        const yy = y + 3 * k, c = slate(k + (o.phase || 0));
        for (const side of [0, 1]) {
          const b = side ? D - 2 - k : k, r = alongX ? (side ? 0 : 2) : (side ? 1 : 3);
          let a = 0;
          while (a < L) {
            if (ends.includes(a)) { const [cx, cz] = cell(a, b); B.part('slope45 2x1', cx, cz, yy, 'tan', r); a++; continue; }
            let n = L - a; for (const e of ends) if (e > a) n = Math.min(n, e - a);
            const sz = n >= 4 ? 4 : n >= 2 ? 2 : 1, [cx, cz] = cell(a, b);
            B.part(sz === 4 ? 'slope45 2x4' : sz === 2 ? 'slope45 2x2' : 'slope45 2x1', cx, cz, yy, c, r); a += sz;
          }
        }
        for (const a of ends) { const [cx, cz] = cell(a, k + 2); if (D - 4 - 2 * k > 0) B.box(cx, cz, alongX ? 1 : D - 4 - 2 * k, alongX ? D - 4 - 2 * k : 1, yy, 3, endC); }
      }
      const yy = y + 3 * k, [rx, rz] = cell(0, k);
      B.box(rx, rz, alongX ? L : 2, alongX ? 2 : L, yy, 1, 'darkgray');
      if (o.crest) for (let a = 1; a + 4 <= L - 1; a += 4) { const [fx, fz] = cell(a, k); B.part('fence 1x4', fx, fz, yy + 1, 'black', alongX ? 0 : 1); }
      return yy + 1;
    }
    // painted disc on a wall face: fn(r, theta) → colour or null; face 'z' (wall along x at z=zf) or 'x'
    function disc(cx, zf, cy, R, face, fn) {
      const RY = R * 2.5;
      for (let i = -Math.ceil(R); i < Math.ceil(R); i++) for (let k = -Math.ceil(RY); k < Math.ceil(RY); k++) {
        const dx = (i + 0.5) / R, dy = (k + 0.5) / RY, r = Math.hypot(dx, dy);
        if (r > 1) continue;
        const c = fn(r, Math.atan2(dy, dx), i, k);
        if (!c) continue;
        if (face === 'z') B.paint(cx + i, zf, 1, 1, cy + k, 1, c); else B.paint(zf, cx + i, 1, 1, cy + k, 1, c);
      }
    }

    const W = 112, D = 64, G = 3;
    const BRICK = 'darkred', WARM = 'red', STONE = 'warmcream';
    B.base(W, D, 'darkgreen');

    // ---------- site: bevelled skirt, zoned ground (lawns, brick walks, granite forecourt, Quincy Street) ----------
    const zone = [];
    for (let z = 0; z < D; z++) zone.push(new Array(W).fill('g'));
    const Z = (x, z, w, d, c) => { for (let j = z; j < z + d; j++) for (let i = x; i < x + w; i++) if (i > 0 && j > 0 && i < W - 1 && j < D - 1) zone[j][i] = c; };
    Z(1, 1, 102, 2, 'p');                    // Kirkland Street sidewalk (north)
    Z(1, 60, 102, 3, 'p');                   // Cambridge Street brick walk (south)
    Z(1, 59, 56, 1, 'k'); Z(71, 59, 32, 1, 'k'); Z(1, 3, 102, 1, 'k');
    Z(1, 46, 55, 2, 'p'); Z(1, 45, 55, 1, 'k'); Z(1, 48, 52, 1, 'k');        // walk along Annenberg
    Z(56, 58, 16, 2, 'c');                   // granite forecourt at the south portal
    Z(76, 48, 3, 11, 'p'); Z(75, 48, 1, 11, 'k'); Z(79, 48, 1, 11, 'k');     // walk to the Sanders side door
    Z(103, 1, 2, 62, 'p'); Z(102, 4, 1, 55, 'k');                             // Quincy Street sidewalk
    Z(105, 1, 6, 62, 'r');                   // Quincy Street
    B.sub('Base and ground', () => {
      B.skirt(0, 0, W, D, { colour: 'darkgreen', fill: false });
      const used = zone.map(r => r.map(() => false));
      for (let z = 1; z < D - 1; z++) for (let x = 1; x < W - 1; x++) {
        if (used[z][x]) continue;
        const c = zone[z][x]; let x2 = x; while (x2 < W - 1 && zone[z][x2] === c && !used[z][x2]) x2++;
        let z2 = z + 1;
        while (z2 < D - 1) { let ok = true; for (let i = x; i < x2; i++) if (zone[z2][i] !== c || used[z2][i]) { ok = false; break; } if (!ok) break; z2++; }
        for (let j = z; j < z2; j++) for (let i = x; i < x2; i++) used[j][i] = true;
        const w = x2 - x, d = z2 - z;
        if (c === 'g') B.box(x, z, w, d, 0, G, 'green', { tag: 'ground' });
        else if (c === 'p') { B.box(x, z, w, d, 0, G - 1, 'darkgray', { tag: 'ground' }); B.path(x, z, w, d, G - 1, 'reddishbrown'); }
        else if (c === 'k') B.box(x, z, w, d, 0, G, 'darkgray', { tag: 'ground', top: 'tile', keepTile: true });
        else if (c === 'c') { B.box(x, z, w, d, 0, G - 1, 'darkgray', { tag: 'ground' }); B.checker(x, z, w, d, G - 1, 'lightgray', 'white', { size: 2 }); }
        else if (c === 'r') B.box(x, z, w, d, 0, G, 'darkgray', { tag: 'ground', top: 'tile', keepTile: true });
      }
      for (let z = 3; z < 62; z += 6) B.paint(107, z, 1, 3, G - 1, 1, 'white');          // lane dashes
    });

    // ---------- Annenberg Hall: the nave ----------
    const NX = 6, NZ = 22, NW = 50, ND = 20, NH = 40;
    const BUTT = []; for (let i = 0; i < 10; i++) BUTT.push(9 + 5 * i);        // buttress lines x = 9, 14, ... 54
    B.sub('Annenberg Hall: walls', () => {
      B.walls(NX, NZ, NW, ND, G, NH, BRICK);
      B.paint(NX, NZ, NW, ND, G, 2, STONE);
      for (const y of [G + 13, G + 36]) B.paint(NX, NZ, NW, ND, y, 2, STONE);
      B.paint(NX, NZ, NW, ND, G + 26, 1, 'black');
      for (const bx of BUTT.slice(0, 9)) {
        // south: a pair of tall lancets under a pointed stone head, a low window below
        B.recessWindows(bx + 2, NZ + ND - 1, bx + 3, NZ + ND - 1, G + 15, { face: 's', w: 2, h: 21, back: 'black', sill: STONE, head: STONE });
        B.part('arch 1x4', bx + 1, NZ + ND - 1, G + 36, STONE, 0);
        B.recessWindows(bx + 2, NZ + ND - 1, bx + 3, NZ + ND - 1, G + 3, { face: 's', w: 2, h: 9, back: 'black', sill: STONE });
        B.recessWindows(bx + 2, NZ, bx + 3, NZ, G + 15, { face: 'n', w: 2, h: 21, back: 'black', sill: STONE, head: STONE });
      }
      // the great west window, lit: Annenberg at dinner time
      B.recessWindows(NX, NZ, NX, NZ + ND - 1, G + 9, { face: 'w', w: 4, h: 27, offset: 8, every: 20, back: 'transyellow', sill: STONE, head: STONE });
      for (const zz of [NZ + 3, NZ + 15]) B.recessWindows(NX, zz, NX, zz + 1, G + 15, { face: 'w', w: 2, h: 18, back: 'black', sill: STONE, head: STONE });
      B.weather(NX, NZ, NW, ND, G + 3, 33, { colours: [WARM], density: 0.05, seed: 4 });
    });
    B.sub('Annenberg Hall: stepped buttresses', () => {
      for (const bx of BUTT) {
        for (const [bz, r] of [[NZ + ND, 0], [NZ - 2, 2]]) {
          B.box(bx, bz, 1, 2, G, 30, BRICK);
          B.paint(bx, bz, 1, 2, G, 2, STONE); B.paint(bx, bz, 1, 2, G + 14, 1, STONE);
          B.part('slope45 2x1', bx, bz, G + 30, STONE, r);
        }
      }
      // west corner buttresses rising to pinnacles with gold finials
      for (const z of [NZ - 2, NZ + ND]) {
        B.box(NX - 1, z, 2, 2, G, 48, BRICK);
        for (const y of [G, G + 14, G + 36]) B.paint(NX - 1, z, 2, 2, y, y === G ? 2 : 1, STONE);
        B.part('cone 2x2', NX - 1, z, G + 48, 'darkgray');
        B.part('finial', NX - 1, z, G + 54, 'pearlgold');
      }
    });
    B.sub('Annenberg Hall: polychrome roof and cresting', () => {
      strip(NX - 1, NZ - 1, NW + 1, 2, G + NH, STONE, false);
      strip(NX - 1, NZ + ND - 1, NW + 1, 2, G + NH, STONE, false);
      strip(NX - 1, NZ + 1, ND - 2, 2, G + NH, STONE, true);
      pgable(NX - 1, NZ - 1, NW + 1, ND + 2, G + NH + 1, 'x', BRICK, { ends: [0], crest: true });
      // a small rose in the west gable
      disc(NZ + ND / 2, NX - 1, G + 58, 1.6, 'x', r => r > 0.7 ? STONE : 'black');
    });

    // ---------- the Memorial Transept ----------
    const TX = 56, TW = 16, TZ0 = 6, TZ1 = 58, TH = 44;
    const QX = 58, QZ = 26, Q = 12;                  // the tower over the crossing
    function roseGlass(r, th, i, k) {                 // stained glass mosaic by ring and sector
      const s = Math.floor(((th + Math.PI) / (Math.PI / 4)) + 0.5) % 8;
      if (r < 0.24) return 'pearlgold';
      return (s % 2) ? 'red' : 'blue';
    }
    function transeptEnd(zf, zi, face, full) {
      const cx = TX + TW / 2;
      // portal: stone jambs, a recessed door and a pointed stone arch; flanking stone pilasters
      B.paint(cx - 4, zf, 8, 1, G, 24, STONE);
      B.clear(cx - 2, zf, 4, 1, G, 18);
      B.part('door 1x4x6', cx - 2, zi, G, STONE, 0, { leaf: 'darkbrown' });
      B.part('arch 1x6', cx - 3, zf, G + 18, STONE, 0);
      const zo = face === 's' ? zf + 1 : zf - 1;
      for (const x of [TX + 2, TX + TW - 4]) { B.box(x, zo, 2, 1, G - 1, 25, STONE); B.part('slope45 2x2', x, face === 's' ? zo : zo - 1, G + 24, STONE, face === 's' ? 0 : 2); }
      // rose window: stone ring, hub and eight spokes flush; the glass one stud back
      const cy = G + 33, R = 5;
      if (full) B.box(cx - R, zi, 2 * R, 1, G + 20, 24, 'darkblue');
      disc(cx, zf, cy, R, 'z', (r, th, i, k) => {
        if (r > 0.78) return STONE;
        if (!full) return r < 0.3 ? STONE : 'black';
        B.clear(cx + i, zf, 1, 1, cy + k, 1);
        B.paint(cx + i, zi, 1, 1, cy + k, 1, roseGlass(r, th));
        return null;
      });
    }
    B.sub('Memorial Transept: walls, portals and rose windows', () => {
      B.walls(TX, TZ0, TW, TZ1 - TZ0, G, TH, BRICK);
      B.paint(TX, TZ0, TW, TZ1 - TZ0, G, 2, STONE);
      for (const y of [G + 13, G + 36]) B.paint(TX, TZ0, TW, TZ1 - TZ0, y, 2, STONE);
      B.paint(TX, TZ0, TW, TZ1 - TZ0, G + 26, 1, 'black');
      lid(TX, 42, TW, 15, G + 18, 'darkgray');              // floors behind the roses
      lid(TX, TZ0 + 1, TW, 15, G + 18, 'darkgray');
      // side lancets of the two arms
      for (const [z0, z1] of [[43, 53], [TZ0 + 2, 18]]) {
        for (const [xf, f] of [[TX, 'w'], [TX + TW - 1, 'e']]) {
          B.recessWindows(xf, z0, xf, z1, G + 27, { face: f, w: 2, h: 15, offset: 1, every: 4, back: 'black', sill: STONE, head: STONE });
          B.recessWindows(xf, z0, xf, z1, G + 3, { face: f, w: 2, h: 9, offset: 1, every: 4, back: 'black', sill: STONE });
        }
      }
      B.weather(TX, TZ0, TW, TZ1 - TZ0, G + 3, 39, { colours: [WARM], density: 0.05, seed: 6 });
      transeptEnd(TZ1 - 1, TZ1 - 2, 's', true);
      transeptEnd(TZ0, TZ0 + 1, 'n', false);
      lid(TX, 38, TW, 20, G + TH, STONE);
      lid(TX, TZ0, TW, 20, G + TH, STONE);
      lid(TX, 26, 2, 12, G + TH, 'darkgray'); lid(TX + TW - 2, 26, 2, 12, G + TH, 'darkgray');
    });
    B.sub('Memorial Transept: polychrome roofs', () => {
      pgable(TX, 38, TW, 20, G + TH + 2, 'z', BRICK, { ends: [19], crest: true, phase: 1 });
      pgable(TX, TZ0, TW, 20, G + TH + 2, 'z', BRICK, { ends: [0], crest: true, phase: 1 });
    });
    // four turrets at the gable ends, steep banded caps with gold finials
    for (const [x, z] of [[TX - 4, TZ1 - 4], [TX + TW, TZ1 - 4], [TX - 4, TZ0], [TX + TW, TZ0]]) {
      B.sub('Transept turret', () => {
        B.box(x, z, 4, 4, G, 65, BRICK);
        B.paint(x, z, 4, 4, G, 2, STONE);
        for (const y of [G + 13, G + 36, G + 56]) B.paint(x, z, 4, 4, y, 2, STONE);
        B.paint(x, z, 4, 4, G + 26, 1, 'black');
        for (const y of [G + 39]) { B.paint(x + 1, z, 2, 1, y, 9, 'black'); B.paint(x + 1, z + 3, 2, 1, y, 9, 'black'); B.paint(x, z + 1, 1, 2, y, 9, 'black'); B.paint(x + 3, z + 1, 1, 2, y, 9, 'black'); }
        B.weather(x, z, 4, 4, G + 3, 48, { colours: [WARM], density: 0.05, seed: x + z });
        B.ledge(x, z, 4, 4, G + 64, STONE);
        B.cone(x + 2, z + 2, 2.4, G + 65, 27, 'darkgray');
        for (const k of [6, 15]) B.paint(x - 1, z - 1, 6, 6, G + 65 + k, 2, k === 6 ? 'sandgreen' : 'darkred');
        B.part('finial', x + 1, z + 1, G + 92, 'pearlgold');
      }, { separate: true });
    }

    // ---------- the tower: clock stage, belfry, corner pinnacles, steep banded roof, iron cresting ----------
    B.sub('Tower: shaft', () => {
      B.walls(QX, QZ, Q, Q, G, 100, BRICK);
      B.paint(QX, QZ, Q, Q, G + 84, 2, STONE);
      B.paint(QX, QZ, Q, Q, G + 78, 1, 'black'); B.paint(QX, QZ, Q, Q, G + 90, 1, 'black');
      B.paint(QX, QZ, Q, Q, G + 97, 3, STONE);
      // twin blind lancets on each face, angle buttresses at the corners
      for (const [x0, z0, x1, z1, f] of [[QX, QZ + Q - 1, QX + Q - 1, QZ + Q - 1, 's'], [QX, QZ, QX + Q - 1, QZ, 'n'], [QX, QZ, QX, QZ + Q - 1, 'w'], [QX + Q - 1, QZ, QX + Q - 1, QZ + Q - 1, 'e']])
        B.recessWindows(x0, z0, x1, z1, G + 72, { face: f, w: 2, h: 21, offset: 3, every: 4, back: 'black', sill: STONE, head: STONE });
      for (const [x, z] of [[QX - 1, QZ - 1], [QX + Q - 1, QZ - 1], [QX - 1, QZ + Q - 1], [QX + Q - 1, QZ + Q - 1]]) {
        B.box(x, z, 2, 2, G + 72, 28, BRICK);
        for (const y of [G + 84, G + 97]) B.paint(x, z, 2, 2, y, y === G + 97 ? 3 : 1, STONE);
      }
    });
    B.sub('Tower: clock stage', () => {
      B.ledge(QX, QZ, Q, Q, G + 100, STONE);
      B.walls(QX, QZ, Q, Q, G + 101, 16, BRICK);
      B.paint(QX, QZ, Q, Q, G + 114, 1, 'black');
      // a white dial in a stone ring on every face, the printed clock in the middle
      const face = (r) => r > 0.8 ? STONE : 'white';
      disc(QX + Q / 2, QZ + Q - 1, G + 109, 2.8, 'z', face); disc(QX + Q / 2, QZ, G + 109, 2.8, 'z', face);
      disc(QZ + Q / 2, QX, G + 109, 2.8, 'x', face); disc(QZ + Q / 2, QX + Q - 1, G + 109, 2.8, 'x', face);
      B.part('brick 1x2x2 clock', QX + 5, QZ + Q - 1, G + 106, 'white', 0);
      B.part('brick 1x2x2 clock', QX + 5, QZ, G + 106, 'white', 2);
      B.part('brick 1x2x2 clock', QX, QZ + 5, G + 106, 'white', 3);
      B.part('brick 1x2x2 clock', QX + Q - 1, QZ + 5, G + 106, 'white', 1);
    });
    B.sub('Tower: belfry', () => {
      B.ledge(QX, QZ, Q, Q, G + 117, STONE);
      B.ledge(QX - 1, QZ - 1, Q + 2, Q + 2, G + 118, STONE);
      B.walls(QX, QZ, Q, Q, G + 118, 30, BRICK);
      B.paint(QX, QZ, Q, Q, G + 144, 3, STONE);
      B.paint(QX, QZ, Q, Q, G + 141, 1, 'black');
      for (const [x0, z0, x1, z1, f] of [[QX, QZ + Q - 1, QX + Q - 1, QZ + Q - 1, 's'], [QX, QZ, QX + Q - 1, QZ, 'n']])
        B.recessWindows(x0, z0, x1, z1, G + 121, { face: f, w: 2, h: 18, offset: 2, every: 3, back: 'black', sill: STONE, head: STONE });
      for (const [x0, f] of [[QX, 'w'], [QX + Q - 1, 'e']])
        B.recessWindows(x0, QZ, x0, QZ + Q - 1, G + 121, { face: f, w: 2, h: 18, offset: 2, every: 3, back: 'black', sill: STONE, head: STONE });
      lid(QX, QZ, Q, Q, G + 148, STONE);
    });
    for (const [x, z] of [[QX - 2, QZ - 2], [QX + Q, QZ - 2], [QX - 2, QZ + Q], [QX + Q, QZ + Q]]) {
      B.sub('Tower: corner pinnacle', () => {
        B.box(x, z, 2, 2, G + 119, 30, BRICK);
        for (const y of [G + 130, G + 144]) B.paint(x, z, 2, 2, y, 1, STONE);
        B.part('cone 2x2', x, z, G + 149, 'darkgray');
        B.part('finial', x, z, G + 155, 'pearlgold');
      }, { separate: true });
    }
    B.sub('Tower: banded roof and iron cresting', () => {
      let y = G + 150, band = 0;
      for (let t = 0; t < 4; t++) {
        const s = Q - 2 * t, x = QX + t, z = QZ + t;
        slopeRing(x, z, s, s, y, slate(band++));
        for (let q = 0; q < 2; q++) B.walls(x + 1, z + 1, s - 2, s - 2, y + 3 + 3 * q, 3, slate(band++));
        y += 9;
      }
      lid(QX + 4, QZ + 4, 4, 4, y, 'darkgray');
      y += 2;
      B.part('fence spindled 1x4', QX + 4, QZ + 4, y, 'black', 0); B.part('fence spindled 1x4', QX + 4, QZ + 7, y, 'black', 0);
      B.part('finial', QX + 4, QZ + 5, y, 'pearlgold'); B.part('finial', QX + 7, QZ + 6, y, 'pearlgold');
      B.part('round brick 1x1', QX + 5, QZ + 5, y, 'black'); B.part('bar 3', QX + 5, QZ + 5, y + 3, 'black');
      B.part('round brick 1x1', QX + 6, QZ + 6, y, 'black'); B.part('finial', QX + 6, QZ + 6, y + 3, 'pearlgold');
    });

    // ---------- Sanders Theatre: rectangular hall and half-round apse ----------
    const SX = 72, SZ = 20, SW = 16, SD = 24, SH = 36, AC = 88, AZ = 32, AR = 12;
    B.sub('Sanders Theatre: walls', () => {
      B.cylinder(AC, AZ, AR, G, SH, BRICK);
      B.clear(AC, AZ - 7, 8, 14, G, SH); B.clear(AC, AZ - 4, 10, 8, G, SH);
      B.clear(SX + 1, SZ + 1, AC - SX - 1, SD - 2, G, SH);
      B.walls(SX, SZ, SW, SD, G, SH, BRICK);
      B.box(SX, SZ, SW, SD, G + SH, 2, BRICK); B.cylinder(AC, AZ, AR, G + SH, 2, BRICK);
      for (const y of [G, G + 1, G + 13, G + 14, G + 33, G + 34]) { B.paint(SX, SZ, SW + AR, SD, y, 1, STONE); }
      B.paint(SX, SZ, SW + AR, SD, G + 26, 1, 'black');
      // tall windows between the apse buttresses, lancets on the straight sides
      for (let q = -2; q <= 2; q++) {
        const th = q * Math.PI / 6;
        for (let a = 0; a < 3; a++) {
          const t2 = th + (a - 1) * 0.045, ix = Math.floor(AC + (AR - 0.5) * Math.cos(t2)), iz = Math.floor(AZ + (AR - 0.5) * Math.sin(t2));
          B.paint(ix, iz, 1, 1, G + 16, 16, 'black'); B.paint(ix, iz, 1, 1, G + 4, 8, 'black');
        }
      }
      for (const [zf, f] of [[SZ, 'n'], [SZ + SD - 1, 's']]) {
        B.recessWindows(SX, zf, SX + SW - 1, zf, G + 15, { face: f, w: 2, h: 15, offset: 6, every: 4, back: 'black', sill: STONE, head: STONE });
        B.recessWindows(SX, zf, SX + SW - 1, zf, G + 3, { face: f, w: 2, h: 9, offset: 6, every: 4, back: 'black', sill: STONE });
      }
      B.weather(SX, SZ, SW + AR, SD, G + 3, 30, { colours: [WARM], density: 0.05, seed: 9 });
    });
    B.sub('Sanders Theatre: buttresses', () => {
      for (let q = -3; q <= 3; q++) {
        const th = (q + 0.5) * Math.PI / 6;
        if (Math.abs(th) > Math.PI / 2) continue;
        const bx = Math.round(AC + (AR + 0.6) * Math.cos(th) - 1), bz = Math.round(AZ + (AR + 0.6) * Math.sin(th) - 1);
        B.box(bx, bz, 2, 2, G, 30, BRICK);
        B.paint(bx, bz, 2, 2, G, 2, STONE); B.paint(bx, bz, 2, 2, G + 14, 1, STONE); B.paint(bx, bz, 2, 2, G + 29, 1, STONE);
      }
      for (const x of [SX + 8, SX + 12]) for (const z of [SZ - 1, SZ + SD]) { B.box(x, z, 2, 1, G, 30, BRICK); B.paint(x, z, 2, 1, G, 2, STONE); B.paint(x, z, 2, 1, G + 14, 1, STONE); B.box(x, z, 2, 1, G + 30, 1, STONE); }
    });
    B.sub('Sanders Theatre: banded roof and cresting', () => {
      const y0 = G + SH + 2;
      for (let k = 0; k < 17; k++) {
        const i = Math.floor(k / 2), c = k === 0 ? STONE : slate(i + 1);
        B.box(SX, SZ + i, AC - SX, SD - 2 * i, y0 + k, 1, c);
        B.cylinder(AC, AZ, AR - i, y0 + k, 1, c);
      }
      const yt = y0 + 17;
      for (const x of [SX + 2, SX + 6, SX + 10, SX + 14]) { B.part('fence 1x4', x, AZ - 4, yt, 'black', 0); B.part('fence 1x4', x, AZ + 3, yt, 'black', 0); }
      B.part('fence 1x4', AC + 3, AZ - 2, yt, 'black', 1);
      for (const [x, z] of [[SX + 1, AZ - 4], [SX + 1, AZ + 3], [AC + 2, AZ - 3], [AC + 2, AZ + 2]]) B.part('finial', x, z, yt, 'pearlgold');
    });
    for (const cz of [SZ - 2.5, SZ + SD + 2.5]) {
      B.sub('Sanders stair tower', () => {
        const cx = SX + 4;
        B.cylinder(cx, cz, 2.6, G, 48, BRICK);
        for (const y of [G, G + 1, G + 14, G + 33, G + 47]) B.cylinder(cx, cz, 2.6, y, 1, STONE);
        B.cone(cx, cz, 2.25, G + 48, 15, slate(0));
        for (let k = 0; k < 15; k += 3) B.paint(cx - 3, cz - 3, 6, 6, G + 48 + k, 3, slate(k / 3));
        B.part('finial', Math.floor(cx) - 0, Math.floor(cz), G + 63, 'pearlgold');
      }, { separate: true });
    }

    // ---------- life: trees, flower beds, lamps, benches, two students ----------
    B.sub('Feature trees', () => {
      B.featureTree(9, 52, G, { palette: 'autumn', sturdy: 'mottled', size: 4, trunk: 10, seed: 7 });
      B.featureTree(90, 52, G, { palette: 'autumn', sturdy: 'mottled', size: 4, trunk: 9, seed: 12 });
    });
    B.sub('Lollipop trees', () => {
      for (const z of [10, 20, 30, 38]) B.lollipop(3, z, G, { tiers: 3, sturdy: 'slim', baseColour: 'green', colours: ['green', 'brightgreen'] });
      for (const x of [18, 24, 30, 36, 42]) B.lollipop(x, 56, G, { tiers: 3, sturdy: 'slim', baseColour: 'green', colours: x % 12 ? ['green', 'brightgreen'] : ['darkgreen', 'green'] });
      for (const x of [82, 99]) B.lollipop(x, x === 82 ? 47 : 45, G, { tiers: 3, sturdy: 'slim', baseColour: 'green', colours: ['olivegreen', 'green'] });
          });
    B.sub('Lamps, benches and people', () => {
      for (const x of [6, 16, 26, 36, 46]) B.lamp(x, 49, G);
      for (const x of [20, 40, 74, 96]) B.lamp(x, 57, G);
      for (const x of [21, 31]) { B.part('plate 1x3', x, 44, G, 'reddishbrown'); B.part('tile 1x3', x, 44, G + 1, 'reddishbrown'); }
      B.part('flag', 54, 58, G, 'darkred', 0, { pole: 'lightgray' });
      B.figures(57, 58, 14, 2, G, { count: 2, seed: 5, colours: ['darkred', 'white'] });
      // low post-and-chain fences along the lawns, as around Harvard's yards
      B.chainFence(3, 49, 53, 49, G, { every: 5, post: 'black', chain: 'black' });
      B.chainFence(2, 58, 50, 58, G, { every: 4, post: 'black', chain: 'black' });
      B.chainFence(80, 58, 100, 58, G, { every: 4, post: 'black', chain: 'black' });
      B.chainFence(101, 5, 101, 57, G, { every: 4, post: 'black', chain: 'black' });
    });
    B.sub('East lawns', () => {
      for (const [x, z] of [[98, 48], [98, 55], [99, 14]]) B.lollipop(x, z, G, { tiers: 3, sturdy: 'slim', baseColour: 'green', colours: z < 20 ? ['green', 'brightgreen'] : ['darkgreen', 'green'] });
      B.part('plate 1x3', 81, 51, G, 'reddishbrown'); B.part('tile 1x3', 81, 51, G + 1, 'reddishbrown');
      B.part('plate 1x3', 93, 14, G, 'reddishbrown', 1); B.part('tile 1x3', 93, 14, G + 1, 'reddishbrown', 1);
      B.figures(76, 49, 3, 9, G, { count: 2, seed: 9, colours: ['darkblue', 'darkred'] });
    });
    B.sub('Flower beds', () => {
      for (const [x, z, c] of [[47, 57, 'red'], [73, 51, 'yellow'], [50, 43, 'white'], [2, 43, 'yellow']]) B.part('flower 2x2', x, z, G, c);
      B.meadow(7, 42, 48, 3, G, { base: null, seed: 11, density: 0.4, colours: { white: 0.4, red: 0.3, yellow: 0.2, blossompink: 0.1 } });
      B.meadow(17, 50, 26, 4, G, { base: null, seed: 13, density: 0.3, colours: { white: 0.5, yellow: 0.3, orange: 0.2 } });
      B.meadow(44, 50, 7, 7, G, { base: null, seed: 3, density: 0.5, colours: { white: 0.45, yellow: 0.25, red: 0.15, blossompink: 0.15 } });
      B.meadow(80, 55, 6, 4, G, { base: null, seed: 5, density: 0.5, colours: { white: 0.5, yellow: 0.3, orange: 0.2 } });
      B.meadow(12, 50, 3, 8, G, { base: null, seed: 8, density: 0.4 });
    });
  },
};
