module.exports = (api) => {
  const { stages } = api.primitives;
  const B = {
    name: "Empire State Building", city: "New York",
    scheme: { wall: 19, glass: 47, trim: 15, roof: 72, base: 72, plinth: 28, storeyM: 3.7, glassRatio: 0.34, override(mx, mz, h, color, i) { if (h >= 372) return 15; if (h >= 320) return 71; } },
    site: { width: 132, depth: 60, height: 381 },
    // Indiana limestone with a stainless-steel mooring mast.
    facade(b, ctx) {
      const h = b.layer * ctx.metersPerBrick;
      if (b.interior) return 19;
      if (h >= 320) return h >= 372 ? 15 : 71;       // mast: steel, white cap
      if (b.layer === 0) return 28;
      return 19;
    },
    build() {
      // Base 424 x 187 ft (129.2 x 57 m) to the 5th floor; setback at the 6th floor (60 ft on 5th Ave,
      // 20/30 ft elsewhere); further setbacks at floors 25, 30, 72, 81 and 86; 86th-floor deck at 320 m;
      // roof 381 m. Upper-stage widths are approximate.
      const cx = 66, cz = 30;
      return stages([
        { y0: 0, y1: 20, w: 129.2, d: 57 },
        { y0: 20, y1: 100, w: 105, d: 42, cx: 63 },
        { y0: 100, y1: 118, w: 96, d: 42, cx: 63 },
        { y0: 118, y1: 280, w: 80, d: 42, cx: 63 },
        { y0: 280, y1: 315, w: 62, d: 36, cx: 63 },
        { y0: 315, y1: 320, w: 44, d: 30, cx: 63 },
        { y0: 320, y1: 372, w: 20, d: 20, cx: 63 },
        { y0: 372, y1: 381, w: 10, d: 10, cx: 63 }
      ], cx, cz);
    }
  };
  return B;
};
