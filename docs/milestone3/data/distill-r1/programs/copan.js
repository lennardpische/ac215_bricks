module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: Niemeyer's S-shaped wave slab and its shopping galleries, ~133 x 43 m, 22 points.
  const fp = [[17, 78], [24, 74], [19, 72], [26, 52], [33, 52], [28, 49], [32, 44], [63, 45], [58, 51], [74, 54], [75, 50], [68, 45], [93, 38], [114, 18],
    [118, 20], [119, 12], [106, 0], [78, 26], [42, 24], [21, 31], [12, 41], [0, 72]];
  return {
    name: "Edificio Copan", city: "Sao Paulo",
    site: { width: 119, depth: 78, height: 119 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 71, glass: 72 },
    // Continuous white concrete brise-soleil fins on every floor, dark recesses between, grey galleries.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 9) return 71;
      return b.layer % 2 ? 15 : 72;
    },
    build() {
      // 118.4 m, 38 storeys, 1,160 apartments: the sinuous S-curve slab rises sheer from a three-storey gallery
      // base; horizontal sunshades wrap every floor.
      return union(prism({ footprint: fp, y0: 0, height: 118.4 }));
    }
  };
};
