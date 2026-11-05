# frontend-app

The BrickedUp web app. Pick a building and an engine, press **Build**, and see the model in 3D, built from the
real LEGO part shapes, then watch it go together step by step. You also get the validator's verdict and the
model's LDraw file and parts list to download. It's a React single-page app, built to static files and served by
nginx in its own container. The browser then talks to `api-service` directly.

Milestone 3 moved the page out of `api-service` (where Milestones 1–2 served a static page) into this separate
service. That lets it be deployed and scaled on its own, as a second Cloud Run service.

**In progress (M3):** the 3D view of massing (Model 0) models, the render download, and tests.

## Run

With the rest of the stack, from the repo root:

```
make build
make app            # frontend http://localhost:3000, API http://localhost:8000
```

For development, with hot reload against an API already running on :8000:

```
cd src/frontend-app
npm install
npm run dev         # http://localhost:3000
```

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
- the output files

## Files

| Path | What it is |
|---|---|
| `src/App.jsx` | page state: the catalogue, the current choice, the build result |
| `src/viewer/scene.js` | the 3D stage: renderer, lights, orbit controls, camera framing, PNG snapshot |
| `src/viewer/studio.js` | studio `model.json` → one InstancedMesh per (part type, colour), placed as parts.js defines |
| `src/viewer/steps.js` | build steps: which parts each step places, the manual's sections, what a step places (no three.js) |
| `src/components/BuildPlayer.jsx` | the step player: controls, scrubber, section name, the step's parts |
| `src/viewer/parts.js` | Brick Studio's part catalogue, imported from `src/compiler/studio/engine` (one copy in git) |
| `src/components/` | `Picker` (engine, building, budget), `Summary` (validator panel, downloads), `ApiStatus` |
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
- **Controls:**
  - start, previous/next section, previous/next step, play at 1, 4, 16 or 64 steps per second, finished model, and
    a scrubber;
  - keyboard: arrows step, shift+arrows jump a section, space plays.
