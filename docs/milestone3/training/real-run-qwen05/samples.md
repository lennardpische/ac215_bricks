# Sample generations (greedy, max_new_tokens 700, repetition_penalty 1.1)

Three of the 40 before/after test prompts, verbatim. Compile results come from the real compiler (target 600).

## Good: `bank-of-china#p1` (heldout_real_building)

One of the best real-landmark outputs: valid, a tall tower with the right overall proportions and a stepped shaft. It has no triangulated prisms or diagonal facets, and the colour is wrong (grey instead of blue glass).

**Prompt.** Spec: square 52 x 52 m split into 4 triangles from the centre; tops: south 132 m, east 183 m, west 237 m, north 315 m; masts 2.4 m square to 367 m. Medium blue glass, white bands.

**Fine-tuned** (compiled=True, valid=True, score=95, pieces=554):

```js
module.exports = (api) => {
  const { prism, rect, union } = api.primitives;
  return {
    name: "Mastodon", city: "London",
    site: { width: 54, depth: 54, height: 367 },
    scheme: { wall: 0, trim: 72, roof: 72, base: 72, glass: 40 },
    facade(b, ctx) {
      if (b.interior) return 0;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      if (h >= 2.4) return 72;
      for (const y of [2.4]) if (h > y - ctx.metersPerBrick && h <= y) return 72;
      return 0;
    },
    build() {
      // 4 triangles on a 52 x 52 m base, each ~19% narrower
      return union(
        prism({ footprint: rect(1, 1, 52, 52), y0: 0, height: 2.4 }),
        prism({ footprint: rect(13, 13, 36, 36), y0: 2.4, height: 183 }),
        prism({ footprint: rect(23, 23, 26, 26), y0: 2.4, height: 237 }),
        prism({ footprint: rect(34, 34, 18, 18), y0: 2.4, height: 315 })
      );
    }
  };
};
```

**Base model, same prompt** (valid=False), first 500 chars:

```
const { prism, union, ... } = api.primitives;

return {
  name: 'Square 52x52 M Split',
  city: 'Unknown City',
  scheme: 'Unknown Scheme',
  site: {
    width: 52,
    depth: 52,
    height: 0 // Assuming the height is not specified in the spec
  },
  facade(b, ctx) {
    // Facade function implementation
    return b;
  },
  build() {
    // Build function implementation
    return b;
  }
};
```

<details><summary>Reference program (training-data gold)</summary>

```js
module.exports = (api) => {
  const { prism, union, rect } = api.primitives;
  return {
    name: "Bank of China Tower", city: "Hong Kong",
    site: { width: 54, depth: 54, height: 367 },
    scheme: { wall: 41, trim: 15, roof: 71, base: 72, glass: 41 },
    // Blue reflective glass; silver bands where each triangular shaft stops.
    facade(b, ctx) {
      if (b.interior) return 73;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer < 2) return 72;
      for (const y of [132, 183, 237, 315]) if (h > y - ctx.metersPerBrick && h <= y) return 15;
      return h > 315 ? 71 : 73;
    },
    build() {
      // 315 m roof, 367 m to the mast tips. A 52 m square plan split by its diagonals into four triangular
      // shafts that stop at ~132, ~183, ~237 m; the last rises to the roof and carries two masts.
      const o = 1, s = 52, c = [o + s / 2, o + s / 2];
      const tri = (a, b, top) => prism({ footprint: [a, b, c], y0: 0, height: top });
      const sw = [o, o], se = [o + s, o], ne = [o + s, o + s], nw = [o, o + s];
      return union(
        tri(sw, se, 132),   // south quadrant
        tri(se, ne, 183),   // east
        tri(nw, sw, 237),   // west
        tri(ne, nw, 315),   // north quadrant reaches the roof
        prism({ footprint: rect(o + 6, o + s - 5, 2.4, 2.4), y0: 315, height: 52 }),
        prism({ footprint: rect(o + s - 8.4, o + s - 5, 2.4, 2.4), y0: 315, height: 52 })
      );
    }
  };
};
```
</details>

## Valid but empty: `turning-torso#p1` (heldout_real_building)

The compiler gate passes this program (valid, score 100), but it produces **0 bricks**: the twistedTower shape function returns a polygon the voxeliser never hits. 3 of the 26 'valid' Qwen outputs are empty like this, so the README reports a 'valid & non-empty' rate too.

**Prompt.** Spec: height 190 m; pentagonal plan ~31 m across; twist 90 deg; no taper; bands every 21 m. White and light grey.

**Fine-tuned** (compiled=True, valid=True, score=100, pieces=0):

```js
module.exports = (api) => {
  const { twistedTower, polygonOf } = api.primitives;
  return {
    name: "Pentagonal Plan", city: "London",
    site: { width: 45, depth: 45, height: 190 },
    scheme: { wall: 72, trim: 15, roof: 15, base: 71, glass: 40 },
    facade(b, ctx) {
      if (b.interior) return 72;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 71;
      if (h >= 186) return 15;
      if (Math.floor(h / 21) !== Math.floor((h + ctx.metersPerBrick) / 21)) return 15;
      return 72;
    },
    build() {
      // 190 m pentagonal plan, 31 m across, rotating 90 deg from one corner to the other
      return twistedTower({ cx: 22.5, cz: 22.5, y0: 0, height: 190,
        shape: t => polygonOf(22.5, 22.5, 20.5 + (-11.5) * t, 5, 0) });
    }
  };
};
```

