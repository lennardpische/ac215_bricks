# GKE: the Milestone 5 deployment (Pulumi)

The stack is in `stack.py` (`__main__.py` only imports it). It has not been applied to GCP yet.

| Piece | What | Status |
|---|---|---|
| Network | VPC `brickedup` + subnet in `us-central1` (pods and services ranges, Private Google Access) | written |
| Cluster | GKE **Autopilot**: Workload Identity always on; nodes come and go with pods (a GPU node, L4 or T4, with `qwenGpu`, exists only while a Qwen pod runs) | written |
| Identities | Google service accounts bound to Kubernetes ones: `api` gets `roles/aiplatform.user` (Claude on Vertex, no key); `qwen` gets read access to `gs://ac215-bricks-data` | written |
| Workloads | namespace `brickedup`; `redis`; `api` Deployment + Service + HorizontalPodAutoscaler; `frontend` | written |
| Public entry | reserved global IP, host `<ip>.sslip.io` (or config `host`), Google-managed certificate, http->https redirect, one Ingress: `/api` -> api, `/` -> frontend, health checks on `/health` and `/healthz` | written |
| Qwen | `src/model-deploy` on CPU (4 vCPU / 16 GiB, ~$0.2/h; the project's GPU quota is 0), only when config `qwenImage` is set; the API then gets `QWEN_URL` and offers engine `brickspec` ("Qwen + RAG") | written, off |

The API scales from 1 to 4 replicas (`apiMaxReplicas: 4`): generate jobs and the daily limits live in the `redis`
pod (`REDIS_URL`), so any replica answers for any job (docs/milestone5/JOBS-AND-LIMITS.md).

| File | What |
|---|---|
| `stack.py` | the resources |
| `smoke.sh <url>` | page, `config.js`, API health and one catalogue model through the public URL (the deploy workflow runs it) |
| `setup-github-wif.sh` | one time: lets GitHub Actions deploy with Workload Identity Federation |
| `loadtest.py`, `scaling-demo.sh` | the scaling demo ([docs/milestone5/scaling.md](../../../docs/milestone5/scaling.md)) |
| `qr.sh` | the booth's QR code from the public URL |

## One-time setup

```bash
brew install pulumi/tap/pulumi
gcloud components install gke-gcloud-auth-plugin kubectl
gcloud auth login && gcloud auth application-default login     # Pulumi's GCP provider uses the second one
gcloud services enable container.googleapis.com compute.googleapis.com aiplatform.googleapis.com --project ac215-bricks
gcloud storage buckets create gs://ac215-bricks-pulumi --project ac215-bricks --location us-central1   # stack state
```

## Preview and apply

```bash
cd src/deployment/gke
pulumi login gs://ac215-bricks-pulumi          # state in a GCS bucket, not Pulumi Cloud
pulumi stack select dev --create               # asks for a passphrase that encrypts config secrets; share it with the team
pulumi config set gcp:project ac215-bricks
pulumi config set gcp:region us-central1
pulumi config set imageTag <sha>               # an api-service tag already in Artifact Registry
pulumi preview
pulumi up
$(pulumi stack output getCredentials)          # kubectl now points at the cluster
kubectl -n brickedup get pods
kubectl -n brickedup port-forward svc/api 8000:80   # then curl localhost:8000/health
```

Config (all optional except `gcp:project`): `imageTag` (latest), `registry`
(`us-central1-docker.pkg.dev/<project>/brickedup`), `modelBucket` (ac215-bricks-data), `enableGenerate` (false),
`apiMinReplicas` (1), `apiMaxReplicas` (4), `host` (`<ip>.sslip.io`).

| Qwen config | Default | What |
|---|---|---|
| `qwenImage` | unset: no Qwen pod, and the API reports engine `brickspec` unavailable | the server image, `model-deploy:<tag>` (build: `src/model-deploy/build.sh build`) |
| `qwenAdapter` | `gs://<modelBucket>/data/models/qwen15-r16-spec-v5-fix/adapter` | the LoRA adapter the server downloads at startup ([why this run](../../model-deploy/README.md#which-adapter)) |
| `qwenGpu` | `false` (CPU) | `true`: one GPU, whichever is free: L4, T4, then spot L4, spot T4 (a ComputeClass; fp16). Needs GPU quota of at least 1 |

`anthropicKeySecret` (unset: Claude on Vertex AI with the pod's identity, no key; set to a Secret Manager secret
such as `anthropic-api-key`: the Claude API with that key, for when Vertex grants no Claude quota, as happened on
this project in Dec 2026).
`Pulumi.dev.yaml` holds the dev stack's config. `pulumi stack select dev --create` adds an `encryptionsalt` line to it
(derived from your passphrase, not secret): commit that change, because the deploy workflow needs it to decrypt
the stack. `imageTag` is not in the file on purpose: set it by hand for the first `pulumi up`; after that the deploy
workflow sets it to each commit.

## Tests

What the program would create, checked under Pulumi's mocks (no GCP calls, no credentials). CI runs the same:

```bash
docker run --rm -v "$PWD":/gke -w /gke python:3.12-slim \
  sh -c "pip install -q -r requirements.txt pytest && pytest -q tests"
```

`.github/workflows/deploy.yml` runs `pulumi up` on every merge to `main` after CI passes, once the stack has been
applied by hand once and `setup-github-wif.sh` has run (it skips itself until then).
