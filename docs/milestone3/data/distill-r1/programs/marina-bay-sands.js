module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: one of the three hotel towers, ~59 x 52 m, turned ~35 degrees.
  const fp = [[76, 30], [33, 0], [0, 48], [43, 78]];
  const cx = 38, cz = 39, a = 35 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const box = (u, v, w, d) => [[u - w / 2, v - d / 2], [u + w / 2, v - d / 2], [u + w / 2, v + d / 2], [u - w / 2, v + d / 2]].map(([p, q]) => [cx + p * ca - q * sa, cz + p * sa + q * ca]);
  return {
    name: "Marina Bay Sands (hotel tower)", city: "Singapore",
    site: { width: 76, depth: 78, height: 194 },
    scheme: { wall: 71, trim: 15, roof: 15, base: 72, glass: 41 },
    // Pale glass curtain wall with white floor bands; white SkyPark deck on top.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 6) return 72;
      if (h > 186) return 15;
      return Math.floor(h / 24) !== Math.floor((h + ctx.metersPerBrick) / 24) ? 15 : 41;
    },
    build() {
      // 55 storeys, 194 m. Each tower is two slab legs: the west leg rises straight, the east leg leans in and meets
      // it at the 23rd floor (~80 m); the SkyPark deck sits across the top.
      return union(
        prism({ footprint: box(0, -13, 58, 24), y0: 0, height: 186 }),
        prism({ footprint: box(0, 15, 58, 20), y0: 0, height: 80, shear: { dx: 0.12 * sa, dz: -0.12 * ca } }),
        prism({ footprint: box(0, 4, 58, 26), y0: 80, height: 106 }),
        prism({ footprint: box(0, 0, 60, 50), y0: 186, height: 8 })
      );
    }
  };
};
