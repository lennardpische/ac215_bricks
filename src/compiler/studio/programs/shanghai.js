// BrickedUp M3 benchmark program 'shanghai' (studio engine). Source: studio/models/arch-shanghai-tower.js (Brick Studio gallery, agent-designed),
// converted to the compiler's studio program module format: module.exports = { key, title, design(B, Math) }.
// Shanghai Tower (Gensler, 2015), 632 m. Shanghai-trio scale (shared with Jin Mao and SWFC): 1 plate = 1.6 m,
// 1 stud = 4 m, plan widths about 1.1x true, as LEGO Architecture models do.
// The plan is recomputed for every brick course (not once per zone): a rounded triangle with a V-shaped notch at one
// corner, turned by the twist (120 degrees) and scaled by a convex taper (full low down, narrowing fast near the top), so the outline creeps round a little every course.
// Every one-stud step the outline leaves on the way up is dressed with a cheese slope (or a 1x2 30-degree slope where two
// line up), turned to face away from the wall above it, so the skin reads as a leaning surface instead of ledges.
// The outer curtain wall is trans-light-blue glass one stud deep over a dark bluish-grey inner tower that shows through; the
// notch groove is trans-black glass, a calm shadow line that spirals up the tower; nine zones are marked by light-grey
// sky-lobby rings with a clear-glass atrium course above each; the crown is an open lattice of grey rings and clear
// panes around the damper drum, sliced at an angle and peaking over the notch. At the foot: the bronze crescent podium
// with its planted roof, corner lawns, trees, lamps, flowers and people.
module.exports = {
  key: 'shanghai', studio_id: 'shanghai-tower', section: 'architecture',
  title: 'Shanghai Tower',
  description: 'The 632 m Shanghai Tower: a rounded-triangle glass tower that twists 120 degrees as it tapers, its glass skin over a dark inner tower, the V-notch spiralling up one corner, light-grey sky-lobby rings and an open lattice crown, over the bronze crescent podium.',
  design: function (B, Math) {
    B.title('Shanghai Tower');
    B.description('Shanghai Tower, Lujiazui (Gensler, 2015, 632 m). A rounded-triangle plan with a V-shaped notch twists 120 degrees and tapers in a convex curve from base to a slightly flared, rounded crown, recomputed every brick course so the outline creeps round smoothly; the one-stud steps it leaves are dressed with slopes turned to the local edge. A trans-light-blue curtain wall wraps a dark grey inner tower, the notch groove spirals up as a trans-black shadow line, light-grey sky-lobby rings with clear atria mark the nine zones, and the open lattice crown is sliced at an angle, peaking over the notch. The bronze crescent podium, trees, lamps and people at its foot. Shanghai-trio scale: 1 plate = 1.6 m.');
    B.base(32, 32, 'black');
    B.view([0.8, 0.2, 1.1, 0.5]);
    B.studs(true);

    const CX = 16, CZ = 15, Y0 = 3, TOPF = 357, H = 400, R0 = 11.6, R1 = 6.0;
    const ZONE = 39, NOTCH = -Math.PI / 2 + 0.55, TWIST = 2 * Math.PI / 3;
    const X0 = 2, Z0 = 1, X1 = 30, Z1 = 29, NX = X1 - X0, NZ = Z1 - Z0;
    // convex profile: full through the lower-middle, narrowing faster in the upper third, then a slightly flared crown
    const radius = y => {
      if (y >= TOPF) return R1 + 0.8 * Math.sin(Math.min(1, (y - TOPF) / 24) * Math.PI / 2);
      return R0 - (R0 - R1) * Math.pow(y / TOPF, 1.6);
    };
    const lobe = y => y >= TOPF ? 0.03 : 0.09 - 0.04 * (y / TOPF);                   // the plan rounds off toward the top
    const notchDepth = y => y >= TOPF ? Math.max(0, 1 - (y - TOPF) / 18) : 1;         // the notch fades out into the round crown
    const twist = y => TWIST * (y / H);
    const wrap = a => { a = (a + Math.PI) % (2 * Math.PI); if (a < 0) a += 2 * Math.PI; return a - Math.PI; };
    // plan test in the twisted frame. returns 0 outside, 1 inside; also reports whether the point is in the notch wedge
    function inPlan(px, pz, y, inset) {
      const a = Math.atan2(pz, px) - twist(y), r = Math.hypot(px, pz);
      const L = lobe(y), R = radius(y) - inset, shape = R * (1 + L * Math.cos(3 * (a - NOTCH))) / (1 + L);
      if (r > shape) return false;
      const dn = wrap(a - NOTCH);                                                   // only one corner is notched
      if (Math.abs(dn) < 0.36 && r > shape - 3.4 * notchDepth(y) * (1 - Math.abs(dn) / 0.36)) return false;
      return true;
    }
    const notchSide = (px, pz, y) => wrap(Math.atan2(pz, px) - twist(y) - NOTCH);

    // ---------- precomputed colour grid, one layer per plate ----------
    const C = ['', 'translightblue', 'darkgray', 'lightgray', 'transblack', 'white', 'transclear', 'black', 'transblack', 'transclear', 'pearlgold', 'darkgray', 'green'];
    const GLASS = 1, CORE = 2, RING = 3, GROOVE = 4, LIP = 5, CLEAR = 6, DARK = 7, TBLACK = 8, TLB = 9, GOLD = 10, PODC = 11, ROOF = 12;
    const grid = [];
    for (let y = 0; y < H; y++) {
      const L = new Uint8Array(NX * NZ); grid.push(L);
      const yg = Math.floor(y / 3) * 3 + 1;                                         // the plan is computed per brick course
      const band = y > 24 && y < TOPF - 6 && y % ZONE < 3;                         // sky-lobby rings (one brick course)
      for (let i = 0; i < NX; i++) for (let j = 0; j < NZ; j++) {
        const px = X0 + i + 0.5 - CX, pz = Z0 + j + 0.5 - CZ;
        if (!inPlan(px, pz, yg, 0)) continue;
        // skin = any of the 8 neighbours outside in this course, or open in the course above (a step the outline leaves)
        let surf = !inPlan(px, pz, yg + 3, 0) && yg + 3 < TOPF;
        for (let a = -1; a <= 1 && !surf; a++) for (let b = -1; b <= 1 && !surf; b++) if ((a || b) && !inPlan(px + a, pz + b, yg, 0)) surf = true;
        let c;
        if (y >= TOPF) {                                                            // the open lattice crown
          const dn = Math.abs(notchSide(px, pz, yg));
          const yr = y - TOPF;
          const top = 14 + 30 * (1 - dn / Math.PI);                                // sliced top, peak over the notch
          if (yr >= top) continue;
          if (!surf) {                                                             // the roof and the damper drum inside
            const r = Math.hypot(px, pz);
            if (yr < 3) c = RING; else if (r < 3.3 && yr < 18) c = yr >= 15 ? RING : CORE; else continue;
          } else if (yr >= top - 1 || yr % 4 === 0) c = RING;                    // lattice rings and the cut edge
          else c = CLEAR;                                                           // clear panes
        } else if (surf) {
          const dn = notchSide(px, pz, yg);
          if (band) c = RING;
          else if (dn > -0.32 && dn < 0.46) c = GROOVE;              // the notch groove
          else if (y < 12 || (y > 24 && y % ZONE < 6)) c = CLEAR;                  // clear lobby glass, and the sky-lobby atria above each ring
          else if (y >= TOPF - 7) c = TBLACK;                                       // the dark top-floor band under the crown
          else c = GLASS;
        } else c = CORE;
        L[i * NZ + j] = c;
      }
    }
    // Despeckle each layer: a cell with no 4-neighbour of its own colour would become a lone 1x1 piece (and a stack of
    // them a weak joint), so it borrows the colour of a neighbour; a lone skin cell pulls one core cell behind it along.
    for (let y = 0; y < TOPF; y++) {
      const L = grid[y], g = (i, j) => (i < 0 || j < 0 || i >= NX || j >= NZ) ? 0 : L[i * NZ + j];
      for (let pass = 0; pass < 2; pass++) for (let i = 0; i < NX; i++) for (let j = 0; j < NZ; j++) {
        const c = g(i, j); if (!c) continue;
        const nb = [[1, 0], [-1, 0], [0, 1], [0, -1]].map(([a, b]) => [i + a, j + b, g(i + a, j + b)]).filter(n => n[2]);
        if (nb.some(n => n[2] === c)) continue;
        const skin = nb.filter(n => n[2] !== CORE), core = nb.filter(n => n[2] === CORE);
        if (c === CORE) { if (skin.length) L[i * NZ + j] = skin[0][2]; }
        else if (c !== RING && skin.length && skin.some(n => n[2] !== RING)) L[i * NZ + j] = skin.find(n => n[2] !== RING)[2];
        else if (core.length) { const n = core.sort((p, q) => Math.hypot(p[0] + X0 + 0.5 - CX, p[1] + Z0 + 0.5 - CZ) - Math.hypot(q[0] + X0 + 0.5 - CX, q[1] + Z0 + 0.5 - CZ))[0]; L[n[0] * NZ + n[1]] = c; }
      }
    }
    const N4 = [[1, 0], [-1, 0], [0, 1], [0, -1]];
    const at = (x, y, z) => { if (y < 0 || y >= H || x < X0 || x >= X1 || z < Z0 || z >= Z1) return 0; return grid[y][(x - X0) * NZ + (z - Z0)]; };
    // the bronze crescent podium wrapping the tower's foot, written into the same grid (so it shares the lobby courses):
    // a glazed ground floor, the bronze drum above, a light-grey parapet and a planted roof
    const towerFoot = (x, z) => { for (let y = 0; y < 14; y++) if (at(x, y, z)) return true; return false; };
    const podAng = (x, z) => Math.atan2(z + 0.5 - CZ, x + 0.5 - CX) * 180 / Math.PI;
    const podR = (x, z) => Math.hypot(x + 0.5 - CX, z + 0.5 - CZ);
    const podMask = new Set();
    for (let x = 3; x < 29; x++) for (let z = 16; z < 29; z++) { const a = podAng(x, z), r = podR(x, z); if (a > 38 && a < 150 && r > 11.2 && r < 15.4 && !towerFoot(x, z)) podMask.add(x + ',' + z); }
    const inPodium = (x, z) => podMask.has(x + ',' + z);
    const podEdge = (x, z) => inPodium(x, z) && N4.some(([dx, dz]) => !inPodium(x + dx, z + dz) && !towerFoot(x + dx, z + dz));
    for (const k of podMask) {
      const [x, z] = k.split(',').map(Number), e = podEdge(x, z);
      for (let y = 0; y < 13; y++) grid[y][(x - X0) * NZ + (z - Z0)] = y === 12 ? (e ? RING : ROOF) : y >= 6 ? GOLD : e ? CLEAR : PODC;
    }

    // Emit the field: one B.box per 3-plate course (so bricks merge sideways but never span courses), carved and
    // painted by runs; a cell overhanging the plate below is clamped to a supported neighbour by a 1x2/1x3 plate.
    function field(get, y0, y1, Yo, fx0 = X0, fz0 = Z0, fx1 = X1, fz1 = Z1, fill = C[CORE]) {
      for (let ya = y0; ya < y1;) {
        const yb = Math.min(y1, (Math.floor(ya / 3) + 1) * 3);
        let bx0 = 1e9, bz0 = 1e9, bx1 = -1, bz1 = -1;
        for (let y = ya; y < yb; y++) for (let x = fx0; x < fx1; x++) for (let z = fz0; z < fz1; z++) if (get(x, y, z)) {
          if (x < bx0) bx0 = x; if (x > bx1) bx1 = x; if (z < bz0) bz0 = z; if (z > bz1) bz1 = z;
        }
        if (bx1 >= 0) {
          B.box(bx0, bz0, bx1 - bx0 + 1, bz1 - bz0 + 1, Yo + ya, yb - ya, fill);
          for (let y = ya; y < yb; y++) for (let z = bz0; z <= bz1; z++) {
            let x = bx0;
            while (x <= bx1) {
              const c = get(x, y, z); let e = x + 1;
              while (e <= bx1 && get(e, y, z) === c) e++;
              if (!c) B.clear(x, z, e - x, 1, Yo + y, 1); else if (c !== fill) B.paint(x, z, e - x, 1, Yo + y, 1, c);
              x = e;
            }
          }
        }
        ya = yb;
      }
      for (let y = Math.max(1, y0); y < y1; y++) {
        const claimed = new Set();
        for (let x = fx0; x < fx1; x++) for (let z = fz0; z < fz1; z++) {
          const c = get(x, y, z);
          if (!c || get(x, y - 1, z) || claimed.has(x + ',' + z)) continue;
          let done = false;
          for (const len of [2, 3]) {
            for (const [dx, dz] of N4) {
              const cells = []; for (let i = 1; i < len; i++) cells.push([x + dx * i, z + dz * i]);
              const [ex, ez] = cells[cells.length - 1];
              if (cells.some(([a, b]) => claimed.has(a + ',' + b) || !get(a, y, b)) || !get(ex, y - 1, ez)) continue;
              claimed.add(x + ',' + z); for (const [a, b] of cells) claimed.add(a + ',' + b);
              B.part('plate 1x' + len, Math.min(x, ex), Math.min(z, ez), Yo + y, c, dx ? 0 : 1);
              done = true; break;
            }
            if (done) break;
          }
        }
      }
    }
    const towerGet = (x, y, z) => C[at(x, y, z)] || null;

    // Sub-stud smoothing: every exposed step of the outline (a cell whose layer above has moved inward) gets a slope
    // facing away from the wall above it: a 1x2 30-degree slope where two such cells line up along the wall, a cheese
    // slope where one stands alone, a flat tile where there is only one plate of headroom.
    const DIRS = [[0, 1, 0], [1, 0, 1], [0, -1, 2], [-1, 0, 3]];            // [dx, dz, r]: slope faces +z, +x, -z, -x
    function smooth(y0, y1) {
      const done = new Set();
      for (let y = y0; y < y1; y++) for (let x = X0; x < X1; x++) for (let z = Z0; z < Z1; z++) {
        const c = at(x, y, z);
        if (!c || c === CORE || at(x, y + 1, z) || done.has(x + ',' + y + ',' + z)) continue;
        if (y >= TOPF - 1) continue;
        // which way is out: away from the solid neighbours of the layer above
        let fx = 0, fz = 0;
        for (const [dx, dz] of N4) if (at(x + dx, y + 1, z + dz)) { fx -= dx; fz -= dz; }
        if (!fx && !fz) { fx = x + 0.5 - CX; fz = z + 0.5 - CZ; }
        let best = DIRS[0], bd = -1e9;
        for (const d of DIRS) { const s = d[0] * fx + d[1] * fz; if (s > bd) { bd = s; best = d; } }
        const [dx, dz, r] = best;
        const col = C[c === LIP ? GROOVE : c];
        const two = at(x, y + 2, z) === 0;
        done.add(x + ',' + y + ',' + z);
        if (!two) { B.part('tile 1x1', x, z, Y0 + y + 1, col); continue; }
        // pair along the wall (perpendicular to the facing) with the next cell if it is the same kind of step
        const tx = dz !== 0 ? 1 : 0, tz = dx !== 0 ? 1 : 0;
        const x2 = x + tx, z2 = z + tz, c2 = at(x2, y, z2);
        if (c2 && c2 !== CORE && (c2 === LIP ? GROOVE : c2) === (c === LIP ? GROOVE : c) && !at(x2, y + 1, z2) && !at(x2, y + 2, z2) &&
            !done.has(x2 + ',' + y + ',' + z2) && at(x2 - dx, y + 1, z2 - dz)) {
          done.add(x2 + ',' + y + ',' + z2);
          B.part('slope30 1x2', x, z, Y0 + y + 1, col, r);
        } else B.part('cheese', x, z, Y0 + y + 1, col, r);
      }
    }

    // ---------- the site: plinth, podium, paving, lawns ----------
    const lawn = (x, z) => podR(x, z) > 12.6 && !inPodium(x, z) && (Math.abs(x + 0.5 - CX) > 7.5 && Math.abs(z + 0.5 - CZ) > 7.5);
    // row runs of one kind of cell become one box each
    function rows(test, fn) {
      for (let z = 2; z < 30; z++) { let x = 2; while (x < 30) { if (!test(x, z)) { x++; continue; } let e = x + 1; while (e < 30 && test(e, z)) e++; fn(x, z, e - x); x = e; } }
    }

    B.sub('Base and plaza', () => {
      B.box(0, 0, 32, 32, 0, 1, 'black', { tag: 'ground' });
      B.box(1, 1, 30, 30, 1, 1, 'darkgray', { tag: 'ground' });
      B.box(2, 2, 28, 28, 2, 1, 'lightgray', { tag: 'ground' });
      B.box(11, 31, 10, 1, 1, 1, 'black', { top: 'tile', keepTile: true });   // plain nameplate strip
    });

    const cut = [0, 40, 80, 120, 160, 200, 240, 280, 320, TOPF, H];
    const names = ['Zone 1, the lobby and the bronze podium', 'Zone 2', 'Zone 3', 'Zone 4', 'Zone 5', 'Zone 6', 'Zone 7', 'Zone 8', 'Zone 9', 'The open lattice crown'];
    for (let i = 0; i < names.length; i++) B.sub(names[i], () => { field(towerGet, cut[i], cut[i + 1], Y0); smooth(Math.max(20, cut[i] - 1), cut[i + 1] - 1); });
    // (built after the tower: the tower's course boxes clear everything else inside their bounds)
    B.sub('Plaza and lawns', () => {
      // paving: pale tiles with a white band every fourth row; lawns in the corners
      rows((x, z) => !towerFoot(x, z) && !inPodium(x, z) && !lawn(x, z), (x, z, n) => B.box(x, z, n, 1, 3, 1, z % 4 === 0 ? 'white' : 'lightgray', { top: 'tile', keepTile: true, tag: 'ground' }));
      rows((x, z) => lawn(x, z), (x, z, n) => B.box(x, z, n, 1, 3, 1, (x + z) % 5 ? 'green' : 'brightgreen', { tag: 'ground' }));
    });

    B.sub('Trees, lamps and people', () => {
      B.featureTree(25, 2, 4, { palette: 'summer', size: 3, trunk: 8, seed: 3 });
      for (const [x, z, t] of [[27, 27, 3], [4, 27, 3], [4, 4, 3]]) B.lollipop(x, z, 4, { trunk: 1, tiers: t, colours: ['green', 'brightgreen', 'darkgreen'] });
      for (const z of [9, 14, 19]) B.part('lamp', 29, z, 3, 'black');
      for (const x of [9, 14, 19, 24]) B.part('lamp', x, 29, 3, 'black');
      const people = [[11, 29, 'red'], [16, 29, 'blue'], [21, 29, 'white'], [26, 12, 'darkgray'], [27, 17, 'yellow'], [25, 21, 'coral']];
      for (const [x, z, c] of people) B.part('figure', x, z, 3, c, 0, { head: 'lightnougat' });   // standing on the paving (the tile under them gives way to a stud)
      B.meadow(2, 2, 28, 28, 4, { base: null, density: 0.4, colours: { white: 0.35, yellow: 0.25, coral: 0.2, blossompink: 0.2 }, seed: 6 });
      B.meadow(2, 18, 28, 12, 16, { base: null, density: 0.3, colours: { yellow: 0.4, white: 0.3, red: 0.3 }, grass: 0.2, seed: 8 });
    });

  },
};
