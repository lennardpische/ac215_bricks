# Milestone 3 headline: the 12 benchmark landmarks, model 0 vs the studio engine

Every benchmark building from Milestone 1 (`milestone1/baseline/`) rebuilt as a Brick Studio design program in
`src/compiler/studio/programs/<key>.js` (same keys as model 0, module format from `docs/milestone3/PLAN.md`:
`module.exports = { key, title, design(B, Math) }`). For each building:

- `<key>-before.png`: the model-0 render (massing program, voxelised and tiled), copied from `milestone1/baseline/renders/<key>-v0.png`
- `<key>-after.png`: the studio-engine model, default 3/4 view, rendered in real Chrome through the Brick Studio viewer
- `<key>-compare.png`: the two side by side, with the headline numbers

## Numbers

Model-0 columns come from `milestone1/baseline/metrics.csv`. Studio columns come from compiling each program with the
Brick Studio compiler (`studio/src/compile.js`): `errors` includes floating parts (a part not connected to the
baseplate is an error); `weak` = parts held by a single stud that carry a stack (a warning). Liveliness metrics as
defined by `studio/tools/test.js --lively` (targets: landmark occ 55-90% / hero box 75-90%, col/6 >= 1, dep/4 >= 1,
props/40 >= 1, plants 10-45%, studs 40-70%).

| Building | M0 pcs | M0 colours | M0 score | M0 dropped cells | Studio pcs | Studio colours | errors | floating | weak | base (studs) | occ / hero | col/6 | dep/4 | props/40 | plants | studs | figs | image |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---|---:|---:|---:|---:|---:|---:|---|
| CCTV Headquarters | 1,503 | 3 | 92 | 221 | 10,172 | 17 | 0 | 0 | 46 | 64×64 | 32% / 35% | 1.95 | 0.00 | 0.96 | 6% | 12% | 28 | [compare](cctv-compare.png) |
| CITIC Tower (China Zun) | 1,461 | 5 | 92 | 0 | 4,740 | 22 | 0 | 0 | 36 | 48×48 | 25% / 14% | 2.86 | 2.86 | 1.27 | 2% | 51% | 29 | [compare](citic-compare.png) |
| Willis Tower | 1,499 | 2 | 95 | 0 | 5,803 | 18 | 0 | 0 | 51 | 48×48 | 23% / 17% | 2.01 | 2.81 | 0.90 | 4% | 36% | 18 | [compare](willis-compare.png) |
| Empire State Building | 1,497 | 4 | 92 | 0 | 6,984 | 23 | 0 | 0 | 28 | 48×32 | 71% / 79% | 2.90 | 1.94 | 2.64 | 3% | 68% | 8 | [compare](esb-compare.png) |
| Burj Khalifa | 1,463 | 2 | 92 | 0 | 4,154 | 26 | 0 | 0 | 63 | 34×34 | 29% / 48% | 1.90 | 2.96 | 1.80 | 12% | 56% | 8 | [compare](burj-compare.png) |
| Petronas Towers | 1,377 | 3 | 92 | 0 | 8,943 | 26 | 0 | 0 | 87 | 58×40 | 28% / 34% | 0.44 | 2.19 | 0.92 | 9% | 65% | 13 | [compare](petronas-compare.png) |
| Shanghai Tower | 1,543 | 2 | 95 | 0 | 7,955 | 18 | 0 | 0 | 58 | 32×32 | 49% / 61% | 0.34 | 2.19 | 1.30 | 27% | 70% | 6 | [compare](shanghai-compare.png) |
| Taipei 101 | 1,503 | 2 | 91 | 426 | 4,731 | 28 | 0 | 0 | 47 | 40×35 | 44% / 26% | 1.50 | 0.03 | 2.24 | 8% | 52% | 14 | [compare](taipei-compare.png) |
| Washington Monument | 1,455 | 2 | 95 | 0 | 4,030 | 10 | 0 | 0 | 71 | 80×100 | 7% / 8% | 0.02 | 0.02 | 0.59 | 0% | 14% | 0 | [compare](washington-compare.png) |
| Pyramids of Giza | 1,534 | 2 | 94 | 0 | 4,042 | 23 | 0 | 0 | 12 | 112×80 | 28% / 11% | 1.29 | 0.00 | 0.61 | 6% | 71% | 98 | [compare](giza-compare.png) |
| Arc de Triomphe | 1,482 | 2 | 93 | 0 | 4,203 | 24 | 0 | 0 | 11 | 52×42 | 60% / 62% | 0.61 | 0.26 | 2.14 | 5% | 72% | 7 | [compare](arc-compare.png) |
| Pat Neff Hall | 1,492 | 6 | 90 | 104 | 4,920 | 14 | 0 | 0 | 24 | 96×80 | 32% / 31% | 1.17 | 0.75 | 0.20 | 1% | 65% | 0 | [compare](patneff-compare.png) |

