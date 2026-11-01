// Brick Studio program (engine studio). Ported from studio/models/arch-hallgrimskirkja.js on 2026-11-01:
// only the registration changed (window.SHOWCASE.push -> module.exports, id -> key). Compile with
//   compiler pipeline --engine studio --buildings hallgrimskirkja
// Hallgrímskirkja (Reykjavík, 1945-86, Guðjón Samúelsson), the Lutheran church on Skólavörðuholt hill. Scale about
// 1 stud = 1 m in plan; the 74.5 m tower is about 194 plates. Plan from OpenStreetMap (relation 6184378): a facade
// about 49 m across, the stepped wings about 12 m deep, a nave about 20 m wide and 42 m long, and the half-round apse.
// The model is turned so that the facade faces south (+z), toward Skólavörðustígur and the camera.
// The signature: a pale grey concrete tower flanked by two wings of vertical basalt columns (Svartifoss) that step
// down symmetrically, each column alternately proud and recessed, so the wings read as a staircase of ribs. The tower
// has a lancet portal, a line of small square windows, plain round clock dials (no numerals) with a gold rim, a belfry
// of three lancets and a stepped spire with honeycomb niches and a cross. Behind: the nave with tall slender lancets
// between ribs, a dark grey 45 degree roof, a crow-stepped rear gable and the round apse under a pointed dome, ringed
// by a low ribbed ambulatory. In front: Hallgrímstorg with its chevron paving and Leif Erikson on his granite prow
// plinth, lawns with low planting, lamps, visitors, cars, and colourful corrugated-iron Reykjavík houses at the edges,
// clipped. No lettering anywhere.
module.exports = {
  key: 'hallgrimskirkja', studioId: 'hallgrimskirkja', section: 'architecture',
  title: 'Hallgrímskirkja',
  description: "Reykjavík's hilltop church: the pale concrete tower rising between stepped wings of basalt-column ribs, clock dials and lancet belfry under a honeycombed spire, the long nave with slender lancets and a dark roof, the round apse under its pointed dome, and Leif Erikson on his plinth in the plaza, with colourful corrugated-iron houses at the edges.",
  design: function (B, Math) {
    B.title('Hallgrímskirkja');
    B.description("Reykjavík, 1945 to 1986, by Guðjón Samúelsson, on Skólavörðuholt hill. The 74.5 m concrete tower rises between two wings of vertical ribs that step down like the basalt columns of Svartifoss. It has a lancet portal, a line of small windows, plain clock dials, a belfry of three lancets and a stepped, honeycombed spire. Behind it run the nave, with slender lancets, a dark roof and a crow-stepped gable, and the round apse under its pointed dome. In front, Leif Erikson stands on his granite plinth on Hallgrímstorg, with lawns, lamps, visitors, cars and colourful corrugated-iron houses at the edges.");
    B.view([-0.14, 0.17, 1.1, 0.5], { fit: 'box' });
    B.studs(true);
    const W = 80, D = 112;
    const SH = 'lightgray', GROOVE = 'darkgray', HI = 'white', ROOF = 'darkgray', GOLD = 'pearlgold', GRANITE = 'nougat';
    const HS = 132;                                   // tower shaft height (plates)
    const G = B.skirt(0, 0, W, D, { colour: 'darkgray', ground: 'lightgray' });
    const tileBox = (x, z, w, d, c) => B.box(x, z, w, d, G - 1, 1, c, { top: 'tile', keepTile: true, tag: 'ground' });
    const paintG = (x, z, w, d, c) => B.paint(x, z, w, d, G - 1, 1, c);

    // ---------------- ground: Hallgrímstorg, lawns, streets ----------------
    const CARS = [[68, 22, 'z'], [71, 22, 'z'], [74, 22, 'z'], [68, 34, 'z'], [74, 34, 'z'], [71, 46, 'z'], [6, 99, 'x'], [58, 101, 'x'], [24, 99, 'x']];
    B.sub('Hallgrímstorg and lawns', () => {
      // west lawn, back lawn, east lawn strip and the parking lot
      paintG(1, 1, 22, 97, 'green');
      paintG(1, 1, 78, 5, 'green');
      paintG(58, 1, 21, 97, 'green');
      paintG(66, 18, 13, 40, 'darkgray');
      // the plaza: dark grey paving with pale chevrons pointing at the portal
      tileBox(14, 76, 52, 21, GROOVE);
      for (let x = 14; x < 66; x++) for (let z = 76; z < 97; z++) {
        const v = (z + Math.floor(Math.abs(x + 0.5 - 40))) % 7;
        paintG(x, z, 1, 1, v === 0 ? HI : v === 1 ? SH : GROOVE);
      }
      // studded spots on the tiled plaza for the lamps and benches
      for (const [x, z] of [[20, 77], [20, 95], [59, 77], [59, 95], [30, 96], [49, 96]]) B.box(x, z, 1, 1, G - 1, 1, GROOVE, { tag: 'ground' });
      for (const [x, z] of [[24, 80], [53, 80], [24, 90], [53, 90]]) B.box(x, z, 3, 1, G - 1, 1, GROOVE, { tag: 'ground' });
      for (let x = 15; x < 66; x += 3) B.box(x, 96, 1, 1, G - 1, 1, GROOVE, { tag: 'ground' });
      // walk round the church
      paintG(23, 5, 35, 3, SH);
      // planting beds at the plaza sides
      paintG(14, 78, 4, 18, 'green'); paintG(62, 78, 4, 18, 'green');
      // Eiríksgata / Frakkastígur across the front, Skólavörðustígur leading down toward the viewer
      paintG(1, 97, 78, 1, SH);
      tileBox(1, 98, 78, 5, 'black');
      for (let x = 3; x < 78; x += 5) tileBox(x, 100, 2, 1, HI);
      paintG(1, 103, 78, 1, SH);
      tileBox(34, 104, 12, 7, 'black');
      for (let z = 105; z < 111; z += 3) tileBox(39, z, 2, 1, HI);
      // studded spots for the parked cars
      CARS.forEach(([x, z, a]) => a === 'x' ? paintG(x, z, 4, 2, 'black') : paintG(x, z, 2, 4, 'darkgray'));
      CARS.forEach(([x, z, a]) => { if (z > 96) B.box(x, z, a === 'x' ? 4 : 2, a === 'x' ? 2 : 4, G - 1, 1, 'black', { tag: 'ground' }); });
      // round cobbled dais for the statue
      for (let i = 34; i < 47; i++) for (let j = 82; j < 95; j++) {
        const d = Math.hypot(i + 0.5 - 40, j + 0.5 - 88);
        if (d <= 5.2) B.box(i, j, 1, 1, G, 1, d > 4.3 ? GROOVE : SH, { tag: 'ground' });
      }
    });

    // ---------------- apse, ambulatory and pointed dome (built before the nave; the nave half is cleared) -------------
    const ACX = 40, ACZ = 18, AR = 10, AH = 54;
    B.sub('Apse and dome', () => {
      const ang = (i, j) => (Math.atan2(j + 0.5 - ACZ, i + 0.5 - ACX) + Math.PI) / Math.PI;   // 0..1 across the half circle
      // low ribbed ambulatory ring
      for (let i = ACX - 14; i <= ACX + 14; i++) for (let j = ACZ - 14; j < ACZ; j++) {
        const d = Math.hypot(i + 0.5 - ACX, j + 0.5 - ACZ);
        if (d <= AR || d > 13.2) continue;
        const t = ang(i, j) * 18, ft = t - Math.floor(t);
        B.box(i, j, 1, 1, G, 15, SH, { top: 'tile', keepTile: true });
        if (d > 12.2 && Math.abs(ft - 0.5) < 0.18) B.paint(i, j, 1, 1, G + 6, 3, 'black');
      }
      // the drum
      B.cylinder(ACX, ACZ, AR, G, AH, SH, { wall: 2 });
      for (let i = ACX - AR - 1; i <= ACX + AR; i++) for (let j = ACZ - AR - 1; j < ACZ; j++) {
        const d = Math.hypot(i + 0.5 - ACX, j + 0.5 - ACZ);
        if (d > AR || d <= AR - 1) continue;
        const s = ang(i, j) * 7, fs = s - Math.floor(s);
        if (Math.abs(fs - 0.5) < 0.12) {             // tall slender lancets with a dark reveal
          B.clear(i, j, 1, 1, G + 18, 30);
          const ii = Math.round(i + 0.5 - (i + 0.5 - ACX) / d * 1.2 - 0.5), jj = Math.round(j + 0.5 - (j + 0.5 - ACZ) / d * 1.2 - 0.5);
          B.paint(ii, jj, 1, 1, G + 18, 30, 'black');
        }
      }
      // proud ribs between the lancets, standing on the ambulatory roof
      for (let i = ACX - AR - 2; i <= ACX + AR + 1; i++) for (let j = ACZ - AR - 2; j < ACZ; j++) {
        const d = Math.hypot(i + 0.5 - ACX, j + 0.5 - ACZ);
        if (d <= AR || d > AR + 1) continue;
        const s = ang(i, j) * 7, fs = s - Math.floor(s);
        if (fs < 0.1 || fs > 0.9) B.box(i, j, 1, 1, G + 15, AH - 12, SH, { top: 'tile', keepTile: true });
      }
      B.cylinder(ACX, ACZ, AR + 0.7, G + AH, 1, SH);
      // pointed (ogival) dome
      const R = AR - 0.4, rho = 1.55 * R, HH = Math.sqrt(rho * rho - (rho - R) * (rho - R)), HP = Math.round(HH * 2.5);
      for (let k = 0; k < HP; k++) {
        const yy = k / 2.5, r = Math.sqrt(rho * rho - yy * yy) - (rho - R);
        if (r < 0.75) break;
        B.cylinder(ACX, ACZ, r, G + AH + 1 + k, 1, HI);
      }
      B.clear(ACX - 15, ACZ, 30, 15, G, AH + HP + 4);
    });

    // ---------------- nave ----------------
    const NX = 30, NZ = 18, NW = 20, ND = 44, EH = 45;
    B.sub('Nave', () => {
      B.walls(NX, NZ, NW, ND, G, EH, SH);
      // low side ranges continuing the column motif of the wings
      for (const [ax, px, gx] of [[NX - 4, NX - 5, NX - 4], [NX + NW, NX + NW + 4, NX + NW + 3]]) {
        B.box(ax, NZ + 2, 4, ND - 2, G, 21, GROOVE, { top: 'tile', keepTile: true });
        B.ribs(gx, NZ + 2, gx, NZ + ND - 1, G, 21, SH, { face: gx < NX ? 'w' : 'e', every: 2, tie: true });
      }
      // tall slender lancets between ribs on both long walls
      for (const [x, f] of [[NX, 'w'], [NX + NW - 1, 'e']]) {
        B.recessWindows(x, NZ + 2, x, NZ + ND - 3, G + 24, { face: f, w: 1, h: 18, every: 4, offset: 2, back: 'black' });
        B.ribs(x, NZ + 2, x, NZ + ND - 3, G + 21, 24, SH, { face: f, every: 4, offset: 0, tie: true, cap: false });
      }
      B.gable(NX - 1, NZ + 1, NW + 2, ND - 1, G + EH, ROOF, { axis: 'z' });
      // crow-stepped rear gable
      for (let x = NX; x < NX + NW; x++) {
        const d = Math.min(x - NX, NX + NW - 1 - x), top = EH + 6 * (Math.floor(d / 2) + 1) + 6;
        B.box(x, NZ, 1, 1, G + EH, top - EH, SH, { top: 'tile', keepTile: true });
      }
    });

    // ---------------- the tower ----------------
    const TX = 35, TZ = 66, TW = 10;
    B.sub('Tower shaft', () => {
      // link block between nave and tower
      B.box(TX, 62, TW, 4, G, 84, SH, { top: 'tile', keepTile: true });
      B.walls(TX, TZ, TW, TW, G, HS, SH);
      // lancet portal: two recessed orders with a stepped pointed head, stained glass over the door
      B.box(TX + 1, TZ + TW - 3, 8, 2, G, 66, SH);
      const F = TZ + TW - 1;
      B.clear(37, F, 6, 1, G, 57); B.clear(38, F, 4, 1, G + 57, 3); B.clear(39, F, 2, 1, G + 60, 3);
      B.clear(38, F - 1, 4, 1, G, 51); B.clear(39, F - 1, 2, 1, G + 51, 6);
      B.paint(38, F - 2, 4, 1, G, 18, 'black');
      B.paint(38, F - 2, 4, 1, G + 18, 1, SH);
      for (let y = G + 19; y < G + 51; y++) {
        const band = Math.floor((y - G - 19) / 4) % 2;
        B.paint(38, F - 2, 4, 1, y, 1, band ? 'darkblue' : 'mediumblue');
      }
      B.paint(39, F - 2, 2, 1, G + 51, 6, 'darkblue');
      for (let y = G + 26; y < G + 51; y += 8) B.paint(38, F - 2, 4, 1, y, 1, SH);
      // the line of small square windows up the front
      for (let y = G + 69; y < G + 115; y += 9) B.recessWindows(39, F, 40, F, y, { face: 's', w: 2, h: 6, back: 'darkblue' });
      // clock dials on all four faces, just under the belfry: plain printed dial, gold rim, no numerals
      const YC = G + 122;
      const dial = (x, z, r) => {
        // a black ring round a white face, the plain printed dial in the middle
        const along = r === 0 || r === 2;
        const px = (u, y, h, c) => along ? B.paint(x + u, z, 1, 1, y, h, c) : B.paint(x, z + u, 1, 1, y, h, c);
        px(-1, YC - 1, 8, 'black'); px(2, YC - 1, 8, 'black');
        for (const u of [0, 1]) { px(u, YC - 2, 1, 'black'); px(u, YC - 1, 1, HI); px(u, YC + 6, 1, HI); px(u, YC + 7, 1, 'black'); }
        B.part('brick 1x2x2 clock', x, z, YC, SH, r);
      };
      dial(39, F, 0); dial(39, TZ, 2); dial(TX + TW - 1, 70, 1); dial(TX, 70, 3);
      B.box(TX, TZ, TW, TW, G + HS, 1, SH);
    });

    const YB = G + HS + 2;
    B.sub('Belfry and spire', () => {
      B.ledge(TX, TZ, TW, TW, G + HS + 1, SH);
      B.walls(TX, TZ, TW, TW, YB, 12, SH);
      B.box(TX + 2, TZ + 2, TW - 4, TW - 4, G + HS + 1, 13, 'black');
      // three lancets on every face, the middle one taller, under arch heads (the side ones on the east and west
      // faces are plain, so no two arch heads meet at a corner)
      const faces = [['s', TZ + TW - 1], ['n', TZ], ['e', TX + TW - 1], ['w', TX]];
      for (const [f, line] of faces) for (const [a, h] of [[1, 6], [4, 9], [7, 6]]) {
        const u = (f === 's' || f === 'n') ? TX + a : TZ + a, arch = f === 's' || f === 'n' || a === 4;
        if (f === 's' || f === 'n') { B.clear(u, line, 2, 1, YB, h); if (arch) B.part('arch 1x4', u - 1, line, YB + h, SH, 0); }
        else { B.clear(line, u, 1, 2, YB, arch ? h : h + 2); if (arch) B.part('arch 1x4', line, u - 1, YB + h, SH, 1); }
      }
      B.box(TX, TZ, TW, TW, YB + 12, 1, SH);
      // tall stepped spire with honeycomb niches
      const SY = YB + 13;
      for (let k = 0; k < 5; k++) {
        const s = TW - 2 * k, x0 = TX + k, z0 = TZ + k, y = SY + 8 * k;
        B.box(x0, z0, s, s, y, 8, SH, { top: s === 2 ? 'tile' : 'studs', keepTile: true });
        if (s < 4) continue;
        // the rim left by the next tier gets outward cheese slopes, so the spire reads as a taper
        for (let i = 0; i < s; i++) {
          B.part('cheese', x0 + i, z0 + s - 1, y + 8, SH, 0); B.part('cheese', x0 + i, z0, y + 8, SH, 2);
          if (i > 0 && i < s - 1) { B.part('cheese', x0 + s - 1, z0 + i, y + 8, SH, 1); B.part('cheese', x0, z0 + i, y + 8, SH, 3); }
        }
        for (const [row, ph] of [[1, 0], [5, 1]]) for (let i = 1; i < s - 1; i++) {
          if ((i + k + ph) % 2) continue;
          for (const [cx, cz, bx, bz] of [[x0 + i, z0 + s - 1, x0 + i, z0 + s - 2], [x0 + i, z0, x0 + i, z0 + 1], [x0, z0 + i, x0 + 1, z0 + i], [x0 + s - 1, z0 + i, x0 + s - 2, z0 + i]]) {
            B.clear(cx, cz, 1, 1, y + row, 2);
            B.paint(bx, bz, 1, 1, y + row, 2, GROOVE);
          }
        }
      }
      const TY = SY + 40;
      B.part('cone 2x2', 39, 70, TY, SH);
      B.part('round brick 1x1', 39, 70, TY + 6, HI);
      B.part('plate 1x3', 38, 70, TY + 9, HI, 0);
      B.part('round brick 1x1', 39, 70, TY + 10, HI);
    });

    // ---------------- the basalt-column wings ----------------
    const FR = [0.9, 0.86, 0.8, 0.73, 0.65, 0.57, 0.49, 0.41, 0.33, 0.26, 0.21];
    const colH = i => i < FR.length ? Math.round(FR[i] * HS / 3) * 3 : 21;
    B.sub('Stepped wings', () => {
      for (let i = 0; i < 20; i++) {
        const proud = i % 2 === 0, h = colH(i);
        for (const x of [TX - 1 - i, TX + TW + i]) {
          B.box(x, proud ? 63 : 62, 1, 12, G, h, proud ? SH : GROOVE, { top: 'tile', keepTile: true });
        }
      }
    });

    // ---------------- Leif Erikson (drawn about 1.5x) ----------------
    B.sub('Leif Erikson statue', () => {
      B.box(37, 85, 6, 6, G + 1, 2, 'mediumnougat');
      B.box(38, 86, 4, 4, G + 3, 9, GRANITE);
      B.box(39, 86, 2, 4, G + 12, 3, GRANITE);
      B.box(39, 87, 2, 2, G + 15, 18, GRANITE);
      // the prow: slopes running up the front and back of the shaft
      for (const x of [39, 40]) { B.part('slope45 2x1', x, 89, G + 15, GRANITE, 0); B.part('slope45 2x1', x, 85, G + 15, GRANITE, 2); }
      B.part('plate 2x2', 39, 87, G + 33, 'mediumnougat');
      // the bronze figure in verdigris: mail coat, cloak, shoulders, head and helmet
      B.part('brick 2x2', 39, 87, G + 34, 'darkturquoise');
      B.part('brick 2x2', 39, 87, G + 37, 'darkturquoise');
      B.part('brick 2x2', 39, 87, G + 40, 'sandgreen');
      B.part('plate 2x2', 39, 87, G + 43, 'darkturquoise');
      B.part('round brick 1x1', 39, 88, G + 44, 'sandgreen');
      B.part('cone 1x1', 39, 88, G + 47, 'darkturquoise');
    });
    // ---------------- Reykjavík houses (corrugated iron, colourful roofs), clipped at the edges ----------------
    const house = (x, z, w, d, wall, roof, axis, h, face) => {
      B.walls(x, z, w, d, G, h, wall);
      B.paint(x, z, w, d, G, 2, 'darkgray');
      const lines = { e: [x + w - 1, z + 1, x + w - 1, z + d - 2], w: [x, z + 1, x, z + d - 2], s: [x + 1, z + d - 1, x + w - 2, z + d - 1], n: [x + 1, z, x + w - 2, z] };
      for (const f of face) {
        const [a, b, c, e] = lines[f];
        for (let y = G + 3; y + 6 <= G + h; y += 6) B.recessWindows(a, b, c, e, y, { face: f, w: 1, h: 6, every: 3, offset: 1, back: y === G + 9 && f === face[0] ? 'transyellow' : 'black', sill: HI, head: HI });
      }
      B.box(x, z, w, d, G + h, 1, HI);
      B.gable(x, z, w, d, G + h + 1, roof, { axis, wall });
    };
    B.sub('Reykjavík houses', () => {
      house(1, 76, 12, 8, 'yellow', 'red', 'x', 12, ['e', 's']);
      house(1, 86, 12, 10, HI, 'blue', 'x', 15, ['e', 's']);
      house(67, 76, 12, 8, 'mediumblue', 'red', 'x', 12, ['w', 's']);
      house(67, 86, 12, 10, 'lightgray', 'darkgreen', 'x', 15, ['w', 's']);
      house(22, 104, 10, 7, 'red', ROOF, 'z', 9, ['e', 'n']);
      house(1, 104, 10, 7, 'sandgreen', 'darkred', 'z', 15, ['n']);
      house(48, 104, 10, 7, HI, 'red', 'z', 9, ['w', 'n']);
      house(70, 104, 8, 7, 'darkred', 'darkgreen', 'z', 15, ['n']);
    });

    // ---------------- street life ----------------
    B.sub('Cars, lamps and stones', () => {
      const car = (x, z, a, c) => {
        if (a === 'x') {
          B.part('plate 2x4', x, z, G, 'black', 0); B.part('brick 2x4', x, z, G + 1, c, 0);
          B.part('brick 2x2', x + 1, z, G + 4, 'transblack', 0); B.part('plate 2x2', x + 1, z, G + 7, c, 0);
        } else {
          B.part('plate 2x4', x, z, G, 'black', 1); B.part('brick 2x4', x, z, G + 1, c, 1);
          B.part('brick 2x2', x, z + 1, G + 4, 'transblack', 0); B.part('plate 2x2', x, z + 1, G + 7, c, 0);
        }
      };
      CARS.forEach(([x, z, a], i) => car(x, z, a, ['darkred', 'white', 'darkblue', 'lightgray', 'black', 'red', 'white', 'darkgreen', 'blue'][i]));
      for (const [x, z] of [[20, 77], [20, 95], [59, 77], [59, 95], [30, 96], [49, 96], [24, 60], [55, 60], [24, 30], [55, 30], [65, 62], [14, 62], [33, 103], [46, 103], [28, 7], [52, 7], [8, 97], [20, 97], [60, 97], [72, 97], [64, 18], [64, 45], [21, 5], [58, 5]]) B.part('lamp', x, z, G, 'black');
      // bollards along the plaza front and the kerbs of Skólavörðustígur
      for (let x = 15; x < 66; x += 3) if ((x < 33 || x > 46) && x !== 30 && x !== 49) B.part('post', x, 96, G, 'darkgray');
      for (let z = 104; z < 111; z += 3) { B.part('post', 33, z, G, 'darkgray'); B.part('post', 46, z, G, 'darkgray'); }
      // benches on the plaza
      for (const [x, z] of [[24, 80], [53, 80], [24, 90], [53, 90]]) {
        B.part('brick 1x1', x, z, G, 'darkgray'); B.part('brick 1x1', x + 2, z, G, 'darkgray');
        B.part('plate 1x3', x, z, G + 3, 'reddishbrown'); B.part('tile 1x3', x, z, G + 4, 'reddishbrown');
      }
      // bikes by the east lawn
      for (let k = 0; k < 5; k++) B.bike(66 + 2 * k, 58, G, { turn: 1, colour: ['red', 'blue', 'black', 'white', 'yellow'][k] });
      // rows of low stone blocks on the west lawn, as in the photos
      for (let x = 3; x < 13; x += 3) for (let z = 62; z < 95; z += 4) B.part('brick 1x1', x, z, G, 'darkgray');
    });
    B.sub('Trees and planting', () => {
      for (const [x, z] of [[5, 10], [12, 20], [5, 30], [12, 40], [5, 50], [17, 12], [62, 10], [15, 107], [64, 107], [70, 8], [76, 14], [17, 45], [17, 28], [10, 58], [19, 58], [62, 24], [62, 40], [62, 52], [76, 56]]) B.lollipop(x, z, G, { sturdy: 'slim', tiers: 2, leaf: false, colours: ['green', 'darkgreen'] });
      B.featureTree(8, 2, G, { palette: 'summer', size: 3, sturdy: 'mottled', seed: 3 });
      B.featureTree(70, 66, G, { palette: "autumn", size: 4, sturdy: "mottled", seed: 2 });
      B.meadow(14, 78, 4, 18, G, { base: null, big: true, full: true, seed: 4, colours: { red: 0.3, white: 0.3, yellow: 0.4 } });
      B.meadow(62, 78, 4, 18, G, { base: null, big: true, full: true, seed: 6, colours: { blossompink: 0.4, white: 0.3, yellow: 0.3 } });
      B.meadow(1, 1, 22, 58, G, { base: null, big: true, density: 0.25, seed: 8, colours: { white: 0.5, yellow: 0.3, blossompink: 0.2 } });
      B.meadow(58, 1, 21, 16, G, { base: null, big: true, density: 0.25, seed: 9, colours: { white: 0.5, yellow: 0.5 } });
    }, { separate: false });
    B.sub('Visitors', () => {
      B.figures(20, 76, 40, 21, G, { count: 34, seed: 3, sample: 'valid' });
      B.figures(23, 5, 35, 3, G, { count: 4, seed: 9, sample: 'valid' });
      B.figures(1, 97, 78, 1, G, { count: 5, seed: 11, sample: 'valid' });
      B.figures(1, 60, 22, 36, G, { count: 10, seed: 5, sample: 'valid' });
      B.figures(1, 8, 22, 50, G, { count: 8, seed: 15, sample: 'valid' });
      B.figures(58, 8, 21, 50, G, { count: 10, seed: 17, sample: 'valid' });
      B.figures(12, 104, 58, 7, G, { count: 10, seed: 7, sample: 'valid' });
      B.figures(66, 18, 13, 40, G, { count: 6, seed: 19, sample: 'valid' });
    });
    B.hero(14, 7, 52, 70);
  },
};