**Base model, same prompt** (valid=False), first 500 chars:

```
module.exports = (api) => {
  const { prism, profiledTower, twistedTower, frustum, stages, sweep, union, subtract, cylinder, dome, rect, chamferedSquare, roundedTriangle, polygonOf, starPlan, profile } = api.primitives;
  return {
    name: 'Pentagonal Plan',
    city: 'New York',
    scheme: 'Urban',
    site: {
      width: 31,
      depth: 190,
      height: 190
    },
    facade(b, ctx) {
      // Implement the facade logic here
      console.log('FACADE LOGIC');
    },
    build() {
      /
```

<details><summary>Reference program (training-data gold)</summary>

```js
module.exports = (api) => {
  const { twistedTower, polygonOf } = api.primitives;
  return {
    name: "Turning Torso", city: "Malmö",
    site: { width: 34, depth: 34, height: 190 },
    scheme: { wall: 15, trim: 71, roof: 71, base: 72, glass: 47 },
    // White aluminium panels; a grey band at the top of each of the nine five-storey cubes.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 72;
      return Math.floor(h / 21) !== Math.floor((h + ctx.metersPerBrick) / 21) ? 71 : 15;
    },
    build() {
      // 190 m, 54 storeys in nine segments of five; the pentagon-like plan (~30 m across) turns 90 degrees
      // from bottom to top. No taper.
      return twistedTower({ cx: 17, cz: 17, y0: 0, height: 190, twistDeg: 90,
        shape: t => polygonOf(17, 17, 15.5, 5, 0) });
    }
  };
};
```
</details>

## Bad: `gherkin#p2` (heldout_real_building)

Fails at compile time with `TypeError: p.width is not a function`: it calls profiledTower with numbers where the API wants a width function of height. This is the most common Qwen failure (wrong primitive arguments), not runaway repetition as with SmolLM2.

**Prompt.** Model the Gherkin in the City of London: bullet-shaped glass tower, 180 m tall, bulging to 56 m wide a third of the way up.

**Fine-tuned** (compiled=False, valid=False, score=0, pieces=0):

```js
module.exports = (api) => {
  const { profiledTower, union } = api.primitives;
  return {
    name: "Gherkin Tower", city: "London",
    site: { width: 192, depth: 192, height: 180 },
    scheme: { wall: 379, trim: 15, roof: 15, base: 71, glass: null },
    facade(b, ctx) {
      if (b.interior) return 379;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 71;
      if (h >= 174) return 15;
      return 379;
    },
    build() {
      // 180 m tower, bulging to 56 m at the top, ~3/4 as wide as the entire tower
      return union(
        profiledTower({ y0: 0, height: 180, width: 192, shape: w => { const s = 1 - (w / 192); return [[192 / 3, 192 / 3], [192 / 3 + s, 192 / 3], [192 / 3 + s, 192 / 3 + s / 2], [192 / 3, 192 / 3 + s / 2], [192 / 3, 192 / 3]]; } })
      );
    }
  };
};
```

**Base model, same prompt** (valid=False), first 500 chars:

```
module.exports = (api) => {
  const { prism, profiledTower, twistedTower, frustum, stages, sweep, union, subtract, cylinder, dome, rect, chamferedSquare, roundedTriangle, polygonOf, starPlan, profile } = api.primitives;
  return {
    name: 'Gherkin City Tower',
    city: 'London',
    scheme: 'City of London',
    site: {
      width: 180,
      depth: 56 / 3,
      height: 2 * 56 / 3
    },
    facade(b, ctx) {
      // Implement facade logic here
      console.log('Building facade');
    },
```

<details><summary>Reference program (training-data gold)</summary>

```js
module.exports = (api) => {
  const { profiledTower, profile, polygonOf } = api.primitives;
  return {
    name: "30 St Mary Axe (The Gherkin)", city: "London",
    site: { width: 60, depth: 60, height: 180 },
    scheme: { wall: 71, trim: 272, roof: 272, base: 72, glass: 41 },
    rounded: true,
    // Light grey glass with dark blue glazing spiralling round the tower (diagonals as in CCTV's diagrid).
    facade(b, ctx) {
      if (b.interior) return 71;
      if (b.layer === 0) return 72;
      const s = 8, mod = (v) => ((v % s) + s) % s;
      return mod(b.x + b.z + b.layer) < 2 ? 272 : 71;
    },
    build() {
      // 180 m, 41 floors. Circular plan 49 m across at street level, widest (56.15 m) at the 16th floor (~65 m),
      // curving in to a ~25 m lens at the top and closing in a glass dome.
      const width = profile([[0, 49], [0.36, 56.2], [0.7, 47], [0.9, 30], [1, 6]]);
      return profiledTower({ y0: 0, height: 180, width, shape: w => polygonOf(30, 30, w / 2, 24, 0) });
    }
  };
};
```
</details>

