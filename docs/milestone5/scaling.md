# Scaling on GKE

Two demonstrations, both scripted in `src/deployment/gke/scaling-demo.sh`, which saves its output to
`docs/milestone5/evidence/`. The chart of the autoscaler run is plotted from that log (the pod count and CPU the
HPA reported every 30 s).

## 1. Manual: `kubectl scale`

```bash
$(cd src/deployment/gke && pulumi stack output getCredentials)
src/deployment/gke/scaling-demo.sh manual
```

The frontend goes from 2 pods to 4 and back to 2. It is the frontend, not the API, because the API's replica
count belongs to its HorizontalPodAutoscaler, which would put a hand-set count back within seconds.

Result (14 Dec 2026, `evidence/scaling-hpa.log`): 16 workers for 7 minutes. CPU on the one pod jumped to 122% of
its request; the HPA went 1 -> 2 -> 5 -> 7 -> 8 pods in about 2 minutes and held 8, the maximum, while CPU stayed
at 63-87%, still somewhat above the 60% target. About 5.5 minutes after the load stopped (the stabilization
window) the HPA removed the extra pods, 8 -> 6 -> 5 -> 1 within a minute. 195 requests succeeded and 7 failed;
all 7 were requests sent in the first minute, while one pod was taking the whole load (they hit the client's 120 s
timeout), and none failed after that. p50 latency fell from
about 48 s on one pod to about 21 s on eight, close to the 20 s a single compile takes on an idle pod.

An earlier run, for comparison: on 13 Dec, with a maximum of 4 pods and 24 workers that all built the same two
models, the HPA reached 4 pods but CPU stayed at 75-90% and 64 of 196 requests failed. The API's logs from a
rerun showed 20 s compiles inside 110-325 s requests: most of the waiting was on the per-model lock, not for CPU, which is why each worker now builds its own model.

![api pods and CPU under load](evidence/scaling-hpa.png)
