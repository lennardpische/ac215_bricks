# Application design

BrickedUp takes a building and returns a LEGO model of it that can actually be built. Either pick a landmark from
the catalogue or type the name of any building and let the AI agent design it. You get a 3D model made of real
parts, a step-by-step build player, the validator's verdict (collisions, floating parts, weak joints, a score out
of 100), and the LDraw file and parts list to download.

How to run it: the [root README](../../README.md) (`make up`, then http://localhost:3000). How it is tested:
[TESTING.md](TESTING.md).

**Contents:** [1. User interface](#1-user-interface) · [2. Solution architecture](#2-solution-architecture) ·
[3. Technical architecture](#3-technical-architecture) · [4. Data flow](#4-data-flow) ·
[5. Sequence diagram](#5-sequence-diagram-generating-a-building) · [6. API contract](#6-api-contract) ·
[7. Code organization](#7-code-organization) · [8. Known limits](#8-known-limits-for-milestone-5)

## 1. User interface

### Wireframes from Milestones 1 and 2

The M1 mock-up set the layout: input on the left, the 3D viewer and build-step player in the middle, checks and
downloads on the right. The M2 wireframe made it concrete against the compiler: a picker, a piece budget, the
validator panel and the downloads.

| M1 mock-up | M2 wireframe |
|---|---|
| ![M1 mock-up](../wireframes/m1-mockup.png) | ![M2 wireframe](../wireframes/m2-wireframe.svg) |

What changed on the way to the M4 app:

| Wireframe idea | M4 app | Why |
|---|---|---|
| Picker, piece budget, 3D viewer, build player, validator, downloads | **Kept** | The core of the product |
| Free-text input with a streamed agent chat | **Simplified** to an "Any building" panel that shows the current stage, elapsed time and a Cancel button | The output is a 3D model, not text, so a chat transcript adds little (see §5) |
| Photo upload, recognisability score, instructions PDF | **Left out** | Out of scope for M4; the validator score is the quality signal |

### Primary user flows

**Flow 1: build a catalogue landmark.** Pick an engine and a landmark, set a piece budget, press Build. A spinner
shows while the compiler runs; repeat builds come from the cache. The model then opens in the viewer with its
validator panel, and the player steps through the build.

| 1. Start | 2. Compiling | 3. Result | 4. Build player |
|---|---|---|---|
| ![start](screenshots/m4-01-start.png) | ![compiling](screenshots/m4-02-building.png) | ![result](screenshots/m4-03-studio-finished.png) | ![player](screenshots/m4-04-build-player.png) |

**Flow 2: generate any building.** Type a name, pick an engine and press Generate. The panel shows the job's
stage ("Waiting for a free slot…", "Designing Lowell House: the agent is writing a brick program…", "Compiling
the program…") with elapsed time and a Cancel button. The result opens in the same viewer as Flow 1.

**Error and empty states.** These cover:
- the API being unreachable, with what to run and a Retry button;
- generate being turned off, with the API's reason;
- an unknown building;
- a failed build, with the API's message, request id and compiler log.

| Unknown building | API unreachable |
|---|---|
| ![unknown](screenshots/m4-05-unknown-building.png) | ![unreachable](screenshots/m4-06-api-unreachable.png) |

Demo of Flow 1 end to end: [m4-demo.gif](screenshots/m4-demo.gif).

## 2. Solution architecture

```mermaid
flowchart LR
  user([Browser]) --> fe["frontend-app<br/>React · :3000"]
  fe -- REST/JSON --> api["api-service<br/>FastAPI · :8000"]
  api --> comp["compiler"]
  api --> gen["generator agent"]
  gen --> comp
  gen --> claude{{"Claude API"}}
  gen --> chroma[("ChromaDB<br/>LEGO manual index")]
```

The browser only ever talks to `api-service`. The two pieces of logic behind the API run as subprocesses inside
the API's container, so a crash or hang can't take the server down and each run gets its own timeout:

- **The compiler** is deterministic. It turns a building program (the building's shape) into real bricks, validates
  the result (collisions, floating parts, weak joints, score out of 100) and exports the `.ldr` file and parts list.
- **The generator** is an LLM agent, used only for buildings that aren't in the catalogue. It looks up relevant
  building techniques from LEGO manuals in ChromaDB, asks Claude for a program, compiles it, feeds the errors back,
  and keeps the best version.

Offline, the data and training services (§4) build the ChromaDB index and fine-tune a small student model, which
the generator can use instead of Claude (`engine=brickspec`).

## 3. Technical architecture

| Layer | Technology | Why |
|---|---|---|
| Frontend | React 18 + Vite, three.js; served as static files by nginx | three.js renders real LEGO part shapes in the browser. The API address is set when the container starts, so one image works locally and on Cloud Run |
| API | FastAPI + pydantic | Typed request and response models; Swagger docs at `/docs` for free |
| Compiler | Node.js core, Python command-line wrapper | Building programs are JavaScript, so Node runs them directly |
| Agent model | Claude (Anthropic API) | Best at writing code and fixing it from compiler errors |
| Student model | Qwen2.5-Coder-0.5B + LoRA, trained on Vertex AI, tracked in Weights & Biases | Small and cheap; Claude is the teacher and the fallback |
| Retrieval | ChromaDB | Holds the captioned LEGO manual pages; rebuilds from committed captions with no API calls |
| Packaging | One Docker image per service, Docker Compose, uv / npm lockfiles | `make up` runs the app with no setup; the same images deploy to the cloud |
| CI | GitHub Actions: ruff, ESLint, pytest + coverage, Vitest, Playwright | Every push is linted, tested and built ([TESTING.md](TESTING.md)) |

**Design patterns:**
- **Deterministic core, probabilistic edge.** The LLM only writes the program; the compiler decides what is
  buildable. Every model, whether from Claude, the student or the catalogue, is validated the same way.
- **Caching by run id.** Because the compiler is deterministic, a run id (engine, building, piece budget, version)
  identifies its output. A repeat request returns instantly.
- **Background job + polling** for generation, which takes too long for one request (§5).
- **Files, not service calls, between pipeline steps.** The data and training steps hand off through versioned
  folders under `/data`, so each can be re-run and inspected on its own.
- **Fake models at the edges.** A scripted stand-in replaces Claude, so tests and CI run the full generate path
  with no API key.

## 4. Data flow

```mermaid
flowchart LR
  src["LEGO manuals,<br/>parts data,<br/>building footprints"] --> coll[data-collector] --> proc["data-processor<br/>caption + embed"] --> chroma[(ChromaDB)]
  chroma --> gen[generator]
  coll --> train["model-training<br/>+ evaluation"] -. student model .-> gen
  gen -- program --> comp[compiler] --> out[("model files<br/>/data/outputs")] --> api[api-service] --> fe[frontend]
```

1. **Ingestion.** `data-collector` downloads LEGO instruction manuals, LEGO parts data (Rebrickable, LDraw) and real
   building footprints (OpenStreetMap, Wikipedia) into dated, checksummed snapshots.
2. **Preprocessing.** `data-processor` has Claude caption each manual page once, then embeds the captions into
   ChromaDB. Separately, `model-training` turns building footprints into training examples.
3. **Model and inference.**
   - Offline, the student model is fine-tuned on Vertex AI, then evaluated. `ml-workflow` runs these steps as one
     Vertex AI pipeline.
   - At request time the generator writes a program and the compiler turns it into a validated model.
     Catalogue buildings skip the generator.
4. **API.** `api-service` returns a summary (pieces, score, validity) and links to the model files.
5. **Frontend.** It downloads the model for the 3D viewer and the build player.

## 5. Sequence diagram: generating a building

```mermaid
sequenceDiagram
  actor U as User
  participant FE as frontend-app
  participant API as api-service
  participant G as generator
  participant C as compiler

  U->>FE: type "Lowell House", press Generate
  FE->>API: POST /api/v1/jobs
  API-->>FE: 202 {id, status: queued}
  par job runs in the background
    API->>G: run generator
    G->>G: retrieve techniques, ask Claude, compile, fix (repeat)
    G-->>API: best program
    API->>C: compile final program
    C-->>API: model files
  and browser polls every 1.5 s
    FE->>API: GET /api/v1/jobs/{id}
    API-->>FE: {status, stage, elapsed_s}
  end
  API-->>FE: {status: succeeded, result}
  FE->>API: GET the model file
  FE-->>U: 3D model, build player, validator
```

Why it is built this way:
- **A background job, not one request.** Generating takes tens of seconds. A single request would show no progress,
  could hit proxy and Cloud Run time limits, and could not be cancelled (`DELETE /api/v1/jobs/{id}` stops it).
- **Polling, not streaming.** Polling is plain JSON, so it works through nginx, CORS and Cloud Run without changes,
  and it is easy to test.
- **Same result shape.** A finished job's `result` is exactly what `/predict` returns, so generated and catalogue
  buildings share the same frontend code.

A catalogue build is the simple case: one `POST /api/v1/predict`, the compiler runs (or the cache answers), and the
same result comes back directly.

## 6. API contract

Full reference with examples, errors and settings: [API.md](../../src/api-service/docs/API.md). The live OpenAPI spec
is at http://localhost:8000/docs.

| Method | Path | Request | Response |
|---|---|---|---|
| `GET` | `/api/v1/models` | | Catalogue buildings per engine; whether generate is on |
| `POST` | `/api/v1/predict` | `{building, engine, target}` for a catalogue build (or `program` / `name`) | `200` `{run_id, pieces, score, valid, validation, files, …}` |
| `POST` | `/api/v1/jobs` | `{name, engine}` | `202` `{id, status: "queued"}` |
| `GET` | `/api/v1/jobs/{id}` | | `200` `{status, stage, elapsed_s, result, error}`; `result` is the `/predict` body once finished |
| `DELETE` | `/api/v1/jobs/{id}` | | `200` the job, now `cancelled` |
| `GET` | `/api/outputs/{run_id}/{key}/{file}` | | The model file (`model.json`, `.ldr`, parts `.csv`) |
| `GET` | `/health`, `/metrics` | | Health check; Prometheus metrics |

Errors are `{"detail": …}` with a standard status code:
- **404:** unknown building or job.
- **422:** invalid request.
- **429:** too many jobs running.
- **501:** generate is turned off.
- **502:** the generator failed.
- **504:** the generator or compiler timed out.

## 7. Code organization

Each service is a folder under `src/` with its own Dockerfile, dependencies, tests and README. They split cleanly
into frontend, backend and data science:

```
src/
├── frontend-app/       FRONTEND      React app served by nginx
│   ├── src/api.js                    every call to the API, including the job polling loop
│   ├── src/components/               Picker, GeneratePanel, Viewer, BuildPlayer, Summary, ...
│   ├── src/viewer/                   three.js scene and build steps
│   └── e2e/                          Playwright system tests
│
├── api-service/        BACKEND       FastAPI: routes, request models, jobs, sandboxed subprocesses
├── compiler/           BACKEND       program → bricks → validation → .ldr / parts list
├── generator/          BACKEND       the LLM agent that writes programs
│
├── data-collector/     DATA SCIENCE  downloads raw data into snapshots
├── data-processor/     DATA SCIENCE  captions and embeds manuals into ChromaDB
├── model-training/     DATA SCIENCE  datasets and LoRA fine-tuning (Vertex AI)
├── model-evaluation/   DATA SCIENCE  benchmark: validity, score, shape error
├── ml-workflow/        DATA SCIENCE  Vertex AI pipeline chaining the steps above
│
├── deployment/         INFRA         Cloud Run deploy scripts, monitoring
├── mcp-service/        placeholder, not built yet
└── model-deploy/       placeholder, not built yet
```

- The frontend talks to the backend only over HTTP.
- The API runs the compiler and generator as command-line tools rather than importing them, so the compiler's
  Node.js code stays out of the Python API.
- The data science steps are batch jobs with no web server.

Outside `src/`:
- `docker-compose.yml` and `Makefile` run everything (`make up`).
- `.github/workflows/` has CI.
- `docs/` has the write-ups, wireframes and screenshots.

## 8. Known limits, for Milestone 5

- **Jobs are kept in the API's memory.** They're lost on restart, and on Cloud Run with several instances a poll
  could reach the wrong one. M5 fix: shared job state, or one instance.
- **Generate needs an Anthropic API key**, so it is off by default in `make up`. The catalogue works without it.
- **User-submitted programs are only sandboxed by process limits and the container.** M5 plan: a proper JavaScript
  sandbox ([API.md, security](../../src/api-service/docs/API.md#security-of-submitted-programs)).
