module.exports = (api) => {
  const { prism, cylinder, union } = api.primitives;
  // OSM outline: the rotunda, the small "monitor" and the 1992 annex, long axis running at 119 degrees (near z).
  const fp = [[28, 0], [14, 26], [6, 32], [2, 42], [1, 43], [0, 48], [2, 51], [10, 59], [27, 68], [29, 70], [44, 43], [40, 41], [55, 14]];
  const cx = 27, cz = 34.9, a = 119 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const P = (u, v) => [cx + u * ca - v * sa, cz + u * sa + v * ca];
  const box = (u, v, w, d) => [[u - w / 2, v - d / 2], [u + w / 2, v - d / 2], [u + w / 2, v + d / 2], [u - w / 2, v + d / 2]].map(([p, q]) => P(p, q));
  return {
    name: "Solomon R. Guggenheim Museum", city: "New York",
    site: { width: 55, depth: 70, height: 42 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 71, glass: 47 },
    // White painted concrete bands with light grey glazing slots between the ramps.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 1.2) return 71;
      return Math.floor(h / 4.5) % 2 === 1 && h < 26 ? 71 : 15;
    },
    build() {
      // Wright's rotunda: an inverted ziggurat spiral ~28 m tall, widening from ~28 m at the base to ~38 m at the
      // top; the small rotunda (monitor) on the other end; the 1992 annex slab rises behind to 41.6 m.
      const [rx, rz] = P(-14, 0), [mx, mz] = P(16, -2), parts = [prism({ footprint: fp, y0: 0, height: 4 })];
      for (let i = 0; i < 6; i++) parts.push(cylinder({ cx: rx, cz: rz, r: 14 + 1 * i, y0: 4 + 4 * i, height: 4 }));
      parts.push(cylinder({ cx: mx, cz: mz, r: 9, y0: 4, height: 9 }), prism({ footprint: box(22, 9, 22, 12), y0: 0, height: 41.6 }));
      return union(...parts);
    }
  };
};
