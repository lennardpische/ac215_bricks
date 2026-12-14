"""BrickedUp on GKE (Milestone 5): the resources, in build order. `__main__.py` imports this; tests import it under
Pulumi mocks (tests/test_stack.py), so everything here runs at import time like any Pulumi program.

    network()     VPC + subnet
    cluster()     GKE Autopilot: Workload Identity always on, nodes created per pod and removed when idle (a GPU node
                  for Qwen too, with qwenGpu), so there is no node pool to manage
    identities()  Google service accounts bound to Kubernetes ones: api -> roles/aiplatform.user (Claude on
                  Vertex), qwen -> read the model bucket
    claude_env()  how the API reaches Claude: Vertex AI (default, no key) or an Anthropic API key from Secret Manager
    workloads()   namespace, redis, api Deployment + Service + HorizontalPodAutoscaler
    public_host() a reserved global IP and the hostname the app is served on
    frontend()    the web app (nginx serving the built page), told where the API is at startup
    qwen()        the fine-tuned Qwen server (src/model-deploy) on CPU (or one GPU: L4 or T4, whichever is free), once its image exists
    ingress()     one HTTPS hostname with a Google-managed certificate: /api -> api, everything else -> frontend
"""

import pulumi
import pulumi_gcp as gcp
import pulumi_kubernetes as k8s

gcp_cfg = pulumi.Config("gcp")
cfg = pulumi.Config()

project = gcp_cfg.require("project")
region = gcp_cfg.get("region") or "us-central1"
image_tag = cfg.get("imageTag") or "latest"            # the deploy workflow sets this to the commit sha
registry = cfg.get("registry") or f"{region}-docker.pkg.dev/{project}/brickedup"
model_bucket = cfg.get("modelBucket") or "ac215-bricks-data"
enable_generate = cfg.get_bool("enableGenerate") or False
# Generate jobs and the daily limits live in Redis (REDIS_URL below; docs/milestone5/JOBS-AND-LIMITS.md), so any
# API replica answers for any job and the HPA can scale the API out. A job runs in the replica that accepted it; if
# that pod goes away mid-job (scale-down), the job is marked failed after JOBS_STALE_S (30 s) instead of hanging.
api_min_replicas = cfg.get_int("apiMinReplicas") or 1
api_max_replicas = cfg.get_int("apiMaxReplicas") or 4
# src/model-deploy's image name and tag (model-deploy:<tag>); unset = no Qwen pod, and engine brickspec reports
# unavailable. It serves on CPU unless qwenGpu is true (one GPU; needs GPUS_ALL_REGIONS quota of at least 1).
qwen_image = cfg.get("qwenImage")
qwen_gpu = cfg.get_bool("qwenGpu") or False
# The adapter the server loads at startup: the best real run (src/model-deploy/README.md says why this one).
qwen_adapter = cfg.get("qwenAdapter") or f"gs://{model_bucket}/data/models/qwen15-r16-spec-v5-fix/adapter"
# A Secret Manager secret holding an Anthropic API key. Unset: Claude on Vertex AI with the pod's identity (no key).
# Set (e.g. anthropic-api-key): the API calls the Claude API with that key instead, for when Vertex has no quota
# for Claude on this project.
anthropic_key_secret = cfg.get("anthropicKeySecret")

NAMESPACE = "brickedup"
LABELS = {"app.kubernetes.io/part-of": "brickedup"}


def claude_env(key_secret):
    """The API container's environment for Claude. The generator uses Vertex when ANTHROPIC_VERTEX_PROJECT_ID is
    set and the Claude API (ANTHROPIC_API_KEY) otherwise, so exactly one of the two is given."""
    if key_secret:
        return [{"name": "ANTHROPIC_API_KEY", "value_from": {"secret_key_ref": {"name": "anthropic", "key": "api-key"}}}]
    # Claude on Vertex AI, authenticated as the api Google service account through Workload Identity: no key.
    return [{"name": "ANTHROPIC_VERTEX_PROJECT_ID", "value": project}, {"name": "CLOUD_ML_REGION", "value": "global"}]


