module.exports = (api) => {
  const { prism, frustum, cylinder, union } = api.primitives;
  // OSM outline: the tower with its stepped six-storey mall podium, axis-aligned, 139 x 148 m.
  const fp = [[3, 7], [0, 127], [26, 135], [39, 119], [63, 119], [63, 136], [89, 135], [89, 148], [101, 148], [101, 135], [127, 138],
    [139, 99], [128, 99], [129, 73], [111, 73], [112, 48], [128, 37], [122, 10], [74, 8], [71, 0]];
  const cx = 62, cz = 66;
  return {
    name: "Taipei 101", city: "Taipei",
    site: { width: 139, depth: 148, height: 508 },
    scheme: { wall: 378, trim: 15, roof: 72, base: 72, glass: 40 },
    // Blue-green glass (sand green), white band at the top of every pagoda module, grey podium.
    facade(b, ctx) {
      if (b.interior) return 378;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 36) return 72;
      if (h > 390) return 71;
      return (h - 100) % 36 > 36 - ctx.metersPerBrick ? 15 : 378;
    },
    build() {
      // 508 m, 101 floors. A truncated-pyramid base (floors 1-25, to ~100 m) carries eight flared 8-floor modules
      // (~36 m each, wider at the top like a pagoda), a small crown and the spire from ~448 m.
      const parts = [
        prism({ footprint: fp, y0: 0, height: 36 }),
        frustum({ cx, cz, y0: 0, height: 100, w0: 62, w1: 50 })
      ];
      for (let i = 0; i < 8; i++) parts.push(frustum({ cx, cz, y0: 100 + 36 * i, height: 36, w0: 44, w1: 56 }));
      parts.push(frustum({ cx, cz, y0: 388, height: 60, w0: 34, w1: 18 }), cylinder({ cx, cz, r: 4, y0: 448, height: 60 }));
      return union(...parts);
    }
  };
};
