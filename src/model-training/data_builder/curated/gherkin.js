module.exports = (api) => {
  const { profiledTower, profile, polygonOf } = api.primitives;
  return {
    name: "30 St Mary Axe (The Gherkin)", city: "London",
    site: { width: 60, depth: 60, height: 180 },
    scheme: { wall: 71, trim: 272, roof: 272, base: 72, glass: 41 },
    rounded: true,
    // Light grey glass with dark blue glazing spiralling round the tower (diagonals as in CCTV's diagrid).
    facade(b, ctx) {
      if (b.interior) return 71;
      if (b.layer === 0) return 72;
      const s = 8, mod = (v) => ((v % s) + s) % s;
      return mod(b.x + b.z + b.layer) < 2 ? 272 : 71;
    },
    build() {
      // 180 m, 41 floors. Circular plan 49 m across at street level, widest (56.15 m) at the 16th floor (~65 m),
      // curving in to a ~25 m lens at the top and closing in a glass dome.
      const width = profile([[0, 49], [0.36, 56.2], [0.7, 47], [0.9, 30], [1, 6]]);
      return profiledTower({ y0: 0, height: 180, width, shape: w => polygonOf(30, 30, w / 2, 24, 0) });
    }
  };
};
