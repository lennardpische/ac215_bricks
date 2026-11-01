module.exports = (api) => {
  const { frustum } = api.primitives;
  const B = {
    name: "Great Pyramid of Giza", city: "Giza",
    scheme: { wall: 19, trim: 19, roof: 19, base: 28, glass: null, override(mx, mz, h, color, i) { if (h < 3 && i.side) return 28; } },
    site: { width: 240, depth: 240, height: 147 },
    // Weathered limestone core; darker courses at the base.
    facade(b, ctx) { return b.interior ? 19 : b.layer < 2 ? 28 : 19; },
    build() { return frustum({ cx: 120, cz: 120, y0: 0, height: 146.6, w0: 230.3, w1: 0.5 }); } // original height
  };
  return B;
};
