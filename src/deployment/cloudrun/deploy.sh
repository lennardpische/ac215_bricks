#!/usr/bin/env bash
# Deploy api-service to Cloud Run. Ran on ac215-bricks 5-8 Nov 2026 (setup, build, deploy, redeploy, rollback;
# see README.md and evidence/). Run it from the repo root as a project editor; owner is not needed.
#
#   src/deployment/cloudrun/deploy.sh setup            # once: APIs, Artifact Registry repo, service account, roles, secret
#   src/deployment/cloudrun/deploy.sh build            # Cloud Build: image -> Artifact Registry (tag = git short sha)
#   src/deployment/cloudrun/deploy.sh deploy           # new revision with 100% traffic
#   src/deployment/cloudrun/deploy.sh all              # build + deploy (the redeploy command)
#   src/deployment/cloudrun/deploy.sh canary           # new revision with 0% traffic, tag `canary`, own URL
#   src/deployment/cloudrun/deploy.sh promote          # send 100% traffic to the newest revision
#   src/deployment/cloudrun/deploy.sh rollback [REV]   # 100% traffic back to REV (default: the previous revision)
#   src/deployment/cloudrun/deploy.sh revisions | url | logs | smoke | monitoring
#
# Configuration (environment variables, all optional):
#   GCP_PROJECT_ID (ac215-bricks)  REGION (us-central1)  SERVICE (brickedup-api)  AR_REPO (brickedup)
#   TAG (git short sha)  ENABLE_GENERATE (0)  PUBLIC (1: --allow-unauthenticated; 0: IAM invokers only)
#   MIN_INSTANCES (0)  MAX_INSTANCES (3)  CPU (2)  MEMORY (2Gi)  CONCURRENCY (4)
#   GCS_BUCKET_OUTPUTS (unset: outputs live in the instance's memory; set: mounted at /data via Cloud Storage FUSE)
#   ALLOWED_ORIGINS (browser origins allowed to call the API, comma-separated: the frontend's Cloud Run URL. Default:
#     the URL of the brickedup-frontend service when it exists, so redeploying the API keeps the frontend working)
set -euo pipefail

PROJECT="${GCP_PROJECT_ID:-ac215-bricks}"
REGION="${REGION:-us-central1}"
SERVICE="${SERVICE:-brickedup-api}"
AR_REPO="${AR_REPO:-brickedup}"
TAG="${TAG:-$(git rev-parse --short HEAD 2>/dev/null || echo manual)}"
IMAGE="${IMAGE:-${REGION}-docker.pkg.dev/${PROJECT}/${AR_REPO}/api-service:${TAG}}"
SA_NAME="${SA_NAME:-brickedup-api}"
SA="${SA_NAME}@${PROJECT}.iam.gserviceaccount.com"
SECRET="${SECRET:-anthropic-api-key}"
ENABLE_GENERATE="${ENABLE_GENERATE:-0}"
PUBLIC="${PUBLIC:-1}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

g() { echo "+ gcloud $*" >&2; gcloud "$@"; }
# The two remaining IAM bindings (secret access for mode=generate, bucket access when outputs go to GCS) need
# Owner; warn and carry on so setup finishes on Editor + Cloud Run Admin.
g_iam() { g "$@" || echo "setup: optional IAM grant skipped (needs Owner): gcloud $*" >&2; }

setup() {
  g services enable run.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com \
    secretmanager.googleapis.com logging.googleapis.com monitoring.googleapis.com cloudtrace.googleapis.com --project "$PROJECT"
  g artifacts repositories describe "$AR_REPO" --location "$REGION" --project "$PROJECT" >/dev/null 2>&1 ||
    g artifacts repositories create "$AR_REPO" --repository-format docker --location "$REGION" --project "$PROJECT" \
      --description "BrickedUp container images"
  # Runtime identity for the service (no extra roles: Cloud Run captures stdout logs on its own).
  g iam service-accounts describe "$SA" --project "$PROJECT" >/dev/null 2>&1 ||
    g iam service-accounts create "$SA_NAME" --project "$PROJECT" --display-name "BrickedUp api-service (Cloud Run)"
  # ANTHROPIC_API_KEY in Secret Manager, readable by the runtime service account only. Read from the caller's
  # environment, never from a file in the repo. Skipped when unset (generate stays off).
  if [[ -n "${ANTHROPIC_API_KEY:-}" ]]; then
    g secrets describe "$SECRET" --project "$PROJECT" >/dev/null 2>&1 ||
      g secrets create "$SECRET" --project "$PROJECT" --replication-policy automatic
    printf %s "$ANTHROPIC_API_KEY" | g secrets versions add "$SECRET" --project "$PROJECT" --data-file=-
    g_iam secrets add-iam-policy-binding "$SECRET" --project "$PROJECT" --member "serviceAccount:$SA" --role roles/secretmanager.secretAccessor
  else
    echo "ANTHROPIC_API_KEY not set: skipping the secret (mode=generate will answer 501)" >&2
  fi
  if [[ -n "${GCS_BUCKET_OUTPUTS:-}" ]]; then
    g_iam storage buckets add-iam-policy-binding "gs://${GCS_BUCKET_OUTPUTS}" --member "serviceAccount:$SA" --role roles/storage.objectUser
  fi
}

