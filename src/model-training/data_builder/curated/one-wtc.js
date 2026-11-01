module.exports = (api) => {
  const { prism, twistedTower, union, rect, polygonOf } = api.primitives;
  return {
    name: "One World Trade Center", city: "New York",
    site: { width: 70, depth: 70, height: 541 },
    scheme: { wall: 71, trim: 15, roof: 15, base: 72, glass: 41 },
    // Silver reflective glass; a white parapet band, a dark podium, a white spire.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 57) return 72;
      if (h > 413) return 15;
      return 71;
    },
    build() {
      // Roof 417 m, spire to 541 m (1,776 ft). A 61 m square, 57 m-tall podium; above it the square's corners
      // are chamfered progressively so the plan becomes an octagon at mid-height and a 43 m square rotated
      // 45 degrees at the roof (modelled as a square shrinking while it turns 45 degrees).
      return union(
        prism({ footprint: rect(4.5, 4.5, 61, 61), y0: 0, height: 57 }),
        twistedTower({ cx: 35, cz: 35, y0: 57, height: 360, twistDeg: 45,
          shape: t => polygonOf(35, 35, 43.1 - 12.6 * t, 4, 45) }),
        prism({ footprint: rect(33, 33, 4, 4), y0: 417, height: 124 })   // spire
      );
    }
  };
};