def lb_backend(name, nsopts, health_path, timeout_sec):
    """A BackendConfig the load balancer reads for one Service: its health check path and request timeout. GKE's
    default health check is `GET /` on the serving port, which neither the API nor nginx is meant to answer."""
    k8s.apiextensions.CustomResource(
        f"{name}-backend", api_version="cloud.google.com/v1", kind="BackendConfig",
        metadata={"name": name, "namespace": NAMESPACE},
        spec={"healthCheck": {"type": "HTTP", "requestPath": health_path, "checkIntervalSec": 15},
              "timeoutSec": timeout_sec},
        opts=nsopts)
    # Container-native load balancing (traffic straight to pod IPs) and this BackendConfig on every port.
    return {"cloud.google.com/neg": '{"ingress": true}', "cloud.google.com/backend-config": f'{{"default": "{name}"}}'}


def network():
    vpc = gcp.compute.Network("brickedup", auto_create_subnetworks=False)
    subnet = gcp.compute.Subnetwork(
        "brickedup", network=vpc.id, region=region, ip_cidr_range="10.10.0.0/20",
        private_ip_google_access=True,
        secondary_ip_ranges=[
            {"range_name": "pods", "ip_cidr_range": "10.20.0.0/14"},
            {"range_name": "services", "ip_cidr_range": "10.30.0.0/20"},
        ],
    )
    return vpc, subnet


def cluster(vpc, subnet):
    gke = gcp.container.Cluster(
        "brickedup", location=region, enable_autopilot=True,
        network=vpc.id, subnetwork=subnet.id,
        ip_allocation_policy={"cluster_secondary_range_name": "pods", "services_secondary_range_name": "services"},
        release_channel={"channel": "REGULAR"},
        deletion_protection=False,   # a course project: `pulumi destroy` must be able to remove it
    )
    # kubeconfig for the Kubernetes provider; gke-gcloud-auth-plugin turns the caller's gcloud login into a token.
    kubeconfig = pulumi.Output.all(gke.name, gke.endpoint, gke.master_auth).apply(lambda a: f"""apiVersion: v1
kind: Config
clusters:
- name: {a[0]}
  cluster:
    server: https://{a[1]}
    certificate-authority-data: {a[2]["cluster_ca_certificate"]}
contexts:
- name: {a[0]}
  context: {{cluster: {a[0]}, user: {a[0]}}}
current-context: {a[0]}
users:
- name: {a[0]}
  user:
    exec:
      apiVersion: client.authentication.k8s.io/v1beta1
      command: gke-gcloud-auth-plugin
      provideClusterInfo: true
      installHint: gcloud components install gke-gcloud-auth-plugin
""")
    provider = k8s.Provider("brickedup", kubeconfig=kubeconfig)
    return gke, provider


def identities(gke):
    """One Google service account per workload that calls Google APIs, usable only by its Kubernetes account."""
    def bound(name, ksa, display):
        gsa = gcp.serviceaccount.Account(name, account_id=f"brickedup-gke-{name}", display_name=display)
        gcp.serviceaccount.IAMMember(
            f"{name}-workload-identity", service_account_id=gsa.name, role="roles/iam.workloadIdentityUser",
            member=f"serviceAccount:{project}.svc.id.goog[{NAMESPACE}/{ksa}]",
            opts=pulumi.ResourceOptions(depends_on=[gke]),   # the identity pool exists once the cluster does
        )
        return gsa

    api = bound("api", "api", "BrickedUp api-service (GKE)")
    gcp.projects.IAMMember("api-vertex", project=project, role="roles/aiplatform.user",
                           member=api.email.apply(lambda e: f"serviceAccount:{e}"))
    qwen = bound("qwen", "qwen", "BrickedUp Qwen serving (GKE)")
    gcp.storage.BucketIAMMember("qwen-model-bucket", bucket=model_bucket, role="roles/storage.objectViewer",
                                member=qwen.email.apply(lambda e: f"serviceAccount:{e}"))
    return {"api": api, "qwen": qwen}


