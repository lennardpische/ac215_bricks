module.exports = (api) => {
  const { prism, twistedTower, cylinder, union } = api.primitives;
  // OSM outline: the 65 m square base, turned 27 degrees with the Manhattan grid.
  const fp = [[0, 58], [58, 88], [88, 30], [30, 0]];
  const cx = 44, cz = 44;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "One World Trade Center", city: "New York",
    site: { width: 88, depth: 88, height: 541 },
    scheme: { wall: 41, trim: 71, roof: 71, base: 71, glass: 41 },
    // Prismatic glass (pale blue) over a silver podium; a light grey parapet and white spire.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 57) return 71;
      if (h > 410) return 15;
      return 41;
    },
    build() {
      // 541 m (1,776 ft) to the spire tip, roof 417 m. A 57 m cubic podium on the 61 m square; above it the edges
      // are chamfered into eight isosceles triangles: modelled as a square that rotates 45 degrees while shrinking
      // so the roof is a square set diagonally. A 124 m spire stands on the roof.
      return union(
        prism({ footprint: fp, y0: 0, height: 57 }),
        twistedTower({ cx, cz, y0: 57, height: 360, twistDeg: 45, shape: t => inset(1 - 0.29 * t) }),
        prism({ footprint: inset(0.6), y0: 417, height: 8 }),
        cylinder({ cx, cz, r: 4, y0: 425, height: 116 })        // spire (widened to read at brick scale)
      );
    }
  };
};
