"""Adds HTTP startup and liveness probes on /health to an exported Cloud Run service YAML, in place.

Used by deploy.sh (`gcloud run services describe --format export` -> this -> `gcloud run services replace`),
because `gcloud run deploy` has no flags for probes. Needs PyYAML (`pip install pyyaml`); deploy.sh only warns
if this step fails, since Cloud Run's default TCP startup probe is still in place.
"""

import sys

import yaml

PROBES = {
    # Startup: the app imports, lists the catalogue lazily, binds $PORT. Allow up to 10 x 3 s after a 2 s delay.
    "startupProbe": {"httpGet": {"path": "/health"}, "initialDelaySeconds": 2, "periodSeconds": 3, "timeoutSeconds": 2, "failureThreshold": 10},
    # Liveness: a wedged instance (no /health answer for 3 x 30 s) is restarted.
    "livenessProbe": {"httpGet": {"path": "/health"}, "periodSeconds": 30, "timeoutSeconds": 5, "failureThreshold": 3},
}


def main(path: str) -> None:
    with open(path) as f:
        svc = yaml.safe_load(f)
    for container in svc["spec"]["template"]["spec"]["containers"]:
        container.update(PROBES)
    # `replace` creates a new revision; drop the generated name so Cloud Run picks one.
    svc["spec"]["template"].get("metadata", {}).pop("name", None)
    with open(path, "w") as f:
        yaml.safe_dump(svc, f, sort_keys=False)


if __name__ == "__main__":
    main(sys.argv[1])
