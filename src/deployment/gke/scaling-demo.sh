#!/usr/bin/env bash
# The Milestone 5 scaling demo, recorded to docs/milestone5/evidence/ (one log per part).
#
#   src/deployment/gke/scaling-demo.sh manual     # kubectl scale the frontend 2 -> 4 -> 2 and show the pods
#   src/deployment/gke/scaling-demo.sh hpa        # load the API; the HorizontalPodAutoscaler adds pods, then removes them
#
# Needs kubectl pointed at the cluster ($(pulumi stack output getCredentials)). `hpa` needs apiMaxReplicas > 1
# (pulumi config set apiMaxReplicas 4 && pulumi up), which waits for the API's jobs store to move to Redis.
# The manual part uses the frontend because the HPA owns the api's replica count: a hand-set count on the api
# is put back by the HPA within seconds.
set -euo pipefail

NS=brickedup
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
OUT="${OUT:-$HERE/../../../docs/milestone5/evidence}"
mkdir -p "$OUT"
k() { echo "+ kubectl $*"; kubectl -n "$NS" "$@"; }
stamp() { echo; echo "== $(date -u +%H:%M:%SZ) $*"; }

manual() {
  stamp "before"; k get deployment frontend; k get pods -l app=frontend -o wide
  stamp "scale up to 4"; k scale deployment/frontend --replicas 4
  k rollout status deployment/frontend --timeout 5m; k get pods -l app=frontend -o wide
  stamp "scale back to 2"; k scale deployment/frontend --replicas 2
  k rollout status deployment/frontend --timeout 5m; sleep 20; k get pods -l app=frontend -o wide
}

hpa() {
  local url max
  url="${URL:-$(cd "$HERE" && pulumi stack output url)}"
  max="$(kubectl -n "$NS" get hpa api -o jsonpath='{.spec.maxReplicas}')"
  [[ "$max" -gt 1 ]] || { echo "hpa: maxReplicas is $max; run: pulumi config set apiMaxReplicas 4 && pulumi up" >&2; exit 1; }
  stamp "before"; k get hpa api; k get pods -l app=api
  stamp "load: ${WORKERS:-24} workers for ${SECONDS_LOAD:-420} s against $url"
  python3 "$HERE/loadtest.py" "$url" --workers "${WORKERS:-24}" --seconds "${SECONDS_LOAD:-420}" &
  local load=$!
  while kill -0 "$load" 2>/dev/null; do k get hpa api --no-headers; k get pods -l app=api --no-headers; sleep 30; done
  wait "$load" || true
  # The HPA waits 5 minutes of low load before it removes pods (its default scale-down stabilization window).
  stamp "load stopped; watching scale-in for 8 minutes"
  for _ in $(seq 1 16); do k get hpa api --no-headers; sleep 30; done
  k get pods -l app=api; k describe hpa api | sed -n '/Events:/,$p'
}

case "${1:-}" in
  manual) manual 2>&1 | tee "$OUT/scaling-manual.log" ;;
  hpa)    hpa 2>&1 | tee "$OUT/scaling-hpa.log" ;;
  *) echo "usage: $0 manual|hpa" >&2; exit 2 ;;
esac
