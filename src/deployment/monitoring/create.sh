#!/usr/bin/env bash
# Create the monitoring objects for brickedup-api in one go (idempotent: safe to re-run).
#
#   src/deployment/monitoring/create.sh [email]        # email for the alert channel (default: gcloud account)
#
# Steps: 1) email notification channel  2) six log-based metrics (log-metrics/*.yaml)  3) the dashboard
#        4) the alert policies (alerts/*.json, channel id filled in)  5) the /health uptime check.
# Step 5 only passes once the service is public (an IAM-only service answers 403 to the uptime prober), so it is
# skipped unless PUBLIC=1. Needs `gcloud components install alpha beta`. Editor role is enough for all of it.
set -euo pipefail

PROJECT="${GCP_PROJECT_ID:-ac215-bricks}"
REGION="${REGION:-us-central1}"
SERVICE="${SERVICE:-brickedup-api}"
EMAIL="${1:-$(gcloud config get-value account 2>/dev/null)}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

g() { echo "+ gcloud $*" >&2; gcloud "$@"; }

# 1. notification channel (reuse one with display name "brickedup" if it exists)
CHANNEL="$(gcloud beta monitoring channels list --project "$PROJECT" --filter 'displayName="brickedup"' --format 'value(name)' | head -1)"
if [[ -z "$CHANNEL" ]]; then
  CHANNEL="$(g beta monitoring channels create --project "$PROJECT" --type email \
    --channel-labels "email_address=$EMAIL" --display-name brickedup --format 'value(name)')"
fi
echo "channel: $CHANNEL ($EMAIL)"

# 2. log-based metrics
for f in "$HERE"/log-metrics/*.yaml; do
  name="$(basename "$f" .yaml)"
  if gcloud logging metrics describe "$name" --project "$PROJECT" >/dev/null 2>&1; then
    g logging metrics update "$name" --project "$PROJECT" --config-from-file "$f"
  else
    g logging metrics create "$name" --project "$PROJECT" --config-from-file "$f"
  fi
done

# 3. dashboards: Cloud Run (dashboard.json) and GKE (dashboard-gke.json)
for f in "$HERE"/dashboard*.json; do
  TITLE="$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['displayName'])" "$f")"
  if [[ -z "$(gcloud monitoring dashboards list --project "$PROJECT" --filter "displayName=\"$TITLE\"" --format 'value(name)')" ]]; then
    g monitoring dashboards create --project "$PROJECT" --config-from-file "$f"
  else
    echo "dashboard '$TITLE' already exists"
  fi
done

# 4. alert policies, with the channel id substituted into a temp copy of each file
tmp="$(mktemp -d)"
for f in "$HERE"/alerts/*.json; do
  name="$(basename "$f" .json)"
  [[ "$name" == "uptime" && "${PUBLIC:-0}" != "1" ]] && { echo "skip alerts/uptime.json (service not public yet)"; continue; }
  title="$(python3 -c "import json,sys; print(json.load(open(sys.argv[1]))['displayName'])" "$f")"
  if [[ -n "$(gcloud alpha monitoring policies list --project "$PROJECT" --filter "displayName=\"$title\"" --format 'value(name)')" ]]; then
    echo "policy '$title' already exists"; continue
  fi
  sed "s|projects/$PROJECT/notificationChannels/REPLACE_WITH_CHANNEL_ID|$CHANNEL|" "$f" > "$tmp/$name.json"
  g alpha monitoring policies create --project "$PROJECT" --policy-from-file "$tmp/$name.json"
done
rm -rf "$tmp"

# 5. uptime check on /health (public services only)
if [[ "${PUBLIC:-0}" == "1" ]]; then
  HOST="$(gcloud run services describe "$SERVICE" --project "$PROJECT" --region "$REGION" --format 'value(status.url)' | sed 's|https://||')"
  if [[ -z "$(gcloud monitoring uptime list-configs --project "$PROJECT" --filter "displayName=\"${SERVICE}-health\"" --format 'value(name)')" ]]; then
    g monitoring uptime create "${SERVICE}-health" --project "$PROJECT" --resource-type uptime-url \
      --resource-labels "host=$HOST,project_id=$PROJECT" --path /health --protocol https --period 5
  else
    echo "uptime check '${SERVICE}-health' already exists"
  fi
fi

# 6. uptime check on the GKE app's public host (GKE_HOST=<host>, from `pulumi stack output host`). /api/v1/health,
# because /health stays inside the cluster (the Ingress only routes /api and the page).
if [[ -n "${GKE_HOST:-}" ]]; then
  if [[ -z "$(gcloud monitoring uptime list-configs --project "$PROJECT" --filter 'displayName="brickedup-gke-health"' --format 'value(name)')" ]]; then
    g monitoring uptime create brickedup-gke-health --project "$PROJECT" --resource-type uptime-url \
      --resource-labels "host=$GKE_HOST,project_id=$PROJECT" --path /api/v1/health --protocol https --period 5
  else
    echo "uptime check 'brickedup-gke-health' already exists"
  fi
fi

echo
echo "dashboard: https://console.cloud.google.com/monitoring/dashboards?project=$PROJECT"
echo "alerts:    https://console.cloud.google.com/monitoring/alerting?project=$PROJECT"
echo "metrics:   https://console.cloud.google.com/logs/metrics?project=$PROJECT"
