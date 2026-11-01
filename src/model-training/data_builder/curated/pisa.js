module.exports = (api) => {
  const { prism, polygonOf } = api.primitives;
  return {
    name: "Leaning Tower of Pisa", city: "Pisa",
    site: { width: 22, depth: 18, height: 57 },
    scheme: { wall: 15, trim: 19, roof: 19, base: 19, glass: null },
    rounded: true,
    // White and grey San Giuliano marble; tan cornice at each of the eight arcaded storeys.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 19;
      return Math.floor(h / 7) !== Math.floor((h + ctx.metersPerBrick) / 7) ? 19 : 15;
    },
    build() {
      // 56.67 m on the high side, 15.5 m across at the base, a round bell tower of eight storeys leaning about
      // 4 degrees to the south (here +x). The bell chamber on top is slightly narrower (modelled as one cylinder).
      const lean = Math.tan(3.97 * Math.PI / 180);
      return prism({ footprint: polygonOf(8.5, 9, 7.75, 20, 0), y0: 0, height: 56.7, shear: { dx: lean, dz: 0 } });
    }
  };
};
