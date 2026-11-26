# frontend-app

The BrickedUp web app. Pick a landmark from the catalogue, or type the name of any building and let the AI agent
design it. See the model in 3D, built from the real LEGO part shapes, then watch it go together step by step. You
also get the validator's verdict and the model's LDraw file and parts list to download. It's a React single-page
app, built to static files and served by nginx in its own container. The browser then talks to `api-service`
directly.

Milestone 3 moved the page out of `api-service` (where Milestones 1–2 served a static page) into this separate
service. That lets it be deployed and scaled on its own, as a second Cloud Run service.

![Pick Harvard Hall, build it, and play its 1,850 steps](../../docs/milestone4/screenshots/m4-demo.gif)

## What's new in Milestone 4

- **Generate any building.** The "Any building" panel sends a name to the API's jobs endpoint and shows each stage
  (waiting, the agent designing, compiling) with the elapsed time and a Cancel button; the result opens in the same
  viewer, player and validator panel as a catalogue build. Contract: [GENERATE-JOBS.md](../../docs/milestone4/GENERATE-JOBS.md).
- **Loading, error and empty states.** A spinner with elapsed seconds on every long call; the API unreachable (what to
  run, Retry); an API with nothing to build; generate turned off (with the API's reason); an unknown building; a
  failed build or generation with the API's message, request id and compiler log.
- **Lint and tests.** ESLint (`npm run lint`); component tests with Testing Library; system tests with Playwright that
  drive the whole app in a browser. All three run in CI.
- **Screenshots and a demo GIF** in [docs/milestone4/screenshots](../../docs/milestone4/screenshots/).

Both engines work:
- **studio**, the detailed Brick Studio landmarks (Track B);
- **massing**, Model 0 and the fine-tuned Track A model's builds.

You can download a PNG render of the current view, and a link can open the page on a build and step:
`/?engine=studio&building=harvard-hall&step=822`. Deploying it to Cloud Run: [src/deployment/cloudrun/FRONTEND.md](../deployment/cloudrun/FRONTEND.md).

## Run

With the rest of the stack, from the repo root:

```
make up             # builds and starts the app: frontend http://localhost:3000, API http://localhost:8000
make down           # stops it
```

(`make build && make app` does the same in the foreground.) Generating needs the API started with
`ENABLE_GENERATE=1` and an Anthropic key in `.env`; without them the "Any building" panel says generate is off and
the catalogue works as usual.

For development, with hot reload against an API already running on :8000:

```
cd src/frontend-app
npm install
npm run dev         # http://localhost:3000
```

## Lint and test

```
cd src/frontend-app
npm run lint                         # ESLint: recommended rules, React, rules of hooks; any warning fails
npm test                             # 90 unit and component tests, Vitest; no browser or GPU needed
npm run test:e2e                     # 14 system tests, Playwright, against the running app (make up first)
```

The first time, Playwright needs its browser: `npx playwright install chromium`. `make test` from the repo root runs
the Vitest suite inside the image build: the image's build runs `npm test` before `npm run build`, so an image with
failing tests is never produced, locally or in Cloud Build. CI (`.github/workflows/ci.yml`) runs `npm run lint` in
its lint job, and `npm run test:e2e` in its system job after `make up`.

| Kind | Where | Runs against |
|---|---|---|
| Unit | `src/viewer/*.test.js`, `src/api*.test.js` | plain Node: the viewer's maths, the API client (fetch mocked) |
| Component | `src/components/*.test.jsx`, `src/App.test.jsx` | jsdom with Testing Library; the API client and WebGL mocked |
| System | `e2e/*.spec.js` | Chromium (software WebGL) on the real frontend, API and compiler |

### Unit and component tests

| File | What it checks |
|---|---|
| `src/viewer/steps.test.js` | step of each part, the step-ordered prefix counts, sections and section jumps, a step's parts list |
| `src/viewer/massing.test.js` | massing brick → Brick Studio shape (by BrickLink id and footprint, quarter turn when swapped), slopes as boxes, pins skipped, layers as steps |
| `src/viewer/studio.test.js` | the renderer without a GPU: grouping, placement and rotation, bounds, what is shown after *k* steps, dimming, the drop-in |
| `src/api.test.js` | the API client: URLs, the POST body, FastAPI's three error shapes, request ids, an unreachable API |
| `src/api.jobs.test.js` | generate: start a job, poll it to the end, a failed job's error, cancel, a network blip, the `/predict` fallback |
| `src/components/Picker.test.jsx` | engines (studio first, unavailable ones hidden), buildings, budget for massing only, Build enabled only when it can run |
| `src/components/Summary.test.jsx` | score and verdict, errors and warnings, the checks, dropped cells, downloads, the render button |
| `src/components/GeneratePanel.test.jsx` | name and engine, Generate or Cancel, disabled with the reason when generate is off |
| `src/components/ApiStatus.test.jsx`, `Loading.test.jsx` | the API badge's states; the spinner's elapsed seconds |
| `src/App.test.jsx` | the page: connecting, API unreachable and Retry, nothing to build, a build, a failed build, generating, cancelling, links |

### System tests

| File | What it checks |
|---|---|
| `e2e/catalogue.spec.js` | a real build (Giza, 100 pieces): the request sent, the verdict, pixels drawn, stepping by button, keyboard and scrubber, downloads, a link to step 3 |
| `e2e/errors.spec.js` | API down then Retry, an unknown building (link, and the real API's 404), a failed compile's log, a slow build's progress |
| `e2e/generate.spec.js` | generate with the jobs API faked (no LLM key): stages, the model in the viewer, Cancel, a failed job; and the real API's refusal when generate is off |

They use a small massing build so that they are quick on a runner without a GPU, and only fake what the real stack
cannot do on demand (an API that is down, a failing compile, the jobs endpoints until they exist, an LLM).
`E2E_BASE_URL` and `E2E_API_URL` point them at another deployment.

## Screenshots

`node scripts/capture-docs.mjs ../../docs/milestone4/screenshots` takes them from the running app, and
`uv run --with pillow python scripts/frames-to-gif.py <frames> <out.gif>` turns the demo frames into the GIF.

| | |
|---|---|
| ![Start page](../../docs/milestone4/screenshots/m4-01-start.png) | ![Compiling](../../docs/milestone4/screenshots/m4-02-building.png) |
| ![Harvard Hall finished](../../docs/milestone4/screenshots/m4-03-studio-finished.png) | ![Harvard Hall at step 833](../../docs/milestone4/screenshots/m4-04-build-player.png) |
| ![Unknown building](../../docs/milestone4/screenshots/m4-05-unknown-building.png) | ![API unreachable](../../docs/milestone4/screenshots/m4-06-api-unreachable.png) |

## How it reaches the API

| Setting | Where | Default |
|---|---|---|
| `API_BASE_URL` | the frontend container's environment; written into `/config.js` at startup | `http://localhost:8000` |
| `ALLOWED_ORIGINS` | the API's environment (CORS): must include this frontend's address | `http://localhost:3000` |
| `FRONTEND_PORT` | host port in compose | `3000` |

**Why the address is set at startup, not at build time:** one image then serves any deployment. Compose sets
`localhost:8000`; on Cloud Run it's the API's service URL. The startup script
(`nginx/40-brickedup-config.sh`) refuses anything but a plain `http(s)` URL, because the value is written into
JavaScript.

The API calls are all in `src/api.js`:
- `GET /api/v1/health`
- `GET /api/v1/models`
- `POST /api/v1/predict`
- `POST /api/v1/jobs`, `GET` and `DELETE /api/v1/jobs/{id}` (generate; falls back to `POST /api/v1/predict` on an API without them)
- the output files

## Files

| Path | What it is |
|---|---|
| `src/App.jsx` | page state: the catalogue, the current choice, building or generating, the result, errors |
| `src/viewer/scene.js` | the 3D stage: renderer, lights, orbit controls, camera framing, PNG snapshot |
| `src/viewer/studio.js` | studio `model.json` → one InstancedMesh per (part type, colour), placed as parts.js defines |
| `src/viewer/massing.js` | massing `model.json` → the studio shape: real part shapes where the BrickLink id matches, boxes for slopes, one step per layer |
| `src/viewer/steps.js` | build steps: which parts each step places, the manual's sections, what a step places (no three.js) |
| `src/components/BuildPlayer.jsx` | the step player: controls, scrubber, section name, the step's parts |
| `src/viewer/parts.js` | Brick Studio's part catalogue, imported from `src/compiler/studio/engine` (one copy in git) |
| `src/components/` | `Picker` (engine, building, budget), `GeneratePanel` (any building), `Summary` (validator panel, downloads), `ApiStatus`, `Loading` |
| `src/test/` | shared test setup and API response fixtures |
| `e2e/`, `playwright.config.js` | the Playwright system tests |
| `scripts/` | `capture-docs.mjs` (screenshots and demo frames), `frames-to-gif.py` |
| `eslint.config.js` | ESLint |
| `src/api.js`, `src/config.js` | the API client, and where the API's address comes from |
| `public/config.js` | the runtime config default for `npm run dev` (the container overwrites it) |
| `Dockerfile`, `nginx/` | the two-stage build (Node builds, nginx serves) on `$PORT` (Cloud Run sets it; default 8080). It needs the `engine` build context (compose passes it): `docker build --build-context engine=src/compiler/studio/engine src/frontend-app` |

## The 3D view

The compiler's `model.json` for a studio build lists every part: type, colour, position (footprint centre in studs,
bottom in plates) and rotation (quarter turns). The viewer gets each part's shape from Brick Studio's own catalogue,
`parts.js`, the same file the compiler uses, so it draws exactly what was built: studs, slopes, windows, roof
tiles and trees.

A landmark has thousands of parts but only dozens of distinct (type, colour) pairs. Each pair becomes one
`InstancedMesh`, which the GPU draws once per placement. Measured on a MacBook: CCTV (10,172 parts, 3.45M
triangles, 106 draw calls) renders in about 11 ms per frame.

## The step-by-step build

Studio `model.json` lists the build in order: `steps[i]` names the parts step *i* places, and each step belongs to a
section of the manual (`groups`: "Base and the Mall", "Shaft stage 1", ...). Every part is in exactly one step. The
player's position is *k*, the number of steps done: 0 is the empty site, `steps.length` the finished model.

- **Showing step *k* is cheap.** Inside every InstancedMesh the parts are sorted by step, so "everything placed
  after *k* steps" is the first *n* instances. Each step change sets one count per mesh: about 5 ms on CCTV's 10,172 parts.
- **The step just placed stands out.** Earlier steps are drawn darker. Stepping forward by one drops the new parts
  in from two bricks above; jumps and scrubbing skip the animation.
- **Massing models have no steps of their own.** The massing compiler builds layer by layer, so each plate layer
  becomes a step, in sections of ten layers.
- **Controls:**
  - start, previous/next section, previous/next step, play at 1, 4, 16 or 64 steps per second, finished model, and
    a scrubber;
  - keyboard: arrows step, shift+arrows jump a section, space plays.
