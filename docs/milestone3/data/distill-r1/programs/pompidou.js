module.exports = (api) => {
  const { prism, union, subtract } = api.primitives;
  // OSM outline: the 166 x 60 m block, long axis turned ~108 degrees (running near z), with the entrance stair.
  const fp = [[114, 19], [58, 0], [52, 17], [50, 16], [52, 13], [47, 11], [43, 23], [47, 24], [0, 156], [58, 177]];
  const cx = 56.9, cz = 87.8, a = 109 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const box = (u, v, w, d) => [[u - w / 2, v - d / 2], [u + w / 2, v - d / 2], [u + w / 2, v + d / 2], [u - w / 2, v + d / 2]].map(([p, q]) => [cx + p * ca - q * sa, cz + p * sa + q * ca]);
  return {
    name: "Centre Pompidou", city: "Paris",
    site: { width: 115, depth: 177, height: 42 },
    scheme: { wall: 47, trim: 15, roof: 15, base: 71, glass: 47 },
    // Exposed services in colour-coded bands (blue air, green water, yellow electrics, red circulation) over a white frame.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 1.5) return 71;
      return [15, 1, 2, 14, 4, 15][Math.floor(h / 7) % 6];
    },
    build() {
      // 166 m long, 60 m deep, 42 m: six column-free floors inside an exposed steel frame; the building is a box
      // with the external structure and escalator tube on the piazza side.
      return union(
        prism({ footprint: fp, y0: 0, height: 4 }),
        prism({ footprint: box(0, 2, 166, 52), y0: 0, height: 42 })
      );
    }
  };
};
