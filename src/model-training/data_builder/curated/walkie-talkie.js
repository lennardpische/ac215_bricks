module.exports = (api) => {
  const { profile } = api.primitives;
  return {
    name: "20 Fenchurch Street (The Walkie-Talkie)", city: "London",
    site: { width: 64, depth: 58, height: 160 },
    scheme: { wall: 73, trim: 71, roof: 71, base: 72, glass: 41 },
    // Blue-grey glass with silver mullion bands; the Sky Garden glasshouse at the top.
    facade(b, ctx) {
      if (b.interior) return 73;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      if (h > 145) return 71;
      return Math.floor(h / 20) !== Math.floor((h + ctx.metersPerBrick) / 20) ? 71 : 73;
    },
    build() {
      // 160 m, 37 storeys. Top-heavy: the 62 m wide plan's north and south faces curve outward with height, so the
      // depth grows from ~38 m at street level to ~55 m near the top, under a sloping Sky Garden roof.
      const depth = profile([[0, 38], [0.5, 47], [0.88, 55], [1, 40]]);
      return (x, z, y) => {
        if (y < 0 || y >= 160 || x < 1 || x >= 63) return false;
        return Math.abs(z - 29) < depth(y / 160) / 2;
      };
    }
  };
};
