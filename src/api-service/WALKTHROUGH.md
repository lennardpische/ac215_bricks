# api-service walkthrough (read this before the TF meeting)

Five minutes on what happens when someone presses Generate, and why the app is built this way. Commands and
endpoints are in [README.md](README.md).

## In one paragraph

The app is one container: FastAPI plus a static page. It also holds Node and a copy of `src/compiler`, so
Generate runs the same `compiler pipeline` command the Makefile runs, as a subprocess, and reads the four
files the compiler writes under `/data/outputs/`. The page draws `model.json` in 3D in the browser, shows the
validator's numbers (including dropped cells, which the score ignores), and offers the `.ldr` and parts list.
For Milestone 2 the input is one of the compiler's hand-written buildings. In Milestone 3 the same button sends
a free-text building to the LLM, which writes a massing program that goes through the same path
(`compiler pipeline --program`).

## One request, end to end

Press Generate with Washington Monument, 1500 pieces:

1. **Page (`static/app.js`, the Milestone 2 page; removed in Milestone 4, where the app is `src/frontend-app`)** sent `POST /api/generate {"building": "washington", "target": 1500}`.
2. **`main.py`** checks the key against the catalogue. `catalog.py` got that catalogue once at startup by asking
   Node to list `massing.js`'s `BUILDINGS`. An unknown key gives 404 before anything runs. Pydantic rejects a
   target outside 60..20000, the range the compiler clamps to, with 422.
3. **`runner.py`**
   - Builds the run id `app-washington-t1500-v0`.
   - Takes a lock on `/data/outputs/.locks/app-washington-t1500-v0.lock`.
   - If all four output files already exist, returns them (`cached: true`).
   - Otherwise runs `python -m compiler.cli --data-dir /data pipeline --buildings washington --target 1500 --version 0 --run-id app-washington-t1500-v0`, with a 120 s timeout.
   - That is the compiler container's own CLI, installed into this image's venv from `../compiler`.
   - It saves stdout and stderr as `compiler.log`. A non-zero exit becomes a 500 that carries the log.
4. **The compiler** does what it always does (see `src/compiler/WALKTHROUGH.md`): compile, validate, export.
   It writes `model.json`, `validation.json`, `washington.ldr`, `washington-parts.csv` and the run's `metrics.csv`.
5. **`outputs.py`** reads `model.json` and `validation.json`, and returns name, scale, pieces, colours, dropped
   cells, the validator result and four file URLs. That is about 2.5 s for Washington, and the same numbers as
   `milestone1/baseline/metrics.csv` (1455 pieces, 95/100).
6. **Page** fills the validator panel, then fetches `model.json` and the parts CSV:
   - **`viewer.js`** draws one three.js `InstancedMesh`: one box per part at `(x, y·0.4, z)`, with stud = 1 and plate = 0.4.
   - **`colors.js`** maps LDraw colour codes to hex.
   - The Gallery tab re-reads `GET /api/runs`.

## Decisions and why (likely TF questions)

- **Why is the frontend inside api-service, not in `frontend-app`?**
  - The M2 requirement is a minimal skeleton with basic UI and backend interaction. One static page needs no
    npm build, no CORS and no second port.
  - The team diagram already says "static page served by the backend".
  - `src/frontend-app/` is kept for a React app in Milestone 4, when the UI outgrows one page.
- **How does the app run the compiler if "services never call each other"?** The compiler is a library here, not a service:
  - The image includes Node and `src/compiler`, through compose `additional_contexts`. `pyproject.toml` depends on the compiler package by path.
  - The path dependency is editable, because `cli.py` finds `js/run.js` next to itself.
  - The code lives in one place in git. The image copies it at build time.
- **Why not mount the Docker socket and run the compiler container?** The Docker socket is root on the host. A web
  app that can start containers is one bug away from owning the machine.
- **Why not make the compiler an HTTP service?**
  - It would break the "no service-to-service calls" rule.
  - It would turn a batch tool into a second long-running server, with nothing gained at M2's load.
- **What changes when it has to scale?**
  - The proposal's plan: a job queue and compiler workers. The app writes the job (in M3, the LLM's program
    file to `/data/programs/`), and workers pick it up.
  - The runner is already one function with one command, so that is a swap behind the same endpoint.
- **Why synchronous?**
  - One building takes 2–15 s (Washington about 2.5 s, Lowell about 15 s). The route is a plain `def`, so
    FastAPI runs it in a worker thread and other requests are not blocked.
  - The 120 s timeout stops a runaway program.
  - Async jobs with polling arrive with the LLM loop, which takes minutes.
- **Why is the run id built from the inputs?**
  - The compiler is deterministic, so building, target and compiler version decide the output. The run id
    is therefore a cache key: a second click is instant.
  - It also keeps app runs out of `latest`, which `make pipeline` overwrites, and gives each run a `metrics.csv` with exactly one row.
- **Why a lock file, not a Python lock?**
  - Two clicks, or two uvicorn workers, must not write the same folder at once.
  - `fcntl.flock` on a file works across processes and is released if the process dies.
- **Why whitelist file names?**
  - The download route turns a URL into a path. Only plain lowercase ids and the four known file names are accepted.
  - The compiler doesn't sanitise `--run-id`, so this is the one place that stops `../`.
- **Why read the catalogue from `massing.js`?**
  - A second list would drift. Reading it means `lowell` showed up without any change here, and Milestone 3's
    program files will too.
