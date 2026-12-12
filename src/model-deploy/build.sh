#!/usr/bin/env bash
# Build the Qwen student server image with Cloud Build and push it to Artifact Registry. Run from the repo root.
#
#   src/model-deploy/build.sh build       # -> us-central1-docker.pkg.dev/ac215-bricks/brickedup/model-deploy:<git short sha>
#
# Then serve it on GKE (src/deployment/gke):
#   pulumi config set qwenImage model-deploy:<tag> && pulumi up
#
# Configuration (environment variables, all optional):
#   GCP_PROJECT_ID (ac215-bricks)  REGION (us-central1)  AR_REPO (brickedup)  TAG (git short sha)
set -euo pipefail

PROJECT="${GCP_PROJECT_ID:-ac215-bricks}"
REGION="${REGION:-us-central1}"
AR_REPO="${AR_REPO:-brickedup}"
TAG="${TAG:-$(git rev-parse --short HEAD 2>/dev/null || echo manual)}"
IMAGE="${IMAGE:-${REGION}-docker.pkg.dev/${PROJECT}/${AR_REPO}/model-deploy:${TAG}}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

g() { echo "+ gcloud $*" >&2; gcloud "$@"; }

build() {
  # From the repo root: the image needs two contexts (src/model-deploy and src/model-training).
  g builds submit --project "$PROJECT" --region "$REGION" --config "$HERE/cloudbuild.yaml" \
    --substitutions "_IMAGE=${IMAGE}" .
  echo "pushed ${IMAGE}; serve it with: (cd src/deployment/gke && pulumi config set qwenImage model-deploy:${TAG} && pulumi up)"
}

case "${1:-}" in
  build) build ;;
  *) echo "usage: $0 build" >&2; exit 2 ;;
esac
