# Sample generations (greedy, max_new_tokens 700)

Three of the 40 before/after test prompts, verbatim. Compile results come from the real compiler (target 600).

## Good: `proc-dome-0075` (heldout_building)

The best case: valid, the right primitives (podium prism + cylinder drum + dome), the right overall height (31.5 m), the structure of the reference. The numbers are still wrong (drum radius 0.15 m instead of 19 m, dome placed on top of the full height), so it is valid but only partly faithful.

**Prompt.** The Monarch Rotunda in Milan: a round drum of red sandstone, 38 m in diameter and 9.6 m tall on a 44.6 m square podium 4.8 m high, crowned by a dark blue hemispherical dome (34.2 m across); 31.5 m overall. Spec: drum 38 m dia x 9.6 m; dome 34.2 m dia, dark blue; height 31.5 m.

**Fine-tuned** (compiled=True, valid=True, score=98, pieces=646):

```js
module.exports = (api) => {
  const { cylinder, dome, union, prism, rect } = api.primitives;
  return {
    name: "Monarch Rotunda", city: "Milan",
    site: { width: 44.6, depth: 48.6, height: 31.5 },
    scheme: { wall: 19, trim: 28, roof: 19, base: 28, glass: null },
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 28;
      if (h >= 30.5) return 19;
      if (Math.floor(h / 4.8) !== Math.floor((h + ctx.metersPerBrick) / 4.8)) return 28;
      return 19;
    },
    build() {
      // drum 38 m across and 9.6 m high on a 44.6 m podium; hemispherical dome of radius 14.4 m
      // drum width = podium width / hemisphere = 38 m / 38 m = 0.15 m
      const width = 44.6 - 0.15;
      const height = 31.5;
      return union(
        cylinder({ cx: 21.5, cz: 21.5, r: 0.15, y0: 0, height: 31.5 }),
        dome({ cx: 21.5, cz: 21.5, r: 14.4, y0: 31.5 }),
        prism({ footprint: rect(0, 0, 21.5, 21.5), y0: 0, height: height })
      );
    }
  };
};
```

**Base model, same prompt** (valid=False), first 500 chars:

```
The Monarch Rotunda in Milan: a round drum of red sandstone, 38 meters in diameter and 9.6 meters tall on a 44.6 m square podium 4.8 meters high, crowned by a dark blue hemispherical dome (34.2 m across). Spec: drum 38 m dia x 9.6 m; dome 34.2 m dia, dark blue; height 31.5 m.
```

<details><summary>Reference program (training-data gold)</summary>

```js
module.exports = (api) => {
  const { cylinder, dome, union, prism, rect } = api.primitives;
  return {
    name: "Monarch Rotunda", city: "Milan",
    site: { width: 48.6, depth: 48.6, height: 31.5 },
    scheme: { wall: 320, trim: 19, roof: 272, base: 70, glass: null },
    facade(b, ctx) {
      if (b.interior) return 320;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 70;
      if (h >= 14.4) return 272;
      for (const y of [14.4]) if (h > y - ctx.metersPerBrick && h <= y) return 19;
      return 320;
    },
    build() {
      // drum 38 m across and 9.6 m high on a 4.8 m podium; hemispherical dome of radius 17.1 m
      return union(
        prism({ footprint: rect(2, 2, 44.6, 44.6), y0: 0, height: 4.8 }),   // podium
        cylinder({ cx: 24.3, cz: 24.3, r: 19, y0: 4.8, height: 9.6 }),   // drum
        dome({ cx: 24.3, cz: 24.3, r: 17.1, y0: 14.4 })
      );
    }
  };
};
```
</details>

## Valid but unfaithful: `taj-mahal#p0` (heldout_real_building)

Counted as *valid* (it compiles and the bricks stand up), but it is not the Taj Mahal: the site is 6.7 x 6.7 x 95 m (plinth height copied into the width, plinth width into the height) and the model is one thin tower. Validity measures buildability, not faithfulness; workstream I's footprint IoU / height error are the faithfulness metrics.

**Prompt.** Taj Mahal, Agra: a 95 m square plinth 6.7 m high with a minaret (~40 m) at each corner. On it the white-marble mausoleum, a 56.6 m square with chamfered corners rising ~33 m, carries a drum and an onion dome to ~73 m, ringed by four small domed chhatris. Red sandstone base course, gilded finial.

**Fine-tuned** (compiled=True, valid=True, score=99, pieces=601):

```js
module.exports = (api) => {
  const { profiledTower, profile, union, prism, rect } = api.primitives;
  return {
    name: "Taj Mahal", city: "Agra",
    site: { width: 6.7, depth: 6.7, height: 95 },
    scheme: { wall: 19, trim: 28, roof: 19, base: 28, glass: 40 },
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 28;
      if (h >= 93.2) return 19;
      if (Math.floor(h / 33) !== Math.floor((h + ctx.metersPerBrick) / 33)) return 28;
      return 19;
    },
    build() {
      // 95 m square plinth 6.7 m high, 95 m square with a minaret (~40 m) at each corner
      const width = profile([[0, 6.7], [0.5, 6.7], [1, 6.7]]);   // minaret profile (meters per brick)
      const height = profile([[0, 95], [0.5, 95], [1, 95]]);   // minaret profile (meters per brick)
      return union(
        profiledTower({ y0: 0, height, width, shape: w => w.interior ? 33 : w, y0: 0, height, w0: 6.7, w1: 6.7 }),
        prism({ footprint: rect(0, 0, 6.7, 6.7), y0: 0, height: 73, w0: 6.7, w1: 6.7 })   // drum and dome
      );
    }
  };
};
```

**Base model, same prompt** (valid=False), first 500 chars:

