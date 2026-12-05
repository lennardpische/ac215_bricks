# Scaling on GKE

To fill in once the cluster is up: the commands, the before and after replica counts, and screenshots or logs.

1. Manual: `kubectl scale deployment/api --replicas=3`, then back to 1.
2. Under load: the HorizontalPodAutoscaler on `api` scaling out during a short load test, and back in after.
