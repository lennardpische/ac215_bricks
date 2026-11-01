module.exports = (api) => {
  const { frustum, union, polygonOf } = api.primitives;
  const DEG = Math.PI / 180;
  function inPoly(px, pz, poly) {   // even-odd point-in-polygon test in plan
    let c = false;
    for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
      const [xi, zi] = poly[i], [xj, zj] = poly[j];
      if ((zi > pz) !== (zj > pz) && px < (xj - xi) * (pz - zi) / (zj - zi) + xi) c = !c;
    }
    return c;
  }
  const B = {
    name: "Burj Khalifa", city: "Dubai",
    scheme: { wall: 71, glass: 41, trim: 15, roof: 71, base: 72, storeyM: 4.0, glassRatio: 0.6, override(mx, mz, h, color, i) { if (h >= 730) return 71; } },
    site: { width: 170, depth: 170, height: 828 },
    // Stainless steel and reflective glass; white bands mark the helical setbacks.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      return (Math.floor(h / 27) !== Math.floor((h + ctx.metersPerBrick) / 27)) ? 15 : 71;
    },
    build() {
      // Y plan: three wings on a hexagonal core, 27 setbacks spiralling upward. Wings stop by ~660 m,
      // the core continues to ~730 m, and the spire tapers to 828 m. Wing dimensions are approximate.
      const cx = 85, cz = 85, wingW = 28, L0 = 72, wingTop = 660;
      const wing = k => (x, z, y) => {
        if (y < 0 || y >= wingTop) return false;
        const t = y / wingTop;
        const step = Math.floor(t * 9 + k / 3);                 // 9 setbacks per wing, phased per wing
        const L = L0 * (1 - step / 9.5);
        if (L <= 12) return false;
        const a = -(k * 120 + 90) * DEG, dx = x - cx, dz = z - cz;
        const u = dx * Math.cos(a) - dz * Math.sin(a), v = dx * Math.sin(a) + dz * Math.cos(a); // u along wing
        return u >= 0 && u < L && Math.abs(v) < wingW / 2;
      };
      const core = (x, z, y) => y >= 0 && y < 730 && inPoly(x, z, polygonOf(cx, cz, 14, 6, 0));
      return union(wing(0), wing(1), wing(2), core, frustum({ cx, cz, y0: 730, height: 98, w0: 12, w1: 2 }));
    }
  };
  return B;
};
