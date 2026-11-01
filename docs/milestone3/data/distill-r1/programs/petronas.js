module.exports = (api) => {
  const { prism, cylinder, union, starPlan } = api.primitives;
  // OSM outline: both towers with their bustles and the low link between them, long axis on the diagonal.
  const fp = [[81, 1], [74, 15], [91, 31], [88, 41], [97, 54], [53, 92], [41, 81], [30, 83], [14, 63], [0, 72], [13, 95], [7, 104], [12, 126],
    [31, 138], [52, 134], [65, 115], [58, 101], [105, 61], [119, 69], [139, 60], [143, 49], [146, 38], [137, 18], [116, 11], [105, 15]];
  const t1 = [34, 106], t2 = [112, 36];        // tower centres
  // tower: 8-point star (two rotated squares) stepping in near the top, then a pinnacle
  const tower = ([x, z]) => {
    const parts = [];
    for (const [y0, y1, s] of [[0, 250, 50], [250, 330, 42], [330, 375, 33], [375, 390, 22]])
      for (const p of starPlan(x, z, s)) parts.push(prism({ footprint: p, y0, height: y1 - y0 }));
    parts.push(cylinder({ cx: x, cz: z, r: 3, y0: 390, height: 62 }));
    return union(...parts);
  };
  return {
    name: "Petronas Towers", city: "Kuala Lumpur",
    site: { width: 146, depth: 138, height: 452 },
    scheme: { wall: 71, trim: 15, roof: 71, base: 72, glass: 41 },
    // Stainless steel and glass: light grey towers with white bands at each setback, grey podium.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 30) return 72;
      for (const s of [250, 330, 375]) if (h > s - ctx.metersPerBrick && h <= s) return 15;
      return 71;
    },
    build() {
      // Twin 88-storey towers, 452 m to the pinnacles, on an 8-point Islamic star plan (~50 m across with its lobes), linked by
      // a two-storey skybridge at floors 41-42 (~170 m); a 30 m podium fills the outline between them.
      return union(
        prism({ footprint: fp, y0: 0, height: 30 }),
        tower(t1), tower(t2),
        // the skybridge runs on the diagonal between the towers: a thin plan strip from centre to centre
        prism({ footprint: [[t1[0] - 4, t1[1] - 4], [t1[0] + 4, t1[1] + 4], [t2[0] + 4, t2[1] + 4], [t2[0] - 4, t2[1] - 4]], y0: 170, height: 9 })
      );
    }
  };
};
