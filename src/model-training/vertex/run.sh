#!/usr/bin/env bash
# Submit a BrickedUp training job to Vertex AI.
#
#   src/model-training/vertex/run.sh <run-name> [--dataset V] [--config C] [extra submit_job.py flags]
#
# Exists because the environment, not the command, is where these runs go wrong. Every default below
# fails quietly rather than loudly:
#   TRAINER_IMAGE_URI defaults to trainer:latest, which has never been pushed -- Vertex reports the
#     missing image only after ~15 minutes of GPU provisioning.
#   WANDB_API_KEY unset falls back to WANDB_MODE=offline: the run trains fine and produces no dashboard.
#   `gcloud auth login` does NOT create Application Default Credentials, which is what the
#     google-cloud-aiplatform SDK reads.
#   .env sets GOOGLE_APPLICATION_CREDENTIALS to a path inside the compose containers; exporting it on a
#     laptop makes google-auth prefer a file that is not there and ignore working ADC. So this reads only
#     WANDB_API_KEY out of .env and explicitly unsets that variable.
set -euo pipefail

HERE=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)
REPO=$(cd -- "$HERE/../../.." && pwd)

[ $# -ge 1 ] || { echo "usage: $(basename "$0") <run-name> [--dataset V] [--config C] [...]" >&2; exit 2; }
RUN_NAME=$1; shift

export GCP_PROJECT=${GCP_PROJECT:-ac215-bricks}
export GCP_REGION=${GCP_REGION:-us-central1}
export GCS_BUCKET=${GCS_BUCKET:-ac215-bricks-data}
export TRAINER_IMAGE_URI=${TRAINER_IMAGE_URI:-$GCP_REGION-docker.pkg.dev/$GCP_PROJECT/brickedup/trainer:v2}
export VERTEX_SERVICE_ACCOUNT=${VERTEX_SERVICE_ACCOUNT:-brickedup-trainer@$GCP_PROJECT.iam.gserviceaccount.com}
unset GOOGLE_APPLICATION_CREDENTIALS

if [ -z "${WANDB_API_KEY:-}" ] && [ -f "$REPO/.env" ]; then
  WANDB_API_KEY=$(grep -m1 '^WANDB_API_KEY=' "$REPO/.env" | cut -d= -f2- | tr -d '"'\''' | tr -d '\r') || true
  export WANDB_API_KEY
fi

if [ -z "${WANDB_API_KEY:-}" ]; then
  echo "error: WANDB_API_KEY is not set and no usable line in $REPO/.env." >&2
  echo "       the run would log offline and produce no dashboard. see .env.example." >&2
  exit 1
fi
if [ ! -f "$HOME/.config/gcloud/application_default_credentials.json" ]; then
  echo "error: no Application Default Credentials. run: gcloud auth application-default login" >&2
  exit 1
fi

DATASET=spec-v5
CONFIG=configs/vertex-l4-qwen1.5b.json
ARGS=()
while [ $# -gt 0 ]; do
  case "$1" in
    --dataset) DATASET=$2; shift 2 ;;
    --config)  CONFIG=$2;  shift 2 ;;
    *)         ARGS+=("$1"); shift ;;
  esac
done

echo "[vertex] image:   $TRAINER_IMAGE_URI"
echo "[vertex] run:     $RUN_NAME"
echo "[vertex] dataset: $DATASET"
echo "[vertex] config:  $CONFIG"
echo "[vertex] W&B:     online (key length ${#WANDB_API_KEY}) -> brickedup"

cd "$REPO/src/model-training"
exec uv run --extra vertex python vertex/submit_job.py --machine l4 \
    --config "$CONFIG" --dataset "$DATASET" --run-name "$RUN_NAME" "${ARGS[@]}"
