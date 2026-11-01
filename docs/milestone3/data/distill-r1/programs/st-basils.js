module.exports = (api) => {
  const { prism, cylinder, frustum, dome, union } = api.primitives;
  // OSM outline: the cluster of nine chapels on a raised platform, 18 points.
  const fp = [[27, 49], [40, 39], [61, 33], [59, 25], [51, 27], [46, 21], [46, 8], [34, 0], [27, 4], [30, 8], [10, 18], [6, 8], [0, 11], [11, 30], [12, 38],
    [16, 39], [25, 57], [30, 54]];
  const cx = 30, cz = 27;
  return {
    name: "Saint Basil's Cathedral", city: "Moscow",
    site: { width: 61, depth: 57, height: 67 },
    scheme: { wall: 320, trim: 15, roof: 4, base: 320, glass: null },
    // Red brick with white stone trim; onion domes striped red, green, yellow and blue.
    facade(b, ctx) {
      if (b.interior) return 320;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 30) return Math.floor(h / 4) % 3 === 2 ? 15 : 320;
      if (h > 52) return 14;
      return [4, 2, 14, 1][Math.floor(h / 2.5) % 4];
    },
    build() {
      // Nine chapels on one platform: the central Intercession chapel with its tall tented roof to ~47 m and onion
      // cupola at 67 m, four large octagonal chapels on the axes and four smaller ones on the diagonals, each with
      // its own onion dome.
      const parts = [prism({ footprint: fp, y0: 0, height: 9 }),
        cylinder({ cx, cz, r: 7, y0: 9, height: 22 }), frustum({ cx, cz, y0: 31, height: 26, w0: 12, w1: 3 }), dome({ cx, cz, r: 3, y0: 57 }),
        cylinder({ cx, cz, r: 1, y0: 59, height: 8 })];
      for (let i = 0; i < 8; i++) {
        const t = i * Math.PI / 4 + 0.5, R = i % 2 ? 15 : 18, r = i % 2 ? 3.5 : 5, x = cx + R * Math.cos(t), z = cz + R * Math.sin(t);
        parts.push(cylinder({ cx: x, cz: z, r, y0: 9, height: i % 2 ? 16 : 22 }), dome({ cx: x, cz: z, r: r * 1.15, y0: i % 2 ? 25 : 31 }),
          cylinder({ cx: x, cz: z, r: 0.8, y0: (i % 2 ? 25 : 31) + r * 1.1, height: 3 }));
      }
      return union(...parts);
    }
  };
};
