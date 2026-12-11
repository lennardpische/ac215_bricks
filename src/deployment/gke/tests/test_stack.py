"""The GKE stack under Pulumi mocks: no cloud calls, no credentials. Run in Docker (see ../README.md):

    docker run --rm -v "$PWD":/gke -w /gke python:3.12-slim \
      sh -c "pip install -q -r requirements.txt pytest && pytest -q tests"
"""

import os
import sys

import pulumi

RESOURCES: list[dict] = []


class Mocks(pulumi.runtime.Mocks):
    def new_resource(self, args: pulumi.runtime.MockResourceArgs):
        outputs = dict(args.inputs)
        if args.typ == "gcp:serviceaccount/account:Account":
            outputs["email"] = f"{args.inputs['accountId']}@proj.iam.gserviceaccount.com"
            outputs["name"] = f"projects/proj/serviceAccounts/{outputs['email']}"
        if args.typ == "gcp:compute/globalAddress:GlobalAddress":
            outputs.update(address="34.120.1.2", name=args.name)
        if args.typ == "gcp:container/cluster:Cluster":
            outputs.update(name=args.name, endpoint="10.0.0.1", masterAuth={"clusterCaCertificate": "Q0E="})
        RESOURCES.append({"type": args.typ, "name": args.name, "inputs": args.inputs})
        return [f"{args.name}_id", outputs]

    def call(self, args: pulumi.runtime.MockCallArgs):
        return {}


pulumi.runtime.set_mocks(Mocks(), project="brickedup-gke", stack="test", preview=False)
pulumi.runtime.set_all_config({"gcp:project": "proj", "brickedup-gke:imageTag": "abc1234"})
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
import stack  # noqa: E402


def one(typ, name):
    (r,) = [r for r in RESOURCES if r["type"] == typ and r["name"] == name]
    return r["inputs"]


def wait(output):
    """Resolve an Output inside the mocked runtime (Pulumi's test helper pattern)."""
    return pulumi.Output.all(output).apply(lambda v: v[0])


@pulumi.runtime.test
def test_cluster_is_autopilot_on_the_private_subnet():
    def check(_):
        c = one("gcp:container/cluster:Cluster", "brickedup")
        assert c["enableAutopilot"] is True and c["location"] == "us-central1"
        assert c["ipAllocationPolicy"]["clusterSecondaryRangeName"] == "pods"
        assert one("gcp:compute/subnetwork:Subnetwork", "brickedup")["privateIpGoogleAccess"] is True
    return wait(stack.gke.id).apply(check)


@pulumi.runtime.test
def test_api_calls_claude_on_vertex_through_workload_identity_without_a_key():
    def check(_):
        vertex = one("gcp:projects/iAMMember:IAMMember", "api-vertex")
        assert vertex["role"] == "roles/aiplatform.user"
        assert vertex["member"] == "serviceAccount:brickedup-gke-api@proj.iam.gserviceaccount.com"
        wi = one("gcp:serviceaccount/iAMMember:IAMMember", "api-workload-identity")
        assert wi["member"] == "serviceAccount:proj.svc.id.goog[brickedup/api]"
        ksa = one("kubernetes:core/v1:ServiceAccount", "api")
        assert ksa["metadata"]["annotations"]["iam.gke.io/gcp-service-account"] == "brickedup-gke-api@proj.iam.gserviceaccount.com"
        pod = one("kubernetes:apps/v1:Deployment", "api")["spec"]["template"]["spec"]
        assert pod["serviceAccountName"] == "api"
        (c,) = pod["containers"]
        env = {e["name"]: e["value"] for e in c["env"]}
        assert env["ANTHROPIC_VERTEX_PROJECT_ID"] == "proj" and env["CLOUD_ML_REGION"] == "global"
        assert "ANTHROPIC_API_KEY" not in env and env["ENABLE_GENERATE"] == "0"
        assert c["image"] == "us-central1-docker.pkg.dev/proj/brickedup/api-service:abc1234"
    return wait(stack.gsas["api"].email).apply(check)


def test_claude_env_is_vertex_by_default_and_a_secret_key_when_configured():
    vertex = {e["name"]: e for e in stack.claude_env(None)}
    assert vertex["ANTHROPIC_VERTEX_PROJECT_ID"]["value"] == "proj" and "ANTHROPIC_API_KEY" not in vertex
    key = {e["name"]: e for e in stack.claude_env("anthropic-api-key")}
    # Never the Vertex variable as well: the generator would pick Vertex and ignore the key.
    assert set(key) == {"ANTHROPIC_API_KEY"}
    assert key["ANTHROPIC_API_KEY"]["value_from"]["secret_key_ref"] == {"name": "anthropic", "key": "api-key"}