Totals: model 0 has 17,809 pieces over the 12 buildings in 2-6 colours each, with 751 cells of overhang dropped
(CCTV, Taipei 101, Pat Neff). The studio programs have 70,677 pieces in 10-28 colours each, with **0 errors and 0
floating parts on all 12**.

## What changed, qualitatively

- **Facade instead of massing.** Model 0 emits solids in metres and tiles them with a random two-tone speckle. The studio
  programs draw the actual skin: CCTV's irregular diagrid (densest at the podium and the overhang), Empire State's
  limestone piers over recessed glass with aluminium spandrels and cornices at each setback, Taipei 101's eight flared
  pagoda segments in teal glass, Petronas' faceted steel shafts and skybridge, the Arc's sculpture groups, cornice and
  attic, Pat Neff's red brick, white portico and gold-domed tower.
- **No dropped cells.** Model 0 dropped part of CCTV's 75 m cantilever and Taipei 101's flared segments (221 and 426
  cells). The studio programs build them as supported structure, and the checker confirms every part is held.
- **Setting.** Every studio model has a site: streets, cabs, lamps, trees, flower beds and figures, the TVCC tower
  beside CCTV, the Mall lawns and reflecting pool around the Washington Monument, the Giza plateau, Baylor's quad.
  Model 0 has none.
- **Colour.** 10-28 colours per model instead of 2-6.

## Caveats

- **Piece budget.** The brief aimed at ~1,500-3,000 pieces per model, to stay close to model 0's ~1,500. The studio
  models are 4,030-10,172 pieces: they are framed as landmark sets (bases from 32x32 to 112x80 studs), not shrunk to
  model 0's budget. A budget-matched version (each rescaled to ~2,500 pieces) is **not done**.
- **Provenance.** The 12 programs start from the existing Brick Studio gallery models of the same buildings
  (`studio/models/arch-*.js` and `uni-baylor-pat-neff.js`, made earlier by the studio agent loop: research, design,
  compile, render, critique, fix). They were converted to the program module format unchanged, with one exception:
  `cctv.js` gained a "Media park" sub-build for M3 (lamps along the Third Ring Road, 200 flowers and grass tufts on
  the lawns, 28 figures on the plaza): props/40 0.36 -> 0.96, plants 0% -> 6%, figs 0 -> 28, pieces 9,630 -> 10,172.
- **Liveliness misses.** dep/4 is about 0 for CCTV, Taipei 101, Washington and Giza (smooth or diagrid skins without
  1-stud relief). Hero occupancy is below the landmark band where the site is large (Washington 7%, CITIC 25%).
  Weak joints remain on every model (11-87; warnings, not errors).
- Giza is framed as the plateau (all three pyramids and the Sphinx); the model-0 benchmark is the Great Pyramid alone.

## Reproduce

Needs the Brick Studio checkout next to the repo (`../studio`, or set `STUDIO=`), Node 18+, and for renders Google
Chrome plus `npm install` in studio (puppeteer-core). Nothing in studio is modified.

```sh
# numbers (pieces, colours, errors, floating, weak)
STUDIO=../studio node docs/milestone3/compare/tools/stats.js cctv citic willis esb burj petronas shanghai taipei washington giza arc patneff > /tmp/stats.jsonl

# liveliness: wrap a program as a showcase entry and run the studio test tool on it
echo "const p = require('$PWD/src/compiler/studio/programs/esb.js'); window.SHOWCASE.push(Object.assign({}, p, { id: p.key }))" > /tmp/esb-shim.js
(cd ../studio && node tools/test.js /tmp/esb-shim.js --lively)

# renders: overlay server (serves studio read-only and injects the programs as models 'm3-<key>'), one shot at a time
STUDIO=$PWD/../studio PORT=8801 node docs/milestone3/compare/tools/serve.js &
mkdir -p /tmp/shots
(cd ../studio && EVAL="$(cat $OLDPWD/docs/milestone3/compare/tools/viewport-eval.js)" STUDIO_URL=http://localhost:8801/ \
   node tools/shot.js "model=show:m3-esb" /tmp/shots/esb.png 1200 900 2500)
kill %1

# side-by-sides (writes <key>-before/after/compare.png here)
python3 docs/milestone3/compare/tools/compare.py . /tmp/shots /tmp/stats.jsonl
```
