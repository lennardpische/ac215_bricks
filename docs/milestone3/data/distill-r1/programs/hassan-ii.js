module.exports = (api) => {
  const { prism, frustum, union, subtract, rect } = api.primitives;
  // OSM outline: prayer hall (south, 0 < z < 104) and the courtyard wing to the north, ~270 x 182 m.
  const fp = [[4, 0], [0, 103], [38, 104], [33, 148], [94, 182], [158, 149], [158, 111], [240, 103], [269, 76], [255, 33], [208, 11]];
  const court = [[46, 105], [45, 135], [90, 164], [142, 144], [142, 108]];
  return {
    name: "Hassan II Mosque", city: "Casablanca",
    site: { width: 269, depth: 182, height: 210 },
    scheme: { wall: 19, trim: 378, roof: 2, base: 15, glass: null },
    // Cream marble and stone (tan) with green zellige bands and green-tiled roofs.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 2) return 15;
      if (h > 26 && h < 40) return 2;
      if (h > 190) return 378;
      return Math.floor(h / 25) !== Math.floor((h + ctx.metersPerBrick) / 25) ? 378 : 19;
    },
    build() {
      // The prayer hall (200 x 100 m) under a green-tiled roof to ~40 m; the colonnaded courtyard to the north;
      // the 210 m minaret, a 25 m square shaft with a lantern, stands at the north-west corner of the hall.
      return union(
        subtract(prism({ footprint: fp, y0: 0, height: 26 }), prism({ footprint: court, y0: 0, height: 26 })),
        prism({ footprint: rect(30, 10, 200, 88), y0: 26, height: 7 }),
        prism({ footprint: rect(60, 25, 140, 58), y0: 33, height: 7 }),
        prism({ footprint: rect(8, 72, 25, 25), y0: 0, height: 176 }),
        prism({ footprint: rect(13, 77, 15, 15), y0: 176, height: 16 }),
        frustum({ cx: 20.5, cz: 84.5, y0: 192, height: 18, w0: 8, w1: 2 })
      );
    }
  };
};
