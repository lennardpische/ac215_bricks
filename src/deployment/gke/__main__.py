"""BrickedUp on GKE (Milestone 5). Skeleton: reads config and exports it; no resources yet.

Build order (one function per step, filled in on m5/lenny):
    network()     VPC + subnet
    cluster()     GKE, Workload Identity, CPU pool + L4 GPU pool (min 0)
    identities()  KSA <-> GSA bindings (api: roles/aiplatform.user; qwen: bucket read)
    workloads()   api, frontend, qwen, redis Deployments/Services; HPA on api
    ingress()     one HTTPS host, managed certificate: / -> frontend, /api -> api
"""

import pulumi

gcp = pulumi.Config("gcp")
cfg = pulumi.Config()

project = gcp.require("project")
region = gcp.get("region") or "us-central1"
image_tag = cfg.get("imageTag") or "latest"   # the deploy workflow sets this to the commit sha

pulumi.export("project", project)
pulumi.export("region", region)
pulumi.export("imageTag", image_tag)
