# Vendored Brick Studio engine

Verbatim copies (no edits) of the Brick Studio engine files the compiler container needs for `--engine studio`.

| File | Source | Source mtime | Copied | sha256 (first 16) |
|---|---|---|---|---|
| `parts.js` | `ConstructAI/studio/src/parts.js` | 2026-09-29 | 2026-11-01 | `58b3b8f5192ba4e0` |
| `compile.js` | `ConstructAI/studio/src/compile.js` | 2026-10-14 | 2026-11-01 | `a72888ebc81a3922` |
| `kits.js` | `ConstructAI/studio/src/kits.js` | 2026-10-14 | 2026-11-01 | `8a6e868feea3c923` |

Source path on Gianfranco's machine: `~/Library/CloudStorage/OneDrive-Personal/Desktop/Harvard/ConstructAI/studio/src/`
(Brick Studio is not in this repo and not under git, so the date and hash are the version record).

`index.js` (ours) loads them in Node and returns `{ Parts, Compiler }`. What runs: `Compiler.compile` (design script ->
voxels -> bricks -> validate + repair -> build steps), `Compiler.validate`, `Compiler.toLDraw`, `Compiler.toCSV`.
What does not: the THREE.js geometry in `parts.js` (lazy, never called), the app, renderer, manual and Claude client
(`app.js`, `render.js`, `manual.js`, `claude.js` are not copied).

To update: copy the three files again from `studio/src/`, update this table, run `uv run pytest -q` in `src/compiler`.
