# Scaling on GKE

Two demonstrations, both scripted in `src/deployment/gke/scaling-demo.sh`, which saves its output to
`docs/milestone5/evidence/`. Screenshots come from the "BrickedUp app (GKE)" dashboard, "Running pods per workload"
chart (`src/deployment/monitoring/dashboard-gke.json`).

## 1. Manual: `kubectl scale`

```bash
$(cd src/deployment/gke && pulumi stack output getCredentials)
src/deployment/gke/scaling-demo.sh manual
```

The frontend goes from 2 pods to 4 and back to 2. It is the frontend, not the API, because the API's replica
count belongs to its HorizontalPodAutoscaler, which would put a hand-set count back within seconds.

Result: to fill in from `evidence/scaling-manual.log`.

## 2. Automatic: the HorizontalPodAutoscaler under load

The API's HPA targets 60% of requested CPU. `loadtest.py` sends catalogue builds with `force: true`, so every
request is a real compile (a cached answer would cost the pod nothing), and never calls the paid generator.

```bash
cd src/deployment/gke
pulumi config set apiMaxReplicas 4 && pulumi up        # only once the jobs store is on Redis (below)
cd ../../.. && src/deployment/gke/scaling-demo.sh hpa
```

What to expect: CPU climbs above the target within a minute, the HPA adds pods (Autopilot adds a node first if
none has room, so the first new pod takes 1-3 minutes), latency falls back as they become ready; after the load
stops, the HPA waits its 5-minute stabilization window and then removes the extra pods.

**Prerequisite:** the API keeps jobs in process memory until they move to Redis, so a second replica would answer
404 for a job the first one owns. The stack therefore caps the API at one replica (`apiMaxReplicas: 1`) until then.

Result: to fill in from `evidence/scaling-hpa.log`.