def workloads(provider, gsas):
    opts = pulumi.ResourceOptions(provider=provider)
    ns = k8s.core.v1.Namespace("brickedup", metadata={"name": NAMESPACE, "labels": LABELS}, opts=opts)
    nsopts = pulumi.ResourceOptions(provider=provider, depends_on=[ns])

    for name, gsa in gsas.items():
        k8s.core.v1.ServiceAccount(name, metadata={
            "name": name, "namespace": NAMESPACE,
            "annotations": {"iam.gke.io/gcp-service-account": gsa.email},
        }, opts=nsopts)

    redis_labels = {**LABELS, "app": "redis"}
    k8s.apps.v1.Deployment("redis", metadata={"name": "redis", "namespace": NAMESPACE}, spec={
        "replicas": 1,
        "selector": {"match_labels": redis_labels},
        "template": {"metadata": {"labels": redis_labels}, "spec": {"containers": [{
            "name": "redis", "image": "redis:7.4-alpine",
            # Counters and job records only: no persistence, a cap on memory, oldest keys out first.
            "args": ["--save", "", "--appendonly", "no", "--maxmemory", "200mb", "--maxmemory-policy", "allkeys-lru"],
            "ports": [{"container_port": 6379}],
            "resources": {"requests": {"cpu": "250m", "memory": "512Mi"}},
            "readiness_probe": {"exec": {"command": ["redis-cli", "ping"]}, "period_seconds": 5},
        }]}},
    }, opts=nsopts)
    k8s.core.v1.Service("redis", metadata={"name": "redis", "namespace": NAMESPACE}, spec={
        "selector": redis_labels, "ports": [{"port": 6379, "target_port": 6379}],
    }, opts=nsopts)

    api_labels = {**LABELS, "app": "api"}
    env = {
        "PORT": "8000", "DATA_DIR": "/data", "LOCK_DIR": "/tmp/brickedup-locks", "LOG_FORMAT": "json", "LOG_LEVEL": "INFO",
        "GOOGLE_CLOUD_PROJECT": project, "ENABLE_GENERATE": "1" if enable_generate else "0",
        "COMPILER_TIMEOUT": "120", "PROGRAM_TIMEOUT": "60", "PROGRAM_MAX_BYTES": "200000",
        "REDIS_URL": "redis://redis:6379/0",
        "QWEN_URL": "http://qwen.brickedup.svc.cluster.local" if qwen_image else "",   # the brickspec engine's server
        # OpenStreetMap + Wikipedia: the place and outline of a building the dataset doesn't have (Mather House)
        "GENERATOR_LOOKUP": "online",
    }
    if anthropic_key_secret:
        # The key is copied from Secret Manager into a Kubernetes secret; Pulumi keeps it encrypted in the stack state.
        key = gcp.secretmanager.get_secret_version_output(secret=anthropic_key_secret, project=project).secret_data
        k8s.core.v1.Secret("anthropic", metadata={"name": "anthropic", "namespace": NAMESPACE},
                           string_data={"api-key": pulumi.Output.secret(key)}, opts=nsopts)
    probe = {"http_get": {"path": "/health", "port": 8000}}
    # No "replicas": the HorizontalPodAutoscaler below owns the count. Setting it here made every deploy that ran
    # while the HPA had scaled out fail with a server-side apply conflict on .spec.replicas (13 Dec).
    api = k8s.apps.v1.Deployment("api", metadata={"name": "api", "namespace": NAMESPACE}, spec={
        "selector": {"match_labels": api_labels},
        "template": {"metadata": {"labels": api_labels}, "spec": {
            "service_account_name": "api",
            # The compiler runs user-submitted programs: never as root (the image's user is uid 10001).
            "security_context": {"run_as_non_root": True, "run_as_user": 10001, "fs_group": 10001},
            "containers": [{
                "name": "api", "image": f"{registry}/api-service:{image_tag}",
                "ports": [{"container_port": 8000}],
                "env": [{"name": k, "value": v} for k, v in env.items()] + claude_env(anthropic_key_secret),
                # Autopilot sets limits equal to requests. Same size as the Cloud Run service (2 vCPU, 2 GiB).
                "resources": {"requests": {"cpu": "2", "memory": "2Gi", "ephemeral-storage": "2Gi"}},
                "startup_probe": {**probe, "period_seconds": 5, "failure_threshold": 24},
                "readiness_probe": {**probe, "period_seconds": 10},
                "liveness_probe": {**probe, "period_seconds": 30, "timeout_seconds": 5},
                "volume_mounts": [{"name": "data", "mount_path": "/data"},
                                  {"name": "locks", "mount_path": "/tmp/brickedup-locks"}],
            }],
            "volumes": [{"name": "data", "empty_dir": {}}, {"name": "locks", "empty_dir": {}}],
        }},
    }, opts=nsopts)
    # 300 s: a synchronous /predict compile can take minutes (generation itself goes through /jobs).
    k8s.core.v1.Service("api", metadata={"name": "api", "namespace": NAMESPACE,
                                         "annotations": lb_backend("api", nsopts, "/health", 300)}, spec={
        "selector": api_labels, "ports": [{"port": 80, "target_port": 8000}],
    }, opts=nsopts)
    k8s.autoscaling.v2.HorizontalPodAutoscaler("api", metadata={"name": "api", "namespace": NAMESPACE}, spec={
        "scale_target_ref": {"api_version": "apps/v1", "kind": "Deployment", "name": "api"},
        "min_replicas": api_min_replicas, "max_replicas": max(api_min_replicas, api_max_replicas),
        "metrics": [{"type": "Resource", "resource": {"name": "cpu", "target": {"type": "Utilization", "average_utilization": 60}}}],
    }, opts=pulumi.ResourceOptions(provider=provider, depends_on=[api]))
    return api, nsopts


