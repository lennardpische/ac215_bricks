module.exports = (api) => {
  const { prism, union, rect } = api.primitives;
  return {
    name: "Gate of Europe (Torres KIO)", city: "Madrid",
    site: { width: 140, depth: 36, height: 114 },
    scheme: { wall: 72, trim: 4, roof: 72, base: 71, glass: 40 },
    // Dark glass curtain walls with a red-framed grid; grey plinth.
    facade(b, ctx) {
      if (b.interior) return 72;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 71;
      if (h > 110) return 4;
      return Math.floor(h / 12) !== Math.floor((h + ctx.metersPerBrick) / 12) ? 71 : 72;
    },
    build() {
      // Twin 114 m, 26-storey office towers on either side of the Paseo de la Castellana, each ~35 m square and
      // leaning 15 degrees toward the other.
      const lean = Math.tan(15 * Math.PI / 180);
      return union(
        prism({ footprint: rect(0, 0, 35, 35), y0: 0, height: 114, shear: { dx: lean, dz: 0 } }),
        prism({ footprint: rect(105, 0, 35, 35), y0: 0, height: 114, shear: { dx: -lean, dz: 0 } })
      );
    }
  };
};
