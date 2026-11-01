module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the tower and the winter garden on the plaza side, ~79 x 63 m, 11 points.
  const fp = [[74, 9], [7, 0], [0, 44], [25, 33], [26, 65], [64, 71], [67, 53], [74, 54], [80, 41], [84, 20], [73, 16]];
  const cx = 46, cz = 32;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Comcast Center", city: "Philadelphia",
    site: { width: 84, depth: 71, height: 297 },
    scheme: { wall: 41, trim: 71, roof: 71, base: 71, glass: 41 },
    // Low-iron blue-grey glass, a light grey crown and podium.
    facade(b, ctx) {
      if (b.interior) return 41;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 25) return 71;
      if (h > 285) return 71;
      return 41;
    },
    build() {
      // 296.7 m, 57 storeys: a square-ish glass obelisk with softly bevelled corners, tapering toward a flat top;
      // a 25 m glass winter garden fills the plaza side of the outline.
      const parts = [prism({ footprint: fp, y0: 0, height: 25 })];
      for (let i = 0; i < 9; i++) parts.push(prism({ footprint: inset(0.82 - 0.22 * i / 9), y0: 25 + i * 30.2, height: 30.2 }));
      return union(...parts);
    }
  };
};
