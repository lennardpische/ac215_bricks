# Baseline: compiler "model 0" (September 17, 2026)

The first working version of ConstructAI, before the Brick Studio app and every later improvement. It is the Milestone 1 baseline.

## How it works

1. **The LLM writes a massing program.** A language model writes a *parametric massing program* for each building, in real-world metres. The vocabulary is the one architects use: boxes, extrusions, tapers, twists, setbacks, vaults, spines. `code/ENCODING.md` describes it. The programs are in `code/massing.js`.
2. **The compiler turns it into bricks.** A deterministic compiler (`code/core.js`, `code/massing.js`) takes over:
   - it picks a scale so the model lands near a piece budget (1,500 here);
   - it samples the program onto a stud grid at plate resolution;
   - it tiles each layer with catalogue bricks, plates, tiles and slopes.
3. **A validator checks the result.** It looks for collisions, floating and disconnected parts, and weak joints, then scores the model out of 100.
4. **The model is exported.** The output is LDraw (`.ldr`, which opens in Studio, LeoCAD and LDCad) plus a parts list (`-parts.csv`: BrickLink part id, name, LDraw colour code, quantity).

## Contents

| Path | What it is |
|---|---|
| `models/*.ldr`, `models/*-parts.csv` | The original model-0 exports of all 12 buildings, from `examples/v0/` |
| `renders/<building>-v0.png` | Renders of each baseline model |
| `renders/overview-v0.png` | All 12 in one image |
| `metrics.csv` | Scale, pieces, colours, dropped cells, validator score and weak joints per building |
| `code/massing.js` | The building programs (12 landmarks, in metres) and the compiler: sampling, piece-budget scale search, brick/plate/tile/slope tiling. Run with `version: "0"` for the baseline |
| `code/core.js` | Brick catalogue, grid tiler helpers, validator (collisions, floating, disconnected, weak joints, score) and LDraw/CSV export |
| `code/ENCODING.md` | The massing-program format the LLM writes |
| `reproduce-v0.js` | Regenerates the baseline from `code/` |

## Results (1,500-piece budget)

| Building | Scale | Pieces | Colours | Dropped cells | Validator | Weak joints |
|---|---|---|---|---|---|---|
| CCTV Headquarters | 1:816 | 1,503 | 3 | 221 | 92 | 4 |
| CITIC Tower | 1:722 | 1,461 | 5 | 0 | 92 | 0 |
| Willis Tower | 1:521 | 1,499 | 2 | 0 | 95 | 0 |
| Empire State Building | 1:466 | 1,497 | 4 | 0 | 92 | 0 |
| Burj Khalifa | 1:768 | 1,463 | 2 | 0 | 92 | 0 |
| Petronas Towers | 1:798 | 1,377 | 3 | 0 | 92 | 2 |
| Shanghai Tower | 1:729 | 1,543 | 2 | 0 | 95 | 0 |
| Taipei 101 | 1:495 | 1,503 | 2 | 426 | 91 | 9 |
| Washington Monument | 1:144 | 1,455 | 2 | 0 | 95 | 0 |
| Great Pyramid of Giza | 1:783 | 1,534 | 2 | 0 | 94 | 0 |
| Arc de Triomphe | 1:166 | 1,482 | 2 | 0 | 93 | 0 |
| Pat Neff Hall (Baylor) | 1:160 | 1,492 | 6 | 104 | 90 | 17 |

**What the baseline does well.** Every model compiles and validates, with no collisions or floating parts. Silhouettes and proportions follow published dimensions. The output is a real parts list.

**Where it falls short, and what the project must improve:**
- **Massing only:** 2–6 colours, and no windows, facade rhythm, roofs, people or setting.
- **Wasted pieces:** up to about 38% of pieces are hidden fill inside the volume.
- **Overhangs:** the CCTV loop and Taipei 101's flares drop 221–426 cells because they can't be bridged.
- **No real-part renderer:** there are no instructions and no loop that checks how the model looks.

## Reproduce

From the repo root:

```
node milestone1/baseline/reproduce-v0.js        # writes milestone1/baseline/regenerated/
```

The output is byte-identical to `models/` (all 24 files checked), with the same piece counts and scores as `metrics.csv`. It needs only Node.js 18+, with no dependencies.

**Note on the code:** these are the compiler files as they are today. They also contain the later 0.1–0.3 code paths behind the `version` flag, but `version: "0"` takes only the original model-0 path, which is why the output matches exactly.
