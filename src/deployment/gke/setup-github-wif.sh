#!/usr/bin/env bash
# One time: let GitHub Actions deploy to GCP with Workload Identity Federation (no JSON key in GitHub).
#
#   src/deployment/gke/setup-github-wif.sh
#
# Creates a `github` workload identity pool and OIDC provider that trust only this repository's workflows on
# `main`, and a `github-deployer` service account they may impersonate. Prints the two values to save as GitHub
# repository variables (Settings -> Secrets and variables -> Actions -> Variables): GCP_WIF_PROVIDER, GCP_DEPLOY_SA.
# Needs Owner (or Project IAM Admin + Workload Identity Pool Admin + Service Account Admin). Safe to re-run.
set -euo pipefail

PROJECT="${GCP_PROJECT_ID:-ac215-bricks}"
REPO="${GITHUB_REPO:-lennardpische/ac215_bricks}"
SA_NAME="${SA_NAME:-github-deployer}"
SA="${SA_NAME}@${PROJECT}.iam.gserviceaccount.com"
STATE_BUCKET="${STATE_BUCKET:-ac215-bricks-pulumi}"

g() { echo "+ gcloud $*" >&2; gcloud "$@"; }

g services enable iamcredentials.googleapis.com sts.googleapis.com container.googleapis.com --project "$PROJECT"
NUMBER="$(gcloud projects describe "$PROJECT" --format 'value(projectNumber)')"

gcloud iam service-accounts describe "$SA" --project "$PROJECT" >/dev/null 2>&1 ||
  g iam service-accounts create "$SA_NAME" --project "$PROJECT" --display-name "GitHub Actions deploy (Pulumi + images)"
# A new service account takes a few seconds to reach IAM: binding a role at once fails with "does not exist".
for _ in $(seq 1 30); do
  gcloud iam service-accounts get-iam-policy "$SA" --project "$PROJECT" >/dev/null 2>&1 && break
  sleep 2
done
sleep 10

# What `pulumi up` on the stack and the image pushes need. Broad, because the stack itself creates a cluster,
# a network, service accounts and IAM bindings; only workflows on main of this repo can act as this account.
for role in roles/container.admin roles/compute.networkAdmin \
            roles/iam.serviceAccountAdmin roles/iam.serviceAccountUser roles/resourcemanager.projectIamAdmin \
            roles/artifactregistry.writer; do
  g projects add-iam-policy-binding "$PROJECT" --member "serviceAccount:$SA" --role "$role" --condition None >/dev/null
done
# The Retrain workflow (.github/workflows/retrain.yml): build the step images with Cloud Build (builds editor,
# plus serviceUsageConsumer to call the API as this account), submit and list Vertex AI pipeline runs
# (aiplatform.user). Running them as brickedup-trainer is covered by serviceAccountUser above; the template and
# the trigger state live in ac215-bricks-data, below.
g services enable aiplatform.googleapis.com cloudbuild.googleapis.com --project "$PROJECT"
for role in roles/aiplatform.user roles/cloudbuild.builds.editor roles/serviceusage.serviceUsageConsumer; do
  g projects add-iam-policy-binding "$PROJECT" --member "serviceAccount:$SA" --role "$role" --condition None >/dev/null
done
# Pulumi state, and the model bucket's IAM (the stack grants the qwen account read access to it).
g storage buckets add-iam-policy-binding "gs://$STATE_BUCKET" --member "serviceAccount:$SA" --role roles/storage.objectAdmin >/dev/null
g storage buckets add-iam-policy-binding "gs://ac215-bricks-data" --member "serviceAccount:$SA" --role roles/storage.admin >/dev/null
# The Anthropic API key, when the stack uses one (config anthropicKeySecret): `pulumi up` reads it to fill the
# cluster's secret. Only this one secret.
if gcloud secrets describe anthropic-api-key --project "$PROJECT" >/dev/null 2>&1; then
  # accessor reads the value; viewer adds versions.get, which the stack's getSecretVersion needs to resolve "latest".
  for role in roles/secretmanager.secretAccessor roles/secretmanager.viewer; do
    g secrets add-iam-policy-binding anthropic-api-key --project "$PROJECT" --member "serviceAccount:$SA" \
      --role "$role" >/dev/null
  done
fi

gcloud iam workload-identity-pools describe github --location global --project "$PROJECT" >/dev/null 2>&1 ||
  g iam workload-identity-pools create github --location global --project "$PROJECT" --display-name "GitHub Actions"
gcloud iam workload-identity-pools providers describe github --workload-identity-pool github --location global \
  --project "$PROJECT" >/dev/null 2>&1 ||
  g iam workload-identity-pools providers create-oidc github --workload-identity-pool github --location global \
    --project "$PROJECT" --display-name "GitHub OIDC" \
    --issuer-uri https://token.actions.githubusercontent.com \
    --attribute-mapping "google.subject=assertion.sub,attribute.repository=assertion.repository,attribute.ref=assertion.ref" \
    --attribute-condition "assertion.repository=='${REPO}' && assertion.ref=='refs/heads/main'"

POOL="projects/${NUMBER}/locations/global/workloadIdentityPools/github"
g iam service-accounts add-iam-policy-binding "$SA" --project "$PROJECT" --role roles/iam.workloadIdentityUser \
  --member "principalSet://iam.googleapis.com/${POOL}/attribute.repository/${REPO}" >/dev/null

cat <<EOF

GitHub repository variables (Settings -> Secrets and variables -> Actions -> Variables):
  GCP_WIF_PROVIDER = ${POOL}/providers/github
  GCP_DEPLOY_SA    = ${SA}
GitHub repository secret:
  PULUMI_CONFIG_PASSPHRASE = the passphrase the dev stack was created with
EOF
