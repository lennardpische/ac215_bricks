module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: tower, spine and rear bustle, ~61 x 60 m, turned 29 degrees with the grid.
  const fp = [[34, 48], [26, 62], [49, 74], [78, 22], [55, 10], [47, 25], [39, 20], [44, 13], [21, 0], [0, 38], [23, 50], [26, 43]];
  const cx = 39.2, cz = 34.9, a = 29 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const box = (w, d) => [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([u, v]) => [cx + u * ca - v * sa, cz + u * sa + v * ca]);
  return {
    name: "Seagram Building", city: "New York",
    site: { width: 78, depth: 74, height: 162 },
    scheme: { wall: 70, trim: 0, roof: 0, base: 71, glass: 40 },
    // Bronze mullions and bronze-tinted glass (reddish brown); a darker mechanical crown.
    facade(b, ctx) {
      if (b.interior) return 70;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 2) return 71;
      if (h > 150) return 0;
      return 70;
    },
    build() {
      // 157 m to the roof (161.7 m with the plant), 38 storeys: a 5 x 3-bay slab (~45 x 27 m) with a full-height spine
      // and a 10-storey rear bustle filling the rest of the outline.
      return union(
        prism({ footprint: fp, y0: 0, height: 40 }),
        prism({ footprint: box(46, 28), y0: 0, height: 157 }),
        prism({ footprint: box(30, 16), y0: 157, height: 4.7 })
      );
    }
  };
};
