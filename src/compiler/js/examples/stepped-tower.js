// Example program file: the format the LLM writes in Milestone 3 (see ENCODING.md, "Program files").
//   compiler compile --program js/examples/stepped-tower.js --target 600
// A program exports one building entry, or a function (api) => entry; api is massing.js, so
// api.primitives has prism, frustum, union, subtract, rect, ... The file name is the building key.
module.exports = (api) => {
  const { prism, union, rect } = api.primitives;
  return {
    name: "Stepped tower (example program)", city: "Example",
    scheme: { wall: 71, trim: 72, roof: 72, base: 72, glass: 41 },
    site: { width: 40, depth: 40, height: 90 },
    // colour per brick: dark grey base course, light grey above (LDraw colour codes)
    facade(b, ctx) { return b.layer < 2 ? 72 : 71; },
    build() {
      // three stacked blocks in metres: a 40 m podium base, a 28 m shaft, a 16 m crown
      return union(
        prism({ footprint: rect(0, 0, 40, 40), y0: 0, height: 20 }),
        prism({ footprint: rect(6, 6, 28, 28), y0: 20, height: 50 }),
        prism({ footprint: rect(12, 12, 16, 16), y0: 70, height: 20 })
      );
    }
  };
};
