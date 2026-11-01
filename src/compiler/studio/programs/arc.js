// BrickedUp M3 benchmark program 'arc' (studio engine). Source: studio/models/arch-arc-de-triomphe.js (Brick Studio gallery, agent-designed),
// converted to the compiler's studio program module format: module.exports = { key, title, design(B, Math) }.
// Arc de Triomphe (Paris, 1806-1836), hero framing after the Wange 5223 study (docs/set-study/SYNTHESIS.md).
// Scale: 1 stud = 1 m, 1 plate = 0.4 m. The arch is 45 x 22 m and 50 m tall: the 29 m central vault through the
// long faces and the 18.7 m transverse arches through the short ones, the rusticated plinth, the four sculpted groups
// on their pedestals, the bas-relief panels set one stud back in framed recesses (printed relief bricks), the winged
// Victories in the spandrels, the projecting impost courses, the great relief frieze under the projecting cornice,
// the attic with its shields and lit museum slots, the roof terrace; the Tomb of the Unknown Soldier with its eternal
// flame under the vault. The arch now fills its island: the granite platform ringed by bronze bollards and chains,
// candelabra lamps, a strip of the cobbled Étoile in front with traffic, plane trees and flower beds at the corners.
module.exports = {
  key: 'arc', studio_id: 'arc-de-triomphe', section: 'architecture',
  title: 'Arc de Triomphe',
  description: "Napoleon's triumphal arch filling its island: the great vault and the transverse arches, the four sculpted groups, recessed relief panels, the relief frieze under the projecting cornice and the shielded attic, the eternal flame, bollards and chains, lamps, plane trees and a strip of the cobbled Étoile with traffic.",
  design: function (B, Math) {
    B.title('Arc de Triomphe');
    B.description("Paris, 1806-1836. The Arc de Triomphe de l'Étoile at 1:100, framed like a landmark set: honey-stone piers with a rusticated plinth, the central vault and transverse arches with white archivolts, the four sculpted groups on their pedestals, bas-relief panels in framed recesses, the winged Victories, projecting impost courses, the great relief frieze under a double cornice, the attic with its shields and lit museum slots, the terrace railing, and the Tomb of the Unknown Soldier with its eternal flame; around it the granite island with bronze bollards and chains, candelabra lamps and visitors, plane trees and flower beds, and a strip of the cobbled Étoile with cars.");
    B.view([0.62, 0.26, 1.3, 0.45]);
    B.studs(true);

    const STONE = 'warmtan', SHADE = 'darktan', TRIM = 'white', GOLD = 'pearlgold', G = 3;
    const X = 4, Z = 5, W = 44, D = 22;                       // arch footprint
    const CX = X + W / 2, CZ = Z + D / 2;
    const BW = 52, BD = 42;                                   // base
    const PW = 14, PD = 7;                                    // pier width (x) and depth (z)
    const SPRING = G + 53, R1 = 8;                             // central vault: 16 wide, crown at +73
    const TSPRING = G + 37, R2 = 4;                            // transverse arch: 8 wide, crown at +47

    // ---------------- Site: skirt, the island, a strip of the cobbled Étoile ----------------
    const RZ = 34;                                            // the road strip from z = 31
    B.sub('Base and the Étoile', () => {
      B.skirt(0, 0, BW, BD, { colour: 'darkgray', fill: false });
      B.box(1, 1, BW - 2, BD - 2, 0, G - 1, 'darkgray', { tag: 'ground' });
      // the cobbled roundabout: dark setts with lighter flecks, lane markings
      for (let x = 1; x < BW - 1; x++) for (let z = RZ; z < BD - 1; z++) B.box(x, z, 1, 1, G - 1, 1, (x * 7 + z * 3) % 11 === 0 ? 'lightgray' : 'darkgray', { tag: 'ground' });
      for (let x = 2; x < BW - 3; x += 5) B.part('tile 1x3', x, 37, G, 'white');
      // the island: granite kerb and the paved ground
      B.box(1, 1, BW - 2, RZ - 1, G - 1, 1, 'lightgray', { tag: 'ground' });
      B.kerb(1, 1, BW - 2, RZ - 1, G, { colour: 'darkgray', top: 'studs' });
      // stepped granite platform of the arch
      B.box(X - 2, Z - 3, W + 4, D + 6, G, 1, 'lightgray', { tag: 'ground' });
      B.box(X - 1, Z - 3, W + 2, D + 6, G + 1, 1, 'lightgray', { top: 'tile' });
      B.weather(1, 1, BW - 2, BD - 2, 0, G - 1, { colours: ['black'], density: 0.05, seed: 2 });
    });

    // ---------------- The piers and vaults ----------------
    const Y0 = 5;                                                         // arch rests on the platform
    const halfC = y => y < SPRING ? R1 : Math.sqrt(Math.max(0, R1 * R1 - ((y - SPRING + 0.5) / 2.5) ** 2));
    const halfT = y => y < TSPRING ? R2 : Math.sqrt(Math.max(0, R2 * R2 - ((y - TSPRING + 0.5) / 2.5) ** 2));
    const YF = G + 80;                                                    // frieze bottom
    B.sub('Piers and vaults', () => {
      B.box(X, Z, W, D, Y0, YF - Y0, STONE);
      B.walls(X, Z, W, D, Y0, YF - Y0, STONE, { style: 'masonry' });
      B.walls(X, Z, W, D, Y0, 9, SHADE, { style: 'masonry' });               // rusticated plinth course
      B.weather(X, Z, W, D, Y0, 9, { colours: ['tan'], density: 0.08, seed: 6 });
      for (let y = Y0; y < SPRING + 21; y++) {
        const h = Math.round(halfC(y)); if (h >= 1) B.clear(CX - h, Z, 2 * h, D, y, 1);
        const t = Math.round(halfT(y)); if (t >= 1) B.clear(X, CZ - t, W, 2 * t, y, 1);
      }
      // archivolts: a darker voussoir ring around each vault on the faces
      for (let y = SPRING - 2; y < SPRING + 23; y++) {
        const h = Math.round(halfC(y)), o = Math.round(Math.sqrt(Math.max(0, (R1 + 1.4) ** 2 - ((y - SPRING + 0.5) / 2.5) ** 2)));
        for (const z of [Z, Z + D - 1]) for (let x = CX - o; x < CX + o; x++) if (x < CX - h || x >= CX + h) B.paint(x, z, 1, 1, y, 1, 'white');
      }
      for (let y = TSPRING - 1; y < TSPRING + 13; y++) {
        const h = Math.round(halfT(y)), o = Math.round(Math.sqrt(Math.max(0, (R2 + 1.2) ** 2 - ((y - TSPRING + 0.5) / 2.5) ** 2)));
        for (const x of [X, X + W - 1]) for (let z = CZ - o; z < CZ + o; z++) if (z < CZ - h || z >= CZ + h) B.paint(x, z, 1, 1, y, 1, 'white');
      }
      // winged Victories in the spandrels of the great vault
      for (const z of [Z, Z + D - 1]) for (const s of [-1, 1]) {
        for (let k = 0; k < 4; k++) B.box(CX + s * (10 + k) - (s < 0 ? 1 : 0), z, 1, 1, SPRING + 9 + 2 * k, 6 - k, SHADE, { style: 'masonry' });
      }
      // bas-relief panels set one stud back in moulded frames, carved with printed relief bricks
      for (const [z, back, r] of [[Z, Z + 1, 2], [Z + D - 1, Z + D - 2, 0]]) for (const x of [X + 2, X + W - 12]) {
        B.box(x, z, 10, 1, SPRING + 2, 15, 'tan');
        B.clear(x + 1, z, 8, 1, SPRING + 4, 11);
        for (const dx of [1, 5]) for (const k of [0, 1, 2]) B.part('brick 1x4 relief', x + dx, back, SPRING + 5 + 3 * k, 'tan', r);
      }
      for (const [x, back, r] of [[X, X + 1, 3], [X + W - 1, X + W - 2, 1]]) {
        B.box(x, Z + 3, 1, D - 6, SPRING + 2, 15, 'tan');
        B.clear(x, Z + 5, 1, D - 10, SPRING + 4, 11);
        for (const dz of [5, 9, 13]) for (const k of [0, 1, 2]) B.part('brick 1x4 relief', back, Z + dz, SPRING + 5 + 3 * k, 'tan', r);
      }
    });

    // impost courses: projecting plates straddling each pier face (a stud on the wall, a stud out)
    function band(y, c, faces) {
      const piers = [[X, Z], [X + W - PW, Z], [X, Z + D - PD], [X + W - PW, Z + D - PD]];
      for (const [px, pz] of piers) {
        const north = pz === Z, west = px === X;
        if (faces.long) {                                                 // the long face, corners included
          const zz = north ? pz - 1 : pz + PD - 1;
          const x0 = west ? px - 1 : px, x1 = west ? px + PW : px + PW + 1;
          const L = x1 - x0; let a = 0;
          for (const s of L === 15 ? [8, 4, 3] : [8, 6]) { B.part('plate 2x' + s, x0 + a, zz, y, c); a += s; }
        }
        if (faces.short) {                                                // the short face between the corners
          const xx = west ? px - 1 : px + PW - 1;
          const z0 = north ? pz + (faces.long ? 1 : 0) : pz, L = PD - (faces.long ? 1 : 0);
          B.part('plate 2x' + (L === 6 ? 6 : 4), xx, z0 + (L === 7 ? 0 : 0), y, c, 1);
          if (L === 7) B.part('plate 2x3', xx, z0 + 4, y, c, 1);
        }
      }
    }
    B.sub('Impost courses', () => {
      band(SPRING, 'white', { long: true, short: true });
      band(TSPRING, 'white', { long: false, short: true });
      band(Y0 + 9, SHADE, { long: true, short: true });
    });

    // ---------------- The four sculpted groups ----------------
    B.sub('Sculpted groups', () => {
      const prof = [[18, 12], [18, 12], [27, 18], [27, 18], [33, 21], [33, 21], [21, 12], [21, 12]];
      for (const zz of [Z - 2, Z + D]) for (const x0 of [X + 3, X + W - 11]) {
        const out = zz < Z ? zz : zz + 1, inner = zz < Z ? zz + 1 : zz;
        B.box(x0 - 1, zz < Z ? Z - 3 : Z + D, 10, 3, Y0, 10, SHADE, { style: 'masonry' });        // pedestal
        B.box(x0 - 1, zz < Z ? Z - 3 : Z + D, 10, 3, Y0 + 10, 1, 'white');                        // pedestal cap
        prof.forEach(([hi, lo], i) => {
          B.box(x0 + i, inner, 1, 1, Y0 + 11, hi, SHADE);            // the rear figures and the winged genius
          B.box(x0 + i, out, 1, 1, Y0 + 11, lo, i < 4 ? 'white' : 'tan');                    // the figures stepping forward
        });
      }
    });

    // ---------------- Frieze, cornice and attic ----------------
    B.sub('Frieze and cornice', () => {
      B.box(X, Z, W, D, YF, 9, STONE);
      B.box(X, Z, W, 1, YF + 1, 7, SHADE, { style: 'masonry' }); B.box(X, Z + D - 1, W, 1, YF + 1, 7, SHADE, { style: 'masonry' });
      B.box(X, Z, 1, D, YF + 1, 7, SHADE, { style: 'masonry' }); B.box(X + W - 1, Z, 1, D, YF + 1, 7, SHADE, { style: 'masonry' });
      for (let a = 0; a < W; a += 4) { B.part('brick 1x4 relief', X + a, Z, YF + 3, 'tan', 2); B.part('brick 1x4 relief', X + a, Z + D - 1, YF + 3, 'tan', 0); }
      for (let a = 1; a + 4 <= D - 1; a += 4) { B.part('brick 1x4 relief', X, Z + a, YF + 3, 'tan', 3); B.part('brick 1x4 relief', X + W - 1, Z + a, YF + 3, 'tan', 1); }
      B.box(X + 1, Z + 1, W - 2, D - 2, YF + 9, 1, STONE);
      B.ledge(X, Z, W, D, YF + 9, 'white');
      B.box(X, Z, W, D, YF + 10, 1, STONE);
      B.ledge(X - 1, Z - 1, W + 2, D + 2, YF + 10, 'white');
    });
    const YA = YF + 11;
    B.sub('Attic with shields', () => {
      B.box(X, Z, W, D, YA, 26, STONE);
      B.walls(X, Z, W, D, YA, 26, STONE, { style: 'masonry' });
      B.box(X, Z, W, D, YA, 2, 'white');
      // thirty shields in niches around the attic
      for (let x = X + 2; x < X + W - 1; x += 4) for (const z of [Z, Z + D - 1]) { B.clear(x, z, 1, 1, YA + 11, 3); B.part('round brick 1x1', x, z, YA + 11, TRIM); }
      for (let z = Z + 3; z < Z + D - 2; z += 4) for (const x of [X, X + W - 1]) { B.clear(x, z, 1, 1, YA + 11, 3); B.part('round brick 1x1', x, z, YA + 11, TRIM); }
      B.recessWindows(X + W - 1, Z + 5, X + W - 1, Z + 16, YA + 17, { face: 'e', w: 1, h: 6, every: 4, offset: 0, back: 'transyellow' });
      B.box(X + 1, Z + 1, W - 2, D - 2, YA + 26, 1, STONE);
      B.ledge(X, Z, W, D, YA + 26, 'white');
    });
    B.sub('Roof terrace', () => {
      B.box(X, Z, W, D, YA + 27, 1, 'lightgray', { top: 'tile' });
      B.fence(X - 1, Z - 1, X + W, Z - 1, YA + 27, 'black'); B.fence(X - 1, Z + D, X + W, Z + D, YA + 27, 'black');
      B.fence(X - 1, Z, X - 1, Z + D - 1, YA + 27, 'black'); B.fence(X + W, Z, X + W, Z + D - 1, YA + 27, 'black');
      B.box(CX - 3, CZ - 2, 6, 4, YA + 27, 6, 'lightgray');                // stair kiosk
      B.box(CX - 3, CZ - 2, 6, 4, YA + 33, 1, 'lightgray', { top: 'tile' });
    });

    // ---------------- Tomb of the Unknown Soldier ----------------
    B.sub('Eternal flame', () => {
      B.part('tile 2x4', CX - 2, CZ - 1, Y0, 'darkgray');
      B.part('plate 2x2', CX - 1, CZ + 2, Y0, 'darkgray');
      B.part('round plate 1x1', CX - 1, CZ + 2, Y0 + 1, 'transorange');
      B.part('round tile 1x1', CX, CZ + 2, Y0 + 1, 'transred');
      B.part('round tile 1x1', CX - 1, CZ + 2, Y0 + 2, 'transyellow');
      for (const x of [CX - 4, CX + 3]) for (const z of [CZ - 3, CZ + 4]) { B.part('round brick 1x1', x, z, Y0, 'black'); B.part('finial', x, z, Y0 + 3, GOLD); }
    });


    // ---------------- Around the arch: bollards and chains, lamps, trees, flowers, people, traffic ----------------
    B.sub('Bollards and lamps', () => {
      B.chainFence(3, RZ - 2, 21, RZ - 2, G + 1, { every: 3, post: 'black', chain: 'black' });
      B.chainFence(30, RZ - 2, 48, RZ - 2, G + 1, { every: 3, post: 'black', chain: 'black' });
      for (const x of [2, 49]) B.chainFence(x, 2, x, 22, G, { every: 4, post: 'black', chain: 'black' });
      for (const [x, z] of [[23, 32], [28, 32], [2, 26], [49, 26], [8, 2], [43, 2]]) B.part('lamp', x, z, G, 'black');
      for (const [x, z] of [[1, 1], [50, 1]]) { B.part('post', x, z, G, 'darkgray'); B.part('plate 1x1 clip', x, z, G + 3, 'black'); B.part('lantern', x, z, G + 4, 'black', 0, { trim: GOLD }); B.part('finial', x, z, G + 8, GOLD); }
    });
    B.sub('Plane trees and flowers', () => {
      B.lollipop(10, 31, G + 1, { tiers: 2, colours: ['darkgreen', 'green'], top: 'brightgreen' }); B.lollipop(41, 31, G + 1, { tiers: 3, colours: ['green', 'brightgreen'], top: 'lime' });
      B.box(2, 30, 21, 3, G, 1, 'green', { tag: 'ground' }); B.box(29, 30, 21, 3, G, 1, 'green', { tag: 'ground' });
      B.meadow(2, 30, 21, 2, G + 1, { base: null, seed: 4, density: 0.5, colours: { red: 0.4, white: 0.35, blossompink: 0.25 } });
      B.meadow(29, 30, 21, 2, G + 1, { base: null, seed: 5, density: 0.5, colours: { white: 0.4, yellow: 0.3, red: 0.3 } });
      B.figures(X, Z - 3, W, D + 6, G + 2, { count: 5, seed: 3 });
      B.figures(23, 30, 6, 3, G, { count: 2, seed: 7 });
    });
    B.sub('Traffic on the Étoile', () => {
      for (const [x, z, c] of [[6, 35, 'red'], [22, 38, 'white'], [38, 35, 'blue'], [44, 38, 'yellow']]) {
        B.box(x, z, 4, 2, G, 1, 'black');
        B.box(x, z, 4, 2, G + 1, 2, c);
        B.box(x + 1, z, 2, 2, G + 3, 2, 'transblack');
        B.box(x + 1, z, 2, 2, G + 5, 1, c, { top: 'tile' });
      }
    }, { separate: false });
  },
};
