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

Result (13 Dec 2026, `evidence/scaling-manual.log`): 2 -> 4 pods in about 20 s (the two new pods landed on two new
nodes), then back to 2.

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

**Prerequisite (met):** jobs and limits are in Redis, so any replica can answer for any job; the stack sets
`apiMaxReplicas: 4`.

Result (13 Dec 2026, `evidence/scaling-hpa.log`, chart `evidence/scaling-hpa.png`): 24 workers for 7 minutes.
CPU jumped to 114% of the request on one pod; the HPA went 1 -> 2 -> 3 -> 4 pods within about 2.5 minutes and held
4 while CPU settled at 75-90%. After the load stopped, CPU fell to about 20-30% and the HPA removed pods after its
stabilization window: 4 -> 3 at about 13 min, 3 -> 2 at about 15 min (and to 1 later). 128 requests succeeded and 44
failed (client-side timeouts and errors while all pods were saturated); p50 latency fell from about 45 s at the
peak on one pod to about 12 s once 4 pods were serving.

![api pods and CPU under load](evidence/scaling-hpa.png)
