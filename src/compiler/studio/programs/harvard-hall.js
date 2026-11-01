// Brick Studio program (engine studio). Ported from studio/models/uni-harvard-hall.js on 2026-11-01:
// only the registration changed (window.SHOWCASE.push -> module.exports, id -> key). Compile with
//   compiler pipeline --engine studio --buildings harvard-hall
// Harvard Hall, Harvard Yard (Thomas Dawes, 1766; altered 1842, enlarged 1870). Georgian red brick on a brownstone
// basement: the pedimented three-bay centre pavilion with its oculus and twin entrance stairs, the 1870 one-storey
// arcade of tall arched windows between brick pilasters under a white cornice and balustraded terrace, the two-storey
// main block with a slate gable roof, pedimented end gables with a chimney on each, and the white cupola (square clock
// stage, octagonal arcaded belfry, lead dome and gilt finial). Checked against Wikimedia Commons photos (Daderot 2011,
// ajay_suresh 2025, Mariordo 2011). Scale: 1 stud = 0.5 m, 1 plate = 0.2 m (about 1:62); the cupola is drawn about
// 1.3x tall so it reads over the elms.
// Setting traced from OpenStreetMap around 42.3748 N, 71.1183 W with the Yard grid turned 13 degrees so the
// buildings square up: north is up-left. Harvard Hall faces south onto the path from Johnston Gate; Massachusetts
// Avenue and its brick sidewalk run down the west edge with the Yard fence, Johnston Gate and the small side gate;
// the south ends of Hollis Hall (right) and Lionel Hall (left) close the back; the Yard's elms and paths are from the map.
// Life: the Yard elms with full canopies, students, clusters of the red Adirondack chairs, black lamp posts,
// hoop bike racks, planting beds along the arcade and ghost bricks in two tones on the walls.
module.exports = {
  key: 'harvard-hall', studioId: 'uni-harvard-hall', section: 'harvard',
  title: 'Harvard Hall',
  description: 'Harvard Hall (1766) in the Old Yard: the pedimented centre pavilion with its twin stairs, the arcade of tall arched windows between pilasters under the white balustraded terrace, the slate gable roof and white cupola, with Johnston Gate, the Yard fence, Massachusetts Avenue, the elms, students, red Adirondack chairs and bike racks laid out from the map.',
  design: function (B, Math) {
    B.title('Harvard Hall');
    B.description('Harvard Yard, 1766. Harvard Hall at about 1:62, set in the Old Yard as the map has it: red brick on a brownstone basement, the three-bay pavilion with its pediment, oculus and twin entrance stairs, the 1870 arcade of tall arched windows between pilasters under a white cornice and balustraded terrace, the slate gable roof with pedimented ends and chimneys, and the white cupola with its clock, arcaded belfry, lead dome and gilt finial. Around it: Johnston Gate, the Yard fence and Massachusetts Avenue on the west, the ends of Hollis and Lionel Halls, the Yard elms, students on the paths, the red Adirondack chairs, lamp posts and bike racks.');
    B.view([0.5, 0.5, 1.45, 0.3]);

    // ---------- shared helpers ----------
    const L2 = [16, 12, 10, 8, 6, 4, 3, 2], L1 = [12, 10, 8, 6, 4, 3, 2, 1];
    // one layer of real plates over a rectangle (2-deep rows along the long side)
    function rect(x, z, w, d, y, c, kind) {
      if (w <= 0 || d <= 0) return;
      kind = kind || 'plate';
      const alongX = w >= d, len = alongX ? w : d, dep = alongX ? d : w;
      const rows = [];
      for (let j = 0; j < Math.floor(dep / 2); j++) rows.push(2);
      if (dep % 2) rows.splice(Math.floor(rows.length / 2), 0, 1);
      let j = 0;
      for (const dd of rows) {
        let a = 0;
        while (a < len) {
          const n = len - a;
          const list = kind === 'tile' ? (dd === 2 ? [6, 4, 3, 2] : [8, 6, 4, 3, 2, 1]) : (dd === 2 ? L2 : L1);
          const L = list.find(v => v <= n && n - v !== 1) || list.find(v => v <= n) || 1;
          const name = L === 1 ? (dd === 2 ? kind + ' 1x2' : kind + ' 1x1') : kind + ' ' + dd + 'x' + L;
          const rot = (L === 1) === alongX ? 1 : 0;
          B.part(name, alongX ? x + a : x + j, alongX ? z + j : z + a, y, c, dd === 1 && L === 1 ? 0 : rot);
          a += L;
        }
        j += dd;
      }
    }
    // ground from a raster: rows of chars; legend[ch] = [colour, tileTop]; merges equal runs across rows
    function groundRaster(ROWS, legend, x0, z0, y) {
      const open = new Map();   // key "a,b,ch" -> [zStart]
      const flush = (k, zEnd) => { const [a, b, ch] = k.split(','); const zs = open.get(k); const L = legend[ch];
        if (L) B.box(x0 + +a, z0 + zs, +b - +a, zEnd - zs, y, 1, L[0], L[1] ? { top: 'tile', tag: 'ground' } : { tag: 'ground' }); open.delete(k); };
      for (let z = 0; z <= ROWS.length; z++) {
        const row = ROWS[z] || '', runs = new Set();
        let x = 0;
        while (x < row.length) { let e = x + 1; while (e < row.length && row[e] === row[x]) e++; runs.add(x + ',' + e + ',' + row[x]); x = e; }
        for (const k of [...open.keys()]) if (!runs.has(k)) flush(k, z);
        for (const k of runs) if (!open.has(k)) open.set(k, z);
      }
    }
    // park bench (facing: 'z' = seat along x)
    function bench(x, z, y, facing, c) {
      c = c || 'reddishbrown';
      if (facing === 'z') { B.part('plate 1x1', x, z, y, 'black'); B.part('plate 1x1', x + 2, z, y, 'black'); B.part('tile 1x3', x, z, y + 1, c); }
      else { B.part('plate 1x1', x, z, y, 'black'); B.part('plate 1x1', x, z + 2, y, 'black'); B.part('tile 1x3', x, z, y + 1, c, 1); }
    }
    // ---------- end helpers ----------
    const BRICK = 'reddishbrown', GHOST = ['darkbrown', 'darkbrown', 'darkred'], TRIM = 'white', STONE = 'darkbrown', SLATE = 'darkgray';
    const WIN = 'white', GLASS = 'transblack';
    const PATH = 'lightgray', WALK = 'reddishbrown', ROAD = 'darkgray', GRASS = 'green';
    const Y = 3;                                                     // top of the ground layer
    const ROWS = [
      'rrrrrrrrrrrrrrssgggggbbbbbbbbbbbbbbbbbggggsssssssssssssssssssssssssssssssgggggggggggggggggggsssssgbbbbbbbbbbbbbbbbbbbbbbbbbb',
      'rrrrrrrrrrrrrrssgggggbbbbbbbbbbbbbbbbbggggssssssssssssssssssssssssssssssssssgggggggggggggggggssssgbbbbbbbbbbbbbbbbbbbbbbbbbb',
      'rrrrrrrrrrrrrrssgggggbbbbbbbbbbbbbbbbbggggssssssssssssssssssssssssssssssssssssgggggggggggggggssssgbbbbbbbbbbbbbbbbbbbbbbbbbb',
      'rrrrrrrrrrrrrrssgggggbbbbbbbbbbbbbbbbbgggggggggggggggggggggggggggggsssssssssssssgggggggggggggssssgbbbbbbbbbbbbbbbbbbbbbbbbbb',
      'rrrrrrrrrrrrrrssgggggbbbbbbbbbbbbbbbbbgggggggggggggggggggggggggggggssssssssssssssssggggggggggssssgbbbbbbbbbbbbbbbbbbbbbbbbbb',
      'rrrrrrrrrrrrrrssgggggbbbbbbbbbbbbbbbbbgggggggggggggggggggggggggggggsssssggsssssssssssggggggggssssgbbbbbbbbbbbbbbbbbbbbbbbbbb',
      'rrrrrrrrrrrrrrssgggggbbbbbbbbbbbbbbbbbgggggggggggggggggggggggggggggsssssggggsssssssssssggggggssssgbbbbbbbbbbbbbbbbbbbbbbbbbb',
      'rrrrrrrrrrrrrrssgggggbbbbbbbbbbbbbbbbbgggggggggggggggggggggggggggggsssssgggggggsssssssssssgggsssssbbbbbbbbbbbbbbbbbbbbbbbbbb',
      'rrrrrrrrrrrrrrssgggggbbbbbbbbbbbbbbbbggggggggggggggggggggggggggggggsssssgggggggggsssssssssssgsssssbbbbbbbbbbbbbbbbbbbbbbbbbb',
      'rrrrrrrrrrrrrrrsgggggggggggggggggggggggggggggggggggggggggggggggggggsssssgggggggggggsssssssssssssssbbbbbbbbbbbbbbbbbbbbbbbbbb',
      'rrrrrrrrrrrrrrrsgggggggggggggggggggggggggggggggggggggggggggggggggggsssssggggggggggggggssssssssssssbbbbbbbbbbbbbbbbbbbbbbbbbb',
      'rrrrrrrrrrrrrrrsgggggggggggggggggggggggggggggggggggggggggggggggggggsssssggggggggggggggggssssssssssbbbbbbbbbbbbbbbbbbbbbbbbbb',
      'rrrrrrrrrrrrrrrssggggggggggggggggggggggggggggggggggggggggggggggggggsssssggggggggggggggggggsssssssssssssssggggggggggggggggggg',
      'rrrrrrrrrrrrrrrssggggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbsssssgggggggggggggggggg',
      'rrrrrrrrrrrrrrrssggggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbssssssggggggggggggggggg',
      'rrrrrrrrrrrrrrrssggggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgssssssgggggggggggggggg',
      'rrrrrrrrrrrrrrrssggggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggssssssggggggggggggggg',
      'rrrrrrrrrrrrrrrssgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgggssssssgggggggggggggg',
      'rrrrrrrrrrrrrrrssgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggssssssggggggggggggs',
      'rrrrrrrrrrrrrrrssgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgggggssssssggggggggggss',
      'rrrrrrrrrrrrrrrssgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggggssssssgggggggggss',
      'rrrrrrrrrrrrrrrssgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgggggggssssssgggggggsss',
      'rrrrrrrrrrrrrrrssgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggggggssssssgggggssss',
      'rrrrrrrrrrrrrrrssgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgggggggggssssssggggssss',
      'rrrrrrrrrrrrrrrssgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggggggggssssssggsssss',
      'rrrrrrrrrrrrrrrssgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgggggggggggssssssssssss',
      'rrrrrrrrrrrrrrrssgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggggggggggssssssssssg',
      'rrrrrrrrrrrrrrrssgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgggggggggggggssssssssgg',
      'rrrrrrrrrrrrrrrssgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggggggggggggsssssssgg',
      'rrrrrrrrrrrrrrrssgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggggggggggggssssssssg',
      'rrrrrrrrrrrrrrrrsgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgggggggggggggssssssssss',
      'rrrrrrrrrrrrrrrrsgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggggggggggsssssssssss',
      'rrrrrrrrrrrrrrrrsgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgggggggggggssssssgsssss',
      'rrrrrrrrrrrrrrrrsgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgggggggggggsssssggggsss',
      'rrrrrrrrrrrrrrrrsgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggggggggssssssgggggss',
      'rrrrrrrrrrrrrrrrsgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggggggggssssssgggggggs',
      'rrrrrrrrrrrrrrrrsgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgggggggggssssssggggggggg',
      'rrrrrrrrrrrrrrrrsgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggggggssssssgggggggggg',
      'rrrrrrrrrrrrrrrrsgggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgggggggssssssggggggggggg',
      'rrrrrrrrrrrrrrrrsgggggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggggssssssgggggggggggg',
      'rrrrrrrrrrrrrrrrsgggggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggggsssssggggggggggggg',
      'rrrrrrrrrrrrrrrrsgggggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgggggssssssggggggggggggg',
      'rrrrrrrrrrrrrrrrsgggggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggggssssssgggggggggggggg',
      'rrrrrrrrrrrrrrrrsgggggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgggssssssggggggggggggggg',
      'rrrrrrrrrrrrrrrrsgggggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbggssssssgggggggggggggggg',
      'rrrrrrrrrrrrrrrrsgggggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbgssssssggggggggggggggggg',
      'rrrrrrrrrrrrrrrrsgggggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbssssssgggggggggggggggggg',
      'rrrrrrrrrrrrrrrrsgggggggggggggggggbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbsssssggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrgggggggggggggggggggggggggggggggggggggggggbbbbbbbbbbbbbbbbbbbbbggggggggggggggggggggsssssgggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrgggggggggggggggggggggggggggggggggggggggggbbbbbbbbbbbbbbbbbbbbbgggggggggggggggggggssssssgggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrggggggggggggggggggggggggggggggggggggggggggggggggssssggggggggggggggggggggggggggggssssssgggssssssssssssssssss',
      'rrrrrrrrrrrrrrrrrgggggggggggggggggggggggggggggggggggsssssssssssssssssssssssgggggggggggggggggggggssssssssssssssssssssssssssss',
      'rrrrrrrrrrrrrrrrrggggggggggggggggggggggggggggggsssssssssssssssssssssssssssssssssssssssssgggggggsssssssssssssssssssssssssssss',
      'rrrrrrrrrrrrrrrrrggggggggggggggggggggggggggsssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssss',
      'rrrrrrrrrrrrrrrrrgggggggggggggggggggggggssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssgggggggggggggggg',
      'rrrrrrrrrrrrrrrrrggggggggggggggggggggssssssssssssssssssssssssgggggggggssssssssssssssssssssssssssssssssssgggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrsgggggggggggggssssssssssssssssssgggggggggggggggggggggggggggggggggsssssssssssssssssssggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrsgssssssssssssssssssssssssssggggggggggggggggggggggggggggggggggggggggggssssssssssssssssggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrsssssssssssssssssssssssssggggggggggggggggggggggggggggggggggggggggggggsssssssssgssssssssgggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrssssssssssssssssssssssgggggggggggggggggggggggggggggggggggggggggggggsssssssssgggggssssssssgggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrssssssssssssssssssgggggggggggggggggggggggggggggggggggggggggggggggsssssssssggggggggssssssssggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrsssssssggggggggggggggggggggggggggggggggggggggggggggggggggggggggsssssssssggggggggggggssssssssggggggggggggggg',
      'rrrrrrrrrrrrrrrrrsggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggsssssssssgggggggggggggggssssssssgggggggggggggg',
      'rrrrrrrrrrrrrrrrrsgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggsssssssssggggggggggggggggggssssssssgggggggggggg',
      'rrrrrrrrrrrrrrrrrsgggggggggggggggggggggggggggggggggggggggggggggggggggggggggsssssssssgggggggggggggggggggggssssssssggggggggggg',
      'rrrrrrrrrrrrrrrrrsgggggggggggggggggggggggggggggggggggggggggggggggggggggggsssssssssgggggggggggggggggggggggggssssssssggggggggg',
      'rrrrrrrrrrrrrrrrrsgggggggggggggggggggggggggggggggggggggggggggggggggggggsssssssssggggggggggggggggggggggggggggssssssssgggggggg',
      'rrrrrrrrrrrrrrrrrrggggggggggggggggggggggggggggggggggggggggggggggggggggsssssssssgggggggggggggggggggggggggggggggssssssssgggggg',
      'rrrrrrrrrrrrrrrrrrggggggggggggggggggggggggggggggggggggggggggggggggggsssssssssggggggggggggggggggggggggggggggggggssssssssggggg',
      'rrrrrrrrrrrrrrrrrrggggggggggggggggggggggggggggggggggggggggggggggggsssssssssggggggggggggggggggggggggggggggggggggggsssssssgggg',
      'rrrrrrrrrrrrrrrrrrggggggggggggggggggggggggggggggggggggggggggggggsssssssssgggggggggggggggggggggggggggggggggggggggggssssssssgg',
      'rrrrrrrrrrrrrrrrrrgggggggggggggggggggggggggggggggggggggggggggggssssssssgggggggggggggggggggggggggggggggggggggggggggggsssssssg',
      'rrrrrrrrrrrrrrrrrrgggggggggggggggggggggggggggggggggggggggggggsssssssssggggggggggggggggggggggggggggggggggggggggggggssssssssss',
      'rrrrrrrrrrrrrrrrrrgggggggggggggggggggggggggggggggggggggggggsssssssssggggggggggggggggssssssssssssssssssssssssssssssssssssssss',
      'rrrrrrrrrrrrrrrrrrgggggggggggggggggggggggggggggggggsssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssss',
      'rrrrrrrrrrrrrrrrrrssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssss',
      'rrrrrrrrrrrrrrrrrrssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssss',
      'rrrrrrrrrrrrrrrrrrssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssgggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrsssssssssssssssssssssssssssssssssssssssssssssssggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrsssssssssssgggggggggggggggggggggssssssssgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrgggggggggggggggggggggggggggggggsssssssgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrgggggggggggggggggggggggggggggssssssssggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrggggggggggggggggggggggggggggsssssssggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrggggggggggggggggggggggggggssssssssgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrgggggggggggggggggggggggggssssssssggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrggggggggggggggggggggggggsssssssggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrrgggggggggggggggggggggssssssssgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrrggggggggggggggggggggsssssssgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrrggggggggggggggggggssssssssggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrrgggggggggggggggggssssssssgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrrggggggggggggggggsssssssgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrrggggggggggggggssssssssggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrrgggggggsssssssssssssggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrrsssssssssssssssssssssgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrrssssssssssssssssssssssssggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrrsssssssssssssssssssssssssssgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrrsssssssssssggssssssssssssssssgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggg',
      'rrrrrrrrrrrrrrrrrrrsggggggggggggssssggsssssssssssssggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggsss',
      'rrrrrrrrrrrrrrrrrrrgggggggggggggssssgggggsssssssssssssgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggsssssssssss',
      'rrrrrrrrrrrrrrrrrrrgggggggggggggssssggggggggsssssssssssssggggggggggggggggggggggggggggggggggsssssssssssssssssssssssssssssssss',
      'rrrrrrrrrrrrrrrrrrrgggggggggggggssssgggggggggggsssssssssssssgggggggsssssssssssssssssssssssssssssssssssssssssssssssssssssssss',
      'rrrrrrrrrrrrrrrrrrrgggggggggggggsssssggggggggggggsssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssss',
      'rrrrrrrrrrrrrrrrrrrgggggggggggggsssssgggggggggggggggssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssssgggggggg',
      'rrrrrrrrrrrrrrrrrrrgggggggggggggsssssggggggggggggggggggsssssssssssssssssssssssssssssssssssssssssssssggggggggggsssssggggggggg',
      'rrrrrrrrrrrrrrrrrrrgggggggggggggsssssgggggggggggggggggggggssssssssssssssssssggggggggggggggggggggggggggggggggggsssssggggggggg',
      'rrrrrrrrrrrrrrrrrrrsggggggggggggsssssgggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggggsssssggggggggg',
    ];
    const R = ROWS.map(r => r.split(''));
    const stamp = (x, z, w, d, ch) => { for (let j = z; j < z + d; j++) for (let i = x; i < x + w; i++) if (R[j] && R[j][i] !== undefined) R[j][i] = ch; };
    const at = (x, z) => (R[z] && R[z][x]) || 'g';

    // ---- structures claim their ground first ----
    stamp(32, 12, 70, 36, 'b');                                       // Harvard Hall (z 12..47)
    stamp(54, 48, 26, 5, 'b');                                        // pavilion front and the twin stairs
    stamp(32, 48, 22, 2, 'g'); stamp(80, 48, 22, 2, 'g');             // planting beds along the arcade
    stamp(18, 0, 5, 106, 'k');                                        // Yard fence strip
    for (let z = 0; z < 106; z++) for (let x = 0; x < 18; x++) if (R[z][x] === 's') R[z][x] = 'w';   // city sidewalk
    for (let z = 64; z <= 88; z++) for (let x = 18; x < 23; x++) R[z][x] = 's';                      // gate opening
    stamp(103, 26, 8, 8, 'S'); stamp(74, 7, 10, 4, 'S');              // bike-rack pads (studded paving)
    const TREES = [[89.5, 65.0], [44.9, 61.5], [121.7, 59.4], [122.3, 43.9], [73.9, 87.8], [56.2, 94.0], [110.3, 94.5],
      [118.8, 83.8], [94.2, 87.3], [26.5, 17.6], [11.5, 94.5], [11.5, 63.8], [28.7, 55.2], [110, 22], [40, 100], [86, 102]];
    for (const [tx, tz] of TREES) stamp(Math.floor(tx) - 1, Math.floor(tz) - 1, 2, 2, at(Math.floor(tx), Math.floor(tz)) === 'w' ? 'W' : at(Math.floor(tx), Math.floor(tz)) === 's' ? 'S' : 'g');
    const onGrass = (x, z) => at(x, z) === 'g';

    B.base(128, 112, 'black');
    // everything sits one plate of ground above the baseplate (the design's local y 2 is the baseplate top)
    B.sub('Base', () => {
      // Harvard crimson bevel round the edge, then a plate of ground under the border strip
      const edge = (len, fn) => { let a = 1; while (a < len - 1) { if (len - 1 - a >= 2) { fn(a, 2); a += 2; } else { fn(a, 1); a += 1; } } };
      edge(128, (a, n) => { B.part(n === 2 ? 'slope30 1x2' : 'cheese', a, 0, 0, 'darkred', 2); B.part(n === 2 ? 'slope30 1x2' : 'cheese', a, 111, 0, 'darkred', 0); });
      edge(112, (a, n) => { B.part(n === 2 ? 'slope30 1x2' : 'cheese', 127, a, 0, 'darkred', 1); B.part(n === 2 ? 'slope30 1x2' : 'cheese', 0, a, 0, 'darkred', 3); });
      for (const [x, z] of [[0, 0], [127, 0], [0, 111], [127, 111]]) B.part('plate 1x1', x, z, 0, 'darkred');
      B.box(1, 1, 1, 110, 0, 1, ROAD, { tag: 'ground' });
      B.box(2, 1, 16, 1, 0, 1, ROAD, { tag: 'ground' }); B.box(18, 1, 108, 1, 0, 1, GRASS, { tag: 'ground' });
      B.box(2, 108, 16, 3, 0, 1, ROAD, { tag: 'ground' }); B.box(18, 108, 109, 3, 0, 1, GRASS, { tag: 'ground' });
      B.box(126, 2, 1, 106, 0, 1, GRASS, { tag: 'ground' });
    });
    B.sub('Massachusetts Avenue and the Yard', () => B.at(2, -2, 2, () => {
      groundRaster(R.map(r => r.join('')), { g: [GRASS, false], s: [PATH, true], r: [ROAD, true], w: [WALK, true], W: [WALK, false],
        S: [PATH, false], b: ['darkgray', false], k: [GRASS, false] }, 0, 0, 2);
      // lane markings: dashed lane line, the bus-stop box and the crosswalk south of the gate
      for (let z = 0; z < 106; z++) {
        if (at(8, z) === 'r' && z % 6 < 3) B.paint(8, z, 1, 1, 2, 1, 'white');
        if (at(15, z) === 'r' && z >= 24 && z <= 38) B.paint(15, z, 1, 1, 2, 1, 'white');
      }
      for (let z = 97; z <= 104; z++) for (let x = 0; x < 17; x++) if (at(x, z) === 'r' && x % 2 === 0) B.paint(x, z, 1, 1, 2, 1, 'white');
    }));

    // ---- Harvard Hall ----
    const X0 = 33, X1 = 101, CX = 67;                                // footprint x 33..100, mirror axis 67 (x <-> 133 - x)
    const ZB = 13, MZF = 39, ZF = 47;                                // main block rows 13..39, arcade rows 40..47
    const PX0 = 56, PX1 = 78, PZF = 49;                              // centre pavilion x 56..77, rows 40..49
    const MAINTOP = Y + 55, PAVTOP = Y + 67;
    // a tall arched window set one stud into a wall: cleared opening, white sill, two sashes on the inside row, arch head
    function archWin(x, z, face, y0) {
      y0 = y0 || Y + 11;
      if (face === 's') {
        B.clear(x, z, 2, 1, y0, 18);
        B.part('plate 2x2', x, z - 1, y0 - 1, TRIM);
        B.window(x, z - 1, y0, 'z', { size: 3, color: WIN, glass: GLASS }); B.window(x, z - 1, y0 + 9, 'z', { size: 3, color: WIN, glass: GLASS });
        B.part('arch 1x4', x - 1, z, y0 + 18, TRIM);
      } else {                                                       // west face at x (inside is x + 1)
        B.clear(x, z, 1, 2, y0, 18);
        B.part('plate 2x2', x, z, y0 - 1, TRIM);
        B.window(x + 1, z, y0, 'x', { size: 3, color: WIN, glass: GLASS }); B.window(x + 1, z, y0 + 9, 'x', { size: 3, color: WIN, glass: GLASS });
        B.part('arch 1x4', x, z - 1, y0 + 18, TRIM, 1);
      }
    }
    // an upper sash window set one stud in, with a white cornice cap
    function upWin(x, z, y0) {
      B.clear(x, z, 2, 1, y0, 15);
      B.part('plate 2x2', x, z - 1, y0 - 1, TRIM);
      B.window(x, z - 1, y0, 'z', { size: 3, color: WIN, glass: GLASS }); B.window(x, z - 1, y0 + 9, 'z', { color: WIN, glass: GLASS });
      B.part('plate 1x4', x - 1, z, y0 + 15, TRIM);
    }
    B.sub('Harvard Hall: basement, main block and arcade walls', () => B.at(2, -2, 2, () => {
      // main block: brownstone basement, brick walls to the eaves
      B.box(X0, ZB, X1 - X0, MZF - ZB + 1, Y, 9, STONE, { hollow: true });
      B.box(X0, ZB, X1 - X0, MZF - ZB + 1, Y + 9, 46, BRICK, { hollow: true, style: 'masonry' });
      // the 1870 arcade in front, left and right of the pavilion
      B.symmetricX(CX, () => {
        B.box(X0, 40, PX0 - X0, 8, Y, 9, STONE, { hollow: true });
        B.box(X0, 40, PX0 - X0, 8, Y + 9, 25, BRICK, { hollow: true });
      });
      // pavilion
      B.box(PX0, 40, PX1 - PX0, PZF - 40 + 1, Y, 9, STONE, { hollow: true });
      B.box(PX0, 40, PX1 - PX0, PZF - 40 + 1, Y + 9, PAVTOP - Y - 9, BRICK, { hollow: true, style: 'masonry' });
      // two-tone brick: ghost bricks on every brick wall
      B.weather(X0, ZB, X1 - X0, MZF - ZB + 1, Y + 9, 46, { colours: GHOST, density: 0.03, seed: 3 });
      B.weather(X0, 40, X1 - X0, 8, Y + 9, 24, { colours: GHOST, density: 0.03, seed: 5 });
      B.weather(PX0, 40, PX1 - PX0, 10, Y + 9, PAVTOP - Y - 9, { colours: GHOST, density: 0.03, seed: 7 });
    }));
    B.sub('Harvard Hall: arched windows, pilasters and entrance', () => B.at(2, -2, 2, () => {
      B.symmetricX(CX, () => {
        // arcade front: four arched bays between pilasters, basement windows below
        for (const x of [35, 40, 45, 50]) { archWin(x, ZF, 's'); B.window(x, ZF, Y + 2, 'z', { color: WIN, glass: GLASS }); }
        // pilasters: a column of 1x2 bricks bonded through the wall, brownstone plinth, white capital under the frieze
        for (const x of [X0, 38, 43, 48, 53, PX0 - 1]) {
          for (let k = 0; k < 10; k++) B.part('brick 1x2', x, ZF, Y + 3 * k, k < 3 ? STONE : BRICK, 1);
          B.part('plate 1x2', x, ZF, Y + 30, BRICK, 1); B.part('plate 1x2', x, ZF, Y + 31, TRIM, 1);
          B.part('plate 1x2', x, ZF, Y + 32, TRIM, 1); B.part('plate 1x2', x, ZF, Y + 33, TRIM, 1);
        }
        // ends of the main block: four arched windows on the ground storey
        for (const z of [17, 23, 28, 34]) { archWin(X0, z, 'w'); B.window(X0, z, Y + 2, 'x', { color: WIN, glass: GLASS }); }
        // pavilion: arched windows either side of the door
        archWin(59, PZF, 's'); B.window(59, PZF, Y + 2, 'z', { color: WIN, glass: GLASS });
      });
      // brownstone plinths and white capitals on the pilasters, white frieze under the cornice, water table
      B.paint(X0, ZF, PX0 - X0, 2, Y + 32, 2, TRIM); B.paint(PX1, ZF, X1 - PX1, 2, Y + 32, 2, TRIM);
      B.paint(X0, ZF, PX0 - X0, 2, Y + 8, 1, TRIM); B.paint(PX1, ZF, X1 - PX1, 2, Y + 8, 1, TRIM);
      B.paint(PX0, PZF, PX1 - PX0, 1, Y + 8, 1, TRIM); B.paint(PX0, PZF, PX1 - PX0, 1, Y + 32, 2, TRIM);
      B.paint(X0, ZB, 1, MZF - ZB + 1, Y + 8, 1, TRIM); B.paint(X1 - 1, ZB, 1, MZF - ZB + 1, Y + 8, 1, TRIM);
      // entrance: door with fanlight, brownstone landing and twin flights, the basement door under the landing
      B.door(65, PZF, Y + 9, 'z', { color: TRIM, leaf: 'darkgreen' });
      B.part('arch 1x6', 64, PZF, Y + 27, TRIM);
      B.box(62, 50, 10, 3, Y, 8, STONE); B.box(62, 50, 10, 3, Y + 8, 1, 'lightgray', { top: 'tile' });
      B.symmetricX(CX, () => {
        [[60, 7], [58, 5], [56, 3], [54, 1]].forEach(([x, h]) => {
          if (h > 1) B.box(x, 50, 2, 3, Y, h - 1, STONE);
          B.box(x, 50, 2, 3, Y + h - 1, 1, 'lightgray', { top: 'tile' });
        });
      });
      B.paint(66, 52, 2, 1, Y, 6, 'black');
      // back (north) wall: plain sash windows, two storeys
      for (const x of [39, 45, 51, 57, 63, 69, 75, 81, 87, 93]) {
        B.window(x, ZB, Y + 13, 'z', { size: 3, color: WIN, glass: GLASS });
        B.window(x, ZB, Y + 38, 'z', { size: 3, color: WIN, glass: GLASS });
      }
    }));
    B.sub('Harvard Hall: terrace and upper storey', () => B.at(2, -2, 2, () => {
      B.symmetricX(CX, () => {
        // cornice and terrace deck over the arcade (one white plate layer projecting a stud at the front and end)
        rect(X0 - 1, 40, PX0 - X0 + 1, 9, Y + 34, TRIM);
        // balustrade: pedestals over the pilasters, spindles between, returning along the end
        for (const x of [X0, 38, 43, 48, 53]) { B.part('brick 1x2', x, ZF - 1, Y + 35, TRIM, 1); B.part('brick 1x2', x, ZF - 1, Y + 38, TRIM, 1); B.part('tile 1x2', x, ZF - 1, Y + 41, TRIM, 1); }
        for (const x of [34, 39, 44, 49]) B.part('fence spindled 1x4', x, ZF, Y + 35, TRIM);
        B.part('brick 1x2', 54, ZF, Y + 35, TRIM); B.part('brick 1x2', 54, ZF, Y + 38, TRIM); B.part('tile 1x2', 54, ZF, Y + 41, TRIM);
        B.part('fence spindled 1x4', X0, 42, Y + 35, TRIM, 1);
        B.part('brick 1x2', X0, 40, Y + 35, TRIM, 1); B.part('brick 1x2', X0, 40, Y + 38, TRIM, 1); B.part('tile 1x2', X0, 40, Y + 41, TRIM, 1);
        // upper storey windows above the terrace, and the pavilion's
        for (const x of [36, 41, 46, 51]) upWin(x, MZF, Y + 38);
        upWin(59, PZF, Y + 38);
      });
      upWin(66, PZF, Y + 38);
    }));
    // ---- roof: cornice, slate gable roof with pedimented ends, chimneys; the pavilion pediment ----
    // parts of the roof skip these areas (the pavilion's walls, the chimneys and the cupola base rise through them)
    const EXCL = [[PX0, PX1 - 1, 40, 50], [X0, X0 + 1, 24, 27], [X1 - 2, X1 - 1, 24, 27], [63, 70, 22, 29]];
    function segs(x0, x1, z0, z1) {
      let out = [[x0, x1]];
      for (const [ex0, ex1, ez0, ez1] of EXCL) {
        if (ez1 < z0 || ez0 > z1) continue;
        const nx = [];
        for (const [a, b] of out) { if (ex1 < a || ex0 > b) { nx.push([a, b]); continue; } if (ex0 > a) nx.push([a, ex0 - 1]); if (ex1 < b) nx.push([ex1 + 1, b]); }
        out = nx;
      }
      return out;
    }
    function slopeRow(x0, x1, z, y, r) {
      for (const [a, b] of segs(x0, x1, z, z)) { let x = a; while (x <= b) { if (b - x >= 1) { B.part('slope30 1x2', x, z, y, SLATE, r); x += 2; } else { B.part('cheese', x, z, y, SLATE, r); x += 1; } } }
    }
    // plates over rows z..z+d-1: full depth where nothing is excluded, row by row next to an exclusion
    function rectX(x0, x1, z, d, y, c, kind) {
      const full = segs(x0, x1, z, z + d - 1);
      for (const [a, b] of full) rect(a, z, b - a + 1, d, y, c, kind);
      if (d > 1) for (let j = z; j < z + d; j++) {
        for (const [a, b] of segs(x0, x1, j, j)) {
          // pieces of this row not already covered by a full-depth run
          let s = a;
          for (let x = a; x <= b + 1; x++) {
            const inFull = x <= b && full.some(([p, q]) => x >= p && x <= q);
            if (inFull || x > b) { if (x > s) rect(s, j, x - s, 1, y, c, kind); s = x + 1; }
          }
        }
      }
    }
    B.sub('Harvard Hall: slate roof, gables and chimneys', () => B.at(2, -2, 2, () => {
      // cornice / attic floor at the eaves (projecting one stud all round, stopping at the pavilion)
      // (a ring of plates straddling the wall tops, and two beams across the middle that carry the cupola)
      rect(X0 - 1, ZB - 1, 63 - X0 + 1, 2, MAINTOP, TRIM); rect(71, ZB - 1, X1 - 71 + 1, 2, MAINTOP, TRIM);
      rect(X0 - 1, ZB + 1, 2, 25, MAINTOP, TRIM); rect(X1 - 1, ZB + 1, 2, 25, MAINTOP, TRIM);
      rect(X0 - 1, 39, PX0 - X0 + 1, 2, MAINTOP, TRIM); rect(PX1, 39, X1 - PX1 + 1, 2, MAINTOP, TRIM);
      rect(PX0, 39, 63 - PX0, 1, MAINTOP, TRIM); rect(71, 39, PX1 - 71, 1, MAINTOP, TRIM);
      rect(63, ZB - 1, 8, 16, MAINTOP, TRIM); rect(63, 28, 8, 12, MAINTOP, TRIM);
      const RY = MAINTOP + 1;
      for (let k = 0; ; k++) {
        const za = ZB - 1 + k, zb = MZF + 1 - k, y = RY + 2 * k;
        if (za > zb) break;
        if (za === zb) { rectX(X0 - 1, X1, za, 1, y, SLATE, 'tile'); break; }
        slopeRow(X0, X1 - 1, za, y, 2); slopeRow(X0, X1 - 1, zb, y, 0);
        for (const [x, r] of [[X0 - 1, 0], [X1, 0]]) { void r; B.part('cheese', x, za, y, TRIM, 2); B.part('cheese', x, zb, y, TRIM, 0); }  // white raking cornice
        const n = zb - za - 1;
        if (n <= 0) break;
        if (n <= 4) { rectX(X0 - 1, X1, za + 1, n, y, SLATE); rectX(X0 - 1, X1, za + 1, n, y + 1, SLATE); }
        else {
          for (const yy of [y, y + 1]) { rectX(X0 - 1, X1, za + 1, 2, yy, SLATE); rectX(X0 - 1, X1, zb - 2, 2, yy, SLATE); }
          B.box(X0, za + 3, 1, n - 4, y, 2, BRICK); B.box(X1 - 1, za + 3, 1, n - 4, y, 2, BRICK);   // brick gable in the end walls
        }
      }
      // chimneys rising from the end gables
      B.symmetricX(CX, () => {
        B.box(X0, 24, 2, 4, RY, 45, BRICK);
        B.ledge(X0, 24, 2, 4, RY + 45, STONE);
        B.box(X0, 24, 2, 4, RY + 46, 2, BRICK, { top: 'tile' });
      });
      // pavilion: white cornice, then a slate pediment with a brick tympanum, white rakes and the oculus
      rect(PX0 - 1, 40, PX1 - PX0 + 2, PZF - 40 + 2, PAVTOP, TRIM);
      for (let k = 0; ; k++) {
        const xa = PX0 - 1 + k, xb = PX1 - k, yy = PAVTOP + 1 + 2 * k;
        if (xb < xa) break;
        if (xb - xa === 1) { for (let z = 40; z <= PZF; z += 2) B.part('tile 2x2', xa, z, yy, SLATE); B.part('tile 1x2', xa, PZF + 1, yy, TRIM, 0); break; }
        for (let z = 40; z < PZF; z += 2) { B.part('slope30 1x2', xa, z, yy, SLATE, 3); B.part('slope30 1x2', xb, z, yy, SLATE, 1); }
        B.part('cheese', xa, PZF + 1, yy, TRIM, 3); B.part('cheese', xb, PZF + 1, yy, TRIM, 1);
        B.box(xa + 1, 40, xb - xa - 1, 1, yy, 2, SLATE);
        B.box(xa + 1, 41, xb - xa - 1, PZF - 40 + 1, yy, 2, BRICK);                              // tympanum

      }
      // oculus with a white surround and cross glazing
      const oy = PAVTOP + 7;
      for (const [x, dy, c] of [[66, 0, TRIM], [67, 0, TRIM], [65, 2, TRIM], [66, 2, GLASS], [67, 2, GLASS], [68, 2, TRIM],
        [65, 4, TRIM], [66, 4, TRIM], [67, 4, TRIM], [68, 4, TRIM], [65, 6, TRIM], [66, 6, GLASS], [67, 6, GLASS], [68, 6, TRIM], [66, 8, TRIM], [67, 8, TRIM]])
        B.paint(x, PZF + 1, 1, 1, oy + dy, 2, c);
    }));
    B.sub('Cupola', () => B.at(2, -2, 2, () => {
      const cx = 67, cz = 26, RY = MAINTOP + 1;
      B.box(63, 22, 8, 8, RY, 38, TRIM, { hollow: true });          // square clock stage, rising through the roof
      const yC = RY + 38;                                            // top of the square stage (9 plates above the ridge)
      B.part('brick 1x2x2 clock', 66, 29, yC - 7, TRIM, 0); B.part('brick 1x2x2 clock', 66, 22, yC - 7, TRIM, 2);
      rect(62, 21, 10, 10, yC, TRIM);                                // cornice / belfry floor
      B.cylinder(cx, cz, 4.1, yC + 1, 18, TRIM, { hollow: true });   // octagonal belfry
      B.box(66, 25, 2, 2, yC + 1, 12, 'darkbrown');                  // bell frame
      B.part('round brick 2x2', 66, 25, yC + 13, 'darkgray');        // bell
      const yO = yC + 3;
      B.clear(66, 22, 2, 1, yO, 11); B.part('arch 1x4', 65, 22, yO + 11, TRIM);
      B.clear(66, 29, 2, 1, yO, 11); B.part('arch 1x4', 65, 29, yO + 11, TRIM);
      B.clear(63, 25, 1, 2, yO, 11); B.part('arch 1x4', 63, 24, yO + 11, TRIM, 1);
      B.clear(70, 25, 1, 2, yO, 11); B.part('arch 1x4', 70, 24, yO + 11, TRIM, 1);
      rect(62, 21, 10, 10, yC + 19, TRIM);                           // entablature
      B.cylinder(cx, cz, 4, yC + 20, 2, 'lightgray');                // drum, as wide as the dome's base ring
      B.dome(cx, cz, 3.8, yC + 22, 'lightgray');                     // lead dome
      B.part('dish 2x2', 66, 25, yC + 31, 'lightgray');              // hub: the ball and finial centre on the axis
      B.part('round brick 1x1', 66, 25, yC + 32, 'lightgray');
      B.part('finial', 66, 25, yC + 35, 'pearlgold');
    }));

    // ---- neighbours at the edges of the frame ----
    B.sub('Hollis Hall (south end) and Lionel Hall', () => B.at(2, -2, 2, () => {
      B.box(99, 0, 25, 12, Y, 66, BRICK, { hollow: true });
      B.paint(99, 11, 25, 1, Y, 3, STONE);
      for (let fl = 0; fl < 4; fl++) for (const x of [102, 108, 114, 120]) B.window(x, 11, Y + 6 + 15 * fl, 'z', { size: 3, color: WIN, glass: GLASS });
      B.weather(99, 0, 25, 12, Y, 66, { colours: GHOST, density: 0.03, seed: 17 });
      B.ledge(99, 0, 25, 12, Y + 66, TRIM);
      rect(100, 1, 23, 10, Y + 66, 'lightgray');
      B.gable(98, 0, 27, 13, Y + 67, SLATE, { axis: 'z', wall: BRICK });
      B.box(21, 0, 17, 9, Y, 36, BRICK, { hollow: true });
      for (const x of [23, 28, 33]) { B.window(x, 8, Y + 6, 'z', { size: 3, color: WIN, glass: GLASS }); B.window(x, 8, Y + 21, 'z', { size: 3, color: WIN, glass: GLASS }); }
      B.weather(21, 0, 17, 9, Y, 36, { colours: GHOST, density: 0.03, seed: 19 });
      B.ledge(21, 0, 17, 9, Y + 36, TRIM);
      rect(22, 1, 15, 7, Y + 36, 'lightgray');
      B.gable(20, 0, 19, 10, Y + 37, SLATE, { axis: 'x', wall: BRICK });
    }));
    B.sub('Johnston Gate and the Yard fence', () => B.at(2, -2, 2, () => {
      const pier = (z, h, s) => {
        B.box(20, z, s, s, Y, h, BRICK, { style: 'masonry' });
        B.ledge(20, z, s, s, Y + h, 'lightgray');
        B.box(20, z, s, s, Y + h + 1, 1, 'lightgray');
        if (s === 3) { B.part('round brick 1x1', 21, z + 1, Y + h + 2, 'lightgray'); B.part('cone 1x1', 21, z + 1, Y + h + 5, 'lightgray'); }
      };
      // main gate piers, side piers and the curved brick walls to the gate
      pier(70, 27, 3); pier(80, 27, 3); pier(65, 18, 3); pier(85, 18, 3);
      B.box(21, 68, 1, 2, Y, 12, BRICK); B.box(21, 83, 1, 2, Y, 12, BRICK);
      B.part('fence spindled 1x4', 21, 73, Y, 'black', 1);
      B.part('arch 1x6', 21, 73, Y + 24, 'black', 1);
      B.box(20, 50, 2, 15, Y, 15, BRICK, { style: 'masonry' }); B.box(20, 50, 2, 15, Y + 15, 1, 'lightgray', { top: 'tile' });
      B.box(20, 88, 2, 8, Y, 15, BRICK, { style: 'masonry' }); B.box(20, 88, 2, 8, Y + 15, 1, 'lightgray', { top: 'tile' });
      B.weather(20, 50, 2, 46, Y, 15, { colours: GHOST, density: 0.08, seed: 23 });
      // the Yard fence: brick posts with stone caps and iron railings on a low brick wall
      const run = (z0, z1) => {
        for (let z = z0; z < z1; z += 9) {
          B.box(20, z, 2, 2, Y, 12, BRICK); B.box(20, z, 2, 2, Y + 12, 1, 'lightgray', { top: 'tile' });
          const e = Math.min(z1, z + 9);
          if (e - z - 2 >= 4) { B.box(21, z + 2, 1, e - z - 2, Y, 3, BRICK); for (let a = z + 2; a + 4 <= e; a += 4) B.part('fence spindled 1x4', 21, a, Y + 3, 'black', 1); }
        }
      };
      run(0, 49); run(96, 106);
    }));
    // Yard elms: a tall trunk, a vase of widening discs, a broad full crown and a domed top, with darker leaf patches
    function elm(x, z, y, R, th, top, shade, seed) {
      B.box(x, z, 2, 2, y, 1, 'reddishbrown', { tag: 'trunk0' }); B.box(x, z, 2, 2, y + 1, th - 1, 'reddishbrown', { tag: 'veg' });
      const cx = x + 1, cz = z + 1, y0 = y + th;
      let s = seed * 7919 + 17; const rnd = () => { s = (s * 16807) % 2147483647; return s / 2147483647; };
      const rs = [1.6, 2.4, 3.2, 4.0, 4.7, R - 0.3, R + 0.1, R + 0.4, R + 0.5, R + 0.5, R + 0.4, R + 0.2, R - 0.1, R - 0.5, R - 1.0, R - 1.6, R - 2.3, R - 3.1, R - 4.0];
      rs.forEach((r, k) => B.cylinder(cx, cz, r, y0 + k, 1, k < 5 ? shade : top, { tag: 'veg' }));
      const used = new Set();
      for (let n = 0; n < 6; n++) {                                  // bright leaves on the crown's shoulders
        const a = rnd() * 6.283, k = rs.length - 1 - Math.floor(rnd() * 4), r = rs[k] - 0.8 - rnd() * 1.2;
        const px = Math.floor(cx + Math.cos(a) * r), pz = Math.floor(cz + Math.sin(a) * r);
        if (r < 0.5 || used.has(px + ',' + pz)) continue; used.add(px + ',' + pz);
        // top of the crown at that cell: the highest layer whose disc covers it
        let kk = -1; rs.forEach((rr, j) => { if (Math.hypot(px + 0.5 - cx, pz + 0.5 - cz) <= rr) kk = j; });
        if (kk >= 0) B.part('leaf plate', px, pz, y0 + kk + 1, 'brightgreen', 0, { tag: 'veg' });
      }
    }
    TREES.forEach(([tx, tz], i) => {
      const big = [0, 1, 4, 5, 8, 12].includes(i);
      const [top, shade] = [['green', 'darkgreen'], ['darkgreen', 'green'], ['green', 'brightgreen'], ['darkgreen', 'green']][i % 4];
      B.sub('Yard elm', () => B.at(2, -2, 2, () => elm(Math.floor(tx) - 1, Math.floor(tz) - 1, Y, big ? 6 : 5, big ? 24 : 21, top, shade, 31 + i)), { separate: false });
    });
    B.sub('Lamps, racks, chairs and planting', () => B.at(2, -2, 2, () => {
      // black Yard lamp posts beside the paths
      for (const [x, z] of [[46, 58], [80, 58], [100, 70], [30, 80], [60, 103], [95, 12], [15, 50], [15, 95], [36, 58], [98, 58], [64, 78], [104, 50], [26, 66], [50, 82], [52, 51], [81, 51], [70, 90], [112, 64], [30, 100], [88, 80]])
        if (onGrass(x, z) || at(x, z) === 'W' || at(x, z) === 'S') B.lamp(x, z, Y);
      bench(40, 64, Y, 'z', 'darkgreen'); bench(85, 55, Y, 'z', 'darkgreen'); bench(105, 76, Y, 'x', 'darkgreen'); bench(62, 84, Y, 'z', 'darkgreen'); bench(32, 86, Y, 'x', 'darkgreen');
      // MBTA stop at Johnston Gate: a shelter on the sidewalk
      B.box(15, 28, 1, 6, Y, 12, 'darkgray'); for (const z of [28, 33]) B.box(17, z, 1, 1, Y, 12, 'darkgray');
      B.box(15, 27, 3, 8, Y + 12, 1, 'darkgray', { top: 'tile' });
      // hoop bike racks on the two pads (east end and north side)
      for (const x of [104, 106, 108]) for (const z of [27, 31]) B.part('arch 1x3', x, z, Y, 'silver', 1);
      for (const x of [75, 77, 79, 81]) B.part('arch 1x3', x, 7, Y, 'silver', 1);
      // parked bikes: a coloured frame bar lying between the hoops
      [[105, 27, 'red'], [107, 31, 'blue'], [105, 31, 'black'], [76, 7, 'darkgreen'], [80, 7, 'yellow']].forEach(([x, z, c]) => B.part('plate 1x3', x, z, Y, c, 1));
      // the red Adirondack chairs, in conversation circles on the lawns
      const chairs = [];
      const circle = (cx, cz, n) => {
        const seats = [[cx - 3, cz, 1], [cx + 2, cz, 3], [cx, cz - 3, 0], [cx, cz + 2, 2], [cx - 3, cz - 2, 1], [cx + 2, cz + 1, 3]];
        for (const [x, z, r] of seats.slice(0, n)) {
          const cells = r % 2 ? [[x, z], [x + 1, z]] : [[x, z], [x, z + 1]];
          if (cells.every(([a, b]) => onGrass(a, b))) { B.part('slope45 2x1', x, z, Y, 'red', r); chairs.push([x, z]); }
        }
      };
      circle(38, 72, 5); circle(56, 66, 4); circle(84, 74, 6); circle(100, 64, 4); circle(66, 99, 5); circle(34, 92, 4); circle(106, 84, 3); circle(116, 70, 4); circle(48, 76, 5); circle(94, 96, 4); circle(28, 72, 3); circle(72, 70, 4);
      // planting beds along the arcade: clipped shrubs and a few autumn flowers
      B.symmetricX(CX, () => {
        B.meadow(X0, 48, PX0 - X0 - 2, 2, Y, { base: null, density: 0.18, grass: 0.25, leaves: 0.45, colours: { coral: 0.5, orange: 0.3, red: 0.2 }, seed: 41 });
      });
      // flower clusters by the gate and the stair
      for (const [x, z, c] of [[24, 62, 'yellow'], [24, 90, 'coral'], [52, 52, 'orange'], [81, 52, 'coral'], [26, 95, 'white']])
        B.scatter(x - 1, z - 1, 3, 3, Y, { count: 4, minDist: 1, seed: x + z, items: [{ part: 'flower', colours: [c, 'white'] }] });
      // clover and grass tufts on the lawns
      B.scatter(23, 50, 100, 56, Y, { count: 70, seed: 29, items: [{ part: 'grass', colours: ['lime', 'green'] }, { part: 'leaf plate', colours: ['brightgreen'] }, { part: 'flower', colours: ['yellow', 'white'], weight: 0.4 }] });
      // students: on the paths and lawns of the Yard, a few on the Mass Ave sidewalk
      const STU = ['darkred', 'darkred', 'red', 'darkblue', 'white', 'black', 'lightgray', 'mediumblue', 'yellow', 'darkgreen'];
      B.figures(23, 50, 100, 56, Y, { count: 34, colours: STU, seed: 7 });
      B.figures(23, 0, 10, 50, Y, { count: 3, colours: STU, seed: 9 });
      B.figures(40, 0, 60, 12, Y, { count: 4, colours: STU, seed: 11 });
      B.figures(9, 0, 9, 106, Y, { count: 6, colours: STU, seed: 13 });
    }));
  },
};
