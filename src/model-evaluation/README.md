# model-evaluation container

The benchmark harness. Takes a set of programs (model 0's hand-written ones, the fine-tuned model's, Claude's),
compiles each through the compiler container's CLI, and scores the result: does it compile, is it valid, the
validator score and counts, pieces vs budget, colours, and **geometry against a building spec** (height error,
ground-footprint IoU). `compare` puts two or three runs side by side with bar charts.

## Commands

```
# 1. benchmark a folder of program files (file name = building key) against a spec
model-evaluation evaluate --programs programs/model0 --engine massing --spec specs/landmarks.jsonl \
    --target 1500 --out ../../docs/milestone3/eval/model0 [--label "model 0"] [--version 0.3] [--wandb] [--notes FILE]

# 1b. the compiler's built-in keys instead of files
model-evaluation evaluate --buildings all --spec specs/landmarks.jsonl --out /tmp/eval-builtin

# 2. side by side (2 or 3 reports): table + PNG bar charts
model-evaluation compare --a eval/model0 --b eval/finetuned [--c eval/claude] --labels "model 0,fine-tuned,Claude" --out eval/compare

# 3. pipeline mode (called by the Vertex pipeline's evaluate step, src/ml-workflow)
model-evaluation --data-dir /data evaluate --dataset v1 --run-name lora-v1 --split test [--reference] [--limit N]

# helper: write each massing.js building as a program file (how programs/model0/ was made)
model-evaluation export-programs --buildings all --out programs/model0
```

`--engine studio` passes `--engine studio` to the compiler (workstream A); for `massing` the flag is omitted so the
harness also runs against the M2 compiler. The compiler is found as `python -m compiler.cli` (path dependency on
`../compiler`, like api-service), or `$COMPILER_CMD` if set.

## Files

| Mode | Reads | Writes |
|---|---|---|
| `evaluate --programs/--buildings` | `*.js` programs, `--spec` | `OUT/metrics.json` (meta, aggregate, per_building), `OUT/per_building.csv`, `OUT/report.md`, `OUT/score.png`, `height_error.png`, `footprint_iou.png`; compiler outputs under `--data-dir` (default `OUT/compiler-data`) |
| `evaluate --dataset V --run-name R` | `D/processed/train/V/<split>.jsonl`, `D/models/R/predictions/<split>.jsonl` (`{id, completion}` per line), spec = `--spec` or newest `D/raw/*/buildings/buildings.jsonl` | `D/models/R/eval/<split>/` (programs + the files above), **`D/models/R/eval.json`** (`validity_rate`, `n`, `valid`, `mean_score`, `median_abs_height_error_pct`, `mean_footprint_iou`, ...), compiler outputs in `D/outputs/eval-R-<split>/` |
| `compare` | 2-3 report folders | `OUT/compare.md`, `compare.json`, `compare_rates.png`, `compare_score.png`, `compare_height_error.png`, `compare_iou.png` |

Pipeline mode exits 3 if the predictions file is missing (so the deploy gate never passes on nothing). `--reference`
scores the split's own gold completions instead (a data sanity check / upper bound), recorded as
`"predictions": "reference"` in eval.json. Writing `predictions/<split>.jsonl` (running the adapter on the test
prompts) is the trained model's job, not this container's.

## Spec

`--spec` takes workstream E's `buildings.jsonl` (PLAN.md format: `key, name, height_m, footprint_m [[x,z],...]`
in local metres, ...). The loader is tolerant: jsonl or a JSON list/object, `height`/`height_m`, a polygon or a
multipolygon, missing key derived from the name; programs are matched by key, then by normalised name.
`specs/landmarks.jsonl` (made by `specs/make_landmarks.py`) is a **hand-entered approximation** for the 12
benchmark landmarks until the OSM dataset lands: published heights, simple footprint shapes, a `confidence` per entry.

## Metrics

See the "How the numbers are computed" section at the end of every `report.md`. In short: height = (top plate -
ground slab) x 0.4 x metersPerStud (from model.json, else scale 1:N x 8 mm per stud, else n/a); footprint IoU =
the model's lowest building plate vs the spec polygon rasterised on the same stud grid, centroids aligned, best of
4 rotations. Aggregates: compile rate, validity rate (failed compiles count as invalid), mean score, mean
|pieces - target| %, median and mean |height error| %, mean and median IoU, total collisions/floating/weak.

## W&B

`--wandb` logs the aggregate (`eval/*`) and the per-building table to project `$WANDB_PROJECT` (default `brickedup`).
`WANDB_MODE` defaults to `offline`, so no key is needed; with a key: `WANDB_MODE=online WANDB_API_KEY=... model-evaluation evaluate ... --wandb`.
Install with `uv sync --extra wandb` (the Docker image includes it). Not run with a key on this machine.

## Results

`docs/milestone3/eval/model0/` is model 0 (the 13 hand-written massing programs, compiler v0, target 1500);
`model0-v03/` the same programs at compiler 0.3; `compare-v0-v03/` the comparison.

## Test

```
cd src/model-evaluation && uv run pytest -q     # offline; needs Node 18+ for the end-to-end tests
```

## Docker / compose

Not built on this machine (no Docker per the M3 rules). `docker-compose.yml` is shared, so the service entry is left
to the integration merge; it mirrors api-service:

```yaml
  model-evaluation:
    build:
      context: ./src/model-evaluation
      additional_contexts:
        compiler: ./src/compiler
    env_file: [{path: .env, required: false}]
    volumes: [./data:/data]
    profiles: [jobs]
```

Then `docker compose run --rm model-evaluation --data-dir /data evaluate --dataset v1 --run-name lora-v1 --split test`.
