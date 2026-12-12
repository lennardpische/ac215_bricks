#!/usr/bin/env bash
# Smoke-test the public app: the page, its runtime config, the API's health, and one catalogue model.
#
#   src/deployment/gke/smoke.sh https://34-120-1-2.sslip.io
#   src/deployment/gke/smoke.sh "$(cd src/deployment/gke && pulumi stack output url)"
#
# Retries for up to ATTEMPTS x 15 s (default 40 = 10 min): a new load balancer takes minutes to answer, and a new
# managed certificate up to an hour, during which HTTPS fails.
set -euo pipefail

base="${1:?usage: smoke.sh <https://host>}"
base="${base%/}"
attempts="${ATTEMPTS:-40}"

for i in $(seq 1 "$attempts"); do
  if curl -fsS --max-time 10 "$base/api/v1/health" >/dev/null 2>&1; then break; fi
  [[ "$i" == "$attempts" ]] && { echo "smoke: $base/api/v1/health never answered" >&2; exit 1; }
  echo "smoke: waiting for $base ($i/$attempts)" >&2
  sleep 15
done

fail() { echo "smoke: FAIL $*" >&2; exit 1; }

curl -fsS "$base/api/v1/health" | grep -q '"status"' || fail "/api/v1/health has no status"
curl -fsS "$base/" | grep -q '<title>BrickedUp</title>' || fail "/ is not the BrickedUp page"
# The page must call the API on its own origin (the Ingress routes /api); a localhost here means a broken config.
curl -fsS "$base/config.js" | grep -q "apiBaseUrl: \"$base\"" || fail "/config.js does not point at $base"
model="$(curl -fsS --max-time 300 -X POST "$base/api/v1/predict" -H 'Content-Type: application/json' \
  -d '{"building": "giza", "target": 300}')" || fail "catalogue predict"
grep -q '"pieces"' <<<"$model" || fail "catalogue predict returned no pieces: ${model:0:300}"
echo "smoke: OK $base"
