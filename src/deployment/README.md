# Deployment: environments that run the containers

**Milestone 3:** the api-service is deployed serverless on Cloud Run: [cloudrun/README.md](cloudrun/README.md)
(`cloudrun/deploy.sh`, `cloudrun/cloudbuild.yaml`; deploy, redeploy, canary, rollback, cost, staff access), and
monitored with Cloud Logging and Cloud Monitoring: [monitoring/README.md](monitoring/README.md) (queries,
log-based metrics, dashboard JSON, alert policies). Both ran against project `ac215-bricks` on 5-8 Nov 2026; the
service is public and the monitoring objects exist (evidence and screenshots linked from those READMEs).

Milestone 2 runs everything with `docker compose` on one host: a laptop today, a GCP VM next. Everything below
is a one-time setup. After it, the whole pipeline is `make build && make run`, and the app is `make app`.
Infrastructure as code (Pulumi) and Kubernetes come in Milestone 5.

## 1. Laptop (the environment used for the Milestone 2 evidence)

| Tool | Why | Check |
|---|---|---|
| Docker Desktop (Compose v2.24+) | runs every container; `additional_contexts` and optional `env_file` need a recent Compose | `docker compose version` |
| make | the short commands | `make --version` |
| uv (optional) | running a service's tests without Docker: `cd src/<svc> && uv run pytest` | `uv --version` |
| Node 18+ (optional) | the compiler and api-service tests outside Docker | `node --version` |

```bash
git clone <repo> && cd ac215_bricks && git switch milestone2
cp .env.example .env
```

Then the two credentials `make run` needs. Neither one is ever committed. `.env` and `secrets/` are
git-ignored, and the GCS key lives outside the repo.

### 1a. GCS service-account key (for `make pull-data`, the first step of `make run`)

The bucket `gs://ac215-bricks-data` lives in GCP project `ac215-bricks`. It is reached through the service
account `data-pipeline`, which has Storage Object Admin on this one bucket only. Each person makes their own
key, so any one key can be revoked without affecting the others.

1. Open https://console.cloud.google.com/iam-admin/serviceaccounts?project=ac215-bricks, signed in with the
   Google account the project was shared with.
2. Click **data-pipeline** → the **Keys** tab → **Add key** → **Create new key** → **JSON** → **Create**. The browser
   downloads a file such as `ac215-bricks-1a2b3c4d5e6f.json`.
3. Move it out of Downloads, under the name compose expects, readable only by you:

   ```bash
   mkdir -p ~/secrets
   mv ~/Downloads/ac215-bricks-*.json ~/secrets/brickedup-sa.json
   chmod 600 ~/secrets/brickedup-sa.json
   ```

4. Nothing else to edit. `.env.example` already sets `GCP_PROJECT_ID=ac215-bricks`, `GCS_BUCKET_DATA=ac215-bricks-data`
   and `GOOGLE_APPLICATION_CREDENTIALS=/secrets/brickedup-sa.json`. That is the path **inside** the container:
   compose mounts `~/secrets` read-only at `/secrets` for data-collector.
5. Check: `make pull-data ONLY=rebrickable` should print `gcs down …` lines and end by setting `raw/LATEST`.

If the console says you lack permission, ask the project owner (Nate) to grant your Google account
*Service Account Key Admin* on `data-pipeline`, or to make the key for you and send it outside the group chat.

### 1b. Anthropic API key (for `make caption`, the only paid step)

Put it in `.env` as `ANTHROPIC_API_KEY=...`. Compose passes `.env` to data-processor through `env_file`, so the
key exists only in the running container, never in an image or in git. The default `make run` captions about
30 manual pages (roughly a dollar). The run resumes, so pages already captioned are free.

### 1c. Run it

```bash
make build          # four images
make run            # pull-data -> caption -> embed -> query -> compile -> validate -> export
make app            # http://localhost:8000
make test           # every container's tests, offline
docker compose ps   # the running instances: chromadb (healthy) and api-service (healthy)
```

## 2. GCP VM (next step; Lenny)

The same stack on a Compute Engine VM, with the bucket mounted at `/data` so every container reads and writes
the team's data directly.

```bash
# Once, from a machine with gcloud, as a project owner:
gcloud compute instances create brickedup-vm \
  --project ac215-bricks --zone us-central1-a \
  --machine-type e2-standard-4 --boot-disk-size 50GB \
  --image-family debian-12 --image-project debian-cloud \
  --service-account data-pipeline@ac215-bricks.iam.gserviceaccount.com \
  --scopes cloud-platform
gcloud compute ssh brickedup-vm --zone us-central1-a
```

On the VM:

```bash
# Docker + Compose
curl -fsSL https://get.docker.com | sudo sh && sudo usermod -aG docker $USER && newgrp docker
# gcsfuse, then mount the bucket where compose expects ./data
sudo apt-get install -y gcsfuse    # after adding Google's gcsfuse apt repo (cloud.google.com/storage/docs/gcsfuse-install)
git clone <repo> && cd ac215_bricks && git switch milestone2 && mkdir -p data
gcsfuse --implicit-dirs ac215-bricks-data ./data
cp .env.example .env               # add ANTHROPIC_API_KEY; DELETE the GOOGLE_APPLICATION_CREDENTIALS line
make build && make run && make app
```

- **No key file on the VM.** The VM runs as `data-pipeline`, and the Google client libraries get its
  credentials from the metadata server. That is why the `GOOGLE_APPLICATION_CREDENTIALS` line must go: it
  would point them at a key file that does not exist.
- **With the bucket mounted, `pull-data` is not needed.** `data/raw/` already is the bucket. Run the steps
  from `caption` on: `make caption embed query compile validate export`.
- **Reach the app** with `gcloud compute ssh brickedup-vm -- -L 8000:localhost:8000`, then open
  http://localhost:8000. No firewall rule or public port is needed for Milestone 2.
- **Evidence:** a screenshot of the VM in the console, plus `docker compose ps` on it.
- **Known limit:** gcsfuse does not support the file locks api-service uses to serialise two Generates
  of the same building. Since Milestone 3, set `LOCK_DIR=/tmp/brickedup-locks` in `.env` to keep the locks on local disk.
- **Since Milestone 3 the api-service image runs as uid 10001, not root.** On a Linux host, the bind-mounted
  `./data` must be writable by it: `sudo chown -R 10001 data/outputs` on a plain folder, or mount gcsfuse with
  `-o allow_other --uid 10001 --gid 10001` (or `--file-mode 666 --dir-mode 777`). Docker Desktop on a Mac needs nothing.
