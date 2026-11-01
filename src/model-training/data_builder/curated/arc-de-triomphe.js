module.exports = (api) => {
  const { prism, union, subtract, rect } = api.primitives;
  const B = {
    name: "Arc de Triomphe", city: "Paris",
    scheme: { wall: 19, trim: 19, roof: 19, base: 28, glass: null, override(mx, mz, h, color, i) { if (h > 36 && h <= 40 && i.side) return 28; } },
    site: { width: 46, depth: 24, height: 50 },
    // Limestone; a darker attic frieze band.
    facade(b, ctx) { const h = b.layer * ctx.metersPerBrick; return b.interior ? 19 : (h > 36 && h <= 40) ? 28 : 19; },
    build() {
      // 50 m tall, 45 m wide, 22 m deep. Central vault 29.19 m tall x 14.62 m wide (along the axis);
      // transverse vaults 18.68 m tall x 8.44 m wide. Attic set back slightly above ~40 m.
      const body = union(prism({ footprint: rect(0.5, 1, 45, 22), y0: 0, height: 40 }),
                         prism({ footprint: rect(2, 2.5, 42, 19), y0: 40, height: 10 }));
      const vault = (cx, cz, w, h, alongX) => (x, z, y) => {   // rectangular opening with semicircular top
        const u = alongX ? Math.abs(z - cz) : Math.abs(x - cx);
        if (u >= w / 2) return false;
        const r = w / 2, yc = h - r;
        return y < yc || (u * u + (y - yc) * (y - yc) < r * r);
      };
      return subtract(subtract(body, vault(23, 12, 14.62, 29.19, false)), vault(23, 12, 8.44, 18.68, true));
    }
  };
  return B;
};
