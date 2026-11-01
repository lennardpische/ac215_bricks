module.exports = (api) => {
  const { prism, polygonOf, union } = api.primitives;
  // OSM outline: the base pavilion around the fluted column, ~22 m across, 18 points.
  const fp = [[4, 5], [1, 6], [1, 9], [0, 12], [2, 18], [4, 20], [5, 23], [8, 22], [8, 23], [12, 23], [22, 18], [21, 7], [20, 4], [18, 4], [18, 2], [14, 3], [14, 0], [3, 3]];
  const cx = 11.1, cz = 11.9;
  return {
    name: "Coit Tower", city: "San Francisco",
    site: { width: 22, depth: 23, height: 64 },
    scheme: { wall: 15, trim: 19, roof: 19, base: 19, glass: null },
    // Unpainted reinforced concrete (white) with a tan base pavilion.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 8) return 19;
      return 15;
    },
    build() {
      // 64 m: the fluted Art Deco column (~11 m across, 16 flutes) rises from the mural-lined base pavilion to the
      // open-arched observation crown.
      return union(
        prism({ footprint: fp, y0: 0, height: 8 }),
        prism({ footprint: polygonOf(cx, cz, 5.8, 16, 0), y0: 8, height: 50 }),
        prism({ footprint: polygonOf(cx, cz, 6.4, 16, 11.25), y0: 58, height: 6 })
      );
    }
  };
};
