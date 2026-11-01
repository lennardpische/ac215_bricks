module.exports = (api) => {
  const { prism, frustum, union, cylinder, rect } = api.primitives;
  function inPoly(px, pz, poly) {   // even-odd point-in-polygon test in plan
    let c = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const [xi, zi] = poly[i], [xj, zj] = poly[j];
      if ((zi > pz) !== (zj > pz) && px < (xj - xi) * (pz - zi) / (zj - zi) + xi) c = !c;
    }
    return c;
  }
  const B = {
    name: "Pat Neff Hall", city: "Baylor University, Waco",
    // 0.1: plain storey courses. 0.2 (Baker Library study): white-framed window bays between brick piers,
    // white string course and plinth, dark blue roof with skylights, lattice balustrade, light blue pediment face.
    scheme: { wall: 320, glass: 47, trim: 15, roof: 272, base: 72, plinth: 15, storeyM: 4.3, glassRatio: 0.34,
      bays: { pier: 2, window: 2 }, frame: 15, balustrade: [{ y0: 13.0, y1: 14.6 }, { y0: 22.4, y1: 23.2 }],
      // 0.3 (design notes): pronounced ledges, recessed bays, corner pilasters, height exaggeration, landscape
      verticalScale: 1.3, quoins: true, recessBays: { below: 13.2 },
      ledges: [{ y0: 13.2, y1: 14.4, out: 1, region: (mx, mz, h) => mz >= B.geom.oz && mx >= B.geom.ox && mx <= B.geom.ox + 60.2 },
               { y0: 0, y1: 1.2, out: 1, region: (mx, mz, h) => mz >= B.geom.oz - 0.5 }],
      spire: { color: 297, rounds: 2 },                       // 0.3 spire kit on the tower collar: gold round bricks, cone, bar finial
      landscape: { lawn: 288, path: 19, foliage: 288, foliage2: 2,
        lawns: [[0, 0, 33, 16.5], [43, 0, 76, 16.5], [0, 40.5, 76, 48]], paths: [[33, 0, 43, 16.5]],
        trees: [[5, 6], [12, 4], [22, 7], [54, 7], [64, 4], [71, 6], [4, 44], [20, 45], [56, 45], [72, 44]] },
      override(mx, mz, h, color, i) { const B = B, G = B.geom; const mat = B.material(mx, mz, h);
        const portico = mz < G.oz || mx < G.ox || mx > G.ox + 60.2;
        if (!i.v3) {                                                                            // model 0.1 look: grey roof, plain courses
          if (h >= G.corniceY0 || portico) return mat;
          if (i.role === "roof") return 72; if (i.role === "glass") return 47; if (i.role === "plinth") return 19; return color; }
        if (portico && h >= 14.4 && h < 20.0 && i.side && mz < G.oz - 3.8) return 212;      // pediment tympanum (Bright Light Blue) on the front face
        if (portico || (h >= 14.4 + 3.2 && h < 22.4 && i.role !== "roof") || h >= 22.4) return mat;   // porticos, tower, dome keep their materials
        if (i.role === "roof") {                                                               // skylights on the hipped wing roofs
          for (const [x0, x1] of [[G.ox + 4, G.ox + 11], [G.ox + 50, G.ox + 57]]) if (mx > x0 && mx < x1 && Math.abs(mz - (G.oz + 10.5)) < 3.0 && h > 16.5) return 41;
          return color; }
        if (i.role === "glass") return 47; if (i.role === "frame") return 15; if (i.role === "plinth") return 15;
        if (h > 12.4 && h < 13.2 && i.side) return 15;                                          // white string course under the cornice
        return color; } },
    site: { width: 76, depth: 48, height: 46.5 },
    // Red brick body on a stone base, limestone cornice, porticos and tower; gold dome and lantern cap.
    facade(b, ctx) {
      const [mx, mz] = ctx.toM(b.x, b.z), my = (b.plate + 0.5) * ctx.metersPerPlate;
      return B.material(mx, mz, my);
    },
    material(mx, mz, my) {
      const G = B.geom;
      const T = G.tower;
      if (T && my >= T.belfryY[0] && my < T.belfryY[1]) {                    // belfry: alternate white columns and glass around the ring
        const [dx, dz] = B.towerCell(mx, mz); return ((dx + dz) % 2 === 0) ? 15 : 47; }
      if (T && my >= T.drumY[0] && my < T.drumY[1]) {                        // drum: white with a glass slit on each face
        const [dx, dz] = B.towerCell(mx, mz); return (dx === 0 || dz === 0) && Math.max(Math.abs(dx), Math.abs(dz)) === (T.drum - 1) / 2 && T.drum >= 3 ? 47 : 15; }
      if (T && my >= T.collarY[0]) return 297;                                // gold collar, spire and finial
      if (my >= G.corniceY0 && my < 14.4 && G.fp && [[1.5, 0], [-1.5, 0], [0, 1.5], [0, -1.5]].every(([dx, dz]) => inPoly(mx + dx, mz + dz, G.fp))
          && !(Math.abs(mx - (G.ox + 30.6)) < 6.8 && Math.abs(mz - (G.oz + 10.5)) < 6.8)) return 72;   // flat roof behind the parapet
      if (my >= G.corniceY0) return 15;                                      // limestone above the cornice: tower, pediments
      const inPortico = (mz < G.oz || mx < G.ox || mx > G.ox + 60.2);        // porticos stand outside the wall line
      if (inPortico) return 15;
      if (my < 1.2) return 19;                                               // stone base course
      return 320;                                                            // dark red brick
    },
    geom: { ox: 8, oz: 18, corniceY0: 13.2 },
    // Round bricks only for the octagonal belfry, dome, lantern and the columns.
    rounded(mx, mz, my) {
      const G = B.geom;
      const T = G.tower;
      if (T && my >= T.belfryY[0] && my < T.belfryY[1]) { const [dx, dz] = B.towerCell(mx, mz); return (dx + dz) % 2 === 0; }   // belfry columns only
      if (T && ((my >= T.drumY[0] && my < T.drumY[1]) || my >= T.spireY[0])) return true;                                                        // drum, spire, finial
      return (my < 9 && (mx < G.ox || mx > G.ox + 60.2)) || (my < 10 && mz < G.oz);   // portico columns only, not the entablatures
    },
    build(grid) {
      // Footprint from OpenStreetMap (way 30655426), rotated to its long axis: 60.2 x 21.1 m, end
      // pavilions projecting ~2.4 m on both faces. Three brick storeys (~13 m) under a limestone
      // cornice; central six-column pedimented portico; four-column porticos on each end pavilion;
      // square tower stage, octagonal belfry, gold dome and lantern to ~40 m. Heights estimated from photographs.
      const G = B.geom, ox = G.ox, oz = G.oz;
      const fp = [[1.6, 21.1], [1.6, 17.3], [0, 17.3], [0.1, 4.3], [1.7, 4.3], [1.7, 0], [14.3, 0], [14.3, 2.4], [46.9, 2.3], [46.9, 0], [58.1, 0],
        [58.1, 5], [60.2, 5], [60.1, 16.8], [57.9, 16.8], [57.9, 21.1], [46.8, 21.1], [46.8, 18.9], [14.4, 18.9], [14.4, 21.1]].map(([x, z]) => [x + ox, z + oz]);
      G.fp = fp;
      const cx = ox + 30.6, cz = oz + 10.5;
      const parts = [
        prism({ footprint: fp, y0: 0, height: 14.4 }),                                            // body + cornice
        // front portico: entablature, pediment (gable prism), six columns
        prism({ footprint: rect(ox + 18, oz - 5.2, 25, 7.8), y0: 10, height: 4.4 }),   // runs back to the recessed wall
        frustum({ cx: ox + 30.5, cz: oz - 2.5, y0: 14.4, height: 5.6, w0: 25, w1: 0.6, d0: 5.4, d1: 5.4 }),   // steeper pediment
        ...[0, 1, 2, 3, 4, 5].map(i => cylinder({ cx: ox + 18.9 + i * 4.65, cz: oz - 2.6, r: 0.75, y0: 0, height: 10 })),
        // entrance steps: three risers stepping out in front of the portico
        prism({ footprint: rect(ox + 20, oz - 7.2, 21, 2.0), y0: 0, height: 0.45 }),
        prism({ footprint: rect(ox + 21, oz - 6.4, 19, 1.2), y0: 0, height: 0.9 }),
        prism({ footprint: rect(ox + 22, oz - 5.6, 17, 0.5), y0: 0, height: 1.35 }),
        // end porticos on the pavilions
        prism({ footprint: rect(ox - 5, oz + 4.5, 5.2, 12), y0: 9, height: 4 }),
        frustum({ cx: ox - 2.4, cz: oz + 10.5, y0: 13, height: 3, w0: 5.2, w1: 5.2, d0: 12, d1: 0.6 }),
        ...[0, 1, 2, 3].map(i => cylinder({ cx: ox - 2.6, cz: oz + 5.5 + i * 3.4, r: 0.7, y0: 0, height: 9 })),
        prism({ footprint: rect(ox + 60, oz + 4.5, 5.2, 12), y0: 9, height: 4 }),
        frustum({ cx: ox + 62.6, cz: oz + 10.5, y0: 13, height: 3, w0: 5.2, w1: 5.2, d0: 12, d1: 0.6 }),
        ...[0, 1, 2, 3].map(i => cylinder({ cx: ox + 62.8, cz: oz + 5.5 + i * 3.4, r: 0.7, y0: 0, height: 9 })),
        // hipped roofs on the wings (compiled into cheese slopes by the slope pass)
        frustum({ cx: ox + 7.2, cz, y0: 14.4, height: 3.0, w0: 14.3, w1: 7, d0: 21.1, d1: 13 }),
        frustum({ cx: ox + 53.5, cz, y0: 14.4, height: 3.0, w0: 13.3, w1: 6.5, d0: 21.1, d1: 13 }),
        // tower (Baker Library spire study): stages snapped to whole studs so rings and ledges come out clean.
        // square stage -> ledge + balustrade -> octagonal colonnaded belfry -> ledge -> round drum with slits
        // -> gold collar -> tall gold spire -> finial.  T is filled in by towerStages() below.
        ...B.towerStages(grid)
      ];
      return union(...parts);
    },
    towerStages(grid) {
      const G = B.geom, mps = grid ? grid.metersPerStud : 1.2, offX = grid ? grid.offX : 0, offZ = grid ? grid.offZ : 0;
      const cxs = Math.round((G.ox + 30.6 + offX) / mps - 0.5), czs = Math.round((G.oz + 10.5 + offZ) / mps - 0.5);   // stud indices of the tower centre
      const cell = (sx, sz) => [(sx + 0.5) * mps - offX, (sz + 0.5) * mps - offZ];
      const odd = n => Math.max(1, 2 * Math.round((n - 1) / 2) + 1);
      const sq = odd(13 / mps), bel = Math.max(3, odd(10.5 / mps)), drum = Math.max(1, odd(5.5 / mps));
      const T = { cxs, czs, sq, bel, drum, mps, offX, offZ,
        squareY: [14.4, 23.0], ledge1Y: [22.4, 23.0], belfryY: [23.0, 30.5], ledge2Y: [30.5, 31.1], drumY: [31.1, 35.3], collarY: [35.3, 35.9], spireY: [35.9, 44.5], finialY: [44.5, 46.0] };
      G.tower = T;
      const studBox = (half, y0, y1) => (x, z, y) => { if (y < y0 || y >= y1) return false; const sx = Math.floor((x + offX) / mps), sz = Math.floor((z + offZ) / mps); return Math.abs(sx - cxs) <= half && Math.abs(sz - czs) <= half; };
      const ring = (half, y0, y1) => (x, z, y) => { if (y < y0 || y >= y1) return false; const dx = Math.abs(Math.floor((x + offX) / mps) - cxs), dz = Math.abs(Math.floor((z + offZ) / mps) - czs); return Math.max(dx, dz) === half && !(dx === half && dz === half); };
      const [cx, cz] = cell(cxs, czs);
      const spireW = drum * mps;
      return [
        studBox((sq - 1) / 2, T.squareY[0], T.squareY[1]),                     // square stage
        studBox((sq - 1) / 2 + 1, T.ledge1Y[0], T.ledge1Y[1]),                 // cornice ledge, one stud out
        ring((bel - 1) / 2, T.belfryY[0], T.belfryY[1]),                       // octagonal belfry ring (corners cut)
        studBox((bel - 1) / 2 + 1, T.ledge2Y[0], T.ledge2Y[1]),                // belfry cornice
        studBox((drum - 1) / 2, T.drumY[0], T.drumY[1]),                       // round drum (corners rounded by the round pass)
        studBox((drum - 1) / 2 + 1, T.collarY[0], T.collarY[1])                // gold collar; the spire kit (round bricks, cone, bar) is added by the compiler
      ];
    },
    towerCell(mx, mz) {                                                         // stud offsets from the tower centre
      const T = B.geom.tower; if (!T) return null;
      return [Math.floor((mx + T.offX) / T.mps) - T.cxs, Math.floor((mz + T.offZ) / T.mps) - T.czs];
    },
    _unusedTail() { return []; }
  };
  return B;
};
