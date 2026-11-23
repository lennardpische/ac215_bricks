# Milestone 4 plan: design, app, CI, tests

Spec: https://harvard-iacs.github.io/2026-AC215/milestone4/
Due **Mon 1 Dec 2026, 10:00 PM ET**: full commit hash of branch `milestone4` on Canvas, plus a 15-minute slide
presentation to our TF with Q&A. Every one of us must be able to answer on every part, so read each other's PRs.

This branch starts from the tip of `milestone3` (d56effd), the version we submitted.

## Where Milestone 3 left us

What already counts toward M4:

| M4 asks for | What we have | Gap |
|---|---|---|
| Frontend connected to the API | `src/frontend-app` (React + three.js, step-by-step build player) calls `/api/v1/*`; loading and error messages exist | No way to build a building outside the catalogue from the UI (`mode=generate` is API-only). No component tests, no browser end-to-end test. No demo recording |
| API | `src/api-service`: `/api/v1/predict`, `/models`, `/health`, OpenAPI at `/docs`, CORS, logs, `/metrics` | `generate` is one blocking request (tens of seconds) with no progress. `GET /` still serves the old placeholder page |
| Containerized, one command | `make app` starts api-service + frontend-app (+ chromadb) | Needs checking from a fresh clone: no `.env`, no `data/`, nothing pulled. Must start with no manual setup |
| CI | none (no `.github/`) | Everything |
| Unit tests | pytest in every Python container, Vitest (35) in the frontend; `make test` runs them in Docker | No integration or system tests labelled as such. No coverage numbers. No linter anywhere |
| Design document | Architecture section in the root README; WIP system diagram on `main` (775494a, 249622d, not in M3) | Wireframes, solution and technical architecture, data flow, sequence diagram, API contract table, code organization |

## Deliverables and owners

Owners follow what each of us built in M3, so nobody starts cold. Work on `m4/<name>`, PR into `milestone4`.

### Lenny: CI, one-command startup, integration
- `.github/workflows/ci.yml`, on every push and PR:
  - lint: `ruff check` on each Python service, ESLint on the frontend;
  - test: one job per service (matrix), `uv run pytest --cov` with coverage XML and a summary in the job page;
  - build: `docker compose build` for the app services;
  - system: start the stack with compose and run Elvin's end-to-end tests against it.
- Coverage gate: fail CI under 50% for `api-service` (the backend the spec counts). Report the rest.
- One command from a fresh clone: `make up` (or `docker compose up`) with no `.env` and no data pull. Defaults in
  compose; `.env` only for the optional LLM path. Document the URLs (frontend :3000, API :8000).
- Root README: an M4 section (changes since M3, how to run, how to test), CI badge.
- Merge the `m4/*` branches; keep `milestone4` green.

### Gianfranco: API for the full app, backend tests
- Make `generate` usable from a browser: a job endpoint (`POST /api/v1/jobs` returns an id, `GET /api/v1/jobs/{id}`
  returns status and progress, or streaming over SSE). Keep `/predict` working as it is.
- Retire or redirect the placeholder page at `GET /` now that the frontend is the app.
- API contract table (endpoint, method, request, response, errors) for the design doc; point at `/docs` for the rest.
- Unit tests that bring `api-service` over 50% line coverage; generator and compiler tests run under CI without
  network or API keys (fakes for the LLM).

### Elvin: frontend
- UI for the generate flow: type a building name, see progress, get the model in the existing viewer.
- Usability per the spec: loading indicator on every long call, visible error and empty states (API down, unknown
  building, generate failed, no models), clean layout on a desktop browser.
- ESLint config and `npm run lint`; component tests (Vitest + Testing Library) for the picker, summary and errors.
- System tests: Playwright against the running compose stack (pick building, Build, model renders; generate path
  with the LLM faked or skipped; API-down error). CI runs these in the system job.
- Screenshots and a short demo GIF/video of frontend to API end to end, in `docs/milestone4/screenshots/`.

### Josh: integration tests and test documentation
- Integration tests across components, marked `@pytest.mark.integration`: api-service running the real compiler in
  its image; generator retrieving from a real ChromaDB (compose service in CI) with the LLM faked; data-processor
  embed then query.
- `docs/milestone4/TESTING.md`: strategy (unit, integration, system), tools (pytest, pytest-cov, Vitest, Playwright,
  ruff, ESLint), what each suite covers, how to run every suite by hand, where CI shows results and coverage.

### Nate: application design document and slides
- `docs/milestone4/DESIGN.md`:
  - UI wireframes from M1/M2 plus screenshots of the primary user flows (catalogue build, generate);
  - solution architecture (components and how they talk), technical architecture (FastAPI, React/Vite/three.js,
    nginx, ChromaDB, Claude, Vertex AI, Cloud Run, GitHub Actions, and why);
  - data flow: ingest → preprocess → train/generate → compile → API → frontend;
  - sequence diagram for "user generates a building";
  - API contract (from Gianfranco) and code organization (frontend / backend / data science folders).
  Start from the WIP system diagram on `main` (775494a, 249622d).
- The M4 slide deck (start from `MS3-deck.pptx`), with a slide per deliverable and a "what's next: M5" slide.

## Dates

| When | What |
|---|---|
| Wed 25 Nov | CI skeleton green on `milestone4` (lint + unit tests). Everyone's tests must pass without keys or network |
| Thu 26 – Fri 27 Nov | Thanksgiving; work async |
| Sat 29 Nov | All `m4/*` PRs merged; system tests running in CI |
| Sun 30 Nov | Freeze. Fresh-clone check of `make up`, screenshots, design doc and slides final. Dry run of the presentation |
| Mon 1 Dec, 10 PM | Commit hash on Canvas |

## Definition of done

- From a fresh clone, one command brings up the app; http://localhost:3000 builds a model through http://localhost:8000.
- CI on GitHub Actions runs lint, build, unit, integration and system tests on every push/PR, all green.
- `api-service` coverage ≥ 50%, shown in CI.
- `DESIGN.md`, `TESTING.md`, README M4 section and frontend screenshots/demo committed.
- Each of us has walked through the others' parts before the presentation.

Out of scope (Milestone 5): cloud deployment on merge, scaling, Kubernetes.
