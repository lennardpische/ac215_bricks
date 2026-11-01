// BrickedUp M3 benchmark program 'washington' (studio engine). Source: studio/models/arch-washington-monument.js (Brick Studio gallery, agent-designed),
// converted to the compiler's studio program module format: module.exports = { key, title, design(B, Math) }.
// Washington Monument (Washington, D.C., 1848-1884) in LEGO Architecture style.
// Scale: 1 stud = 1.05 m, 1 plate = 0.42 m (about 1:130). The 169 m marble obelisk is 16 studs square at
// its footing and tapers in three setbacks (dressed with cheese slopes) to 10 studs under the steep pyramidion
// and its aluminium tip. The shaft is laid in masonry-profile bricks, with a darker course marking the
// 1854 colour line where construction stopped for 25 years, and the small observation windows under the pyramidion. Around it the
// round granite plaza on its grassy knoll, the ring of 50 flags, the paths of the Mall, rows of elms and the
// east end of the Reflecting Pool.
module.exports = {
  key: 'washington', studio_id: 'washington-monument', section: 'architecture',
  title: 'Washington Monument',
  description: 'The marble obelisk laid in masonry bricks, tapering to its steep pyramidion and aluminium tip, with the 1854 colour line, on its knoll ringed by 50 flags beside the Mall and the Reflecting Pool.',
  design: function (B, Math) {
    B.title('Washington Monument');
    B.description('Washington, D.C., 1848-1884. The Washington Monument at about 1:130: the marble obelisk laid in masonry courses with the colour line where building paused in 1854, the observation windows, the steep pyramidion and aluminium tip, the granite plaza on its grassy knoll ringed by 50 flags, elms along the Mall and the Reflecting Pool.');
    B.view([Math.PI / 4.5, 0.22]);

    const W = 80, D = 100, CX = 40, CZ = 40;
    const MARBLE = 'white', LOWER = 'brightlightyellow', GRASS = 'green', GRANITE = 'lightgray';

    B.sub('Base and the Mall', () => {
      B.box(0, 0, W, D, 0, 1, 'black');
      B.box(0, 0, W, D, 1, 1, 'black', { top: 'tile' });
      B.box(1, 1, W - 2, D - 3, 2, 1, GRASS, { top: 'tile' });
      // Mall paths: the gravel walks east-west and north-south through the knoll
      B.box(1, CZ - 2, W - 2, 4, 2, 1, 'tan', { top: 'tile' });
      B.box(CX - 2, 1, 4, D - 3, 2, 1, 'tan', { top: 'tile' });
      // the Reflecting Pool (east end) with granite coping
      B.box(CX - 11, 74, 22, D - 77, 2, 1, GRANITE, { top: 'tile' });
      B.box(CX - 10, 75, 20, D - 79, 2, 1, 'mediumazure', { top: 'tile' });
      B.box(CX - 2, 71, 4, 3, 2, 1, 'tan', { top: 'tile' });
      B.box(CX - 14, D - 2, 28, 1, 1, 1, 'darkgray', { top: 'tile' });      // plain nameplate strip
    });

    B.sub('Knoll and plaza', () => {
      B.cylinder(CX, CZ, 27, 3, 1, GRASS);
      B.cylinder(CX, CZ, 24.5, 4, 1, GRASS);
      B.cylinder(CX, CZ, 21.5, 5, 1, GRASS, { top: 'tile' });
      B.cylinder(CX, CZ, 16, 6, 1, 'tan', { top: 'tile' });                   // walkway ring
      B.cylinder(CX, CZ, 14, 6, 1, GRANITE, { top: 'tile' });                 // the granite plaza
      B.cylinder(CX, CZ, 13, 7, 1, GRANITE, { top: 'tile' });
      // paths up the knoll on the axes
      for (const [x, z, w, d] of [[CX - 2, CZ + 16, 4, 12], [CX - 2, CZ - 28, 4, 12], [CX + 16, CZ - 2, 12, 4], [CX - 28, CZ - 2, 12, 4]]) {
        B.box(x, z, w, d, 3, 3, 'tan', { top: 'tile' });
      }
      // stone benches round the plaza
      for (let a = 0; a < 16; a++) {
        const t = (a + 0.5) / 16 * Math.PI * 2, x = Math.floor(CX + 17.5 * Math.cos(t)), z = Math.floor(CZ + 17.5 * Math.sin(t));
        if (Math.abs(x + 0.5 - CX) < 3 || Math.abs(z + 0.5 - CZ) < 3) continue;
        B.part('tile 1x1', x, z, 6, GRANITE);
      }
    });

    B.sub('The 50 flags', () => {
      const seen = new Set();
      for (let a = 0; a < 50; a++) {
        const t = (a + 0.5) / 50 * Math.PI * 2, x = Math.floor(CX + 23 * Math.cos(t)), z = Math.floor(CZ + 23 * Math.sin(t));
        if (seen.has(x + ',' + z)) continue; seen.add(x + ',' + z);
        B.part('round plate 1x1', x, z, 5, 'lightgray');
        B.part('bar 6', x, z, 6, 'white');
      }
    });

    // ---------------- The obelisk ----------------
    const stages = [[16, 102], [14, 102], [12, 102], [10, 60]];
    let y = 8, w0 = 18;
    B.sub('Footing', () => {
      B.box(CX - 9, CZ - 9, 18, 18, 7, 1, GRANITE);
      B.box(CX - 8, CZ - 8, 16, 16, 7, 1, MARBLE);
    });
    stages.forEach(([w, h], si) => {
      B.sub('Shaft stage ' + (si + 1), () => {
        const x = CX - w / 2, z = CZ - w / 2;
        // setback ledge from the stage below, dressed with cheese slopes
        if (si > 0) {
          for (let i = 0; i < w + 2; i++) {
            B.part('cheese', x - 1 + i, z - 1, y, MARBLE, 2); B.part('cheese', x - 1 + i, z + w, y, MARBLE, 0);
          }
          for (let j = 0; j < w; j++) { B.part('cheese', x - 1, z + j, y, MARBLE, 3); B.part('cheese', x + w, z + j, y, MARBLE, 1); }
        }
        const body = h - 3;
        B.walls(x, z, w, w, y, body, MARBLE, { style: 'masonry' });
        if (si === 0) B.paint(x, z, w, w, y + 108, 3, 'lightgray');             // the 1854 colour line
        B.box(x, z, w, w, y + body, 3, MARBLE);                                  // solid course carrying the next stage
        if (si === 3) {
          // two observation windows on every face just under the pyramidion
          const wy = y + body - 12;
          for (const off of [3, w - 4]) {
            B.part('brick 1x1 headlight', x + off, z + w - 1, wy, 'black', 0);
            B.part('brick 1x1 headlight', x + off, z, wy, 'black', 2);
            B.part('brick 1x1 headlight', x + w - 1, z + off, wy, 'black', 1);
            B.part('brick 1x1 headlight', x, z + off, wy, 'black', 3);
          }
        }
        y += h;
      });
    });
    B.sub('Pyramidion and aluminium tip', () => {
      let w = 10;
      for (const [nw, h] of [[8, 9], [6, 9], [4, 9], [2, 6]]) {
        const x = CX - nw / 2, z = CZ - nw / 2;
        for (let i = 0; i < nw + 2; i++) { B.part('cheese', x - 1 + i, z - 1, y, MARBLE, 2); B.part('cheese', x - 1 + i, z + nw, y, MARBLE, 0); }
        for (let j = 0; j < nw; j++) { B.part('cheese', x - 1, z + j, y, MARBLE, 3); B.part('cheese', x + nw, z + j, y, MARBLE, 1); }
        B.box(x, z, nw, nw, y, h, MARBLE);
        y += h; w = nw;
      }
      B.part('slope45 2x2 double', CX - 1, CZ - 1, y, 'silver');              // the aluminium capstone
    });

    B.sub('Elms along the Mall', () => {
      const spots = [];
      for (let z = 5; z < D - 8; z += 6) spots.push([4, z], [W - 6, z]);
      for (let x = 11; x < W - 8; x += 6) spots.push([x, 4]);
      for (let x = 10; x < W - 8; x += 7) spots.push([x, 68]);
      for (let z = 76; z < D - 6; z += 5) spots.push([CX - 16, z], [CX + 15, z], [CX - 22, z + 2], [CX + 21, z + 2]);
      for (const [x, z] of spots) {
        if (Math.hypot(x + 0.5 - CX, z + 0.5 - CZ) < 29 || Math.abs(x + 0.5 - CX) < 5 || Math.abs(z + 0.5 - CZ) < 5) continue;
        B.part('plate 2x2', x, z, 2, GRASS);
        B.tree(x, z, 3, { kind: 'round', color: (x + z) % 3 ? 'green' : 'darkgreen' });
      }
    });
  },
};
