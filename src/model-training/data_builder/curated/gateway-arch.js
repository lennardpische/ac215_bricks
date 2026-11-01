module.exports = (api) => {
  return {
    name: "Gateway Arch", city: "St. Louis",
    site: { width: 212, depth: 20, height: 195 },
    scheme: { wall: 71, trim: 71, roof: 71, base: 72, glass: null },
    // Stainless steel skin, grey footings.
    facade(b, ctx) { return b.layer === 0 ? 72 : 71; },
    build() {
      // 192 m tall and 192 m wide at the base: a weighted catenary of triangular section, 16.5 m wide at the legs
      // narrowing to 5.2 m at the top (modelled as a square section, legs along x, the arch in the x-y plane).
      const H = 192, L = 96, a = 2.2, cx = 106, cz = 10;
      const k = Math.cosh(a) - 1;
      const yAt = u => H * (1 - (Math.cosh(a * u) - 1) / k);                         // centreline height at |u| = |x|/L
      const uAt = y => Math.acosh(1 + (1 - y / H) * k) / a;                           // centreline offset at height y
      const t = y => 16.5 - 11.3 * Math.min(1, Math.max(0, y / H));
      return (x, z, y) => {
        if (y < 0 || y >= H + 3) return false;
        const half = t(y) / 2;
        if (Math.abs(z - cz) >= half) return false;
        const dx = Math.abs(x - cx);
        if (y <= H && Math.abs(dx - uAt(y) * L) < half) return true;                 // steep legs
        const u = dx / L;
        return u <= 1 && Math.abs(y - yAt(u)) < half;                                // flat crown
      };
    }
  };
};
