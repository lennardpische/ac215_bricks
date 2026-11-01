module.exports = (api) => {
  const { sweep, union, starPlan } = api.primitives;
  function inPoly(px, pz, poly) {   // even-odd point-in-polygon test in plan
    let c = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const [xi, zi] = poly[i], [xj, zj] = poly[j];
      if ((zi > pz) !== (zj > pz) && px < (xj - xi) * (pz - zi) / (zj - zi) + xi) c = !c;
    }
    return c;
  }
  const inAny = (x, z, polys) => polys.some(p => inPoly(x, z, p));
  const B = {
    name: "Petronas Towers", city: "Kuala Lumpur",
    scheme: { wall: 71, glass: 40, trim: 15, roof: 15, base: 72, storeyM: 4.0, glassRatio: 0.5, override(mx, mz, h, color, i) { if (h >= 375) return 15; } },
    site: { width: 170, depth: 70, height: 452 },
    // Stainless steel and glass; white at the setbacks and pinnacles.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (h >= 375) return 15;
      for (const s of [270, 320, 350]) if (h > s - ctx.metersPerBrick && h <= s + ctx.metersPerBrick) return 15;
      return 71;
    },
    spines: [{ axis: "x", y0: 170, y1: 182, footprint: [[50, 28], [120, 28], [120, 42], [50, 42]] }],
    build() {
      // Twin 451.9 m towers, 8-point-star plans (~46 m across) with setbacks near 270, 320 and 350 m,
      // pinnacles from ~375 m. Skybridge at 170 m (levels 41-42), 58.4 m long, spans the towers.
      const centres = [[33, 35], [137, 35]];
      const tower = ([cx, cz]) => (x, z, y) => {
        if (y < 0 || y >= 452) return false;
        const s = y < 270 ? 46 : y < 320 ? 40 : y < 350 ? 33 : y < 375 ? 26 : y < 420 ? 12 : 5;
        return inAny(x, z, starPlan(cx, cz, s));
      };
      const bridge = sweep({ path: [[33 + 23, 170, 35], [137 - 23, 170, 35]], w: 0, d: 8, h: 12 });
      return union(tower(centres[0]), tower(centres[1]), bridge);
    }
  };
  return B;
};
