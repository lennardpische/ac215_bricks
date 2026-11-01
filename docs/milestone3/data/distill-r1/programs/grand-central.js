module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the terminal head house, ~121 x 104 m, turned 29 degrees with the Manhattan grid.
  const fp = [[104, 148], [154, 58], [51, 0], [1, 86], [1, 90]];
  const cx = 77, cz = 73.9, a = 29.5 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const box = (u, v, w, d) => [[u - w / 2, v - d / 2], [u + w / 2, v - d / 2], [u + w / 2, v + d / 2], [u - w / 2, v + d / 2]].map(([p, q]) => [cx + p * ca - q * sa, cz + p * sa + q * ca]);
  return {
    name: "Grand Central Terminal", city: "New York",
    site: { width: 154, depth: 148, height: 46 },
    scheme: { wall: 19, trim: 15, roof: 378, base: 72, glass: 47 },
    // Stony Creek granite base (grey), Indiana limestone (tan), copper-green roof over the Main Concourse.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 3) return 72;
      if (h > 36) return 378;
      if (h > 30 && h <= 32) return 15;
      return 19;
    },
    build() {
      // Beaux-Arts head house filling the block; the Main Concourse (~84 x 37 m, ~38 m high) rises above the
      // 30 m wings under a low vaulted roof, and the 42nd Street facade carries the clock and sculpture group to 45.8 m.
      return union(
        prism({ footprint: fp, y0: 0, height: 30 }),
        prism({ footprint: box(0, 0, 84, 40), y0: 30, height: 6 }),
        prism({ footprint: box(0, 0, 80, 30), y0: 36, height: 3 }),
        prism({ footprint: box(0, 0, 74, 18), y0: 39, height: 2 }),
        prism({ footprint: box(-2, 50, 18, 6), y0: 30, height: 15.8 })        // clock and Glory of Commerce group
      );
    }
  };
};
