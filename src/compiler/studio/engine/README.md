# Vendored Brick Studio engine

Verbatim copies (no edits) of the Brick Studio engine files the compiler container needs for `--engine studio`.

| File | Source | Source mtime | Copied | sha256 (first 16) |
|---|---|---|---|---|
| `parts.js` | `ConstructAI/studio/src/parts.js` | 2026-12-10 | 2026-12-10 | `2b87a002c37e303d` |
| `compile.js` | `ConstructAI/studio/src/compile.js` | 2026-12-01 | 2026-12-10 | `37cfbb803525eeb1` |
| `kits.js` | `ConstructAI/studio/src/kits.js` | 2026-10-14 | 2026-11-01 | `8a6e868feea3c923` |

Source path on Gianfranco's machine: `~/Library/CloudStorage/OneDrive-Personal/Desktop/Harvard/ConstructAI/studio/src/`
(Brick Studio is not in this repo and not under git, so the date and hash are the version record).

`index.js` (ours) loads them in Node and returns `{ Parts, Compiler }`. What runs: `Compiler.compile` (design script ->
voxels -> bricks -> validate + repair -> build steps), `Compiler.validate`, `Compiler.toLDraw`, `Compiler.toCSV`.
What does not: the THREE.js geometry in `parts.js` (lazy, never called), the app, renderer, manual and Claude client
(`app.js`, `render.js`, `manual.js`, `claude.js` are not copied; the web app has its own React port of the manual in
`src/frontend-app/src/viewer/manual.js` and `components/Manual.jsx`).

## Sync history

- **2026-12-10** (`compile.js`, `parts.js` re-copied; `kits.js` unchanged):
  - `B.options({ avoid: ['brick 1x8 darkred', ...] })`: brick / plate / tile sizes the brickifier must not use in a
    colour (e.g. sizes a supplier does not stock); 1x1 is never avoided.
  - `buildOrder` pass at the end of `plan()`: a topological sort of the main-build parts so nothing is placed after a
    part that sits on it or closely covers it (a tree's foot plate after its trunk, a foundation after its coping).
    Sub-build sections and attach steps keep their place. Piece counts and validation are unchanged for every bundled
    program (all 15 compile with 0 errors); step counts go up by 1-30% because a moved part becomes its own step
    (e.g. harvard-hall 1,850 -> 2,400 steps, cctv 1,407 -> 1,485).
  - New part type `dog` (minifig-scale dog, Pick a Brick "DOG W. DECO") with its three.js shape.
  - Already present from the 2026-11-01 copy and now used by the web app's building manual: `Compiler.bom`,
    `Compiler.toRebrickableCSV`, `Compiler.rebrickableLots`.

To update: copy the three files again from `studio/src/`, update this table, run `uv run pytest -q` in `src/compiler`.
