#!/usr/bin/env bash
# Deploy the frontend (src/frontend-app) to Cloud Run as its own service, next to the API (deploy.sh).
# Run from the repo root as a project owner/editor, after deploy.sh has deployed the API.
#
#   src/deployment/cloudrun/frontend.sh build       # Cloud Build: tests + image -> Artifact Registry (tag = git short sha)
#   src/deployment/cloudrun/frontend.sh deploy      # new revision, API_BASE_URL = the API's Cloud Run URL
#   src/deployment/cloudrun/frontend.sh cors        # let the frontend's URL call the API (sets the API's ALLOWED_ORIGINS)
#   src/deployment/cloudrun/frontend.sh all         # build + deploy + cors + smoke (the redeploy command)
#   src/deployment/cloudrun/frontend.sh url | smoke | revisions | rollback [REV]
#
# How the two services connect: the browser loads the page from this service, then calls the API directly. So the
# page needs the API's address (API_BASE_URL, written into /config.js when the container starts) and the API
# must list this service's URL in ALLOWED_ORIGINS (CORS). `cors` does the second; deploy.sh keeps it on API redeploys.
#
# Configuration (environment variables, all optional):
#   GCP_PROJECT_ID (ac215-bricks)  REGION (us-central1)  SERVICE (brickedup-frontend)  API_SERVICE (brickedup-api)
#   AR_REPO (brickedup)  TAG (git short sha)  PUBLIC (1: --allow-unauthenticated; 0: IAM invokers only)
#   API_BASE_URL (default: the API service's URL). For a staff demo through local proxies when public access is not
#     allowed, deploy with API_BASE_URL=http://localhost:8000 and run both `gcloud run services proxy` commands
#     printed by `frontend.sh proxy`.
set -euo pipefail

PROJECT="${GCP_PROJECT_ID:-ac215-bricks}"
REGION="${REGION:-us-central1}"
SERVICE="${SERVICE:-brickedup-frontend}"
API_SERVICE="${API_SERVICE:-brickedup-api}"
AR_REPO="${AR_REPO:-brickedup}"
TAG="${TAG:-$(git rev-parse --short HEAD 2>/dev/null || echo manual)}"
IMAGE="${IMAGE:-${REGION}-docker.pkg.dev/${PROJECT}/${AR_REPO}/frontend-app:${TAG}}"
PUBLIC="${PUBLIC:-1}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

g() { echo "+ gcloud $*" >&2; gcloud "$@"; }
service_url() { gcloud run services describe "$1" --project "$PROJECT" --region "$REGION" --format 'value(status.url)'; }

build() {
  g builds submit --project "$PROJECT" --region "$REGION" --config "$HERE/cloudbuild-frontend.yaml" \
    --substitutions "_IMAGE=${IMAGE}" .
}

deploy() {
  local api="${API_BASE_URL:-$(service_url "$API_SERVICE")}"
  [[ -n "$api" ]] || { echo "no API URL: deploy the API first (deploy.sh all) or set API_BASE_URL" >&2; exit 1; }
  local access=(--allow-unauthenticated)
  [[ "$PUBLIC" == "1" ]] || access=(--no-allow-unauthenticated)
  # Static files behind nginx: little CPU or memory, many requests per instance. No service account roles needed:
  # the page never calls Google APIs; the browser calls our API.
  g run deploy "$SERVICE" --project "$PROJECT" --region "$REGION" --platform managed --image "$IMAGE" \
    --port 8080 --cpu 1 --memory 256Mi --concurrency 80 --min-instances 0 --max-instances 2 --timeout 60 \
    --set-env-vars "API_BASE_URL=${api}" "${access[@]}" \
    --labels "app=brickedup,component=frontend-app,git-sha=${TAG}"
}

cors() {
  # Add this service's URL to the API's ALLOWED_ORIGINS (keeping localhost:3000 for development). Origins are
  # comma-separated, so the value uses gcloud's ^@^ delimiter syntax.
  local url; url="$(service_url "$SERVICE")"
  g run services update "$API_SERVICE" --project "$PROJECT" --region "$REGION" \
    --update-env-vars "^@^ALLOWED_ORIGINS=${url},http://localhost:3000"
}

smoke() {
  local url api auth=()
  url="$(service_url "$SERVICE")"
  api="$(service_url "$API_SERVICE")"
  [[ "$PUBLIC" == "1" ]] || auth=(-H "Authorization: Bearer $(gcloud auth print-identity-token)")
  echo "frontend: $url"
  curl -fsS "${auth[@]}" "$url/healthz"
  curl -fsS "${auth[@]}" "$url/config.js"
  # The CORS preflight a browser on the frontend sends before POST /api/v1/predict: must name the frontend's origin.
  echo "API CORS for $url:"
  curl -fsS -o /dev/null -D - "${auth[@]}" -X OPTIONS "$api/api/v1/predict" -H "Origin: $url" \
    -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: content-type" | grep -i "access-control-allow-origin"
}

proxy() {
  # When the services cannot be public (org policy), a staff member runs both proxies and opens localhost:3000.
  echo "gcloud run services proxy $API_SERVICE --project $PROJECT --region $REGION --port 8000"
  echo "gcloud run services proxy $SERVICE --project $PROJECT --region $REGION --port 3000"
  echo "(with the frontend deployed with API_BASE_URL=http://localhost:8000; the API already allows localhost:3000)"
}

revisions() { g run revisions list --service "$SERVICE" --project "$PROJECT" --region "$REGION"; }

rollback() {
  local rev="${1:-}"
  if [[ -z "$rev" ]]; then
    rev="$(gcloud run revisions list --service "$SERVICE" --project "$PROJECT" --region "$REGION" \
      --sort-by '~metadata.creationTimestamp' --format 'value(metadata.name)' | sed -n 2p)"
  fi
  [[ -n "$rev" ]] || { echo "no previous revision to roll back to" >&2; exit 1; }
  g run services update-traffic "$SERVICE" --project "$PROJECT" --region "$REGION" --to-revisions "${rev}=100"
}

cmd="${1:-}"; shift || true
case "$cmd" in
  build) build ;;
  deploy) deploy ;;
  cors) cors ;;
  all) build; deploy; cors; smoke ;;
  url) service_url "$SERVICE" ;;
  smoke) smoke ;;
  proxy) proxy ;;
  revisions) revisions ;;
  rollback) rollback "$@" ;;
  *) sed -n '2,22p' "$0"; exit 2 ;;
esac
