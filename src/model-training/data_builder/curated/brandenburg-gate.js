module.exports = (api) => {
  const { prism, cylinder, union, rect } = api.primitives;
  return {
    name: "Brandenburg Gate", city: "Berlin",
    site: { width: 66, depth: 13, height: 26 },
    scheme: { wall: 19, trim: 15, roof: 378, base: 28, glass: null },
    // Elbe sandstone (tan); the copper Quadriga in verdigris green.
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (h >= 20.5) return 378;
      return 19;
    },
    build() {
      // 26 m with the Quadriga, 65.5 m wide, 11 m deep. The central gate has twelve 15 m Doric columns in two rows
      // of six, with walls between them forming five passages (the middle one 5.5 m wide); an attic with stepped
      // top carries the Quadriga. Lower guardhouse wings stand at each end.
      const parts = [];
      const xs = [13.5, 20.5, 27.5, 38.5, 45.5, 52.5];               // column centres (wider central passage)
      for (const x of xs) {
        parts.push(cylinder({ cx: x, cz: 1.8, r: 0.9, y0: 0, height: 15 }));
        parts.push(cylinder({ cx: x, cz: 10.7, r: 0.9, y0: 0, height: 15 }));
        parts.push(prism({ footprint: rect(x - 0.7, 2.6, 1.4, 7.4), y0: 0, height: 15 }));   // passage walls
      }
      parts.push(prism({ footprint: rect(11.5, 0.8, 43, 11), y0: 15, height: 3.5 }));        // entablature
      parts.push(prism({ footprint: rect(13, 1.3, 40, 10), y0: 18.5, height: 2 }));           // attic
      parts.push(prism({ footprint: rect(28, 4, 10, 5), y0: 20.5, height: 5.5 }));            // Quadriga
      parts.push(prism({ footprint: rect(0.25, 0.8, 11, 11), y0: 0, height: 11 }));           // guardhouses
      parts.push(prism({ footprint: rect(54.75, 0.8, 11, 11), y0: 0, height: 11 }));
      return union(...parts);
    }
  };
};
