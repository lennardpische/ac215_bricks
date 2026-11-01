// BrickedUp M3 benchmark program 'giza' (studio engine). Source: studio/models/arch-giza-pyramids.js (Brick Studio gallery, agent-designed),
// converted to the compiler's studio program module format: module.exports = { key, title, design(B, Math) }.
// Pyramids of Giza and the Great Sphinx (Egypt, c. 2560 BC) in LEGO Architecture style.
// Scale: 1 stud = about 6.6 m. Khufu's 230 m base is 34 studs, Khafre (on higher ground, with the surviving
// limestone casing at its summit) 32 studs, Menkaure 16 studs with its red granite lower courses. The faces are
// real 45 degree slopes in mottled sandstone. Around them: the Queens' pyramids, the mastaba fields, Khafre's
// causeway down to the valley temple and the Great Sphinx in its quarried enclosure, camels, and the green
// Nile valley edge with palms.
module.exports = {
  key: 'giza', studio_id: 'giza-pyramids', section: 'architecture',
  title: 'Pyramids of Giza',
  description: 'The Giza plateau: Khufu, Khafre with its limestone cap and Menkaure with its granite courses, the Queens\' pyramids, mastaba fields, the causeway, the valley temple and the Great Sphinx.',
  design: function (B, Math) {
    B.title('Pyramids of Giza');
    B.view([Math.PI / 4, 0.42, 1.3, 0.2]);          // (arch8) closer
    B.description('Giza, c. 2560 BC. Khufu, Khafre and Menkaure in their diagonal line across the desert plateau, faced with real 45 degree slopes in weathered, mottled sandstone: Khafre keeps its pale limestone casing at the summit and Menkaure its red granite lower courses. The Queens\' pyramids, the mastaba tombs, Khafre\'s causeway, the valley temple and the Great Sphinx in its enclosure complete the plateau above the green Nile valley.');

    const SAND = 'tan', DUST = 'darktan', G = 4, W = 112, D = 80;
    // deterministic mottling
    const hash = (a, b, c) => { let h = (a * 73856093) ^ (b * 19349663) ^ (c * 83492791); h = (h ^ (h >>> 13)) * 1274126177; return ((h ^ (h >>> 16)) >>> 0) / 4294967296; };
    const mottle = (x, z, k) => { const r = hash(x, z, k); return r < 0.7 ? SAND : r < 0.96 ? DUST : 'mediumnougat'; };

    // Square pyramid of slopes, one stud in per brick course. colour(x, z, k) picks each piece.
    function pyramid(x, z, n, y, colour, fill) {
      for (let k = 0; ; k++) {
        const S = n - 2 * k, yy = y + 3 * k, x0 = x + k, z0 = z + k;
        if (S < 4) {
          if (S >= 2) for (let b = 0; b < S; b++) B.part('slope45 2x1 double', x0, z0 + b, yy, colour(x0, z0 + b, k), 1);
          return yy + 3;
        }
        B.part('slope45 corner', x0, z0, yy, colour(x0, z0, k), 2); B.part('slope45 corner', x0 + S - 2, z0, yy, colour(x0 + 1, z0, k), 1);
        B.part('slope45 corner', x0 + S - 2, z0 + S - 2, yy, colour(x0 + 2, z0, k), 0); B.part('slope45 corner', x0, z0 + S - 2, yy, colour(x0 + 3, z0, k), 3);
        // mostly 2x2 slopes so the mottling reads; stagger the joints course by course
        let a = 0; const len = S - 4;
        while (a < len) {
          const m = len - a, sz = (a + k) % 3 === 0 && m >= 2 ? 2 : 1, t = sz === 2 ? 'slope45 2x2' : 'slope45 2x1';
          B.part(t, x0 + 2 + a, z0, yy, colour(x0 + 2 + a, z0, k), 2); B.part(t, x0 + 2 + a, z0 + S - 2, yy, colour(x0 + 2 + a, z0 + 9, k), 0);
          B.part(t, x0, z0 + 2 + a, yy, colour(x0, z0 + 2 + a, k + 50), 3); B.part(t, x0 + S - 2, z0 + 2 + a, yy, colour(x0 + 9, z0 + 2 + a, k + 50), 1);
          a += sz;
        }
        if (S > 4) B.box(x0 + 2, z0 + 2, S - 4, S - 4, yy, 3, fill || DUST);
      }
    }
    function palm(x, z, y) {
      B.part('round plate 2x2', x, z, y, DUST);
      B.part('round brick 1x1', x, z, y + 1, 'reddishbrown'); B.part('round brick 1x1', x + 1, z + 1, y + 1, 'reddishbrown');
      B.part('round brick 1x1', x, z, y + 4, 'reddishbrown');
      B.part('leaves', x, z, y + 7, 'green');
    }
    function camel(x, z, y, back, lie) {
      // (animals) a B.animal camel (curved hump, thin legs) facing +x (or -x when back), same 1x3 footprint as before, with
      // a bright saddle rug as its blanket (Commons "Camels resting at the Pyramids of Giza.jpg"); lie: couched on the sand
      // with its legs folded, as the resting camels in that photo (animals4)
      const coat = (x + z) % 3 ? 'darktan' : 'tan';
      B.animal('camel', back ? x - 1 : x, z, y, { colour: coat, legs: coat, head: coat, turn: back ? 2 : 0, blanket: ['red', 'darkorange', 'magenta', 'darkred'][(x + z) % 4], pose: lie ? 'lying' : 'standing' });
    }

    // ---------- Base and desert plateau ----------
    B.sub('Base and plateau', () => {
      B.box(0, 0, W, D, 0, 2, 'black', { top: 'tile' });
      B.box(1, 1, W - 2, D - 2, 2, 1, 'darkgray', { top: 'tile' });
      B.box(2, 2, 96, D - 4, 3, 1, SAND, { tag: 'ground' });                   // the plateau (arch8: studded sand)
      for (let i = 0; i < 70; i++) {                                            // wind-blown darker sand and rock
        const x = 3 + Math.floor(hash(i, 1, 2) * 92), z = 3 + Math.floor(hash(i, 3, 4) * 72), w = 2 + Math.floor(hash(i, 5, 6) * 4);
        B.paint(x, z, w, 1, 3, 1, DUST);
      }
      B.box(98, 2, 5, D - 4, 3, 1, 'green', { tag: 'ground' });                 // the cultivated Nile valley
      B.box(103, 2, 7, D - 4, 3, 1, 'brightgreen', { tag: 'ground' });
      for (let z = 4; z < D - 4; z += 5) B.paint(104 + (z % 4), z, 2, 2, 3, 1, 'green');
      B.box(40, 77, 32, 2, 2, 1, 'darkgray');                                 // plain nameplate strip
      B.box(40, 77, 32, 2, 3, 1, 'black', { top: 'tile' });
      // Khafre's causeway: a paved ramp from its east face down to the valley temple
      for (let s = 1; s <= 20; s++) B.box(58 + s, 44 + Math.round(s * 0.7), 2, 2, G, 1, DUST, { top: 'tile' });
      // the modern road along the plateau edge
      B.box(2, 72, 96, 3, G, 1, 'darkgray', { top: 'tile' });
    });

    // ---------- The three pyramids ----------
    B.sub('Pyramid of Menkaure', () => {
      pyramid(10, 52, 16, G, (x, z, k) => k < 2 ? (hash(x, z, k) < 0.5 ? 'mediumnougat' : 'reddishbrown') : mottle(x, z, k));
    });
    B.sub('Pyramid of Khafre', () => {
      B.box(25, 21, 34, 34, G, 2, DUST, { top: 'tile' });                    // the higher bedrock it stands on
      pyramid(26, 22, 32, G + 2, (x, z, k) => k >= 11 ? (hash(x, z, k) < 0.75 ? 'white' : SAND) : mottle(x, z, k));
    });
    B.sub('Great Pyramid of Khufu', () => {
      pyramid(62, 3, 34, G, mottle);
    });
    B.sub('Queens\' pyramids', () => {
      for (const x of [74, 82, 90]) pyramid(x, 40, 6, G, mottle);
      for (const x of [8, 14, 20]) pyramid(x, 70 - 2, 4, G, mottle);
    });

    // ---------- Mastaba fields ----------
    B.sub('Mastaba tombs', () => {
      const field = (x0, z0, nx, nz) => {
        for (let i = 0; i < nx; i++) for (let j = 0; j < nz; j++) {
          const x = x0 + i * 5, z = z0 + j * 4;
          B.box(x, z, 4, 3, G, 2, hash(i, j, 7) < 0.5 ? DUST : SAND);
          B.box(x, z, 4, 3, G + 2, 1, hash(i, j, 8) < 0.5 ? SAND : DUST, { top: 'tile' });
        }
      };
      field(36, 3, 5, 4);                      // west field
    });

    // ---------- Valley temple and the Great Sphinx ----------
    B.sub('Valley temple', () => {
      B.box(79, 58, 10, 10, G, 6, DUST);
      B.box(79, 58, 10, 10, G + 6, 1, SAND, { top: 'tile' });
      for (const x of [81, 85]) B.box(x, 60, 2, 6, G + 6, 1, DUST, { top: 'tile' });
      B.box(83, 68, 2, 1, G, 3, 'darkbrown');
    });
    B.sub('Great Sphinx', () => {
      const sx = 80, sz = 49, y = G;
      // the walls of the quarried enclosure
      B.box(sx - 3, sz - 3, 3, 12, G, 3, DUST); B.box(sx + 14, sz - 3, 2, 12, G, 2, DUST);
      B.box(sx, sz - 3, 14, 2, G, 3, DUST); B.box(sx, sz + 7, 14, 2, G, 3, DUST);
      // lying body, facing east (+x)
      B.box(sx, sz + 1, 9, 4, y, 6, SAND, { top: 'tile' });
      B.box(sx, sz + 1, 3, 4, y + 6, 2, SAND, { top: 'tile' });            // haunches
      B.box(sx + 9, sz + 1, 4, 1, y, 3, SAND, { top: 'tile' });           // front paws
      B.box(sx + 9, sz + 4, 4, 1, y, 3, SAND, { top: 'tile' });
      B.box(sx + 7, sz + 1, 3, 4, y + 6, 3, SAND);                         // chest and shoulders
      B.box(sx + 7, sz + 1, 3, 4, y + 9, 6, SAND);          // nemes headdress
      for (const k of [10, 12]) B.paint(sx + 7, sz + 1, 3, 4, y + k, 1, DUST);  // its stripes
      B.box(sx + 10, sz + 2, 1, 2, y, 15, SAND);                           // chest and face
      B.part('tile 1x2', sx + 10, sz + 2, y + 15, SAND, 1);
      B.part('cheese', sx + 10, sz + 2, y + 13, 'darkbrown', 1);
      B.part('tile 1x2', sx + 7, sz + 2, y + 15, SAND, 1);
      B.part('slope45 2x1', sx + 5, sz + 1, y + 6, SAND, 3);             // back sloping to the haunches
      B.part('slope45 2x1', sx + 5, sz + 3, y + 6, SAND, 3);
    });

    // ---------- Palms, camels ----------
    B.sub('Palms and camels', () => {
      for (const [x, z] of [[99, 6], [100, 16], [99, 26], [101, 36], [99, 46], [100, 60], [99, 68], [106, 10], [107, 30], [106, 50], [107, 64], [92, 70]]) palm(x, z, G);
      camel(46, 66, G); camel(50, 67, G, false, true); camel(54, 66, G);
      camel(68, 62, G, true); camel(72, 64, G, true, true);
    });
    // (arch8) liveliness pass after Commons "Camels resting at the Pyramids of Giza.jpg": camel strings with bright saddle
    // rugs, tourists in groups at the pyramid bases, the Sphinx enclosure and the Panorama point, guides in white
    // galabiyas, tour coaches and cars on the plateau road, and field crops and clover along the Nile valley edge
    B.sub('Camel strings by the road', () => {
      camel(58, 69, G); camel(62, 70, G); camel(36, 69, G, true); camel(40, 70, G, true, true); camel(44, 69, G, true);
    });
    B.sub('Coaches and cars on the road', () => {
      for (const [x, c] of [[8, 'white'], [26, 'white'], [58, 'mediumazure'], [84, 'white']]) {
        B.part('brick 1x6', x, 73, G + 1, c); B.part('plate 1x6', x, 73, G + 4, 'transblack'); B.part('tile 1x6', x, 73, G + 5, c);
      }
      for (const [x, c] of [[18, 'red'], [40, 'white'], [48, 'blue'], [70, 'yellow'], [92, 'lightgray']]) { B.part('plate 1x2', x, 72, G + 1, c); B.part('tile 1x1', x, 72, G + 2, 'transblack'); }
    });
    B.sub('Fields by the Nile', () => {
      B.scatter(98, 2, 12, D - 4, G, { count: 110, minDist: 1.6, seed: 17, items: [{ part: 'leaves', colours: ['green', 'darkgreen'], weight: 3 }, { part: 'flower 2x2', colours: ['yellow', 'white'] }, { part: 'grass', colours: ['lime', 'green'] }] });
    });
    B.sub('Visitors', () => {
      const T = ['white', 'red', 'blue', 'yellow', 'mediumazure', 'coral', 'darkblue', 'lime', 'magenta', 'black'], H = ['lightnougat', 'nougat', 'mediumnougat', 'reddishbrown'];
      B.figures(40, 52, 40, 20, G, { count: 30, minDist: 2, seed: 81, colours: T, heads: H });           // round the Sphinx and the valley temple
      B.figures(8, 56, 34, 14, G, { count: 18, minDist: 2, seed: 82, colours: T, heads: H });            // the Panorama point
      B.figures(2, 2, 96, 70, G, { count: 40, minDist: 3, seed: 83, colours: T, heads: H });             // along the pyramid bases
      B.figures(2, 2, 96, 70, G, { count: 10, minDist: 3, seed: 84, colours: ['white', 'white', 'darkblue'], heads: ['reddishbrown', 'mediumnougat'] });   // guides
    });
  },
};
