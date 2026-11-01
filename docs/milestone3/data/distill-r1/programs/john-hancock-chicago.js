module.exports = (api) => {
  const { frustum, cylinder, prism, union } = api.primitives;
  // OSM outline: the 82 x 53 m rectangular base, axis-aligned.
  const fp = [[83, 53], [82, 0], [0, 1], [1, 54]];
  const cx = 41.5, cz = 27;
  return {
    name: "875 North Michigan Avenue (John Hancock Center)", city: "Chicago",
    site: { width: 83, depth: 54, height: 457 },
    scheme: { wall: 0, trim: 72, roof: 0, base: 72, glass: 40 },
    // Black anodised aluminium and bronze glass with the dark grey X-braces on every face.
    facade(b, ctx) {
      if (b.interior) return 0;
      const s = ctx.diagPeriod, mod = n => ((n % s) + s) % s;
      return mod(b.x + b.layer) === 0 || mod(b.x - b.layer) === 0 || mod(b.z + b.layer) === 0 || mod(b.z - b.layer) === 0 ? 72 : 0;
    },
    build() {
      // 100 storeys, roof 344 m, antennas to 457 m. A tapered box (82 x 53 m at the base, ~49 x 30 m at the roof)
      // with X-braced faces; two antenna masts on the roof.
      return union(
        prism({ footprint: fp, y0: 0, height: 6 }),
        frustum({ cx, cz, y0: 0, height: 344, w0: 82, d0: 53, w1: 49, d1: 30 }),
        cylinder({ cx: cx - 10, cz, r: 4, y0: 344, height: 113 }),          // antennas (widened to read at brick scale)
        cylinder({ cx: cx + 10, cz, r: 4, y0: 344, height: 105 })
      );
    }
  };
};
