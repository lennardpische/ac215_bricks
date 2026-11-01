module.exports = (api) => {
  const { prism, sweep, union, rect } = api.primitives;
  // OSM outline: the 158 x 168 m site square (axis-aligned) with the open court in the middle.
  return {
    name: "CCTV Headquarters", city: "Beijing",
    site: { width: 158, depth: 168, height: 245 },
    scheme: { wall: 72, trim: 71, roof: 72, base: 71, glass: 40 },
    // Dark glass behind a light grey steel diagrid; black plinth.
    facade(b, ctx) {
      if (b.layer === 0) return 0;
      if (b.interior) return 72;
      const s = ctx.diagPeriod, mod = n => ((n % s) + s) % s;
      return mod(b.x + b.z + b.layer) === 0 || mod(b.x - b.z - b.layer) === 0 ? 71 : 72;
    },
    build() {
      // 51 floors, 234 m (245 m to the roof plant). Two 50 m towers lean ~6 degrees toward each other in both plan
      // axes from an L-shaped 40 m podium on the west and south sides, and meet in a 13-storey cantilevered
      // overhang (~56 m deep) at 178 m. Seen from above the loop closes around a central court.
      const tan6 = Math.tan(6 * Math.PI / 180), s = 50;
      const aTop = s / 2 + tan6 * 234, bTop = [158 - s / 2 - tan6 * 210, 168 - s / 2 - tan6 * 210];
      return union(
        prism({ footprint: [[0, 0], [s, 0], [s, 118], [158, 118], [158, 168], [0, 168]], y0: 0, height: 40 }),
        prism({ footprint: rect(0, 0, s, s), y0: 0, height: 234, shear: { dx: tan6, dz: tan6 } }),
        prism({ footprint: rect(158 - s, 168 - s, s, s), y0: 0, height: 210, shear: { dx: -tan6, dz: -tan6 } }),
        sweep({ path: [[aTop, 178, aTop], [bTop[0], 178, aTop], [bTop[0], 178, bTop[1]]], w: s, d: s, h: 56 }),
        prism({ footprint: rect(aTop - 10, aTop - 10, 20, 20), y0: 234, height: 11 })   // roof plant
      );
    }
  };
};
