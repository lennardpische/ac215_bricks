module.exports = (api) => {
  const { prism, frustum, union, subtract, cylinder, dome, rect } = api.primitives;
  const B = {
    name: "Lowell House", city: "Harvard University, Cambridge",
    // See docs/buildings/lowell-house.md. Block 104 x 86 m of 13 m deep ranges, 4 storeys to 14.4 m eaves,
    // hipped slate roofs to 19.5 m with capped chimneys, main court 56 x 60 m with quadrant lawns and a
    // perimeter path, east court 18 x 60 m paved, tower over the north range (165 ft = 50 m).
    site: { width: 120, depth: 102, height: 50 },
    // version 0 signature palette: brick with a white cornice band and slate roof
    facade(b, ctx) { const h = b.layer * ctx.metersPerBrick; return h >= 19.4 ? 15 : h > 14.4 ? 272 : (b.layer === Math.round(13.5 / ctx.metersPerBrick) ? 15 : 320); },
    scheme: { wall: 320, glass: 47, trim: 15, roof: 272, base: 19, plinth: 71, storeyM: 3.6, glassRatio: 0.34,
      bays: { pier: 1, window: 2 }, frame: 15, balustrade: [{ y0: 23.6, y1: 24.4 }, { y0: 29.6, y1: 30.4 }, { y0: 35.4, y1: 36.2 }],
      verticalScale: 1.15, quoins: true, recessBays: { below: 14.4 },
      ledges: [{ y0: 13.2, y1: 14.4, out: 1, region: (mx, mz, h) => true }, { y0: 0, y1: 0.9, out: 1, region: (mx, mz, h) => true }],
      spire: { color: 297, rounds: 1 },
      landscape: { lawn: 288, path: 19, foliage: 288, foliage2: 2,
        lawns: [[24, 24, 46.5, 49.5], [51.5, 24, 74, 49.5], [24, 54.5, 46.5, 78], [51.5, 54.5, 74, 78], [0, 0, 120, 6], [0, 96, 120, 102]],
        paths: [[46.5, 21, 51.5, 81], [21, 49.5, 77, 54.5], [21, 21, 77, 24], [21, 78, 77, 81], [21, 21, 24, 81], [74, 21, 77, 81], [81, 21, 99, 81]],
        trees: [[30, 30], [41, 30], [57, 30], [68, 30], [30, 72], [41, 72], [57, 72], [68, 72], [30, 44], [68, 44], [30, 60], [68, 60], [86, 30], [94, 72], [6, 3], [114, 3], [6, 99], [114, 99]] },
      override(mx, mz, h, color, i) {
        const B = B, T = B.geom.tower;
        const [dx, dz] = T ? B.towerCell(mx, mz) : [99, 99];
        const inTower = T && Math.max(Math.abs(dx), Math.abs(dz)) <= (T.shaft - 1) / 2 + 1;
        if (inTower && h >= 19.4) return B.material(mx, mz, h);                 // tower stages keep their own materials
        if (h >= 19.4) return (i.role === "roof" || i.role === "parapet") ? 71 : 320;   // chimneys: brick with grey caps
        if (i.role === "roof") return h > 14.6 ? 272 : color;
        if (i.role === "parapet" && h > 14.6) return 272;
        if (i.role === "glass") return 47; if (i.role === "plinth") return 71;
        return color; } },
    material(mx, mz, my) {
      const T = B.geom.tower; if (!T) return 15;
      const [dx, dz] = B.towerCell(mx, mz);
      if (my >= T.ballY[0]) return 297;                                          // gold ball and vane
      if (my >= T.capY[0]) return 272;                                           // small blue cap
      if (my >= T.lanternY[0]) return ((dx + dz) % 2 === 0) ? 15 : 47;            // lantern columns
      if (my >= T.domeY[0]) return 272;                                          // dark blue dome
      if (my >= T.belfry1Y[0]) return ((dx + dz) % 2 === 0) ? 15 : 47;            // belfry arcades, both tiers
      if (my >= T.clockY[0]) return (dx === 0 || dz === 0) && Math.max(Math.abs(dx), Math.abs(dz)) === (T.clock - 1) / 2 ? 0 : 15;   // white stage, black clock faces
      if (my >= 19.4) return (Math.abs(dx) === (T.shaft - 1) / 2 && Math.abs(dz) === (T.shaft - 1) / 2) ? 15 : ((dx === 0 || dz === 0) && Math.abs(dx) + Math.abs(dz) === (T.shaft - 1) / 2 && my > 20.5 && my < 23 ? 47 : 320);   // brick shaft, white quoins, arched window
      return 320;
    },
    geom: { ox: 8, oz: 8 },
    rounded(mx, mz, my) {
      const T = B.geom.tower; if (!T) return false;
      const [dx, dz] = B.towerCell(mx, mz);
      if (Math.max(Math.abs(dx), Math.abs(dz)) > (T.shaft - 1) / 2 + 1) return false;
      if (my >= T.belfry1Y[0] && my < T.domeY[0]) return (dx + dz) % 2 === 0;
      if (my >= T.lanternY[0] && my < T.capY[0]) return (dx + dz) % 2 === 0;
      return my >= T.domeY[0];
    },
    towerCell(mx, mz) { const T = B.geom.tower; return [Math.floor((mx + T.offX) / T.mps) - T.cxs, Math.floor((mz + T.offZ) / T.mps) - T.czs]; },
    towerStages(grid) {
      const G = B.geom, mps = grid ? grid.metersPerStud : 1.5, offX = grid ? grid.offX : 0, offZ = grid ? grid.offZ : 0;
      const cxs = Math.round((G.ox + 40 + offX) / mps - 0.5), czs = Math.round((G.oz + 6.5 + offZ) / mps - 0.5);   // tower centre on the north range, west of centre
      const odd = n => Math.max(1, 2 * Math.round((n - 1) / 2) + 1);
      const shaft = Math.max(3, odd(9 / mps)), clock = Math.max(3, odd(7.6 / mps)), bel = Math.max(3, odd(6.4 / mps)), lan = Math.max(1, odd(2.6 / mps));
      const T = { cxs, czs, shaft, clock, bel, lan, mps, offX, offZ,
        shaftY: [0, 24.0], ledge0Y: [23.4, 24.0], clockY: [24.0, 30.0], ledge1Y: [29.4, 30.0], belfry1Y: [30.0, 35.4], ledge2Y: [34.8, 35.4],
        belfry2Y: [35.4, 40.6], ledge3Y: [40.0, 40.6], domeY: [40.6, 43.8], lanternY: [43.8, 46.6], capY: [46.6, 47.8], ballY: [47.8, 48.6] };
      G.tower = T;
      const box = (half, y0, y1) => (x, z, y) => { if (y < y0 || y >= y1) return false; const sx = Math.floor((x + offX) / mps), sz = Math.floor((z + offZ) / mps); return Math.abs(sx - cxs) <= half && Math.abs(sz - czs) <= half; };
      const octRing = (half, y0, y1) => (x, z, y) => { if (y < y0 || y >= y1) return false; const dx = Math.abs(Math.floor((x + offX) / mps) - cxs), dz = Math.abs(Math.floor((z + offZ) / mps) - czs); return Math.max(dx, dz) === half && !(dx === half && dz === half); };
      const cx = (cxs + 0.5) * mps - offX, cz = (czs + 0.5) * mps - offZ;
      return [
        box((shaft - 1) / 2, T.shaftY[0], T.shaftY[1]),
        box((shaft - 1) / 2 + 1, T.ledge0Y[0], T.ledge0Y[1]),
        box((clock - 1) / 2, T.clockY[0], T.clockY[1]),
        box((clock - 1) / 2 + 1, T.ledge1Y[0], T.ledge1Y[1]),
        octRing((bel - 1) / 2, T.belfry1Y[0], T.belfry1Y[1]),
        box((bel - 1) / 2 + 1, T.ledge2Y[0], T.ledge2Y[1]),
        octRing(Math.max(1, (bel - 1) / 2 - (bel >= 5 ? 1 : 0)), T.belfry2Y[0], T.belfry2Y[1]),
        box((bel - 1) / 2, T.ledge3Y[0], T.ledge3Y[1]),
        dome({ cx, cz, y0: T.domeY[0], r: (bel * mps) / 2 }),
        box((lan - 1) / 2, T.lanternY[0], T.lanternY[1]),
        box((lan - 1) / 2, T.capY[0], T.capY[1]),
        cylinder({ cx, cz, r: mps * 0.45, y0: T.ballY[0], height: T.ballY[1] - T.ballY[0] })
      ];
    },
    build(grid) {
      const G = B.geom, ox = G.ox, oz = G.oz, BW = 104, BD = 86, t = 13;
      const ring = (x0, z0, w, d, th, y0, h) => subtract(prism({ footprint: rect(x0, z0, w, d), y0, height: h }), prism({ footprint: rect(x0 + th, z0 + th, w - 2 * th, d - 2 * th), y0, height: h }));
      const hip = (cx, cz, w0, d0, h) => frustum({ cx, cz, y0: 14.4, height: h, w0, w1: w0 <= d0 ? Math.max(1, w0 - 1.5 * h) : w0, d0, d1: d0 < w0 ? Math.max(1, d0 - 1.5 * h) : d0 });
      const chimneys = [];
      for (let x = ox + 7; x < ox + BW - 3; x += 12) { chimneys.push(prism({ footprint: rect(x, oz + 5, 1.8, 1.8), y0: 14, height: 8 })); chimneys.push(prism({ footprint: rect(x, oz + BD - 6.8, 1.8, 1.8), y0: 14, height: 8 })); }
      for (let z = oz + 19; z < oz + BD - 15; z += 12) { chimneys.push(prism({ footprint: rect(ox + 5, z, 1.8, 1.8), y0: 14, height: 8 })); chimneys.push(prism({ footprint: rect(ox + BW - 6.8, z, 1.8, 1.8), y0: 14, height: 8 })); }
      const parts = [
        ring(ox, oz, BW, BD, t, 0, 14.4),                                              // four ranges around the main court
        prism({ footprint: rect(ox + 69, oz + t, 4, BD - 2 * t), y0: 0, height: 14.4 }),  // cross range separating the east court
        hip(ox + BW / 2, oz + t / 2, BW, t, 5.1), hip(ox + BW / 2, oz + BD - t / 2, BW, t, 5.1),
        hip(ox + t / 2, oz + BD / 2, t, BD, 5.1), hip(ox + BW - t / 2, oz + BD / 2, t, BD, 5.1),
        frustum({ cx: ox + 71, cz: oz + BD / 2, y0: 14.4, height: 3.6, w0: 4, w1: 1, d0: BD - 2 * t, d1: BD - 2 * t }),
        ...chimneys,
        ...B.towerStages(grid)
      ];
      return union(...parts);
    }
  };
  return B;
};
