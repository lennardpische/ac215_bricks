module.exports = (api) => {
  const { prism, subtract, rect } = api.primitives;
  return {
    name: "La Grande Arche de la Défense", city: "Paris",
    site: { width: 110, depth: 114, height: 110 },
    scheme: { wall: 15, trim: 71, roof: 15, base: 71, glass: 41 },
    // White Carrara marble and grey glass; the inside faces of the frame in light grey.
    facade(b, ctx) {
      if (b.interior) return 15;
      const [mx] = ctx.toM(b.x, b.z);
      if (b.layer === 0) return 71;
      return (mx > 20 && mx < 90) ? 71 : 15;
    },
    build() {
      // A hollow near-cube: 108 m wide, 112 m deep, 110 m tall. The opening through it is ~70 m wide and ~80 m
      // high, leaving 19 m legs, a 12 m base and an 18 m roof slab of offices.
      return subtract(
        prism({ footprint: rect(1, 1, 108, 112), y0: 0, height: 110 }),
        prism({ footprint: rect(20, 0, 70, 114), y0: 12, height: 80 })
      );
    }
  };
};
