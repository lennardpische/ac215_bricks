module.exports = (api) => {
  const { prism, cylinder, dome, frustum, union, rect } = api.primitives;
  return {
    name: "Hagia Sophia", city: "Istanbul",
    site: { width: 84, depth: 84, height: 62 },
    scheme: { wall: 4, trim: 19, roof: 71, base: 320, glass: null },
    rounded: true,
    // Rose-red plastered walls (now pinkish ochre), lead-grey domes, pale stone minarets.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      const [mx, mz] = ctx.toM(b.x, b.z);
      const minaret = (mx < 8 || mx > 76) && (mz < 8 || mz > 76);
      if (minaret) return 15;
      if (h >= 40) return 71;
      return 19;
    },
    build() {
      // Main block ~70 x 75 m to ~25 m; a square base around the central dome to ~40 m; the 31 m dome rises to
      // 55.6 m with half-domes east and west; four minarets (~60 m) at the corners of the precinct.
      const cx = 42, cz = 42;
      const minaret = (x, z) => union(cylinder({ cx: x, cz: z, r: 2, y0: 0, height: 50 }),
                                      frustum({ cx: x, cz: z, y0: 50, height: 10, w0: 4, w1: 0.5 }));
      return union(
        prism({ footprint: rect(7, 4.5, 70, 75), y0: 0, height: 25 }),
        prism({ footprint: rect(25, 25, 34, 34), y0: 25, height: 15 }),            // dome base and buttress piers
        dome({ cx, cz, r: 15.6, y0: 40 }),
        dome({ cx: cx - 15, cz, r: 13, y0: 25 }), dome({ cx: cx + 15, cz, r: 13, y0: 25 }),   // half-domes
        minaret(4, 4), minaret(80, 4), minaret(4, 80), minaret(80, 80)
      );
    }
  };
};
