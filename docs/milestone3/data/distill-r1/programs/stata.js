module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: the whole Stata Center complex, 20 points; the two towers sit on a common base.
  const fp = [[61, 21], [40, 23], [0, 48], [10, 72], [23, 68], [29, 98], [65, 105], [58, 131], [72, 125], [75, 100], [81, 110], [130, 86], [124, 69],
    [132, 65], [135, 45], [127, 5], [116, 7], [115, 15], [100, 3], [77, 1]];
  return {
    name: "Ray and Maria Stata Center", city: "Cambridge MA",
    site: { width: 135, depth: 131, height: 44 },
    scheme: { wall: 71, trim: 25, roof: 71, base: 320, glass: 47 },
    // Brushed aluminium (light grey) volumes, bright orange and yellow accent blocks, brick base.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 12) return 320;
      const [x, z] = ctx.toM(b.x, b.z);
      if (h > 26 && x < 50) return 14;
      if (h > 30 && x > 85 && z < 50) return 25;
      return 71;
    },
    build() {
      // Gehry's complex: a three-storey base (~12 m) under the Student Street, carrying the Gates tower (west) and
      // the Dreyfoos tower (east), each a cluster of tilted and skewed volumes up to 9 storeys (43.1 m).
      return union(
        prism({ footprint: fp, y0: 0, height: 12 }),
        prism({ footprint: [[14, 50], [44, 30], [62, 44], [60, 92], [30, 90]], y0: 12, height: 24, shear: { dx: 0.12, dz: 0 } }),
        prism({ footprint: [[22, 56], [40, 46], [50, 60], [36, 74]], y0: 36, height: 7.1 }),
        prism({ footprint: [[82, 14], [118, 10], [128, 48], [122, 76], [88, 84]], y0: 12, height: 20, shear: { dx: -0.1, dz: 0.08 } }),
        prism({ footprint: [[96, 22], [118, 22], [120, 50], [100, 56]], y0: 32, height: 11.1 })
      );
    }
  };
};
