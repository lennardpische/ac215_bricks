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
pulumi.runtime.set_all_config({"gcp:project": "proj", "brickedup-gke:qwenImage": "model-deploy:abc1234"})
sys.path.insert(0, os.getcwd())
import stack
# pulumi.runtime.test waits for every registration before it returns; print what was registered at exit.
atexit.register(lambda: print(json.dumps(seen)))
@pulumi.runtime.test
def done():
    return stack.gke.id
done()
"""


def test_qwen_runs_on_one_l4_gpu_with_the_bucket_identity():
    gke_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    out = subprocess.run([sys.executable, "-W", "ignore", "-c", PROGRAM], cwd=gke_dir, capture_output=True, text=True,
                         check=True).stdout
    seen = json.loads(out.strip().splitlines()[-1])
    (dep,) = [r["inputs"] for r in seen if r["type"] == "kubernetes:apps/v1:Deployment" and r["name"] == "qwen"]
    pod = dep["spec"]["template"]["spec"]
    assert pod["serviceAccountName"] == "qwen"
    assert pod["nodeSelector"] == {"cloud.google.com/gke-accelerator": "nvidia-l4"}
    (c,) = pod["containers"]
    assert c["image"] == "us-central1-docker.pkg.dev/proj/brickedup/model-deploy:abc1234"
    assert c["resources"]["limits"] == {"nvidia.com/gpu": "1"}
    (api,) = [r["inputs"] for r in seen if r["type"] == "kubernetes:apps/v1:Deployment" and r["name"] == "api"]
    env = {e["name"]: e["value"] for e in api["spec"]["template"]["spec"]["containers"][0]["env"]}
    assert env["QWEN_URL"] == "http://qwen.brickedup.svc.cluster.local"