- **Why draw `model.json` instead of rendering the `.ldr`?**
  - Rendering real parts needs the LDraw part library (thousands of files) and a heavier renderer.
  - `model.json` already has every part's grid box and colour, so the boxes are exact for bricks and plates.
    The library is one three.js module from a pinned CDN URL.
  - Slopes and round bricks are drawn as boxes; a real-part renderer is Milestone 4.
- **Why show dropped cells next to the score?**
  - The score counts collisions, floating parts and weak joints, but not cells the compiler dropped because
    it could not support them: CCTV drops 221, Taipei 101 drops 426.
  - The number is shown so a high score cannot hide a broken shape. Milestone 3 adds it to the benchmark metric.
- **Why no auth?** It is a local and course-VM demo with no user data and no paid API calls. Auth comes with the LLM
  key in Milestone 3 (so strangers cannot spend it) or with the public deployment in Milestone 4.
- **Why port 8000 inside, always?** `API_PORT` in `.env` changes only the host side of the mapping. The
  healthcheck and the container stay fixed.
- **Why `service_started` instead of `service_healthy` for chromadb?** Generate never touches the vector DB, so the app must
  come up even when Chroma is slow or its healthcheck fails. The Milestone 3 retriever will degrade to "no
  techniques" rather than block the page.

## How it fits the rest of the repo

| Piece | Relation to the app |
|---|---|
| `src/compiler` | Copied into this image and called through its own CLI. Same outputs as `make pipeline` |
| `/data/outputs/` | Shared with `make pipeline`: the gallery shows both |
| `src/data-collector`, `src/data-processor` | Not used by Generate in M2. In M3 the app queries `manual_steps` in ChromaDB for technique chunks to put in the LLM prompt |
| `src/frontend-app` | Empty on purpose until Milestone 4 |

## Changes to the Milestone 1 mock-up

| Milestone 1 mock-up | Milestone 2 wireframe (what is built, and what comes when) |
|---|---|
| ![M1 mock-up](../../docs/wireframes/m1-mockup.png) | ![M2 wireframe](../../docs/wireframes/m2-wireframe.svg) |

The working page itself: [evidence/app-cctv.png](evidence/app-cctv.png).

Same three columns:
- **Left:** input and log. The text, address and photo input becomes a building picker plus a piece budget, until the LLM arrives.
- **Centre:** the 3D viewer.
- **Right:** the checks. Dropped cells were added, and downloads moved here.
- **Bottom tabs:**
  - Parts list and Gallery work.
  - Program (M3: the LLM's massing program) and Instructions (M4) are placeholders.

## Known limits (honest answers)

- Only the compiler's hand-written buildings: no free text and no LLM yet (that is M3).
- Boxes, not real part shapes, in the viewer. No building instructions yet.
- Synchronous Generate: fine for one user and seconds-long compiles, not for many users or minute-long LLM loops.
- three.js loads from a CDN, so the viewer needs internet. The API does not.

## Next (Milestone 3)

1. A free-text building goes in; the LLM (with techniques retrieved from `manual_steps`) writes a program file to `/data/programs/<id>.js`.
2. Run `compiler pipeline --program` on it, in a sandbox, because program files are code.
3. Show the program in the Program tab.
4. Move Generate to a job with progress, since the LLM's critique loop takes minutes.

## Milestone 3: what changed in the request path

`POST /api/v1/predict` is the M3 entry point (reference: [docs/API.md](docs/API.md)). The path is the same as
Generate's, with three inputs instead of one:

1. **`schemas.PredictRequest`** validates the body and infers the mode: `building` -> catalogue, `program` -> program,
   `name` (+ `spec`) -> generate. Two inputs, unknown fields or a target outside 60..20000 give 422.
2. **`predict.py`**
   - catalogue: checks the key against `catalog.programs(engine)` (massing.js for massing, `studio/programs/*.js` for studio).
   - program: refuses sources over 200 KB (413), writes the source to `$DATA_DIR/programs/api/<sha>/<key>.js`.
   - generate: 501 unless `ENABLE_GENERATE=1` and the `generator` CLI is installed; otherwise runs
     `generator generate --name ... --engine ... --out $DATA_DIR/generated/<run-id>/` and takes the `<key>.js` it wrote.
3. **`runner.pipeline`** runs `compiler pipeline [--engine studio] (--buildings K | --program F) ...`. A massing call is
   the exact M2 command. Program files (user or LLM) are untrusted: 60 s timeout with a process-group kill, a scrubbed
   environment (no API keys), CPU/file-size rlimits and a V8 heap cap. That limits damage; it is not a sandbox (the
   container is). docs/API.md, "Security of submitted programs", says what is still possible and the M4 plan.
4. **`outputs.summary`** reads either engine's `model.json` + `validation.json` (studio adds `lively` and `pieces`).
5. **`observability.py`** wraps every request: request id, trace id from `X-Cloud-Trace-Context`, a JSON log line
   for Cloud Logging, and Prometheus counters/histograms served at `/metrics`.

Decisions:
- **Why keep the compiler as a subprocess?** It is the isolation boundary for user code (a crash or infinite loop
  kills a child, not the server), and it keeps the API byte-identical to `make pipeline`.
- **Why is generate off by default?** It spends API credits per call and the URL is public. Turn it on with the
  service made IAM-only, or with a budget alert.
- **Why log-based metrics as well as `/metrics`?** Cloud Run does not scrape Prometheus endpoints without a sidecar;
  log-based metrics work from the JSON lines with nothing extra running.
