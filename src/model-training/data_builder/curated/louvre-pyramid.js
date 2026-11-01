module.exports = (api) => {
  const { frustum, prism, union, rect } = api.primitives;
  return {
    name: "Louvre Pyramid", city: "Paris",
    site: { width: 80, depth: 80, height: 21.6 },
    scheme: { wall: 47, trim: 71, roof: 71, base: 71, glass: 47 },
    // Clear laminated glass on a steel frame; grey stone paving of the Cour Napoléon.
    facade(b, ctx) {
      if (b.interior) return 47;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 0.6) return 71;
      return 47;
    },
    build() {
      // The main pyramid: 35.4 m square base, 21.6 m high (I. M. Pei, 1989), on the courtyard paving; three
      // small pyramids (~7.5 m base, ~5 m high) stand to the north, east and south.
      const c = 40;
      const small = (x, z) => frustum({ cx: x, cz: z, y0: 0.6, height: 4.4, w0: 7.5, w1: 0.4 });
      return union(
        prism({ footprint: rect(0, 0, 80, 80), y0: 0, height: 0.6 }),
        frustum({ cx: c, cz: c, y0: 0.6, height: 21, w0: 35.4, w1: 0.4 }),
        small(c, 8), small(72, c), small(c, 72)
      );
    }
  };
};
