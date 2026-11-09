#!/bin/zsh
# BrickedUp: re-run full training on Vertex with the compile-routing fix (trainer:v2).
# Usage:  zsh rerun-vertex.sh
#
# Reads ONLY WANDB_API_KEY out of .env. Do not `source .env` here: it also sets
# GOOGLE_APPLICATION_CREDENTIALS=/secrets/brickedup-sa.json, which is a path inside the compose
# containers. Exporting that on the Mac makes google-auth prefer a file that does not exist and
# ignore the working Application Default Credentials, so submission dies with
# DefaultCredentialsError before it ever reaches Vertex.
set -e
export PATH=/opt/homebrew/bin:"$PATH"

ENV_FILE=/Users/josh/Desktop/215/.env
if [ -f "$ENV_FILE" ]; then
  WANDB_API_KEY=$(grep -m1 '^WANDB_API_KEY=' "$ENV_FILE" | cut -d= -f2- | tr -d '"'"'"' \r')
  export WANDB_API_KEY
fi

export GCP_PROJECT=ac215-bricks
export GCP_REGION=us-central1
export GCS_BUCKET=ac215-bricks-data
export TRAINER_IMAGE_URI=us-central1-docker.pkg.dev/ac215-bricks/brickedup/trainer:v2
export VERTEX_SERVICE_ACCOUNT=brickedup-trainer@ac215-bricks.iam.gserviceaccount.com
unset GOOGLE_APPLICATION_CREDENTIALS      # belt and braces: always use gcloud ADC here

RUN_NAME=qwen15-r16-spec-v5-fix

if [ -z "$WANDB_API_KEY" ]; then
  echo "[rerun] ERROR: no WANDB_API_KEY line in $ENV_FILE"
  exit 1
fi
if [ ! -f "$HOME/.config/gcloud/application_default_credentials.json" ]; then
  echo "[rerun] ERROR: no Application Default Credentials."
  echo "[rerun]   run: gcloud auth application-default login"
  exit 1
fi

cd /Users/josh/Desktop/215/src/model-training
echo "[rerun] image:   $TRAINER_IMAGE_URI   <-- v2, carries the compile fix"
echo "[rerun] run:     $RUN_NAME"
echo "[rerun] W&B:     ONLINE (key length ${#WANDB_API_KEY}) -> brickedup"
echo "[rerun] creds:   gcloud ADC"
uv run --extra vertex python vertex/submit_job.py --machine l4 \
    --config configs/vertex-l4-qwen1.5b.json --dataset spec-v5 \
    --run-name $RUN_NAME
