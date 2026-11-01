module.exports = (api) => {
  const { prism, cylinder, union } = api.primitives;
  // OSM outline (local metres): the full Fifth Avenue lot, its long side turned 29 degrees off the x axis.
  const fp = [[0, 52], [113, 115], [142, 63], [29, 0]];
  const cx = 71, cz = 57.5, a = 29 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  // box of w x d metres centred on the lot, aligned with the street grid
  const box = (w, d) => [[-w / 2, -d / 2], [w / 2, -d / 2], [w / 2, d / 2], [-w / 2, d / 2]].map(([u, v]) => [cx + u * ca - v * sa, cz + u * sa + v * ca]);
  return {
    name: "Empire State Building", city: "New York",
    site: { width: 142, depth: 115, height: 444 },
    scheme: { wall: 19, trim: 15, roof: 72, base: 72, glass: 47 },
    // Indiana limestone with pale setback bands; grey granite base and a silver mooring mast.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 6) return 72;
      if (h > 320) return 71;
      for (const s of [25, 90, 110, 272]) if (h > s - ctx.metersPerBrick && h <= s) return 15;
      return 19;
    },
    build() {
      // 102 storeys, roof 381 m, antenna tip 443 m. Five-storey base fills the 129 x 57 m lot; setbacks at the
      // 6th, 21st, 25th, 72nd and 81st floors step the shaft in; the mast rises from 320 to 372 m, then the antenna.
      return union(
        prism({ footprint: fp, y0: 0, height: 25 }),
        prism({ footprint: box(100, 46), y0: 25, height: 65 }),
        prism({ footprint: box(88, 40), y0: 90, height: 20 }),
        prism({ footprint: box(72, 36), y0: 110, height: 162 }),
        prism({ footprint: box(54, 30), y0: 272, height: 48 }),
        prism({ footprint: box(22, 18), y0: 320, height: 52 }),
        cylinder({ cx, cz, r: 4, y0: 372, height: 71 })            // antenna (widened to read at brick scale)
      );
    }
  };
};
