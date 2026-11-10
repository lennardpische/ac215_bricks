# frontend-app on Cloud Run

> **Status: written and checked locally, not yet run on GCP.**
> - Checked by building the image (its 35 tests run in the build), running it as Cloud Run would (`PORT`,
>   `API_BASE_URL`), and dry-running the scripts' flags.
> - The first deploy needs `gcloud` and a project Editor; see "Who can run it" below.

The frontend is its own Cloud Run service, `brickedup-frontend`, next to the API (`brickedup-api`, see
[README.md](README.md)). It's static files behind nginx. The browser loads the page from this service and then
calls the API directly, which takes two settings:

| Setting | On which service | Set by |
|---|---|---|
| `API_BASE_URL`: the API's address, written into the page's `/config.js` at container start | frontend | `frontend.sh deploy` (defaults to the API service's URL) |
| `ALLOWED_ORIGINS`: browser origins allowed to call the API (CORS) | API | `frontend.sh cors`; kept on every API redeploy by `deploy.sh` |

## Deploy and redeploy

From the repo root, after the API is deployed:

```bash
src/deployment/cloudrun/frontend.sh all        # build (tests run in it) + deploy + CORS on the API + smoke test
src/deployment/cloudrun/frontend.sh url        # https://brickedup-frontend-<hash>-uc.a.run.app
TAG=abc1234 src/deployment/cloudrun/frontend.sh deploy    # redeploy an image already in Artifact Registry
src/deployment/cloudrun/frontend.sh rollback   # 100% traffic back to the previous revision
```

- **`build`** runs `cloudbuild-frontend.yaml`: `buildx` with the `engine` build context
  (`src/compiler/studio/engine`, the part catalogue the 3D viewer uses), for `linux/amd64`. It pushes
  `us-central1-docker.pkg.dev/ac215-bricks/brickedup/frontend-app:<git sha>`.
- **`deploy`** uses 1 vCPU, 256 MiB, 80 concurrent requests, 0–2 instances and a 60 s timeout, sized for static
  files. The service account has no roles, because the page itself calls no Google APIs.
- **`smoke`** checks `/healthz`, prints `/config.js`, and checks that the API answers the frontend's CORS preflight
  for `POST /api/v1/predict`.

## Who can reach it

- **Public (`PUBLIC=1`, the default).** Anyone with the URL opens the app. This needs the `allUsers` invoker
  binding on both services, which takes Owner or Run Admin. Editor can't grant it; that's why the API is
  token-only today. If Harvard's org policy blocks `allUsers` ("Domain restricted sharing"), use the next option.
- **Staff through local proxies.**
  - Deploy the frontend with `API_BASE_URL=http://localhost:8000`, then have the grader run the two commands
    `frontend.sh proxy` prints:

    ```bash
    gcloud run services proxy brickedup-api --project ac215-bricks --region us-central1 --port 8000
    gcloud run services proxy brickedup-frontend --project ac215-bricks --region us-central1 --port 3000
    ```

  - Then they open http://localhost:3000. Each proxy adds the grader's identity token, and the API already allows
    `http://localhost:3000`.

## Who can run it

- `gcloud` installed and logged in: `gcloud auth login && gcloud config set project ac215-bricks`.
- The roles `deploy.sh setup` already relies on: Editor on the project, enough to build and deploy.
- Granting public access additionally needs Owner or Run Admin.
