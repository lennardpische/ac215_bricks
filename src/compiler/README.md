# compiler container

Turns a **massing program** (a building's shape in metres) into a LEGO model: `compile` picks a scale to hit a
piece budget and tiles the shape with catalogue bricks; `validate` checks collisions, floating parts and weak
joints and scores it out of 100; `export` writes LDraw (`.ldr`) and a BrickLink parts list (`.csv`).

The compiler itself is JavaScript in `js/` (`core.js`, `massing.js`, format in `js/ENCODING.md`), written by
Gianfranco. This folder is its container shell: the course requires a uv-managed Python project per container,
so `compiler/cli.py` parses arguments and shells out to `node js/run.js`. The Python does no compiling.

## Run

From the repo root, after `make build`:

```
docker compose run --rm compiler pipeline --buildings all --target 1500      # the 12 baseline buildings
docker compose run --rm compiler pipeline --buildings cctv,giza --target 300
docker compose run --rm compiler compile  --buildings washington
docker compose run --rm compiler validate --buildings washington
docker compose run --rm compiler export   --buildings washington
docker compose run --rm compiler --help
```

Or via make: `make compile`, `make validate`, `make export` (variables `BUILDINGS`, `TARGET`, `RUN_ID`).

## Files

| Command | Reads | Writes (under `$DATA_DIR/outputs/<run-id>/<building>/`) |
|---|---|---|
| `compile` | a building key, or `--program <file>` (`--engine studio`: a studio program key or file) | `model.json` |
| `validate` | `model.json` | `validation.json` |
| `export` | `model.json` | `<building>.ldr`, `<building>-parts.csv`, and `../metrics.csv` for the run |
| `pipeline` | | all of the above |

`metrics.csv` is the benchmark table: one row per building with scale, pieces, colours, dropped cells, score and
validator counts. At `--target 1500 --version 0` it reproduces `milestone1/baseline/metrics.csv` (plus the `engine`
column appended in Milestone 3).

Known buildings: `cctv citic willis esb burj petronas shanghai taipei washington giza arc patneff` (`all`),
plus `lowell`.

`--program <file>` loads a massing program from a file instead (the path the LLM-written programs will take in
Milestone 3). The file exports a `BUILDINGS`-style entry, or a function `(api) => entry` that can use
`api.primitives`. Format: `js/ENCODING.md`. Not exercised in Milestone 2 beyond the smoke test.

## Engine 2: Brick Studio (`--engine studio`, Milestone 3)

`--engine massing` (the default) is everything above, unchanged. `--engine studio` runs the Brick Studio engine
(vendored in `studio/engine/`, source and copy date in its README; last synced with the local Brick Studio on
2026-12-10: `B.options({ avoid })`, the physical build-order pass in the step planner, the `dog` part) on a
**studio program**: a CommonJS module

```js
module.exports = { key: 'memorial-hall', title: 'Memorial Hall', design(B, Math) { B.base(112, 64, 'green'); ... } };
```

whose `design` body is the Brick Studio design language (`studio/LANGUAGE.md`; `studio/api.json` lists the `B.*`
functions). `--buildings k1,k2` resolves keys in `studio/programs/<key>.js` (`all` = every file there);
`--program FILE` compiles any file, registered under its file name. `--target` and `--version` are accepted and
ignored: a studio design sets its own scale and base size.

```
compiler pipeline --engine studio --buildings memorial-hall --run-id m3
compiler pipeline --engine studio --program /data/programs/lowell-house.js --run-id m3
compiler validate --engine studio --buildings memorial-hall --run-id m3
```

Same files, same `validation.json` keys as the massing engine (`valid score collisions floating disconnected weak
errors warnings`), plus `pieces`, `lively` (the liveliness metrics of `studio/tools/test.js --lively`, ported to
`studio/lively.js`), `score_breakdown` and `stats`. `disconnected` = parts not connected to the baseplate through studs
(studio's "not connected" error); `floating` = the subset with no stud joint below at all. A design that throws
(syntax error, unknown `B.` call) writes a `validation.json` with `valid: false`, `score: 0` and the error, no
`model.json`, and exits 1 with `compiler: <key>: design error: ...` on stderr.

**Score (studio, 0-100)**, `studio/score.js`:
`100 - P_fatal - P_weak - P_warn - P_lively`, where `P_fatal` = 0 with no errors, else `min(60, 40 + 5*collisions +
2*disconnected)` (an invalid model scores 60 or less); `P_weak` = `min(15, 1.5 * weak joints per 1,000 pieces)`;
`P_warn` = `min(5, other compile warnings)`; `P_lively` = `25 * (1 - mean credit)` over six liveliness targets
(occ 30-90%, col/6 >= 1, dep/4 >= 1, props/40 >= 1, plants 10-45%, studs 40-70%; credit 1 when met, linear
shortfall otherwise). A clean model that meets every target scores 100; a clean but bare one about 75-85.

`metrics.csv` (both engines) has an `engine` column appended last; for studio rows `scale` and `dropped_cells` are empty.

Seeded programs (ported from Brick Studio's gallery; the 12 benchmark landmarks are workstream B's):

| key | pieces | score | weak | valid |
|---|---|---|---|---|
| `memorial-hall` | 7437 | 90 | 30 | yes |
| `hallgrimskirkja` | 8563 | 96 | 24 | yes |
| `harvard-hall` | 9453 | 89 | 10 | yes |

To refresh `studio/LANGUAGE.md` and `studio/api.json` after Brick Studio's prompt changes:
`node studio/tools/extract-language.js <path to studio/src/claude.js>`.

## Data version

Reads nothing from `/data/raw` or `/data/processed`: the compiler's inputs are the programs in `js/massing.js`.
Writes only under `/data/outputs/`. Data version: n/a for M2 (`DATA_VERSION` in `.env` is for ingest and rag).

## Test

```
make test                                   # inside the container
cd src/compiler && uv run pytest            # on a laptop with Node 18+
```

`tests/test_smoke.py` runs one building through all three steps and checks the outputs. `tests/test_cli.py`
checks that bad arguments fail with a usable message. Both must pass unchanged when `js/` is updated.
`tests/test_studio.py` covers `--engine studio`: a seeded program through the pipeline (4 files, validation keys,
metrics `engine` column), a fixture program next to a massing building in one run, a broken program failing with its
design error, and the language reference files.
