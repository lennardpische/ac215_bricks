module.exports = (api) => {
  const { prism, frustum, union, chamferedSquare } = api.primitives;
  return {
    name: "Jin Mao Tower", city: "Shanghai",
    site: { width: 56, depth: 56, height: 420.5 },
    scheme: { wall: 71, trim: 72, roof: 71, base: 72, glass: 40 },
    // Silver aluminium and glass; a dark band at the top of each pagoda tier.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      let y = 0, seg = 56;
      for (let k = 0; k < 13; k++) { y += seg; if (h > y - ctx.metersPerBrick && h <= y) return 72; seg *= 7 / 8; }
      return 71;
    },
    build() {
      // 420.5 m, 88 floors (8 is lucky). Pagoda rhythm: 13 tiers, each 1/8 shorter than the one below
      // (56 m at the base), the octagon-like plan stepping in from 54 m to ~26 m; a metal spire from ~370 m.
      const parts = [];
      let y = 0, seg = 56;
      for (let k = 0; k < 13; k++) {
        const w = 54 - k * 2.3;
        parts.push(prism({ footprint: chamferedSquare(28, 28, w, 0.2), y0: y, height: seg }));
        y += seg; seg *= 7 / 8;
      }
      parts.push(frustum({ cx: 28, cz: 28, y0: y, height: 420.5 - y, w0: 18, w1: 1 }));
      return union(...parts);
    }
  };
};
