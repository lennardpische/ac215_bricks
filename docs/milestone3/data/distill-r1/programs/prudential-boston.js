module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the ~55 x 52 m tower, turned ~20 degrees.
  const fp = [[20, 69], [67, 52], [48, 0], [0, 17]];
  const cx = 33.7, cz = 34.4;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Prudential Tower", city: "Boston",
    site: { width: 67, depth: 69, height: 229 },
    scheme: { wall: 71, trim: 15, roof: 72, base: 72, glass: 40 },
    // Grey aluminium and dark glass in horizontal ribbons; white bands at the observatory.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 4) return 72;
      if (h > 196 && h < 204) return 15;
      return Math.floor(h / 8) % 2 ? 40 : 71;
    },
    build() {
      // 52 storeys, 228.6 m to the top of the penthouse: a square tower with the observatory near the top and a
      // smaller mechanical penthouse.
      return union(
        prism({ footprint: fp, y0: 0, height: 210 }),
        prism({ footprint: inset(0.65), y0: 210, height: 18.6 })
      );
    }
  };
};
