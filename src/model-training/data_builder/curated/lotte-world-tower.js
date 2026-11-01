module.exports = (api) => {
  const { profiledTower, profile, chamferedSquare } = api.primitives;
  return {
    name: "Lotte World Tower", city: "Seoul",
    site: { width: 72, depth: 72, height: 555 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 72, glass: 47 },
    // Pale silver glass with light grey bands; the open lantern crown in grey.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      if (h > 500) return 71;
      return Math.floor(h / 40) !== Math.floor((h + ctx.metersPerBrick) / 40) ? 71 : 15;
    },
    build() {
      // 554.5 m, 123 floors. A rounded square ~69 m across at the base whose sides curve inward continuously
      // (Korean ceramics and brush) to a slender ~20 m lantern at the top.
      const width = profile([[0, 69], [0.4, 60], [0.8, 43], [0.95, 28], [1, 20]]);
      return profiledTower({ y0: 0, height: 555, width, shape: w => chamferedSquare(36, 36, w, 0.24) });
    }
  };
};
