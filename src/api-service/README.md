# api-service

The app. A FastAPI backend on port 8000 that also serves the web page. You pick a building and a piece budget,
press **Generate**, and the backend runs the compiler for that building. The page then shows the validator
score, the piece count, a 3D view of the model, the parts list, and `.ldr` / `.csv` downloads.

The compiler (Node + `src/compiler`) is **inside this image**, so Generate runs the same
`compiler pipeline` command `make pipeline` runs, and calls no other container. Reasons and alternatives are in
[WALKTHROUGH.md](WALKTHROUGH.md).

## Run

From the repo root, after `cp .env.example .env`:

```
make build                                    # builds compiler and api-service
make app                                      # http://localhost:8000 (also starts chromadb)
```

Without make: `docker compose up api-service`. On a laptop without Docker (Node 18+ on PATH):

```
cd src/api-service
DATA_DIR=../../data uv run api-service        # same app on http://localhost:8000
```

From the command line:

```
curl localhost:8000/health
curl localhost:8000/api/buildings
curl -X POST localhost:8000/api/generate -H 'Content-Type: application/json' -d '{"building": "washington", "target": 1500}'
curl -O localhost:8000/api/outputs/app-washington-t1500-v0/washington/washington.ldr
```

## Endpoints

| Method and path | What it does |
|---|---|
| `GET /` | The page (`api_service/static/`) |
| `GET /health` | `{"status": "ok"}`, polled by the compose healthcheck |
| `GET /api/buildings` | Every building the compiler knows (`key`, `name`, `city`), read from `massing.js` |
| `POST /api/generate` | `{building, target=1500, force=false}`: compile, validate and export one building, then return its summary (scale, pieces, colours, dropped cells, validator result, file URLs) plus the compiler log. Unknown building gives 404; a target outside 60..20000 gives 422 |
| `GET /api/runs` | Every compiled building on disk, from each run's `metrics.csv`, including `make pipeline`'s `latest` |
| `GET /api/outputs/{run_id}/{building}` | The summary of one compiled building |
| `GET /api/outputs/{run_id}/{building}/{file}` | `model.json`, `validation.json`, `<building>.ldr` or `<building>-parts.csv`. Any other name gives 400 |

Interactive docs: http://localhost:8000/docs.

## Files

| Reads | Writes |
|---|---|
| `/data/outputs/<run-id>/<building>/` (its own runs, and anything `make pipeline` wrote) | `/data/outputs/app-<building>-t<target>-v<version>/<building>/`: the compiler's four files, plus `compiler.log` and `metrics.csv` for that run |
| `massing.js` in its own image (the building catalogue) | `/data/outputs/.locks/<run-id>.lock` (empty lock files) |

The run id is built from the inputs. The compiler is deterministic, so a second Generate with the same
building and budget returns the files already on disk; tick "Re-run even if cached" (`force`) to compile again.

## Data version

Generate reads no versioned data: its input is a building key, plus the programs in the compiler's
`massing.js` baked into this image. The output folder records the inputs in its name (`t<target>`,
`v<compiler version>`), and the compiler code version is the git commit the image was built from. In Milestone 3,
the retrieval step will read Josh's ChromaDB collection `manual_steps`, whose every chunk carries
the `snapshot_id` of the raw data it came from.

## Configuration

| Variable | Default | Used for |
|---|---|---|
| `DATA_DIR` | `/data` in the image, `./data` otherwise | Root of the shared data folder |
| `COMPILER_TIMEOUT` | `120` | Seconds before a compile is killed and a 500 is returned |
| `API_PORT` | `8000` | Host port only (compose maps it to 8000 in the container) |

No secrets: M2's app calls no paid API. The Milestone 3 LLM key will come from `.env` like Josh's.

## Test

```
make test                                     # inside the container (with the compiler's tests)
cd src/api-service && uv run pytest -q        # on a laptop with Node 18+
```

`tests/test_api.py` runs the real compiler into a temporary data folder. It checks the catalogue, Generate and
the cache hit, the downloads, the gallery, the 404 and 422 responses, and that only the four output files can
be fetched (no `../`).