@pulumi.runtime.test
def test_api_runs_unprivileged_with_probes_and_one_replica_until_jobs_move_to_redis():
    def check(_):
        pod = one("kubernetes:apps/v1:Deployment", "api")["spec"]["template"]["spec"]
        assert pod["securityContext"]["runAsNonRoot"] is True and pod["securityContext"]["runAsUser"] == 10001
        (c,) = pod["containers"]
        assert c["readinessProbe"]["httpGet"] == {"path": "/health", "port": 8000}
        hpa = one("kubernetes:autoscaling/v2:HorizontalPodAutoscaler", "api")["spec"]
        assert hpa["minReplicas"] == 1 and hpa["maxReplicas"] == 1
        assert hpa["scaleTargetRef"]["name"] == "api"
    return wait(stack.gke.id).apply(check)


@pulumi.runtime.test
def test_qwen_can_only_read_the_model_bucket():
    def check(_):
        b = one("gcp:storage/bucketIAMMember:BucketIAMMember", "qwen-model-bucket")
        assert b["bucket"] == "ac215-bricks-data" and b["role"] == "roles/storage.objectViewer"
        roles = [r["inputs"]["role"] for r in RESOURCES if r["type"] == "gcp:projects/iAMMember:IAMMember"]
        assert roles == ["roles/aiplatform.user"]          # no project-wide role for anything else
    return wait(stack.gsas["qwen"].email).apply(check)


@pulumi.runtime.test
def test_frontend_serves_the_built_page_from_the_same_image_tag():
    def check(_):
        pod = one("kubernetes:apps/v1:Deployment", "frontend")["spec"]["template"]["spec"]
        (c,) = pod["containers"]
        assert c["image"] == "us-central1-docker.pkg.dev/proj/brickedup/frontend-app:abc1234"
        assert c["readinessProbe"]["httpGet"] == {"path": "/healthz", "port": 8080}
        assert {e["name"] for e in c["env"]} == {"PORT", "API_BASE_URL"}
        assert one("kubernetes:core/v1:Service", "frontend")["spec"]["ports"] == [{"port": 80, "targetPort": 8080}]
    return wait(stack.gke.id).apply(check)


@pulumi.runtime.test
def test_public_host_defaults_to_an_sslip_name_for_the_static_ip():
    return stack.host.apply(lambda h: (assert_equal(h, "34-120-1-2.sslip.io")))


def assert_equal(a, b):
    assert a == b, (a, b)


@pulumi.runtime.test
def test_load_balancer_health_checks_hit_the_real_health_routes():
    def check(_):
        for name, path in (("api", "/health"), ("frontend", "/healthz")):
            bc = one("kubernetes:cloud.google.com/v1:BackendConfig", f"{name}-backend")
            assert bc["spec"]["healthCheck"]["requestPath"] == path
            ann = one("kubernetes:core/v1:Service", name)["metadata"]["annotations"]
            assert ann["cloud.google.com/backend-config"] == f'{{"default": "{name}"}}'
    return wait(stack.gke.id).apply(check)


@pulumi.runtime.test
def test_managed_certificate_covers_the_public_host():
    def check(_):
        assert one("kubernetes:networking.gke.io/v1:ManagedCertificate", "cert")["spec"]["domains"] == ["34-120-1-2.sslip.io"]
    return stack.host.apply(check)


@pulumi.runtime.test
def test_http_redirects_to_https():
    def check(_):
        fc = one("kubernetes:networking.gke.io/v1beta1:FrontendConfig", "https-redirect")
        assert fc["spec"]["redirectToHttps"]["enabled"] is True
    return wait(stack.gke.id).apply(check)


@pulumi.runtime.test
def test_ingress_routes_api_and_page_on_one_https_host():
    def check(_):
        ing = one("kubernetes:networking.k8s.io/v1:Ingress", "brickedup")
        ann = ing["metadata"]["annotations"]
        assert ann["kubernetes.io/ingress.global-static-ip-name"] == "brickedup"
        assert ann["networking.gke.io/managed-certificates"] == "brickedup"
        (rule,) = ing["spec"]["rules"]
        assert rule["host"] == "34-120-1-2.sslip.io"
        routes = {p["path"]: p["backend"]["service"]["name"] for p in rule["http"]["paths"]}
        assert routes == {"/api": "api", "/docs": "api", "/openapi.json": "api", "/": "frontend"}
        env = {e["name"]: e["value"] for e in
               one("kubernetes:apps/v1:Deployment", "frontend")["spec"]["template"]["spec"]["containers"][0]["env"]}
        assert env["API_BASE_URL"] == "https://34-120-1-2.sslip.io"
    return stack.host.apply(check)


@pulumi.runtime.test
def test_no_qwen_pod_and_no_gpu_until_its_image_is_configured():
    def check(_):
        assert not [r for r in RESOURCES if r["name"] == "qwen" and r["type"] == "kubernetes:apps/v1:Deployment"]
        env = {e["name"]: e["value"] for e in
               one("kubernetes:apps/v1:Deployment", "api")["spec"]["template"]["spec"]["containers"][0]["env"]}
        assert env["QWEN_URL"] == ""
    return wait(stack.gke.id).apply(check)


def test_the_public_url_is_exported_for_the_deploy_workflow_and_the_qr_code():
    src = open(os.path.join(os.path.dirname(os.path.dirname(__file__)), "stack.py")).read()
    assert 'pulumi.export("url"' in src
