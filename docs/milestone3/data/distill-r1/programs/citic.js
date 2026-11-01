module.exports = (api) => {
  const { prism, profiledTower, union, chamferedSquare, profile } = api.primitives;
  // OSM outline: a near-square 81 x 77 m plot, axis-aligned; tower centred on it.
  const fp = [[0, 0], [0, 77], [81, 77], [80, 0]];
  const cx = 40.3, cz = 38.6;
  return {
    name: "CITIC Tower (China Zun)", city: "Beijing",
    site: { width: 81, depth: 77, height: 528 },
    scheme: { wall: 28, trim: 19, roof: 70, base: 72, glass: 40 },
    // Champagne-bronze curtain wall: dark tan body, tan spandrel bands, reddish-brown waist and crown.
    facade(b, ctx) {
      if (b.interior) return 28;
      const h = b.layer * ctx.metersPerBrick, t = h / 528;
      if (h < 12) return 72;
      if (h > 505) return 70;
      if (Math.abs(t - 0.6) < 0.015) return 70;
      return Math.floor(h / 40) !== Math.floor((h + ctx.metersPerBrick) / 40) ? 19 : 28;
    },
    rounded: true,
    build() {
      // 528 m, 108 floors. Rounded-square plan 77 m at the base, waisted to ~54 m at 60% of the height and flaring
      // back to ~69 m at the crown, like a ritual zun vessel; a 12 m podium fills the plot.
      const width = profile([[0, 77], [0.15, 66], [0.6, 54], [0.85, 60], [1, 69]]);
      return union(
        prism({ footprint: fp, y0: 0, height: 28 }),
        profiledTower({ y0: 0, height: 528, width, shape: w => chamferedSquare(cx, cz, w, 0.14) })
      );
    }
  };
};
