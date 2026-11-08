# frontend-app

The BrickedUp web app. Pick a building and an engine, press **Build**, and see the model in 3D, built from the
real LEGO part shapes, then watch it go together step by step. You also get the validator's verdict and the
model's LDraw file and parts list to download. It's a React single-page app, built to static files and served by
nginx in its own container. The browser then talks to `api-service` directly.

Milestone 3 moved the page out of `api-service` (where Milestones 1–2 served a static page) into this separate
service. That lets it be deployed and scaled on its own, as a second Cloud Run service.

![Harvard Hall at step 822 of 1,850](../../docs/milestone3/screenshots/frontend-harvard-hall-step822.png)

Both engines work:
- **studio**, the detailed Brick Studio landmarks (Track B);
- **massing**, Model 0 and the fine-tuned Track A model's builds.

You can download a PNG render of the current view, and a link can open the page on a build and step:
`/?engine=studio&building=harvard-hall&step=822`. Deploying it to Cloud Run: [src/deployment/cloudrun/FRONTEND.md](../deployment/cloudrun/FRONTEND.md).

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

## Test

```
cd src/frontend-app && npm test      # 35 tests, Vitest; no browser or GPU needed
make test                            # from the repo root: also runs them, inside the image build
```

The image's build runs `npm test` before `npm run build`, so an image with failing tests is never produced, locally
or in Cloud Build. The tests cover:

| File | What it checks |
|---|---|
| `src/viewer/steps.test.js` | step of each part, the step-ordered prefix counts, sections and section jumps, a step's parts list |
| `src/viewer/massing.test.js` | massing brick → Brick Studio shape (by BrickLink id and footprint, quarter turn when swapped), slopes as boxes, pins skipped, layers as steps |
| `src/viewer/studio.test.js` | the renderer without a GPU: grouping, placement and rotation, bounds, what is shown after *k* steps, dimming, the drop-in |
| `src/api.test.js` | the API client: URLs, the POST body, FastAPI's three error shapes, request ids, an unreachable API |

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
| `src/viewer/massing.js` | massing `model.json` → the studio shape: real part shapes where the BrickLink id matches, boxes for slopes, one step per layer |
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
- **Massing models have no steps of their own.** The massing compiler builds layer by layer, so each plate layer
  becomes a step, in sections of ten layers.
- **Controls:**
  - start, previous/next section, previous/next step, play at 1, 4, 16 or 64 steps per second, finished model, and
    a scrubber;
  - keyboard: arrows step, shift+arrows jump a section, space plays.