def public_host():
    """A global static IP for the load balancer, and the hostname for the certificate and the QR code. Without a
    `host` config the name is <ip-with-dashes>.sslip.io, a public DNS name that resolves to that IP: a real HTTPS
    hostname with no domain to buy. With one, point its A record at the `publicIp` output."""
    ip = gcp.compute.GlobalAddress("brickedup")
    host = cfg.get("host")
    return ip, (pulumi.Output.from_input(host) if host else ip.address.apply(lambda a: f"{a.replace('.', '-')}.sslip.io"))


def frontend(nsopts, api_base_url):
    labels = {**LABELS, "app": "frontend"}
    probe = {"http_get": {"path": "/healthz", "port": 8080}}
    k8s.apps.v1.Deployment("frontend", metadata={"name": "frontend", "namespace": NAMESPACE}, spec={
        "replicas": 2,   # static files: two small pods so a node move never takes the page down
        "selector": {"match_labels": labels},
        "template": {"metadata": {"labels": labels}, "spec": {"containers": [{
            "name": "frontend", "image": f"{registry}/frontend-app:{image_tag}",
            "ports": [{"container_port": 8080}],
            # The image writes /config.js from API_BASE_URL at startup (src/frontend-app/nginx/40-brickedup-config.sh).
            "env": [{"name": "PORT", "value": "8080"}, {"name": "API_BASE_URL", "value": api_base_url}],
            "resources": {"requests": {"cpu": "250m", "memory": "256Mi"}},
            "readiness_probe": {**probe, "period_seconds": 10},
            "liveness_probe": {**probe, "period_seconds": 30},
        }]}},
    }, opts=nsopts)
    return k8s.core.v1.Service("frontend", metadata={"name": "frontend", "namespace": NAMESPACE,
                                                     "annotations": lb_backend("frontend", nsopts, "/healthz", 30)}, spec={
        "selector": labels, "ports": [{"port": 80, "target_port": 8080}],
    }, opts=nsopts)


