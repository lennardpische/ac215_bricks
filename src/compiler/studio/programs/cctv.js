// BrickedUp M3 benchmark program 'cctv' (studio engine). Source: studio/models/arch-cctv.js (Brick Studio gallery, agent-designed),
// converted to the compiler's studio program module format: module.exports = { key, title, design(B, Math) }.
// CCTV Headquarters, Beijing (OMA, 2012), 234 m. Scale: 1 plate = 1.6 m (a course = 4.8 m), 1 stud = 4 m.
// Two towers lean 6 degrees towards each other out of an L-shaped podium and are joined at the top by an L-shaped
// overhang that cantilevers about 75 m, closing the building into a continuous loop. The skin is grey glass behind
// a light grey structural diagrid whose diagonals crowd together where the loads are highest (the podium, the tower
// feet and the overhang) and open out in the quieter middle of the towers. Satellite dishes line the podium roof;
// the angular TVCC tower stands in the media park beside it, off the East Third Ring Road.
module.exports = {
  key: 'cctv', studio_id: 'cctv', section: 'architecture',
  title: 'CCTV Headquarters',
  description: 'OMA\'s CCTV Headquarters in Beijing: two leaning towers, an L-shaped podium and a cantilevered L-shaped overhang forming a loop, in grey glass behind an irregular light grey diagrid, with the TVCC tower and media park.',
  design: function (B, Math) {
    B.title('CCTV Headquarters');
    B.description('CCTV Headquarters, Beijing (OMA, 2012, 234 m). Two towers lean six degrees out of an L-shaped podium and meet in an L-shaped overhang cantilevered 75 m into the air, making one continuous loop. Grey glass sits behind an irregular light grey diagrid, densest where the loads are highest. Satellite dishes crowd the podium roof; beside it stand the angular TVCC tower and the media park. Scale: 1 plate = 1.6 m.');
    B.base(64, 64, 'black');
    B.view([0.85, 0.2]);

    const O = 13, Y0 = 3;                 // site cells O..O+N-1; the building starts on the plaza
    const N = 38, W = 12;                 // site 38 studs (152 m), tower legs 12 studs (48 m) wide
    const KT = 49;                        // 49 courses of 4.8 m = 235 m
    const K_POD = 8, K_OVER = 37;         // podium: courses 0-7 (38 m); overhang: courses 37-48 (14 storeys)
    const GLASS = 'darkgray', GRID = 'lightgray', CORE = 'darkgray';
    const tan6 = Math.tan(6 * Math.PI / 180);
    const lean = k => Math.round(k * 4.8 * tan6 / 4);   // stud shift of each tower at course k
    let seed = 21;
    const rnd = () => { seed = (seed * 16807) % 2147483647; return seed / 2147483647; };

    // Occupied cells of course k, in site coordinates 0..N-1.
    function occ(x, z, k) {
      if (x < 0 || z < 0 || x >= N || z >= N || k < 0 || k >= KT) return false;
      const s = lean(k);
      if (k < K_POD && (x < W + 2 || z >= N - W - 2)) return true;                         // L-shaped podium
      if (x >= s && x < s + W && z >= s && z < s + W) return true;                         // tower 1 (leans SE)
      if (x >= N - W - s && x < N - s && z >= N - W - s && z < N - s) return true;         // tower 2 (leans NW)
      if (k >= K_OVER) {
        if (z >= s && z < s + W && x >= s && x < N - s) return true;                       // overhang, north leg
        if (x >= N - W - s && x < N - s && z >= s && z < N - s) return true;               // overhang, east leg
      }
      return false;
    }
    // Irregular diagrid: two families of diagonals rising one stud per two plates. The spacing tightens in the podium,
    // at the tower feet, towards the corners and around the overhang, and opens out mid-height.
    function grid(u, yp, k) {
      const p = k < K_POD ? 9 : k < K_POD + 6 ? 10 : k < K_OVER - 7 ? 14 : k < K_OVER ? 11 : 9;
      const v = Math.floor(yp / 2), m = n => ((n % p) + p) % p;
      return m(u + v) === 0 || m(u - v + 4) === 0;
    }
    const faceZ = (x, z, k) => occ(x, z, k) && (!occ(x, z - 1, k) || !occ(x, z + 1, k));
    const faceX = (x, z, k) => occ(x, z, k) && !faceZ(x, z, k) && (!occ(x - 1, z, k) || !occ(x + 1, z, k));

    function course(k) {
      const y = Y0 + 3 * k;
      // hidden core and floors: runs along x on even courses, along z on odd ones
      const coreAt = (x, z) => occ(x, z, k) && !faceZ(x, z, k) && !faceX(x, z, k);
      for (let a = 0; a < N; a++) {
        let st = null;
        for (let b = 0; b <= N; b++) {
          const on = b < N && (k % 2 ? coreAt(a, b) : coreAt(b, a));
          if (on && st === null) st = b;
          if (!on && st !== null) { if (k % 2) B.box(O + a, O + st, 1, b - st, y, 3, CORE); else B.box(O + st, O + a, b - st, 1, y, 3, CORE); st = null; }
        }
      }
      // the skin, one plate at a time: glass and diagrid in runs along each face
      for (let j = 0; j < 3; j++) {
        const yp = y + j;
        for (let z = 0; z < N; z++) {
          let st = null, sc = null;
          for (let x = 0; x <= N; x++) {
            const c = x < N && faceZ(x, z, k) ? (grid(x + O, yp, k) ? GRID : GLASS) : null;
            if (c !== sc) { if (sc) B.box(O + st, O + z, x - st, 1, yp, 1, sc); st = x; sc = c; }
          }
        }
        for (let x = 0; x < N; x++) {
          let st = null, sc = null;
          for (let z = 0; z <= N; z++) {
            const c = z < N && faceX(x, z, k) ? (grid(z + O, yp, k) ? GRID : GLASS) : null;
            if (c !== sc) { if (sc) B.box(O + x, O + st, 1, z - st, yp, 1, sc); st = z; sc = c; }
          }
        }
        // diagrid cells painted two deep: the hidden core cell behind each one takes the grid colour at that plate, so
        // the brickifier lays 1x2 plates into the core instead of lone 1x1 plates between the glass
        // (overhang only, to keep the piece count; not on the first plate, where the soffit is open underneath)
        for (let x = 0; x < N; x++) for (let z = 0; z < N; z++) {
          let dx = 0, dz = 0;
          if (faceZ(x, z, k)) dz = occ(x, z - 1, k) ? -1 : 1; else if (faceX(x, z, k)) dx = occ(x - 1, z, k) ? -1 : 1; else continue;
          const u = x + dx, v = z + dz;
          if (k < K_OVER || !grid((dz ? x : z) + O, yp, k) || !coreAt(u, v) || (j === 0 && !occ(u, v, k - 1))) continue;
          B.paint(O + u, O + v, 1, 1, yp, 1, GRID);
        }
      }
    }

    B.sub('Base and nameplate', () => {
      B.box(0, 0, 64, 64, 0, 1, 'black');
      B.box(1, 1, 62, 61, 1, 1, 'black');
      B.box(22, 62, 20, 1, 1, 1, 'darkgray', { top: 'tile' });                  // plain nameplate strip
    });
    B.sub('Plaza, media park and Third Ring Road', () => {
      B.box(1, 1, 62, 61, 2, 1, 'lightgray', { top: 'tile' });
      B.box(1, 1, 5, 61, 2, 1, 'darkgray', { top: 'tile' });                    // East Third Ring Road
      for (let z = 2; z < 62; z += 4) B.paint(3, z, 1, 2, 2, 1, 'white');
      // lawns of the media park with paths, and paving joints across the plaza
      for (let x = 7; x < 63; x++) for (let z = 1; z < 62; z++) {
        const inSite = x >= O - 1 && x <= O + N && z >= O - 1 && z <= O + N;
        if (!inSite && ((x > 52 && z > 14) || z < 10 || (x < 12 && z > 20)) && (x + 2 * z) % 11 !== 0) B.paint(x, z, 1, 1, 2, 1, (x * 7 + z * 3) % 13 === 0 ? 'darkgreen' : 'green');
        else if (!inSite && (x + z) % 6 === 0) B.paint(x, z, 1, 1, 2, 1, 'white');
      }
      for (const [x, z] of [[8, 3], [15, 4], [22, 3], [29, 5], [36, 3], [43, 4], [55, 20], [58, 28], [55, 36], [58, 44], [55, 52], [9, 30], [8, 40], [9, 50]]) B.tree(x, z, 2, { kind: 'round', color: rnd() < 0.5 ? 'green' : 'olivegreen' });
    });

    // The site is mirrored north-south so the cantilevered corner of the overhang points at the default camera.
    const M = fn => () => B.mirrorZ(32, fn);
    B.sub('Podium: L-shaped base', M(() => { for (let k = 0; k < K_POD; k++) course(k); }));
    B.sub('Podium roof and satellite dishes', M(() => {
      for (let x = 0; x < N; x++) for (let z = 0; z < N; z++) {
        if (occ(x, z, K_POD - 1) && !occ(x, z, K_POD)) B.box(O + x, O + z, 1, 1, Y0 + 3 * K_POD, 1, (x + z) % 7 === 0 ? 'lightgray' : 'darkgray', { top: 'tile' });
      }
      const dishes = [[2, 16], [6, 18], [2, 22], [6, 25], [2, 29], [7, 31], [11, 28], [15, 32], [19, 29], [22, 33], [11, 34]];
      for (const [x, z] of dishes) {
        if (!(occ(x, z, K_POD - 1) && !occ(x, z, K_POD) && !occ(x + 1, z + 1, K_POD))) continue;
        B.part('plate 2x2', O + x, O + z, Y0 + 3 * K_POD, 'lightgray');
        B.part('round brick 1x1', O + x, O + z, Y0 + 3 * K_POD + 1, 'lightgray');
        B.part('dish 2x2', O + x, O + z, Y0 + 3 * K_POD + 4, 'white');
      }
    }));
    B.sub('Towers: floors 10-24', M(() => { for (let k = K_POD; k < 22; k++) course(k); }));
    B.sub('Towers: floors 25-37', M(() => { for (let k = 22; k < K_OVER; k++) course(k); }));
    B.sub('Overhang: cantilevered L', M(() => { for (let k = K_OVER; k < KT; k++) course(k); }));
    B.sub('Roof', M(() => {
      for (let x = 0; x < N; x++) for (let z = 0; z < N; z++) if (occ(x, z, KT - 1)) B.box(O + x, O + z, 1, 1, Y0 + 3 * KT, 1, (x + 2 * z) % 9 === 0 ? 'lightgray' : 'darkgray', { top: 'tile' });
    }));
    B.sub('TVCC tower', () => {
      // the angular zinc-clad Television Cultural Centre in the north-east corner of the site
      const x0 = 50, z0 = 2, w = 11, d = 9;
      for (let k = 0; k < 20; k++) {
        const cut = Math.max(0, k - 12);
        B.box(x0 + cut, z0, w - cut, d, 3 + 3 * k, 3, k % 3 === 2 ? 'darkgray' : 'darktan');
      }
      for (let k = 0; k < 18; k += 2) for (let x = x0 + 1; x < x0 + w - 1; x += 3) if (x >= x0 + Math.max(0, k - 12)) B.paint(x, z0 + d - 1, 1, 1, 3 + 3 * k, 3, 'transblack');
      B.box(x0 + 8, z0, 3, d, 63, 1, 'darkgray', { top: 'tile' });
    });
    // M3 benchmark addition: life in the media park and on the plaza (people, lamps along the Third Ring Road,
    // flower beds and grass on the lawns), so the setting reads at landmark-set density.
    B.sub('Media park: people, lamps and flower beds', () => {
      const G = 3, inSite = (x, z) => x >= O - 1 && x <= O + N && z >= O - 1 && z <= O + N;
      const lawn = (x, z) => !inSite(x, z) && x >= 7 && ((x > 52 && z > 14) || z < 10 || (x < 12 && z > 20)) && (x + 2 * z) % 11 !== 0;
      for (let z = 4; z < 60; z += 7) B.lamp(6, z, G);
      for (let x = 14; x < 50; x += 7) B.lamp(x, 11, G);
      B.scatter(7, 1, 56, 61, G, { items: ['flower', 'grass', { part: 'flower', colours: ['yellow', 'white', 'red'] }], count: 200, sample: 'valid', where: lawn, seed: 5 });
      B.figures(7, 1, 56, 61, G, { count: 28, sample: 'valid', where: (x, z) => !lawn(x, z) && x > 7, seed: 9 });
    });
  },
};
