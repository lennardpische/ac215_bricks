module.exports = (api) => {
  const { prism, union, subtract, polygonOf } = api.primitives;
  return {
    name: "The Pentagon", city: "Arlington, Virginia",
    site: { width: 459, depth: 437, height: 24 },
    scheme: { wall: 19, trim: 71, roof: 72, base: 71, glass: null },
    // Indiana limestone facade on concrete, dark slate-grey roofs.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h > 21) return 72;
      return 19;
    },
    build() {
      // Regular pentagon with 281 m sides (circumradius ~239 m), five storeys to 23.5 m. Five concentric rings
      // around a 2 ha central courtyard (circumradius ~92 m); the rings are separated by light wells (two shown).
      const cx = 229.5, cz = 197.4, rot = 90;
      const pent = (R, h) => prism({ footprint: polygonOf(cx, cz, R, 5, rot), y0: 0, height: h });
      const ring = (R0, R1, h) => subtract(pent(R1, h), pent(R0, h));
      return union(ring(205, 239, 23.5), ring(150, 199, 23.5), ring(92, 144, 23.5));
    }
  };
};
