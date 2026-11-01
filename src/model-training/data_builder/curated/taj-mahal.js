module.exports = (api) => {
  const { prism, cylinder, dome, frustum, profiledTower, profile, polygonOf, union, rect, chamferedSquare } = api.primitives;
  return {
    name: "Taj Mahal", city: "Agra",
    site: { width: 98, depth: 98, height: 73 },
    scheme: { wall: 15, trim: 19, roof: 15, base: 320, glass: null },
    rounded: true,
    // White Makrana marble on a red sandstone base course; a gilded finial.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 320;
      if (h >= 68) return 297;
      return 15;
    },
    build() {
      // Plinth 95 m square, 6.7 m high, with a minaret at each corner (~40 m). The mausoleum is a 56.6 m square with
      // chamfered corners, ~33 m to the parapet; a drum and onion dome rise to ~73 m; four domed chhatris surround it.
      const c = 49;
      const minaret = (x, z) => union(cylinder({ cx: x, cz: z, r: 2.4, y0: 6.7, height: 33 }),
                                      dome({ cx: x, cz: z, r: 2.6, y0: 39.7 }));
      const chhatri = (x, z) => union(cylinder({ cx: x, cz: z, r: 3.6, y0: 33, height: 4 }), dome({ cx: x, cz: z, r: 3.6, y0: 37 }));
      const onion = profile([[0, 18], [0.3, 27], [0.6, 24], [0.85, 12], [1, 2]]);
      return union(
        prism({ footprint: rect(1.5, 1.5, 95, 95), y0: 0, height: 6.7 }),
        prism({ footprint: chamferedSquare(c, c, 56.6, 0.18), y0: 6.7, height: 26.3 }),
        cylinder({ cx: c, cz: c, r: 9.5, y0: 33, height: 9 }),                       // drum
        profiledTower({ y0: 42, height: 26, width: onion, shape: w => polygonOf(c, c, w / 2, 20, 0) }),
        frustum({ cx: c, cz: c, y0: 68, height: 5, w0: 1.6, w1: 0.4 }),              // finial
        chhatri(c - 17, c - 17), chhatri(c + 17, c - 17), chhatri(c - 17, c + 17), chhatri(c + 17, c + 17),
        minaret(5, 5), minaret(93, 5), minaret(5, 93), minaret(93, 93)
      );
    }
  };
};
