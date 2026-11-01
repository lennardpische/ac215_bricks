module.exports = (api) => {
  const { prism, profiledTower, union, chamferedSquare, profile } = api.primitives;
  const B = {
    name: "CITIC Tower (China Zun)",
    scheme: { wall: 28, glass: 40, trim: 19, roof: 70, base: 72, storeyM: 4.9, glassRatio: 0.5, override(mx, mz, h, color, i) { if (h > 510) return 70; } },
    city: "Beijing",
    site: { width: 100, depth: 100, height: 528 },
    // Champagne-bronze curtain wall: Dark Tan body, Tan spandrel bands, Reddish Brown
    // crown and waist bands, Dark Bluish Gray podium.
    facade(b, ctx) {
      const t = b.layer / ctx.layers;
      if (b.interior) return 28;
      if (b.layer < ctx.podiumLayers) return b.layer === 0 ? 0 : 72;
      if (b.layer >= ctx.layers - 2) return 70;                             // crown band
      if (Math.abs(t - 0.6) < 0.02) return 70;                           // waist band
      // Tan spandrel band at every mechanical floor (horizontal bands never fragment the tiling).
      return (b.layer % ctx.bandEvery === ctx.bandEvery - 1) ? 19 : 28;   // Tan on Dark Tan
    },
    rounded: true,
    build() {
      // 528 m, 108 floors. Plan is a rounded square: ~78 m at the base, narrowing to ~54 m
      // near the waist (about 60% of height), then flaring back to ~69 m at the crown.
      const width = profile([[0, 78], [0.15, 66], [0.6, 54], [0.85, 60], [1, 69]]);
      return union(
        profiledTower({ y0: 0, height: 528, width, shape: w => chamferedSquare(50, 50, w, 0.14) }),
        prism({ footprint: chamferedSquare(50, 50, 92, 0.1), y0: 0, height: 12 }) // low podium
      );
    }
  };
  return B;
};
