# GKE: the Milestone 5 deployment (Pulumi)

The stack is in `stack.py` (`__main__.py` only imports it). It has not been applied to GCP yet.

| Piece | What | Status |
|---|---|---|
| Network | VPC `brickedup` + subnet in `us-central1` (pods and services ranges, Private Google Access) | written |
| Cluster | GKE **Autopilot**: Workload Identity always on; nodes come and go with pods, so an L4 GPU node exists only while a Qwen pod runs | written |
| Identities | Google service accounts bound to Kubernetes ones: `api` gets `roles/aiplatform.user` (Claude on Vertex, no key); `qwen` gets read access to `gs://ac215-bricks-data` | written |
| Workloads | namespace `brickedup`; `redis`; `api` Deployment + Service + HorizontalPodAutoscaler | written |
| Later | `frontend`, `qwen` (model-deploy), one HTTPS Ingress with a managed certificate (`/` frontend, `/api` api) | once their images exist |

The API stays at one replica (`apiMaxReplicas: 1`) until its jobs store moves to Redis: jobs live in one process's
memory, so a second replica would answer 404 for a job the first one owns. Then raise it for the scaling demo:
`pulumi config set apiMaxReplicas 4`.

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
`apiMinReplicas` (1), `apiMaxReplicas` (1).

## Tests

What the program would create, checked under Pulumi's mocks (no GCP calls, no credentials). CI runs the same:

```bash
docker run --rm -v "$PWD":/gke -w /gke python:3.12-slim \
  sh -c "pip install -q -r requirements.txt pytest && pytest -q tests"
```

`.github/workflows/deploy.yml` will run `pulumi up` on merge to `main` once the stack has been applied by hand once.
