module.exports = (api) => {
  const { prism, frustum, union, rect, polygonOf } = api.primitives;
  return {
    name: "Notre-Dame de Paris", city: "Paris",
    site: { width: 140, depth: 50, height: 96 },
    scheme: { wall: 19, trim: 28, roof: 72, base: 28, glass: null },
    // Lutetian limestone; dark lead roofs and spire.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      const [mx] = ctx.toM(b.x, b.z);
      if (mx > 14 && h >= 33) return 72;                          // nave roof and spire
      if (mx > 14 && h >= 24 && h < 33) return 19;
      return 19;
    },
    build() {
      // 128 m long, 48 m wide at the transept. West front ~40 m wide with twin towers to 69 m; nave vault 33 m with
      // a steep lead roof to ~43 m; aisles to ~24 m; a rounded east apse; the spire over the crossing to 96 m.
      return union(
        prism({ footprint: rect(0, 5, 14, 40), y0: 0, height: 43 }),               // west front
        prism({ footprint: rect(0, 5, 14, 13), y0: 43, height: 26 }),              // south tower
        prism({ footprint: rect(0, 32, 14, 13), y0: 43, height: 26 }),             // north tower
        prism({ footprint: rect(14, 7, 100, 36), y0: 0, height: 24 }),             // aisles
        prism({ footprint: rect(14, 14, 114, 22), y0: 0, height: 33 }),            // nave clerestory
        frustum({ cx: 71, cz: 25, y0: 33, height: 10, w0: 114, w1: 114, d0: 22, d1: 1 }),   // nave roof
        prism({ footprint: rect(70, 1, 14, 48), y0: 0, height: 33 }),              // transept
        frustum({ cx: 77, cz: 25, y0: 33, height: 10, w0: 14, w1: 1, d0: 48, d1: 48 }),     // transept roof
        prism({ footprint: polygonOf(118, 25, 18, 16, 0), y0: 0, height: 24 }),    // apse and ambulatory
        frustum({ cx: 77, cz: 25, y0: 40, height: 56, w0: 6, w1: 0.5 })            // spire
      );
    }
  };
};
