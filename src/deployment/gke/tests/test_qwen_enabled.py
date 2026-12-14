"""The stack with qwenImage set. A separate Python process: Pulumi's mocks and config are global per process, and
test_stack.py already imported the stack without it."""

import json
import os
import subprocess
import sys

PROGRAM = r"""
import atexit, json, os, sys
import pulumi
seen = []
class Mocks(pulumi.runtime.Mocks):
    def new_resource(self, args):
        out = dict(args.inputs)
        if args.typ == "gcp:compute/globalAddress:GlobalAddress":
            out.update(address="34.120.1.2", name=args.name)
        if args.typ == "gcp:serviceaccount/account:Account":
            out["email"] = f"{args.inputs['accountId']}@proj.iam.gserviceaccount.com"
        if args.typ == "gcp:container/cluster:Cluster":
            out.update(name=args.name, endpoint="10.0.0.1", masterAuth={"clusterCaCertificate": "Q0E="})
        seen.append({"type": args.typ, "name": args.name, "inputs": args.inputs})
        return [args.name + "_id", out]
    def call(self, args):
        return {}
pulumi.runtime.set_mocks(Mocks(), project="brickedup-gke", stack="test", preview=False)
pulumi.runtime.set_all_config({"gcp:project": "proj", "brickedup-gke:qwenImage": "model-deploy:abc1234", **json.loads(sys.argv[1])})
sys.path.insert(0, os.getcwd())
import stack
# pulumi.runtime.test waits for every registration before it returns; print what was registered at exit.
atexit.register(lambda: print(json.dumps(seen)))
@pulumi.runtime.test
def done():
    return stack.gke.id
done()
"""


def registered(extra_config=None):
    """Every resource the stack registers with qwenImage (and extra_config) set: {"type", "name", "inputs"}."""
    gke_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = subprocess.run([sys.executable, "-W", "ignore", "-c", PROGRAM, json.dumps(extra_config or {})], cwd=gke_dir,
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out.strip().splitlines()[-1])


def qwen_pod(seen):
    (dep,) = [r["inputs"] for r in seen if r["type"] == "kubernetes:apps/v1:Deployment" and r["name"] == "qwen"]
    return dep["spec"]["template"]["spec"]


def test_qwen_serves_on_cpu_by_default_with_the_bucket_identity_and_the_best_adapter():
    seen = registered()
    pod = qwen_pod(seen)
    assert pod["serviceAccountName"] == "qwen"
    assert "nodeSelector" not in pod           # GPU quota is 0: a GPU node selector would leave the pod Pending
    (c,) = pod["containers"]
    assert c["image"] == "us-central1-docker.pkg.dev/proj/brickedup/model-deploy:abc1234"
    assert c["resources"]["requests"]["cpu"] == "4" and c["resources"]["requests"]["memory"] == "16Gi"
    assert "limits" not in c["resources"]
    env = {e["name"]: e["value"] for e in c["env"]}
    assert env["ADAPTER_URI"] == "gs://ac215-bricks-data/data/models/qwen15-r16-spec-v5-fix/adapter"
    assert env["TORCH_THREADS"] == "4" and env["PORT"] == "8080"
    # the model loads for minutes: the startup probe waits on /health long enough before restarting the pod
    probe = c["startupProbe"]
    assert probe["httpGet"]["path"] == "/health"
    assert probe["initialDelaySeconds"] + probe["periodSeconds"] * probe["failureThreshold"] >= 600
    assert c["readinessProbe"]["httpGet"]["path"] == "/health"
    (api,) = [r["inputs"] for r in seen if r["type"] == "kubernetes:apps/v1:Deployment" and r["name"] == "api"]
    api_env = {e["name"]: e["value"] for e in api["spec"]["template"]["spec"]["containers"][0]["env"]}
    assert api_env["QWEN_URL"] == "http://qwen.brickedup.svc.cluster.local"


def test_qwen_gpu_and_adapter_are_config():
    seen = registered({"brickedup-gke:qwenGpu": "true", "brickedup-gke:qwenAdapter": "gs://b/data/models/R/adapter"})
    pod = qwen_pod(seen)
    assert pod["nodeSelector"] == {"cloud.google.com/compute-class": "qwen-gpu"}
    (cc,) = [r["inputs"] for r in seen if r["type"] == "kubernetes:cloud.google.com/v1:ComputeClass"]
    assert [(p["gpu"]["type"], p.get("spot", False)) for p in cc["spec"]["priorities"]] == [
        ("nvidia-l4", False), ("nvidia-tesla-t4", False), ("nvidia-l4", True), ("nvidia-tesla-t4", True)]
    (c,) = pod["containers"]
    assert c["resources"]["limits"] == {"nvidia.com/gpu": "1"}
    assert {e["name"]: e["value"] for e in c["env"]}["DTYPE"] == "fp16"
    (dep,) = [r["inputs"] for r in registered({"brickedup-gke:qwenGpu": "true"}) if r["name"] == "qwen" and r["type"].endswith("Deployment")]
    assert dep["spec"]["strategy"] == {"type": "Recreate"}
    assert {e["name"]: e["value"] for e in c["env"]}["ADAPTER_URI"] == "gs://b/data/models/R/adapter"
