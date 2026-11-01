module.exports = (api) => {
  const { prism, polygonOf, union } = api.primitives;
  // OSM outline: the whole Marina City block on the river (towers, plaza, theatre and office), axis-aligned.
  const fp = [[8, 111], [8, 123], [14, 123], [14, 121], [99, 118], [100, 104], [103, 104], [103, 93], [107, 93], [104, 0], [0, 3], [3, 101], [7, 101], [7, 111]];
  return {
    name: "Marina City", city: "Chicago",
    site: { width: 107, depth: 123, height: 180 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 71, glass: 40 },
    // White concrete balcony scallops alternating with dark recessed glazing; grey plaza.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 60) return h < 12 ? 71 : (b.layer % 2 ? 15 : 72);
      return b.layer % 2 ? 15 : 40;
    },
    build() {
      // Two 65-storey "corncob" towers (179 m, ~32 m across with petal balconies) on the river edge: the lower
      // 19 floors are a spiral parking ramp, the flats above. A 12 m plaza and service block fill the block.
      const cob = (x, z) => union(prism({ footprint: polygonOf(x, z, 16.5, 16, 0), y0: 0, height: 179.2 }),
        prism({ footprint: polygonOf(x, z, 18, 16, 11.25), y0: 60, height: 117 }));
      return union(prism({ footprint: fp, y0: 0, height: 12 }), cob(28, 28), cob(78, 28));
    }
  };
};
