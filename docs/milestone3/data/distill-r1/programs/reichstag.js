module.exports = (api) => {
  const { prism, dome, cylinder, union, subtract, rect } = api.primitives;
  // OSM outline: the 104 x 138 m palace (axis-aligned, long side along z) with two light courts.
  const fp = [[96, 84], [104, 83], [104, 56], [96, 55], [94, 0], [6, 5], [9, 49], [0, 53], [0, 85], [9, 88], [10, 137], [93, 138]];
  return {
    name: "Reichstag building", city: "Berlin",
    site: { width: 104, depth: 138, height: 48 },
    scheme: { wall: 19, trim: 28, roof: 71, base: 28, glass: 47 },
    // Sandstone (tan) with dark tan cornices; Foster's glass dome in trans-clear over a grey roof.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 2) return 28;
      if (h > 29) return 47;
      if (h > 24 && h <= 27) return 28;
      return 19;
    },
    build() {
      // Wallot's palace: ranges ~27 m to the cornice round two courtyards, four corner towers to ~40 m, and the
      // glass dome (40 m across, 23.5 m high) over the plenary hall, its top at ~47 m.
      const tower = (x, z) => prism({ footprint: rect(x, z, 18, 16), y0: 0, height: 40 });
      return union(
        subtract(prism({ footprint: fp, y0: 0, height: 27 }),
          union(prism({ footprint: rect(38, 28, 28, 15), y0: 0, height: 27 }), prism({ footprint: rect(38, 95, 28, 15), y0: 0, height: 27 }))),
        tower(6, 4), tower(78, 4), tower(9, 119), tower(76, 121),
        cylinder({ cx: 52, cz: 69, r: 21, y0: 27, height: 3 }),
        dome({ cx: 52, cz: 69, r: 18, y0: 30 })
      );
    }
  };
};
