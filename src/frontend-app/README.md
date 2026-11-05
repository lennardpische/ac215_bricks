# frontend-app

The BrickedUp web app. Pick a building and an engine, press **Build**, and see the validator's verdict, with the
model's LDraw file and parts list to download. It's a React single-page app, built to static files and served by
nginx in its own container. The browser then talks to `api-service` directly.

Milestone 3 moved the page out of `api-service` (where Milestones 1–2 served a static page) into this separate
service. That lets it be deployed and scaled on its own, as a second Cloud Run service.

**In progress (M3):** the 3D viewer with real LEGO part geometry, and the step-by-step build view.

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
| `src/components/` | `Picker` (engine, building, budget), `Summary` (validator panel, downloads), `ApiStatus` |
| `src/api.js`, `src/config.js` | the API client, and where the API's address comes from |
| `public/config.js` | the runtime config default for `npm run dev` (the container overwrites it) |
| `Dockerfile`, `nginx/` | the two-stage build (Node builds, nginx serves) on `$PORT` (Cloud Run sets it; default 8080) |
