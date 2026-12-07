# api-service on Cloud Run

> **Status: deployed, public, redeploy and rollback exercised (Lenny, 5-8 Nov 2026).** `deploy.sh setup` and `deploy.sh all` ran from an
> Editor account on `ac215-bricks`. Cloud Build built `api-service:485ce2e` (regional build `759fc6a5`, 15:02 local; the trainer image for Vertex was a separate global build, `91508444`) and
> `brickedup-api` revision `brickedup-api-00001-rx6` is serving at
> https://brickedup-api-ht7p3a5zja-uc.a.run.app. `/health` answers 200 with an identity token
> (`curl -H "Authorization: Bearer $(gcloud auth print-identity-token)" <url>/health`). Anonymous calls got 403
> until Cloud Run Admin was granted (7 Nov); `deploy.sh setup` no longer grants roles to the service account or to Cloud Build:
> the service runs without them (Cloud Run captures stdout logs itself), and only an Owner could make them. If
> someone wants `cloudbuild.yaml`'s `_DEPLOY=1` step, the Cloud Build account needs `roles/run.admin` and
> `roles/iam.serviceAccountUser` on `brickedup-api@`; deploys from a laptop (`deploy.sh deploy`) do not. Live evidence: `evidence/m3-cloudrun-live.txt` (service, revisions, 403 anonymous / 200 with token, `/docs`
> 200) and `evidence/m3-cloudrun-predict.txt` (`POST /api/v1/predict` washington: 1,455 pieces, score 95, valid, 15 s
> cold). Monitoring objects are created by `../monitoring/create.sh` (Editor is enough; the uptime check waits for
> public access). 8 Nov: `allUsers` invoker granted with Cloud Run Admin, anonymous `/health` and `/docs` answer 200
> (`evidence/m3-cloudrun-public-traffic.txt`); `deploy.sh deploy` twice (revisions 00003, 00004) then `deploy.sh
> rollback` moved 100% of traffic to 00003 (`evidence/m3-cloudrun-redeploy-rollback.txt`). Monitoring objects exist
> (`../monitoring/create.sh`, with the uptime check). Screenshots: `docs/milestone3/screenshots/`.

| File | What it is |
|---|---|
| `deploy.sh` | setup, build, deploy, canary, promote, rollback, logs, smoke test, monitoring setup |
| `cloudbuild.yaml` | Cloud Build: buildx build (two contexts) -> push to Artifact Registry -> tests in the image -> optional deploy |
| `add_probes.py` | adds HTTP startup/liveness probes on `/health` to the exported service (gcloud has no probe flags) |
| `../monitoring/` | log-based metrics, the Cloud Monitoring dashboard, alert policies (see its README) |

## What makes the image Cloud Run ready

- Listens on `$PORT` (Cloud Run injects 8080; compose leaves 8000). `api_service.main:run`.
- Runs as a non-root user (`app`, uid 10001). Logs JSON to stdout in Cloud Logging's structured format.
- `/health` for the startup and liveness probes; `/api/v1/health` for a human-readable readiness check.
- No state needed across instances: outputs are a cache keyed by the inputs. By default `/data` is the instance's
  in-memory filesystem (lost when the instance stops; counts against its memory). Set `GCS_BUCKET_OUTPUTS` to mount
  a bucket at `/data` with Cloud Storage FUSE so outputs survive and are shared; locks then go to local
  `LOCK_DIR=/tmp/brickedup-locks`, because flock does not work on FUSE.
