module.exports = (api) => {
  const { prism } = api.primitives;
  return {
    name: "Flatiron Building", city: "New York",
    site: { width: 28, depth: 54, height: 87 },
    scheme: { wall: 19, trim: 28, roof: 28, base: 28, glass: 40 },
    // Limestone and glazed terracotta: darker rusticated base (4 floors) and a heavy cornice band.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 16) return 28;
      if (h > 81) return 28;
      return 19;
    },
    build() {
      // 87 m, 22 floors on a triangular lot: 22nd Street front 26.5 m (south), Fifth Avenue side 52.7 m
      // (west, straight), Broadway side ~59 m (diagonal). The prow is rounded to a ~2 m wide face.
      const plan = [[0.5, 0.5], [27, 0.5], [2.4, 52.6], [0.5, 53.2]];
      return prism({ footprint: plan, y0: 0, height: 87 });
    }
  };
};