build() {
  # From the repo root: the image needs two contexts (src/api-service and src/compiler).
  g builds submit --project "$PROJECT" --region "$REGION" --config "$HERE/cloudbuild.yaml" \
    --substitutions "_IMAGE=${IMAGE},_DEPLOY=0" .
}

# Fills the global array FLAGS (bash 3.2 on macOS has no mapfile, so no subshell + read-back).
deploy_flags() {
  local env="DATA_DIR=/data,LOCK_DIR=/tmp/brickedup-locks,LOG_FORMAT=json,LOG_LEVEL=INFO,GOOGLE_CLOUD_PROJECT=${PROJECT}"
  env+=",ENABLE_GENERATE=${ENABLE_GENERATE},COMPILER_TIMEOUT=120,PROGRAM_TIMEOUT=60,PROGRAM_MAX_BYTES=200000"
  # CORS for the frontend (src/frontend-app on its own Cloud Run service). --set-env-vars replaces every variable on
  # each deploy, so the frontend's origin must be passed here every time, or a redeploy would lock the page out.
  local origins="${ALLOWED_ORIGINS:-$(gcloud run services describe "${FRONTEND_SERVICE:-brickedup-frontend}" --project "$PROJECT" \
    --region "$REGION" --format 'value(status.url)' 2>/dev/null || true)}"
  # Origins are comma-separated, like --set-env-vars itself: switch the list's delimiter to @ (gcloud's ^@^ syntax).
  [[ -n "$origins" ]] && env="^@^${env//,/@}@ALLOWED_ORIGINS=${origins}"
  FLAGS=(
    --project "$PROJECT" --region "$REGION" --image "$IMAGE" --platform managed
    --service-account "$SA"
    --port 8080                                    # Cloud Run sets PORT=8080; the app listens on $PORT
    --cpu "${CPU:-2}" --memory "${MEMORY:-2Gi}"    # Node + Python + an in-memory /data: 2 GiB leaves room for studio
    --concurrency "${CONCURRENCY:-4}"              # compiles are CPU-bound subprocesses; 4 per 2 vCPU keeps p95 sane
    --min-instances "${MIN_INSTANCES:-0}"          # 0 = scale to zero (cold start ~5-10 s); 1 only around demos
    --max-instances "${MAX_INSTANCES:-3}"          # hard cap on spend and on how much CPU untrusted programs can use
    --timeout 300                                  # request deadline; generate mode can take minutes
    --cpu-boost                                    # faster cold starts
    --execution-environment gen2
    --set-env-vars "$env"
    --labels "app=brickedup,component=api-service,git-sha=${TAG}"
  )
  # Secrets persist in the service template across deploys, so a deploy with generate off must drop the mount
  # explicitly; otherwise a revision the service account cannot read the secret for is created and never serves.
  if [[ "$ENABLE_GENERATE" == "1" ]]; then FLAGS+=(--set-secrets "ANTHROPIC_API_KEY=${SECRET}:latest"); else FLAGS+=(--clear-secrets); fi
  if [[ -n "${GCS_BUCKET_OUTPUTS:-}" ]]; then
    FLAGS+=(--add-volume "name=data,type=cloud-storage,bucket=${GCS_BUCKET_OUTPUTS}" --add-volume-mount "volume=data,mount-path=/data")
  fi
  if [[ "$PUBLIC" == "1" ]]; then FLAGS+=(--allow-unauthenticated); else FLAGS+=(--no-allow-unauthenticated); fi
}

deploy() {
  # TAG defaults to the current commit; refuse early if no image was built for it (use `all`, or TAG=<built sha>).
  gcloud artifacts docker images describe "$IMAGE" --project "$PROJECT" >/dev/null 2>&1 ||
    { echo "deploy: image $IMAGE not found. Run 'deploy.sh all' to build it, or TAG=<sha> deploy.sh deploy for an existing one:" >&2
      gcloud artifacts docker images list "${IMAGE%:*}" --project "$PROJECT" --include-tags --format "value(tags)" 2>/dev/null | tr '\n' ' ' >&2; echo >&2; exit 1; }
  deploy_flags
  g run deploy "$SERVICE" "${FLAGS[@]}"
  # After a `rollback`, traffic is pinned to that revision, and `gcloud run deploy` leaves the pin alone: the new
  # revision is created but serves nothing (revisions 00004-00006 on 7-13 Nov). Route 100% to the newest so
  # "deploy" means what the header says.
  g run services update-traffic "$SERVICE" --project "$PROJECT" --region "$REGION" --to-latest
  # Probes: an HTTP startup probe and liveness probe on /health (gcloud run deploy has no probe flags; the default
  # is a TCP startup probe). Applied by exporting the service, adding them, and replacing it.
  probes || echo "warning: HTTP probes not applied (needs python3 + PyYAML); the default TCP startup probe is in place" >&2
  smoke
}

