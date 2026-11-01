module.exports = (api) => {
  const { frustum, prism, union, rect } = api.primitives;
  return {
    name: "John Hancock Center (875 North Michigan)", city: "Chicago",
    site: { width: 84, depth: 54, height: 457 },
    scheme: { wall: 0, trim: 72, roof: 0, base: 72, glass: 40 },
    // Black anodised aluminium and bronze glass; the exterior X-bracing reads as dark grey diagonals.
    facade(b, ctx) {
      if (b.interior) return 0;
      const h = b.layer * ctx.metersPerBrick;
      if (h > 344) return 15;                                     // antennas
      const s = 10, mod = (v) => ((v % s) + s) % s;
      return mod(b.x + b.z + b.layer) === 0 || mod(b.x - b.z - b.layer) === 0 ? 72 : 0;
    },
    build() {
      // 344 m roof, 100 storeys, antennas to ~457 m. Tapered box: 80.8 x 50.3 m (265 x 165 ft) at the base
      // to 48.8 x 30.5 m (160 x 100 ft) at the roof, braced by five stacked X's on each face.
      return union(
        frustum({ cx: 42, cz: 27, y0: 0, height: 344, w0: 80.8, w1: 48.8, d0: 50.3, d1: 30.5 }),
        prism({ footprint: rect(28, 25, 2.5, 2.5), y0: 344, height: 113 }),
        prism({ footprint: rect(53.5, 25, 2.5, 2.5), y0: 344, height: 113 })
      );
    }
  };
};