def qwen(nsopts):
    """One pod serving the student. CPU by default: 4 vCPU / 16 GiB holds the 1.5B model in fp32 (~6 GB) with room
    for sampling, about $0.2/h on Autopilot. With qwenGpu, Autopilot creates a GPU node (L4 or T4) for the pod instead. Either
    way `pulumi config rm qwenImage && pulumi up` (or scaling the Deployment to 0) stops the bill."""
    labels = {**LABELS, "app": "qwen"}
    probe = {"http_get": {"path": "/health", "port": 8080}}
    cpu = "4"
    env = {"PORT": "8080", "ADAPTER_URI": qwen_adapter,
           # torch would otherwise size its thread pool by the node's cores, not the pod's share of them
           "TORCH_THREADS": cpu, "OMP_NUM_THREADS": cpu}
    # 10Gi: Autopilot's ephemeral-storage maximum for a pod (GKE Warden rejects more). The base weights (~3 GB)
    # and the adapter are downloaded to /tmp; the image itself does not count against it.
    resources = {"requests": {"cpu": cpu, "memory": "16Gi", "ephemeral-storage": "10Gi"}}
    pod = {}
    deps = []
    if qwen_gpu:
        # Whichever GPU is free, in this order: us-central1 often has no L4 or T4 capacity
        # (ZONE_RESOURCE_POOL_EXHAUSTED), so one fixed type can leave the pod Pending for hours. Spot (preemptible)
        # GPUs have their own quota and capacity. The torch build is CUDA 13.2 (latest driver); fp16 runs on both
        # cards (the T4 has no native bf16).
        deps.append(k8s.apiextensions.CustomResource(
            "qwen-gpu", api_version="cloud.google.com/v1", kind="ComputeClass", metadata={"name": "qwen-gpu"},
            spec={"priorities": [
                {"gpu": {"type": t, "count": 1, "driverVersion": "latest"}, **({"spot": True} if spot else {})}
                for spot in (False, True) for t in ("nvidia-l4", "nvidia-tesla-t4")],
                "nodePoolAutoCreation": {"enabled": True}, "whenUnsatisfiable": "DoNotScaleUp"},
            opts=nsopts))
        pod["node_selector"] = {"cloud.google.com/compute-class": "qwen-gpu"}
        resources["limits"] = {"nvidia.com/gpu": "1"}
        env["DTYPE"] = "fp16"
    k8s.apps.v1.Deployment("qwen", metadata={"name": "qwen", "namespace": NAMESPACE}, spec={
        "replicas": 1,
        # Recreate: the GPU quota is 1, so a rolling update's second pod could never get a GPU node.
        "strategy": {"type": "Recreate"},
        "selector": {"match_labels": labels},
        "template": {"metadata": {"labels": labels}, "spec": {
            "service_account_name": "qwen",    # reads the adapter from the model bucket through Workload Identity
            **pod,
            "containers": [{
                "name": "qwen", "image": f"{registry}/{qwen_image}",
                "ports": [{"container_port": 8080}],
                "env": [{"name": k, "value": v} for k, v in env.items()],
                "resources": resources,
                # /health is 503 until the base weights (~3 GB from Hugging Face) and the adapter are loaded: a few
                # minutes on a fresh node. The startup probe allows about 15 before the pod is restarted.
                "startup_probe": {**probe, "initial_delay_seconds": 60, "period_seconds": 10, "failure_threshold": 84},
                "readiness_probe": {**probe, "period_seconds": 10},
                # Generous: /health answers from its own thread while a sample runs, but the CPU is busy then.
                "liveness_probe": {**probe, "period_seconds": 30, "timeout_seconds": 10, "failure_threshold": 5},
            }],
        }},
    # Pulumi waits 10 minutes for a Deployment by default; a first GPU node plus the model download takes longer
    # (the startup probe alone allows 15), so wait 30 rather than fail a deploy whose pod is still loading.
    # A GPU <-> CPU switch replaces the Deployment instead of patching it: Autopilot adds its own GPU fields
    # (tolerations, a GPU request, an accelerator-count selector) that a patch leaves behind, and GKE Warden then
    # rejects the half-GPU pod spec.
    }, opts=pulumi.ResourceOptions.merge(nsopts, pulumi.ResourceOptions(
        custom_timeouts=pulumi.CustomTimeouts(create="30m", update="30m"),
        replace_on_changes=["spec.template.spec.nodeSelector"], delete_before_replace=True,
        # Warden rejects a pod naming a compute class that does not exist yet
        depends_on=deps)))
    return k8s.core.v1.Service("qwen", metadata={"name": "qwen", "namespace": NAMESPACE}, spec={
        "selector": labels, "ports": [{"port": 80, "target_port": 8080}],
    }, opts=nsopts)


