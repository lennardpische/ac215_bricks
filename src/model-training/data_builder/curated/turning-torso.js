module.exports = (api) => {
  const { twistedTower, polygonOf } = api.primitives;
  return {
    name: "Turning Torso", city: "Malmö",
    site: { width: 34, depth: 34, height: 190 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 72, glass: 47 },
    // White aluminium panels; a grey band at the top of each of the nine five-storey cubes.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      return Math.floor(h / 21) !== Math.floor((h + ctx.metersPerBrick) / 21) ? 71 : 15;
    },
    build() {
      // 190 m, 54 storeys in nine segments of five; the pentagon-like plan (~30 m across) turns 90 degrees
      // from bottom to top. No taper.
      return twistedTower({ cx: 17, cz: 17, y0: 0, height: 190, twistDeg: 90,
        shape: t => polygonOf(17, 17, 15.5, 5, 0) });
    }
  };
};
