module.exports = (api) => {
  const { prism, union } = api.primitives;
  // OSM outline: Barlow's train shed and the 2007 extension, ~449 m long on an axis turned ~65 degrees.
  const fp = [[196, 209], [98, 0], [0, 49], [102, 260], [111, 256], [112, 261], [99, 264], [133, 368], [142, 364], [156, 392], [171, 388], [200, 444],
    [275, 411], [181, 217]];
  const a = 64.5 * Math.PI / 180, ca = Math.cos(a), sa = Math.sin(a);
  const ox = 99, oz = 105, P = (u, v) => [ox + u * ca - v * sa, oz + u * sa + v * ca];   // u runs north along the platforms
  const box = (u0, u1, v0, v1) => [[u0, v0], [u1, v0], [u1, v1], [u0, v1]].map(([u, v]) => P(u, v));
  return {
    name: "St Pancras railway station", city: "London",
    site: { width: 275, depth: 444, height: 31 },
    scheme: { wall: 320, trim: 19, roof: 73, base: 72, glass: 47 },
    // Red brick walls with stone dressings; the shed roof in pale blue ironwork and glass.
    facade(b, ctx) {
      if (b.interior) return 320;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 1.5) return 72;
      if (h > 9) return 73;
      return h > 7.5 ? 19 : 320;
    },
    build() {
      // Barlow's single-span shed: 73 m wide, 210 m long, its pointed iron arch 30.5 m high over the platforms
      // (modelled as stepped vault slices), and the long flat-roofed 2007 extension to the north.
      const parts = [prism({ footprint: fp, y0: 0, height: 9 })];
      const prof = [[9, 36.5], [14, 33], [19, 28], [23, 22], [26.5, 15], [29, 8], [30.5, 3]];
      for (let i = 0; i < prof.length; i++) {
        const [y0, half] = prof[i], y1 = i + 1 < prof.length ? prof[i + 1][0] : 30.5;
        if (y1 > y0) parts.push(prism({ footprint: box(-30, 180, -half + 0, half), y0, height: y1 - y0 }));
      }
      parts.push(prism({ footprint: box(-30, 180, -3, 3), y0: 29, height: 1.5 }));
      parts.push(prism({ footprint: box(180, 400, -25, 25), y0: 9, height: 6 }));
      return union(...parts);
    }
  };
};