def ingress(nsopts, ip, host):
    # Google-managed certificate for the host. It provisions once the host resolves to the Ingress's IP, which
    # takes 15-60 minutes after the first `pulumi up`; until then HTTPS fails and HTTP works.
    k8s.apiextensions.CustomResource(
        "cert", api_version="networking.gke.io/v1", kind="ManagedCertificate",
        metadata={"name": "brickedup", "namespace": NAMESPACE}, spec={"domains": [host]}, opts=nsopts)
    # Plain http:// answers with a 301 to https:// (the QR code and the slides use https anyway).
    k8s.apiextensions.CustomResource(
        "https-redirect", api_version="networking.gke.io/v1beta1", kind="FrontendConfig",
        metadata={"name": "brickedup", "namespace": NAMESPACE},
        spec={"redirectToHttps": {"enabled": True, "responseCodeName": "MOVED_PERMANENTLY_DEFAULT"}}, opts=nsopts)
    # One external Application Load Balancer on the reserved IP. Every API route is under /api, plus the API's docs
    # page and the OpenAPI schema it loads (the app's "API docs" button); /health and /metrics stay inside the cluster.
    def backend(svc):
        return {"service": {"name": svc, "port": {"number": 80}}}
    return k8s.networking.v1.Ingress("brickedup", metadata={
        "name": "brickedup", "namespace": NAMESPACE,
        "annotations": {
            "kubernetes.io/ingress.class": "gce",
            "kubernetes.io/ingress.global-static-ip-name": ip.name,
            "networking.gke.io/managed-certificates": "brickedup",
            "networking.gke.io/v1beta1.FrontendConfig": "brickedup",
        },
    }, spec={
        "default_backend": backend("frontend"),
        "rules": [{"host": host, "http": {"paths": [
            {"path": "/api", "path_type": "Prefix", "backend": backend("api")},
            {"path": "/docs", "path_type": "Exact", "backend": backend("api")},
            {"path": "/openapi.json", "path_type": "Exact", "backend": backend("api")},
            {"path": "/", "path_type": "Prefix", "backend": backend("frontend")},
        ]}}],
    }, opts=nsopts)


vpc, subnet = network()
gke, provider = cluster(vpc, subnet)
gsas = identities(gke)
api, nsopts = workloads(provider, gsas)
ip, host = public_host()
# Same origin: the page and the API share the host (the Ingress sends /api to the api), so no CORS is needed.
frontend(nsopts, host.apply(lambda h: f"https://{h}"))
ingress(nsopts, ip, host)
if qwen_image:
    qwen(nsopts)

pulumi.export("project", project)
pulumi.export("region", region)
pulumi.export("imageTag", image_tag)
pulumi.export("cluster", gke.name)
pulumi.export("publicIp", ip.address)
pulumi.export("host", host)
pulumi.export("url", host.apply(lambda h: f"https://{h}"))   # the deploy workflow smoke-tests it; the QR code points at it
pulumi.export("apiServiceAccount", gsas["api"].email)
pulumi.export("getCredentials", gke.name.apply(lambda n: f"gcloud container clusters get-credentials {n} --region {region} --project {project}"))
