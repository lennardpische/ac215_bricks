#!/usr/bin/env bash
# The new-data retraining trigger: a Cloud Storage notification on gs://$BUCKET/data/raw/LATEST -> Pub/Sub ->
# this Cloud Run function (2nd gen) -> ml_workflow.trigger -> Vertex AI pipeline. Run by a person, never by CI.
#
#   src/ml-workflow/trigger_function/deploy.sh                # deploy disarmed (DRY_RUN=1): logs what it would submit
#   DRY_RUN=0 src/ml-workflow/trigger_function/deploy.sh      # armed: submits
#
# Before the first deploy, run the Retrain workflow once (Actions -> Retrain -> Run workflow, dry run is fine): it
# builds the images and uploads the compiled template the function submits. Safe to re-run; needs Owner (or
# the admin roles for IAM, Pub/Sub, Cloud Functions). Settings below are env vars with the project's defaults.
set -euo pipefail

PROJECT="${GCP_PROJECT_ID:-ac215-bricks}"
REGION="${GCP_REGION:-us-central1}"
BUCKET="${GCS_BUCKET_DATA:-ac215-bricks-data}"
PIPELINE_SA="${PIPELINE_SA:-brickedup-trainer@${PROJECT}.iam.gserviceaccount.com}"   # what the pipeline runs as
FN="${FUNCTION_NAME:-brickedup-retrain-on-data}"
TOPIC="${TOPIC:-brickedup-new-data}"
SA_NAME="${SA_NAME:-brickedup-retrain}"                                              # what the function runs as
SA="${SA_NAME}@${PROJECT}.iam.gserviceaccount.com"
DRY_RUN="${DRY_RUN:-1}"
COOLDOWN_HOURS="${COOLDOWN_HOURS:-6}"
PIPELINE_PARAMS="${PIPELINE_PARAMS:-}"   # e.g. "max_steps=30 n_procedural=40" for a smoke-sized run
HERE="$(cd "$(dirname "$0")" && pwd)"

g() { echo "+ gcloud $*" >&2; gcloud "$@"; }

g services enable cloudfunctions.googleapis.com run.googleapis.com cloudbuild.googleapis.com \
  eventarc.googleapis.com pubsub.googleapis.com aiplatform.googleapis.com --project "$PROJECT"

gcloud storage ls "gs://${BUCKET}/pipelines/templates/pipeline.yaml" >/dev/null 2>&1 ||
  echo "WARNING: gs://${BUCKET}/pipelines/templates/pipeline.yaml missing; run the Retrain workflow once first" >&2

# The function's own identity: submit pipeline runs (aiplatform.user), read LATEST and write the trigger state
# (objectAdmin on the bucket), run them as the pipeline account (serviceAccountUser on that account only).
gcloud iam service-accounts describe "$SA" --project "$PROJECT" >/dev/null 2>&1 ||
  g iam service-accounts create "$SA_NAME" --project "$PROJECT" --display-name "BrickedUp retraining trigger"
g projects add-iam-policy-binding "$PROJECT" --member "serviceAccount:$SA" --role roles/aiplatform.user \
  --condition None >/dev/null
g storage buckets add-iam-policy-binding "gs://$BUCKET" --member "serviceAccount:$SA" \
  --role roles/storage.objectAdmin >/dev/null
g iam service-accounts add-iam-policy-binding "$PIPELINE_SA" --project "$PROJECT" --member "serviceAccount:$SA" \
  --role roles/iam.serviceAccountUser >/dev/null

# One notification, filtered at the source to the LATEST pointer: a snapshot is many files but one LATEST
# write, and the pipeline's own writes to models/ and processed/ never reach the function.
gcloud pubsub topics describe "$TOPIC" --project "$PROJECT" >/dev/null 2>&1 ||
  g pubsub topics create "$TOPIC" --project "$PROJECT"
GCS_AGENT="$(gcloud storage service-agent --project "$PROJECT")"
g pubsub topics add-iam-policy-binding "$TOPIC" --project "$PROJECT" \
  --member "serviceAccount:$GCS_AGENT" --role roles/pubsub.publisher >/dev/null
if ! gcloud storage buckets notifications list "gs://$BUCKET" --format 'value(topic)' | grep -q "topics/${TOPIC}\$"; then
  g storage buckets notifications create "gs://$BUCKET" --topic "projects/$PROJECT/topics/$TOPIC" \
    --event-types OBJECT_FINALIZE --object-prefix data/raw/LATEST
fi

# The function's source: main.py plus the ml_workflow package it imports (the tested code is the code that runs).
STAGE="$(mktemp -d)"
trap 'rm -rf "$STAGE"' EXIT
cp "$HERE/main.py" "$HERE/requirements.txt" "$STAGE/"
cp -R "$HERE/../ml_workflow" "$STAGE/"
rm -rf "$STAGE/ml_workflow/__pycache__"

# max-instances 1: events are handled one at a time, so the state file's precondition is a backstop, not the
# only thing between a burst of events and a burst of GPU runs. No --retry: a failed submit is logged, not looped.
g functions deploy "$FN" --gen2 --project "$PROJECT" --region "$REGION" --runtime python312 \
  --source "$STAGE" --entry-point on_new_data --trigger-topic "$TOPIC" \
  --service-account "$SA" --trigger-service-account "$SA" \
  --memory 512Mi --timeout 120s --max-instances 1 --ingress-settings internal-only \
  --set-env-vars "^|^GCP_PROJECT_ID=$PROJECT|GCP_REGION=$REGION|GCS_BUCKET_DATA=$BUCKET|PIPELINE_SA=$PIPELINE_SA|DRY_RUN=$DRY_RUN|COOLDOWN_HOURS=$COOLDOWN_HOURS|PIPELINE_PARAMS=$PIPELINE_PARAMS"
# Eventarc delivers as the trigger account, which needs to be allowed to invoke the function.
g functions add-invoker-policy-binding "$FN" --project "$PROJECT" --region "$REGION" \
  --member "serviceAccount:$SA" >/dev/null

cat <<EOF

Deployed $FN (DRY_RUN=$DRY_RUN). Publish a snapshot to fire it:
  gcloud storage cp -r data/raw/<id> gs://$BUCKET/data/raw/
  echo <id> | gcloud storage cp - gs://$BUCKET/data/raw/LATEST
Watch what it decided:
  gcloud functions logs read $FN --project $PROJECT --region $REGION --limit 20
EOF
