module.exports = (api) => {
  const { prism, union, rect } = api.primitives;
  return {
    name: "Marina Bay Sands", city: "Singapore",
    site: { width: 260, depth: 64, height: 200 },
    scheme: { wall: 71, trim: 15, roof: 288, base: 72, glass: 41 },
    // Silver-grey glass hotel towers, white SkyPark deck with green planting on top.
    facade(b, ctx) {
      if (b.interior) return 71;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      if (h >= 196) return 288;
      if (h >= 191) return 15;
      return 71;
    },
    build() {
      // Three 55-storey hotel towers, 194 m tall, about 70 m apart; each tower ~25 m wide and ~60 m deep.
      // The 340 m SkyPark spans all three and cantilevers ~67 m past the north tower (shortened here to ~45 m).
      const tower = x => prism({ footprint: rect(x, 2, 25, 60), y0: 0, height: 194 });
      return union(
        tower(10), tower(80), tower(150),
        prism({ footprint: rect(5, 13, 220, 38), y0: 191, height: 6 }),   // SkyPark deck
        prism({ footprint: rect(5, 13, 220, 38), y0: 197, height: 3 })    // planting and pool
      );
    }
  };
};
