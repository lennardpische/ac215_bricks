module.exports = (api) => {
  const { prism, cylinder, frustum, profiledTower, profile, polygonOf, union, rect } = api.primitives;
  return {
    name: "St. Peter's Basilica", city: "Vatican City",
    site: { width: 140, depth: 200, height: 136.6 },
    scheme: { wall: 19, trim: 15, roof: 71, base: 28, glass: null },
    rounded: true,
    // Travertine facade and walls, lead-grey dome with white ribs reading as a light band at the drum.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h >= 74) return 71;
      if (h >= 46 && h < 74) return 15;
      return 19;
    },
    build() {
      // Facade 114.7 m wide and 45.5 m high; the nave runs ~90 m back to a Greek-cross body ~140 m across. The
      // dome (42 m inside) on a drum to ~74 m, the shell to ~118 m, the lantern and cross to 136.6 m.
      const cx = 70, cz = 150;
      return union(
        prism({ footprint: rect(12.6, 0, 114.7, 20), y0: 0, height: 45.5 }),       // facade block
        prism({ footprint: rect(40, 20, 60, 90), y0: 0, height: 46 }),             // nave
        prism({ footprint: rect(0, 110, 140, 80), y0: 0, height: 46 }),            // crossing and transepts
        cylinder({ cx, cz, r: 26, y0: 46, height: 28 }),                           // drum
        profiledTower({ y0: 74, height: 44, width: profile([[0, 50], [0.5, 42], [0.85, 24], [1, 10]]),
          shape: w => polygonOf(cx, cz, w / 2, 24, 0) }),
        cylinder({ cx, cz, r: 4.5, y0: 118, height: 12 }),                         // lantern
        frustum({ cx, cz, y0: 130, height: 6.6, w0: 3, w1: 0.5 })
      );
    }
  };
};
