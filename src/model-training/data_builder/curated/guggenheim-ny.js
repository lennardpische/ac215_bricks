module.exports = (api) => {
  const { cylinder, prism, union, rect } = api.primitives;
  return {
    name: "Solomon R. Guggenheim Museum", city: "New York",
    site: { width: 76, depth: 48, height: 42 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 71, glass: 40 },
    rounded: true,
    // White painted concrete bands with recessed light-grey glazing slots between them.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 71;
      for (let k = 1; k < 6; k++) { const y = 4.6 * k; if (h > y - ctx.metersPerBrick && h <= y) return 71; }
      return 15;
    },
    build() {
      // The rotunda is an inverted ziggurat: a spiral ramp whose turns widen upward, from ~30 m across at the
      // ground to ~42 m at the top, about 28 m high in six turns. A low "monitor" wing to the north and the 1992
      // ten-storey limestone tower behind it.
      const cx = 22, cz = 24, parts = [];
      for (let k = 0; k < 6; k++) parts.push(cylinder({ cx, cz, r: 15 + k * 1.2, y0: k * 4.6, height: 4.6 }));
      parts.push(prism({ footprint: rect(42, 8, 22, 26), y0: 0, height: 12 }));     // monitor
      parts.push(prism({ footprint: rect(52, 26, 22, 20), y0: 0, height: 42 }));    // annex tower
      return union(...parts);
    }
  };
};