```
Here's a possible solution:

```javascript
const prism = require('../lib/prism');
const profiledTower = require('../lib/profiledTower');
const twistedTower = require('../lib/twistedTower');
const frustum = require('../lib/frustum');
const stages = require('../lib/stages');
const sweep = require('../lib/sweep');
const union = require('../lib/union');
const subtract = require('../lib/subtract');
const cylinder = require('../lib/cylinder');
const dome = require('../lib/dome');
const rect = require(
```

<details><summary>Reference program (training-data gold)</summary>

```js
module.exports = (api) => {
  const { prism, cylinder, dome, frustum, profiledTower, profile, polygonOf, union, rect, chamferedSquare } = api.primitives;
  return {
    name: "Taj Mahal", city: "Agra",
    site: { width: 98, depth: 98, height: 73 },
    scheme: { wall: 15, trim: 19, roof: 15, base: 320, glass: null },
    rounded: true,
    // White Makrana marble on a red sandstone base course; a gilded finial.
    facade(b, ctx) {
      if (b.interior) return 15;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 320;
      if (h >= 68) return 297;
      return 15;
    },
    build() {
      // Plinth 95 m square, 6.7 m high, with a minaret at each corner (~40 m). The mausoleum is a 56.6 m square with
      // chamfered corners, ~33 m to the parapet; a drum and onion dome rise to ~73 m; four domed chhatris surround it.
      const c = 49;
      const minaret = (x, z) => union(cylinder({ cx: x, cz: z, r: 2.4, y0: 6.7, height: 33 }),
                                      dome({ cx: x, cz: z, r: 2.6, y0: 39.7 }));
      const chhatri = (x, z) => union(cylinder({ cx: x, cz: z, r: 3.6, y0: 33, height: 4 }), dome({ cx: x, cz: z, r: 3.6, y0: 37 }));
      const onion = profile([[0, 18], [0.3, 27], [0.6, 24], [0.85, 12], [1, 2]]);
      return union(
        prism({ footprint: rect(1.5, 1.5, 95, 95), y0: 0, height: 6.7 }),
        prism({ footprint: chamferedSquare(c, c, 56.6, 0.18), y0: 6.7, height: 26.3 }),
        cylinder({ cx: c, cz: c, r: 9.5, y0: 33, height: 9 }),                       // drum
        profiledTower({ y0: 42, height: 26, width: onion, shape: w => polygonOf(c, c, w / 2, 20, 0) }),
        frustum({ cx: c, cz: c, y0: 68, height: 5, w0: 1.6, w1: 0.4 }),              // finial
        chhatri(c - 17, c - 17), chhatri(c + 17, c - 17), chhatri(c - 17, c + 17), chhatri(c + 17, c + 17),
        minaret(5, 5), minaret(93, 5), minaret(5, 93), minaret(93, 93)
      );
    }
  };
};
```
</details>

## Bad: `turning-torso#p0` (heldout_real_building)

The typical failure (16 of the 28 invalid fine-tuned outputs): the model starts in the right format, then loops (stage after stage with ever-growing heights, far above 190 m) until it hits 700 tokens, so the file never closes and fails to parse.

**Prompt.** Turning Torso, Malmö: a 190 m, 54-storey residential tower of nine five-storey segments whose pentagon-like plan (about 30 m across) rotates a total of 90 degrees from bottom to top. White aluminium cladding with a grey band at each segment.

**Fine-tuned** (compiled=False, valid=False, score=0, pieces=0):

```js
module.exports = (api) => {
  const { stages } = api.primitives;
  return {
    name: "Malmö Torso", city: "Malmö",
    site: { width: 36, depth: 36, height: 190 },
    scheme: { wall: 19, trim: 28, roof: 19, base: 28, glass: 40 },
    facade(b, ctx) {
      if (b.interior) return 19;
      const h = b.layer * ctx.metersPerBrick;
      if (b.layer === 0) return 28;
      if (h >= 187) return 29;
      if (Math.floor(h / 30) !== Math.floor((h + ctx.metersPerBrick) / 30)) return 28;
      return 19;
    },
    build() {
      // 190 m, 54 storeys, 90 deg rotation from bottom to top
      return stages([
        { y0: 0, y1: 190, w: 36, d: 36 },
        { y0: 190, y1: 287, w: 36, d: 36 },
        { y0: 287, y1: 375, w: 36, d: 36 },
        { y0: 375, y1: 462, w: 36, d: 36 },
        { y0: 462, y1: 541, w: 36, d: 36 },
        { y0: 541, y1: 629, w: 36, d: 36 },
        { y0: 629, y1: 717, w: 36, d: 36 },
        { y0: 717, y1: 804, w: 36, d: 36 },
        { y0: 804, y1: 992, w: 36, d: 36 },
        { y0: 992, y1: 1080, w: 36, d: 36 },
        { y0: 1080, y1: 1164, w: 36, d: 36 },
        { y0: 1164, y1: 1240, w: 36, d: 36 },
        { y0: 1240, y1: 1324, w: 36, d: 36 },
        { y0: 1324, y1: 1400, w: 36, d: 36 },
        { y0: 1400, y1: 1584, w: 36, d:
```

**Base model, same prompt** (valid=False), first 500 chars:

```
Here's a possible solution:

```javascript
const { prism, profiledTower, twistedTower, frustum, stages, sweep, union, subtract, cylinder, dome, rect, chamferedSquare, roundedTriangle, polygonOf, starPlan, profile } = prism.primitives;

const build = (name, city, scheme, site, facade) => {
  const { prism, profiledTower, twistedTower, frustum, stages, sweep, union, subtract, cylinder, dome, rect, chamferedSquare, roundedTriangle, polygonOf, starPlan, profile } = prism.primitives;

  const { prism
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

