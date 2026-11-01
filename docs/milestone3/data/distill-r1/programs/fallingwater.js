module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the main house with its stone core and terraces, turned ~43 degrees, simplified to 20 points.
  const fp = [[16, 23], [21, 28], [34, 14], [27, 8], [32, 4], [28, 0], [20, 8], [17, 4], [14, 7], [13, 6], [11, 8], [12, 9], [0, 21], [3, 25], [10, 18],
    [11, 19], [12, 18], [15, 21], [16, 20], [18, 21]];
  const cx = 19.2, cz = 14.5, a = -45 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const box = (u, v, w, d) => [[u - w / 2, v - d / 2], [u + w / 2, v - d / 2], [u + w / 2, v + d / 2], [u - w / 2, v + d / 2]].map(([p, q]) => [cx + p * ca - q * sa, cz + p * sa + q * ca]);
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Fallingwater", city: "Mill Run",
    site: { width: 34, depth: 28, height: 14 },
    scheme: { wall: 19, trim: 320, roof: 19, base: 72, glass: 47 },
    // Cream (tan) concrete terraces, Cherokee-red window frames as a thin band, grey sandstone core.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 1) return 72;
      if (h > 10.2) return 72;                                  // chimney top
      return h > 6 && h < 6.6 ? 320 : 19;
    },
    build() {
      // Three cantilevered concrete trays stacked over the falls (4 levels, 14 m to the top of the chimney core):
      // the full-width ground floor tray, a slightly smaller first-floor terrace, a small top floor, and the
      // sandstone chimney mass rising through them.
      return union(
        prism({ footprint: fp, y0: 0, height: 4 }),
        prism({ footprint: inset(0.85), y0: 4, height: 3.2 }),
        prism({ footprint: inset(0.5), y0: 7.2, height: 3 }),
        prism({ footprint: box(0, 3, 5, 5), y0: 0, height: 14 })
      );
    }
  };
};
