module.exports = (api) => {
  const { stages, union } = api.primitives;
  return {
    name: "El Castillo (Temple of Kukulcán)", city: "Chichén Itzá",
    site: { width: 66, depth: 66, height: 24 },
    scheme: { wall: 19, trim: 28, roof: 320, base: 28, glass: null },
    // Limestone terraces with darker string courses; the temple's red-painted upper frieze.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h >= 21.5) return 320;
      return Math.floor(h / 2) !== Math.floor((h + ctx.metersPerBrick) / 2) ? 28 : 19;
    },
    build() {
      // 24 m with the temple. Nine terraces 2 m high on a 55.3 m square base, stepping in to a ~19.5 m platform at
      // 18 m; a 13 m temple 6 m high on top. A 91-step stair (8.9 m wide) climbs the middle of each face.
      const c = 33, tiers = [];
      for (let k = 0; k < 9; k++) { const w = 55.3 - k * 4.45; tiers.push({ y0: k * 2, y1: (k + 1) * 2, w, d: w }); }
      tiers.push({ y0: 18, y1: 24, w: 13, d: 13 });
      // each stair rises at 45 degrees from the foot of the base to the top platform edge
      const stairs = (x, z, y) => {
        if (y < 0 || y >= 18) return false;
        const reach = 27.65 + 1.5 - (y / 18) * (27.65 + 1.5 - 9.75);     // half-width of the stair run at height y
        const dx = Math.abs(x - c), dz = Math.abs(z - c);
        return (dx < 4.45 && dz < reach) || (dz < 4.45 && dx < reach);
      };
      return union(stages(tiers, c, c), stairs);
    }
  };
};
