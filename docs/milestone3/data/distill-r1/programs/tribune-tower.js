module.exports = (api) => {
  const { prism, polygonOf, union, rect } = api.primitives;
  // OSM outline: the tower and its newspaper plant behind, ~92 x 68 m, axis-aligned.
  const fp = [[93, 67], [91, 0], [0, 3], [1, 25], [21, 24], [22, 38], [5, 38], [1, 41], [1, 66], [6, 69]];
  const tx = 74, tz = 34;
  return {
    name: "Tribune Tower", city: "Chicago",
    site: { width: 93, depth: 69, height: 141 },
    scheme: { wall: 19, trim: 15, roof: 19, base: 28, glass: null },
    // Indiana limestone (tan) with pale tracery; darker plinth.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 3) return 28;
      if (h > 100 && h <= 104) return 15;
      return 19;
    },
    build() {
      // 141 m Neo-Gothic tower on Michigan Avenue: a ~30 m square shaft to ~104 m, then the octagonal crown ringed
      // by flying buttresses, a lantern stage and the top at 141 m; the plant fills the rest of the outline (~25 m).
      return union(
        prism({ footprint: fp, y0: 0, height: 25 }),
        prism({ footprint: rect(tx - 15, tz - 15, 30, 30), y0: 0, height: 104 }),
        prism({ footprint: polygonOf(tx, tz, 15, 8, 22.5), y0: 104, height: 14 }),
        prism({ footprint: polygonOf(tx, tz, 11, 8, 22.5), y0: 118, height: 12 }),
        prism({ footprint: polygonOf(tx, tz, 7, 8, 22.5), y0: 130, height: 11 })
      );
    }
  };
};
