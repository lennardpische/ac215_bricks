module.exports = (api) => {
  const { twistedTower, roundedTriangle } = api.primitives;
  const lerp = (a, b, t) => a + (b - a) * t;
  const B = {
    name: "Shanghai Tower", city: "Shanghai",
    scheme: { wall: 15, glass: 41, trim: 71, roof: 71, base: 72, storeyM: 4.9, glassRatio: 0.6 },
    site: { width: 100, depth: 100, height: 632 },
    // Clear double-skin glass; a light gray band at the top of each of the nine vertical zones.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      return (Math.floor(h / 70) !== Math.floor((h + ctx.metersPerBrick) / 70)) ? 71 : 15;
    },
    rounded: true,
    build() {
      // 632 m; rounded-triangle plan twisting 120 deg over its height, tapering from ~85 m across to ~45 m.
      const cx = 50, cz = 50;
      return twistedTower({ cx, cz, y0: 0, height: 632, twistDeg: 120,
        shape: t => { const R = lerp(50, 27, t); return roundedTriangle(cx, cz, R, R * 0.42); } });
    }
  };
  return B;
};
