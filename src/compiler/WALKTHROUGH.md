# Compiler walkthrough (read this before the TF meeting)

Five minutes on what happens to one building inside the compiler container, and the "why" behind it.
Format details are in `js/ENCODING.md`; commands are in `README.md`.

## One request, end to end

`docker compose run --rm compiler pipeline --buildings washington --target 300`

1. **`compiler/cli.py` (Python).** Parses the arguments, resolves `$DATA_DIR` (`/data` in the container) and runs
   `node js/run.js ...`. It does no compiling: the course wants a uv/pyproject per container, the compiler is JS.
2. **`js/run.js` (glue).** Picks the building(s): a key from `massing.js` (`BUILDINGS.washington`) or a program
   file passed with `--program` (the Milestone 3 path, where the LLM writes the file). Then runs the three steps
   and writes files under `/data/outputs/<run-id>/<building>/`.
3. **compile (`massing.js`).**
   - The building is a **massing program**: its shape as solids in metres (`prism`, `frustum`, `sweep`,
     `union`, `subtract`, ...). Example: the Washington Monument is a tall `frustum` with a pyramid cap.
   - **Sampling** (`sampleEnvelope`): the solid is sampled on the LEGO grid. One stud is `metersPerStud`
     metres; one plate is 0.4 stud tall (3.2 mm vs 8 mm). Every stud cell on every plate level is in or out.
   - **Scale search** (`generateBuilding`): the compiler does not know the scale up front. It tries ~80 scales
     from coarse to fine and keeps the one whose piece count is closest to `--target`. Piece count is not
     monotonic in scale (grid parity), so it scans instead of bisecting.
   - **Colour** per exposed cell from the building's `scheme` / `facade` (walls, trim, roof, glass bands).
     Interior cells are wildcards so they merge into big bricks.
   - **Tiling** (`core.js tileCells`): each layer's cells become catalogue parts (bricks where three plates are
     free, plates elsewhere, tiles on tops, slopes on one-stud steps). Seams are staggered against the layer
     below so the model interlocks. A part covers only cells of one colour.
   - Output: `model.json` (every part: id, position, size, colour).
4. **validate (`core.js validateModel`).** Checks the model, not the program:
   - **collisions**: two parts claiming the same cell;
   - **floating**: a part with nothing under it that has studs (tiles and slopes give no studs);
   - **disconnected**: parts not connected to the ground through the support graph;
   - **weak joints**: parts resting on less than 34% of their footprint (a warning).
   Score = 100 minus penalties (fatal problems, weak joints, too many part/colour combinations).
   Output: `validation.json`.
5. **export (`core.js toLDraw`, `toCSV`).** `<building>.ldr` (LDraw, opens in Studio/LDView, one line per part)
   and `<building>-parts.csv` (part, colour, quantity: what you'd order). `metrics.csv` gets one row per building
   in the run: the benchmark table (milestone1/baseline/metrics.csv is the same table for model 0).

`--version` picks the compiler generation: `0` is the Milestone 1 baseline (default); `0.1` to `0.3` add
detail passes (storey courses with glass, trim bands, ledges, symmetry, landscape). Same program, more detail.

## Engine 2: Brick Studio (Milestone 3)

`compiler pipeline --engine studio --buildings memorial-hall`

Same container, same three steps, same files; `js/run.js` hands the steps to `js/run_studio.js`.

1. **The program** is a Brick Studio design script (`studio/programs/memorial-hall.js`): JavaScript calls on a builder
   `B` in studs and plates: volumes (`B.box`, `B.walls`, `B.cylinder`), roofs (`B.gable`, `B.hip`), real parts
   (`B.window`, `B.door`, `B.part`), facade helpers (`B.bands`, `B.ribs`, `B.recessWindows`) and the setting (`B.path`,
   `B.featureTree`, `B.scatter`, figures, lamps). Reference: `studio/LANGUAGE.md`.
2. **compile** (`studio/engine/compile.js`, vendored unchanged from Brick Studio): runs the script, turns voxels into
   real bricks, plates, tiles and slopes in a running bond, checks connectivity and repairs floating parts, and
   plans sub-builds and steps. No scale search: the design sets its own size.
3. **validate** re-runs the engine's validator on `model.json` (collisions, parts not connected to the baseplate,
   weak joints), computes the liveliness metrics (`studio/lively.js`: footprint, facade colour and depth rhythm,
   props, plants, studs, figures) and the 0-100 score (`studio/score.js`, formula in README).
4. **export**: LDraw with build steps and a BrickLink parts list, from the engine's own exporters.

**Why a second engine?** Model 0 (massing) is valid but bare: 2-6 colours, no facade, no setting, overhangs dropped.
The studio language describes what makes a model read as the building (windows, bands, roofs, trees, people) and
its 371 gallery models show an agent loop can write it. Keeping it behind the same CLI and output contract means the
generator, evaluation, pipeline and API do not care which engine produced a model, and the old benchmark still runs.
**Why vendor instead of import?** Brick Studio is not in this repo; a dated copy makes the container reproducible.

## Why it is built this way (likely TF questions)

- **Why not have the LLM place bricks directly?** A 3,000-piece model is 3,000 coordinates; LLMs drift, collide
  and float parts. A massing program is ~10 lines in the units sources use (metres, angles, heights), and the
  deterministic compiler guarantees a valid model. The LLM decides *what*; the compiler decides *how*.
- **Why metres and a scale search?** The same program gives a 300-piece desk model or a 3,000-piece display
  model; the piece budget is one number.
- **Why validate if the compiler is deterministic?** Programs (especially LLM-written ones in M3) can describe
  overhangs and thin parts that cannot stand. The validator is the hard check, and its score is the metric.
- **Why JavaScript?** It also runs in the browser for the app's 3D viewer, with no build step or npm packages.
  The Python wrapper exists only for the course's uv requirement.
- **Where does RAG come in (M3)?** api-service retrieves technique chunks (Josh's ChromaDB) and similar programs,
  puts them in the prompt, the LLM writes a program file to `/data/programs/`, and this container compiles it
  with `--program`.

## Known limits (honest answers)

- Model 0 is massing only: few colours, no facade detail, and overhangs (CCTV, Taipei 101) drop cells.
- Hidden interior bricks inflate the piece count.
- No building instructions or real-part renderer in this container yet (the studio engine plans the steps; the
  manual and the 3D renderer stay in Brick Studio).
