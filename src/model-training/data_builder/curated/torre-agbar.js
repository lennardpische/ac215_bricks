module.exports = (api) => {
  const { profiledTower, profile, polygonOf } = api.primitives;
  return {
    name: "Torre Glòries (Torre Agbar)", city: "Barcelona",
    site: { width: 42, depth: 42, height: 144.5 },
    scheme: { wall: 4, trim: 1, roof: 73, base: 320, glass: 41 },
    rounded: true,
    // Coloured glass louvres: dark red at the base through red, blue and light blue to the top.
    facade(b, ctx) {
      if (b.interior) return 4;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 30) return 320;
      if (h < 65) return 4;
      if (h < 100) return 1;
      if (h < 125) return 73;
      return 15;
    },
    build() {
      // 144.4 m, 38 storeys. A ~40 m round concrete cylinder, straight to ~60% of its height, then curving into
      // a bullet-shaped glass dome.
      const width = profile([[0, 40], [0.6, 40], [0.8, 36], [0.93, 25], [1, 6]]);
      return profiledTower({ y0: 0, height: 144.5, width, shape: w => polygonOf(21, 21, w / 2, 24, 0) });
    }
  };
};
