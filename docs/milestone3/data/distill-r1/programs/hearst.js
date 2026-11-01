module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the 1928 six-storey base filling the corner lot, ~61 x 59 m, turned 29 degrees.
  const fp = [[79, 33], [78, 27], [29, 0], [0, 53], [30, 70], [30, 68], [49, 79], [54, 78]];
  const cx = 40.4, cz = 40.6, a = 29 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const box = (w, d) => [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([u, v]) => [cx + u * ca - v * sa, cz + u * sa + v * ca]);
  return {
    name: "Hearst Tower", city: "New York",
    site: { width: 79, depth: 79, height: 182 },
    scheme: { wall: 41, trim: 71, roof: 71, base: 19, glass: 41 },
    // Cast-stone base (tan); the glass tower behind a light grey stainless diagrid.
    facade(b, ctx) {
      if (b.interior) return 41;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 28) return 19;
      const s = ctx.diagPeriod, mod = n => ((n % s) + s) % s;
      return mod(b.x + b.z + b.layer) === 0 || mod(b.x - b.z - b.layer) === 0 ? 71 : 41;
    },
    build() {
      // Foster's 46-storey diagrid tower (182 m) rises out of the hollowed six-storey (28 m) Art Deco base; the
      // tower is a ~48 x 36 m prism set back from the base walls.
      return union(
        prism({ footprint: fp, y0: 0, height: 28 }),
        prism({ footprint: box(48, 36), y0: 28, height: 154 })
      );
    }
  };
};
