# GKE: the Milestone 5 deployment (Pulumi)

Skeleton. Nothing here creates resources yet; see `notes/M5_PLAN.md` for the plan and owners.

What this stack will own, in `__main__.py`:

| Piece | What |
|---|---|
| Network | VPC + subnet in `us-central1` |
| Cluster | GKE with Workload Identity; a CPU node pool for the app, an L4 GPU pool (min 0) for Qwen |
| Identities | Kubernetes service accounts bound to Google service accounts: `api` gets `roles/aiplatform.user` (Claude on Vertex), `qwen` reads the model bucket |
| Workloads | `api`, `frontend`, `qwen` (model-deploy), `redis` Deployments + Services; HPA on `api` |
| Ingress | One HTTPS hostname with a managed certificate: `/` -> frontend, `/api` -> api |

```bash
cd src/deployment/gke
uv venv && uv pip install -r requirements.txt
pulumi login gs://ac215-bricks-pulumi          # state in a GCS bucket, not Pulumi Cloud
pulumi stack select dev --create
pulumi config set gcp:project ac215-bricks
pulumi config set gcp:region us-central1
pulumi preview
```

`.github/workflows/deploy.yml` runs `pulumi up` on merge to `main` once this stack is real.
