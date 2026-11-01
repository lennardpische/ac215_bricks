module.exports = (api) => {
  const { prism, union, subtract } = api.primitives;
  // OSM outline: the saddle-shaped elliptical bowl, ~330 x 300 m, axis along z, simplified to 11 points.
  const fp = [[0, 170], [9, 228], [49, 291], [158, 331], [259, 286], [297, 221], [303, 163], [263, 50], [157, 0], [89, 13], [40, 49]];
  const cx = 151.2, cz = 165.6;
  const inset = k => fp.map(([x, z]) => [cx + (x - cx) * k, cz + (z - cz) * k]);
  return {
    name: "Beijing National Stadium", city: "Beijing",
    site: { width: 303, depth: 331, height: 69 },
    scheme: { wall: 4, trim: 71, roof: 71, base: 72, glass: null },
    // Grey steel lattice (the "nest") over the red concrete bowl.
    facade(b, ctx) {
      if (b.interior) return 4;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 2) return 72;
      const s = ctx.diagPeriod || 6, mod = n => ((n % s) + s) % s;
      return mod(b.x + b.layer) === 0 || mod(b.x - b.layer) === 0 || mod(b.z + b.layer) === 0 ? 72 : 71;
    },
    build() {
      // 333 x 296 m, 68.5 m at the high points of the saddle: the outer steel lattice is a ring around a 70,000-seat
      // bowl with an open roof over the ~180 x 120 m field. Modelled as stepped elliptical rings, high in the middle
      // of the long sides and dipping toward the ends, with the opening cut out.
      const ring = (k0, k1, y0, h) => subtract(prism({ footprint: inset(k1), y0, height: h }), prism({ footprint: inset(k0), y0, height: h }));
      return union(
        ring(0.45, 1.0, 0, 46),
        ring(0.5, 0.92, 46, 12),
        subtract(ring(0.55, 0.85, 58, 10.5), prism({ footprint: [[0, 0], [303, 0], [303, 70], [0, 70]], y0: 58, height: 11 })),
        subtract(ring(0.55, 0.85, 58, 10.5), prism({ footprint: [[0, 261], [303, 261], [303, 331], [0, 331]], y0: 58, height: 11 }))
      );
    }
  };
};
