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
| `compile` | a building key, or `--program <file>` | `model.json` |
| `validate` | `model.json` | `validation.json` |
| `export` | `model.json` | `<building>.ldr`, `<building>-parts.csv`, and `../metrics.csv` for the run |
| `pipeline` | | all of the above |

`metrics.csv` is the benchmark table: one row per building with scale, pieces, colours, dropped cells, score and
validator counts. At `--target 1500 --version 0` it reproduces `milestone1/baseline/metrics.csv`.

Known buildings: `cctv citic willis esb burj petronas shanghai taipei washington giza arc patneff` (`all`),
plus `lowell`.

`--program <file>` loads a massing program from a file instead (the path the LLM-written programs will take in
Milestone 3). The file exports a `BUILDINGS`-style entry, or a function `(api) => entry` that can use
`api.primitives`. Format: `js/ENCODING.md`. Not exercised in Milestone 2 beyond the smoke test.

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
