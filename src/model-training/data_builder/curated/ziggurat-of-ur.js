module.exports = (api) => {
  const { stages, prism, union, rect } = api.primitives;
  return {
    name: "Great Ziggurat of Ur", city: "Ur (Dhi Qar, Iraq)",
    site: { width: 66, depth: 64, height: 30 },
    scheme: { wall: 28, trim: 70, roof: 19, base: 70, glass: null },
    // Fired-brick casing (dark tan) over a mud-brick core; darker bitumen-set courses; pale shrine.
    facade(b, ctx) {
      if (b.interior) return 28;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 70;
      if (h >= 22) return 19;
      return 28;
    },
    build() {
      // c. 2100 BC. Base 64 x 46 m and ~11 m high, a second terrace ~36 x 26 m to ~16.5 m, a third to ~22 m with
      // the shrine on top (~30 m reconstructed). Three stairways meet at a gatehouse on the first terrace: one
      // perpendicular to the north-east face (here z = 0) and two running along it.
      const cx = 33, cz = 40;
      return union(
        stages([
          { y0: 0, y1: 11, w: 64, d: 46 },
          { y0: 11, y1: 16.5, w: 36, d: 26 },
          { y0: 16.5, y1: 22, w: 24, d: 18 },
          { y0: 22, y1: 30, w: 12, d: 10 }
        ], cx, cz),
        prism({ footprint: rect(cx - 3, 0, 6, 17), y0: 0, height: 11 }),            // central stair
        prism({ footprint: rect(1, 13, 26, 4), y0: 0, height: 6 }),                  // side stairs along the face
        prism({ footprint: rect(39, 13, 26, 4), y0: 0, height: 6 })
      );
    }
  };
};
