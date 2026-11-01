module.exports = (api) => {
  const { polygonOf, frustum, cylinder, union } = api.primitives;
  function inPoly(px, pz, poly) {   // even-odd point-in-polygon test in plan
    let c = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const [xi, zi] = poly[i], [xj, zj] = poly[j];
      if ((zi > pz) !== (zj > pz) && px < (xj - xi) * (pz - zi) / (zj - zi) + xi) c = !c;
    }
    return c;
  }
  return {
    name: "CN Tower", city: "Toronto",
    site: { width: 64, depth: 64, height: 553 },
    scheme: { wall: 71, trim: 72, roof: 72, base: 72, glass: 40 },
    // Grey concrete; dark main pod and SkyPod, white antenna.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      if ((h > 330 && h < 368) || (h > 445 && h < 458)) return 72;
      if (h > 458) return 15;
      return 71;
    },
    build() {
      // 553.3 m. Y-shaped concrete base: three wings around a hexagonal core, the wings tapering from ~30 m
      // to nothing by ~335 m. Main pod 342-367 m (~44 m across), SkyPod at 447 m, antenna to 553 m.
      const cx = 32, cz = 32;
      const wing = k => (x, z, y) => {
        if (y < 0 || y >= 335) return false;
        const L = 23 * (1 - y / 335) + 7;
        const a = -(k * 120 + 90) * Math.PI / 180, dx = x - cx, dz = z - cz;
        const u = dx * Math.cos(a) - dz * Math.sin(a), v = dx * Math.sin(a) + dz * Math.cos(a);
        return u >= 0 && u < L && Math.abs(v) < 4;
      };
      const core = (x, z, y) => y >= 0 && y < 447 && inPoly(x, z, polygonOf(cx, cz, 7, 6, 0));
      return union(wing(0), wing(1), wing(2), core,
        frustum({ cx, cz, y0: 330, height: 12, w0: 14, w1: 42 }),     // pod underside flares out
        cylinder({ cx, cz, r: 22, y0: 342, height: 18 }),
        frustum({ cx, cz, y0: 360, height: 8, w0: 42, w1: 16 }),
        cylinder({ cx, cz, r: 9, y0: 447, height: 11 }),             // SkyPod
        frustum({ cx, cz, y0: 458, height: 95, w0: 7, w1: 1.2 }));  // antenna
    }
  };
};
