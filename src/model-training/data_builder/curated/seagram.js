module.exports = (api) => {
  const { prism, union, rect } = api.primitives;
  return {
    name: "Seagram Building", city: "New York",
    site: { width: 60, depth: 92, height: 157 },
    scheme: { wall: 70, trim: 0, roof: 0, base: 71, glass: 40 },
    // Bronze mullions and bronze-tinted glass (reddish brown); pink granite plaza.
    facade(b, ctx) {
      if (b.interior) return 70;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 1) return 71;                                       // plaza
      if (h > 150) return 0;                                      // mechanical crown
      return 70;
    },
    build() {
      // 157 m, 38 storeys. The tower (5 x 3 bays of 8.5 m = 42.5 x 25.5 m) stands 30 m back from Park Avenue
      // behind its granite plaza; a 10-storey rear block and a full-height spine sit behind it.
      return union(
        prism({ footprint: rect(0, 0, 60, 92), y0: 0, height: 0.8 }),                 // plaza
        prism({ footprint: rect(8.75, 30, 42.5, 25.5), y0: 0, height: 157 }),        // tower slab
        prism({ footprint: rect(17.25, 55.5, 25.5, 8.5), y0: 0, height: 157 }),      // spine
        prism({ footprint: rect(2, 55.5, 56, 34), y0: 0, height: 40 })               // rear bustle
      );
    }
  };
};