probes() {
  local tmp; tmp="$(mktemp)"
  g run services describe "$SERVICE" --project "$PROJECT" --region "$REGION" --format export > "$tmp"
  python3 "$HERE/add_probes.py" "$tmp"
  g run services replace "$tmp" --project "$PROJECT" --region "$REGION"
  rm -f "$tmp"
}

canary() {
  deploy_flags
  g run deploy "$SERVICE" "${FLAGS[@]}" --no-traffic --tag canary
  echo "canary URL: $(gcloud run services describe "$SERVICE" --project "$PROJECT" --region "$REGION" --format 'value(status.traffic[].url)' | tr ';' '\n' | grep canary || true)"
  echo "split traffic: gcloud run services update-traffic $SERVICE --region $REGION --to-tags canary=10"
}

promote() { g run services update-traffic "$SERVICE" --project "$PROJECT" --region "$REGION" --to-latest; }

rollback() {
  local rev="${1:-}"
  if [[ -z "$rev" ]]; then
    rev="$(gcloud run revisions list --service "$SERVICE" --project "$PROJECT" --region "$REGION" \
      --sort-by '~metadata.creationTimestamp' --format 'value(metadata.name)' | sed -n 2p)"
  fi
  [[ -n "$rev" ]] || { echo "no previous revision to roll back to" >&2; exit 1; }
  g run services update-traffic "$SERVICE" --project "$PROJECT" --region "$REGION" --to-revisions "${rev}=100"
}

revisions() { g run revisions list --service "$SERVICE" --project "$PROJECT" --region "$REGION"; }
url() { gcloud run services describe "$SERVICE" --project "$PROJECT" --region "$REGION" --format 'value(status.url)'; }
logs() { g logging read "resource.type=\"cloud_run_revision\" AND resource.labels.service_name=\"${SERVICE}\"" --project "$PROJECT" --limit 50 --freshness 1h; }

smoke() {
  local base auth=()
  base="$(url)"
  [[ "$PUBLIC" == "1" ]] || auth=(-H "Authorization: Bearer $(gcloud auth print-identity-token)")
  # ${auth[@]+"${auth[@]}"}: an empty array is "unbound" under set -u on macOS bash 3.2
  curl -fsS ${auth[@]+"${auth[@]}"} "$base/health"; echo
  curl -fsS ${auth[@]+"${auth[@]}"} -X POST "$base/api/v1/predict" -H 'Content-Type: application/json' -d '{"building": "giza", "target": 300}' | head -c 600; echo
}

monitoring() {
  # Log-based metrics, the dashboard and the alert policies in src/deployment/monitoring/.
  local m="$HERE/../monitoring"
  for f in "$m"/log-metrics/*.yaml; do
    local name; name="$(basename "$f" .yaml)"
    g logging metrics describe "$name" --project "$PROJECT" >/dev/null 2>&1 &&
      g logging metrics update "$name" --project "$PROJECT" --config-from-file "$f" ||
      g logging metrics create "$name" --project "$PROJECT" --config-from-file "$f"
  done
  g monitoring dashboards create --project "$PROJECT" --config-from-file "$m/dashboard.json"
  for f in "$m"/alerts/*.json; do g alpha monitoring policies create --project "$PROJECT" --policy-from-file "$f"; done
  g monitoring uptime create "${SERVICE}-health" --project "$PROJECT" --resource-type uptime-url \
    --resource-labels "host=$(url | sed 's|https://||'),project_id=${PROJECT}" --path /health --protocol https --period 5
}

cmd="${1:-}"; shift || true
case "$cmd" in
  setup) setup ;;
  build) build ;;
  deploy) deploy ;;
  all) build; deploy ;;
  canary) canary ;;
  promote) promote ;;
  rollback) rollback "$@" ;;
  revisions) revisions ;;
  url) url ;;
  logs) logs ;;
  smoke) smoke ;;
  probes) probes ;;
  monitoring) monitoring ;;
  flags) deploy_flags; printf '%s\n' "${FLAGS[@]}" ;;
  *) sed -n '2,20p' "$0"; exit 2 ;;
esac
