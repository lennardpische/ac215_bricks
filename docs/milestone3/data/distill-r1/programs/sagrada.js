module.exports = (api) => {
  const { prism, cylinder, union } = api.primitives;
  // OSM outline: Latin cross, nave axis on the diagonal (45 degrees), simplified to 19 points.
  const fp = [[69, 103], [75, 98], [55, 78], [60, 70], [86, 95], [119, 62], [93, 36], [107, 28], [79, 0], [70, 15], [49, 4], [32, 12], [27, 30], [38, 46],
    [32, 53], [19, 42], [24, 23], [13, 19], [0, 34]];
  const cx = 64.5, cz = 47, a = 45 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const P = (u, v) => [cx + u * ca - v * sa, cz + u * sa + v * ca];
  // a Gaudi spire: stacked cylinders narrowing to a point
  const spire = (u, v, r, y0, h) => {
    const [x, z] = P(u, v), parts = [];
    for (let i = 0; i < 6; i++) parts.push(cylinder({ cx: x, cz: z, r: r * (1 - i / 6.5), y0: y0 + h * i / 6, height: h / 6 }));
    return union(...parts);
  };
  return {
    name: "Sagrada Familia", city: "Barcelona",
    site: { width: 119, depth: 103, height: 185 },
    scheme: { wall: 19, trim: 28, roof: 19, base: 28, glass: null },
    // Sandstone body (tan) with darker stone courses; pale tips on the spires.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 2) return 28;
      if (h > 150) return 15;
      return Math.floor(h / 15) !== Math.floor((h + ctx.metersPerBrick) / 15) ? 28 : 19;
    },
    build() {
      // Nave vaults 45 m; Tower of Jesus Christ 172.5 m plus its cross (~185 m) over the crossing, Mary 138 m
      // over the apse, four Evangelists 135 m around Jesus, and twelve apostle spires (98-112 m) in groups of four
      // on the Nativity, Passion and Glory facades.
      const parts = [prism({ footprint: fp, y0: 0, height: 45 })];
      parts.push(spire(0, 0, 9, 45, 140), spire(25, 0, 7, 45, 93));
      for (const [u, v] of [[-11, -11], [-11, 11], [11, -11], [11, 11]]) parts.push(spire(u, v, 5, 45, 90));
      for (const s of [-1, 1]) for (const u of [-9, -3, 3, 9]) parts.push(spire(u, s * 42, 3.5, 0, 108));   // transept facades
      for (const v of [-12, -4, 4, 12]) parts.push(spire(-55, v, 3.5, 0, 112));                             // Glory facade
      return union(...parts);
    }
  };
};
