module.exports = (api) => {
  const { prism, frustum, union } = api.primitives;
  // OSM outline: the podium on Bennelong Point, ~170 x 114 m, axis turned ~103 degrees (shells face the harbour).
  const fp = [[0, 161], [84, 181], [89, 158], [99, 160], [119, 78], [128, 65], [132, 33], [100, 21], [85, 41], [80, 6], [55, 0], [25, 4], [24, 58]];
  const cx = 64.1, cz = 90.4, a = 103 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const P = (u, v) => [cx + u * ca - v * sa, cz + u * sa + v * ca];
  // one sail: a stack of shrinking rotated slabs leaning toward +u
  const sail = (u, v, len, wid, h) => {
    const parts = [];
    for (let i = 0; i < 6; i++) {
      const t = i / 6, w = len * (1 - 0.8 * t), d = wid * (1 - 0.5 * t), uu = u + len * 0.35 * t;
      parts.push(prism({ footprint: [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([p, q]) => P(uu + p, v + q)), y0: 18 + h * t, height: h / 6 }));
    }
    return union(...parts);
  };
  return {
    name: "Sydney Opera House", city: "Sydney",
    site: { width: 132, depth: 181, height: 65 },
    scheme: { wall: 15, trim: 19, roof: 15, base: 28, glass: 47 },
    // White and cream tiled shells on a pink-granite (dark tan) podium.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 18) return 28;
      return Math.floor(h / 6) % 2 ? 19 : 15;
    },
    build() {
      // Podium ~18 m above the point; two halls side by side (Concert Hall to 65 m, Joan Sutherland Theatre ~57 m)
      // each crowned by three interlocking shells rising toward the harbour, and the small Bennelong shells at the tip.
      return union(
        prism({ footprint: fp, y0: 0, height: 18 }),
        sail(-40, -17, 40, 30, 47), sail(-10, -17, 34, 28, 40), sail(16, -17, 26, 24, 30),
        sail(-40, 18, 36, 26, 39), sail(-12, 18, 30, 24, 33), sail(12, 18, 22, 20, 25),
        sail(55, 0, 20, 16, 14)
      );
    }
  };
};
