module.exports = (api) => {
  return {
    name: "The Leadenhall Building (The Cheesegrater)", city: "London",
    site: { width: 72, depth: 48, height: 225 },
    scheme: { wall: 71, trim: 15, roof: 15, base: 14, glass: 41 },
    // Grey glass, white perimeter bracing bands every ~28 m (the megaframe), yellow core at street level.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (h < 4) return 14;
      return Math.floor(h / 28) !== Math.floor((h + ctx.metersPerBrick) / 28) ? 15 : 71;
    },
    build() {
      // 225 m, 52 storeys. Wedge section: the north face (z = 47) is vertical, the south face slopes back at
      // ~10 degrees, so the 70 m wide floor plates shrink from 46 m deep at the base to ~14 m at the top.
      return (x, z, y) => {
        if (y < 0 || y >= 225 || x < 1 || x >= 71) return false;
        const depth = 46 - 32 * y / 225;
        return z < 47 && z >= 47 - depth;
      };
    }
  };
};