- Built for `linux/amd64` (Cloud Run's platform) even from an Apple-silicon laptop (`--platform`).

## One-time setup (project owner)

```bash
gcloud auth login && gcloud config set project ac215-bricks
src/deployment/cloudrun/deploy.sh setup
```

This enables Run, Artifact Registry, Cloud Build, Vertex AI, Logging, Monitoring and Trace; creates the
Docker repo `us-central1-docker.pkg.dev/ac215-bricks/brickedup`; creates the runtime service account
`brickedup-api@ac215-bricks.iam.gserviceaccount.com` with only `logging.logWriter`, `monitoring.metricWriter`
and `cloudtrace.agent`, plus `aiplatform.user` so mode=generate can call Claude on Vertex AI; and lets the Cloud
Build service account deploy as it.

**Claude, without a key (Milestone 5):** mode=generate calls Claude Opus 5.5 on Vertex AI as the service account
above. `deploy.sh` sets `ANTHROPIC_VERTEX_PROJECT_ID` (and `CLOUD_ML_REGION=global`), which makes the generator use
the Vertex client, and clears the `ANTHROPIC_API_KEY` secret mount older revisions had. One-time, by hand: enable
Claude Opus 5.5 in the Vertex AI Model Garden for the project (it has terms to accept). The old
`anthropic-api-key` secret is no longer read and can be deleted once a Vertex revision has served a generate.

## Deploy and redeploy

```bash
src/deployment/cloudrun/deploy.sh all          # build (tag = git short sha) + deploy + probes + smoke test
src/deployment/cloudrun/deploy.sh url          # https://brickedup-api-<hash>-uc.a.run.app
ENABLE_GENERATE=1 src/deployment/cloudrun/deploy.sh deploy     # turn the LLM generator on (Claude on Vertex AI)
TAG=abc1234 src/deployment/cloudrun/deploy.sh deploy          # redeploy an image already in Artifact Registry
```

The `gcloud run deploy` it runs (print it with `deploy.sh flags`):

```bash
gcloud run deploy brickedup-api --image us-central1-docker.pkg.dev/ac215-bricks/brickedup/api-service:<sha> \
  --region us-central1 --service-account brickedup-api@ac215-bricks.iam.gserviceaccount.com --port 8080 \
  --cpu 2 --memory 2Gi --concurrency 4 --min-instances 0 --max-instances 3 --timeout 300 --cpu-boost \
  --execution-environment gen2 --allow-unauthenticated \
  --set-env-vars DATA_DIR=/data,LOCK_DIR=/tmp/brickedup-locks,LOG_FORMAT=json,LOG_LEVEL=INFO,GOOGLE_CLOUD_PROJECT=ac215-bricks,ENABLE_GENERATE=0,COMPILER_TIMEOUT=120,PROGRAM_TIMEOUT=60,PROGRAM_MAX_BYTES=200000 \
  --labels app=brickedup,component=api-service,git-sha=<sha>
```

Sizing, and why:

| Setting | Value | Reason |
|---|---|---|
| CPU / memory | 2 vCPU / 2 GiB | Python + Node + an in-memory `/data`; a 1500-piece massing compile takes ~3 s on one core, studio is heavier. 1 vCPU / 1 GiB is enough for massing-only |
| concurrency | 4 | Compiles are CPU-bound subprocesses. More concurrent requests per instance only queue on the CPU; 4 per 2 vCPU lets cached hits and `/health` through while two compiles run |
| min / max instances | 0 / 3 | Scale to zero between uses; 3 caps spend and how much CPU untrusted programs can consume. Set `MIN_INSTANCES=1` for the demo/grading window to avoid cold starts |
| timeout | 300 s | Catalogue compiles < 10 s; generate mode (LLM + up to 5 fix rounds) can take minutes |
| cpu-boost, gen2 | on | Faster cold start; gen2 for the Cloud Storage volume mount and full Linux syscalls |

**Continuous deployment** (optional): a Cloud Build trigger on pushes to `milestone3` with
`--build-config src/deployment/cloudrun/cloudbuild.yaml --substitutions _DEPLOY=1,_IMAGE=us-central1-docker.pkg.dev/ac215-bricks/brickedup/api-service:$SHORT_SHA`.

## Canary, rollback

```bash
src/deployment/cloudrun/deploy.sh canary       # new revision, 0% traffic, its own https://canary---... URL
gcloud run services update-traffic brickedup-api --region us-central1 --to-tags canary=10    # 10% canary
src/deployment/cloudrun/deploy.sh promote      # 100% to the newest revision
src/deployment/cloudrun/deploy.sh revisions    # list revisions
src/deployment/cloudrun/deploy.sh rollback     # 100% back to the previous revision (or: rollback brickedup-api-00007-abc)
```

Rollback only moves traffic; the bad revision stays, so a roll-forward is `promote`. This is the canary /
blue-green strategy from Lecture 17, with Cloud Run revisions as the two colours.

## How staff reach it

- **Public URL (default, `PUBLIC=1`)**: `--allow-unauthenticated`, so staff open `<url>/docs` or run the curl
  examples in `src/api-service/docs/API.md` with no account. Safe enough because generate (the only paid step)
  is off by default and `--max-instances 3` caps CPU. If the Harvard org policy blocks `allUsers`
  ("Domain restricted sharing"), use IAM.
- **IAM only (`PUBLIC=0`)**: grant each grader the invoker role, and they call with an identity token:
  ```bash
  gcloud run services add-iam-policy-binding brickedup-api --region us-central1 \
    --member user:grader@g.harvard.edu --role roles/run.invoker
  curl -H "Authorization: Bearer $(gcloud auth print-identity-token)" <url>/health
  # or a local proxy that adds the token, then use http://localhost:8080 in a browser:
  gcloud run services proxy brickedup-api --region us-central1 --port 8080
  ```

## Cost notes (estimates, not measured; check https://cloud.google.com/run/pricing before relying on them)

- Request-based billing: you pay for CPU and memory only while a request is being handled (rounded up to 100 ms),
  plus a small per-request fee. The monthly free tier (180,000 vCPU-seconds, 360,000 GiB-seconds, 2 million
  requests) covers course usage: a 3 s compile at 2 vCPU / 2 GiB is 6 vCPU-s + 6 GiB-s, so tens of thousands
  of compiles a month stay free.
- `min-instances 1` keeps one instance warm and bills its idle time; at 2 vCPU / 2 GiB that is on the order of
  tens of dollars a month. Use it only for the grading window, then set it back to 0.
- Artifact Registry storage (~0.5 GB per image; delete old tags), Cloud Build minutes (free tier 2,500 min/month
  on the default machine; `E2_HIGHCPU_8` in `cloudbuild.yaml` is billed from the first minute; drop that line to stay in the free tier),
  Cloud Logging (first 50 GiB/month free; the app skips logging successful `/health` and `/metrics`).
- mode=generate is billed per call (Claude on Vertex AI, on the GCP bill); that is why it is off unless `ENABLE_GENERATE=1`.
- Set a budget alert: `gcloud billing budgets create --billing-account <id> --display-name brickedup --budget-amount 20USD`.

## Evidence to capture after the first real deploy

1. `deploy.sh url` and `deploy.sh smoke` output (health + one prediction from the public URL).
2. Screenshot of the service in the Cloud Run console (revisions, URL).
3. Screenshot of the "BrickedUp API (Cloud Run)" dashboard after ~20 requests, and of Logs Explorer filtered on one `request_id`.
