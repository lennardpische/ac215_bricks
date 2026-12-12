"""The BrickedUp training pipeline, Kubeflow Pipelines v2 DSL, for Vertex AI Pipelines.

    collect -> preprocess -> train -> infer -> evaluate -> deploy-gate -> [gate-passed] promote

Steps 1-5 are *container components*: each runs one of our service images from Artifact Registry with the
command in steps.py. They exchange data through the team bucket, which Vertex mounts at /gcs/<bucket>
(Cloud Storage FUSE), so every container sees the same /data layout it sees under docker compose; the
`data_dir` parameter is that mount. Ordering is explicit (`.after`), because the hand-off is files, not KFP
artifacts, exactly like `make run`. KFP's own metadata (task outputs, the gate's metrics) goes to
pipeline_root, gs://<bucket>/pipelines.

Steps 6-7 are lightweight Python components on the ml-workflow image; they call gate.py, so the gate the
tests check is the gate that runs.
"""


from typing import NamedTuple

from kfp import compiler, dsl

from .steps import DEFAULT_PARAMS, PIPELINE_NAME, STEP_BY_NAME, image_uri

DEFAULT_REGISTRY = "us-central1-docker.pkg.dev/ac215-bricks/brickedup"  # <region>-docker.pkg.dev/<project>/<repo>
# The repo is REGIONAL us-central1, not the US multi-region host (us-docker.pkg.dev). Both are valid
# Artifact Registry hosts; ours was created regional, and the images live there. Override with
# --registry or $ARTIFACT_REGISTRY.
DEFAULT_TAG = "m3"
DEFAULT_ACCELERATOR = "NVIDIA_L4"   # the project holds L4 quota (1, us-central1, approved 2026-11-05);
# T4 quota has never been requested. cpu 8 / memory 32G below is exactly g2-standard-8, the L4 machine,
# and matches what the three completed CustomJobs ran on.


def deploy_gate(data_dir: str, run_name: str, validity_threshold: float, footprint_iou_threshold: float,
                metrics: dsl.Output[dsl.Metrics]) -> NamedTuple("GateOutputs", [("passed", bool), ("validity_rate", float), ("reason", str)]):
    """Read models/<run>/eval.json (and production's) and decide. Logs the numbers as KFP metrics (Vertex UI)."""
    import json
    from collections import namedtuple

    from ml_workflow import gate

    passed, rate, reason = gate.read_and_decide(data_dir, run_name, validity_threshold, footprint_iou_threshold)
    print(reason)
    iou = gate.footprint_iou(json.loads(gate.eval_path(data_dir, run_name).read_text()))
    metrics.log_metric("validity_rate", rate)
    metrics.log_metric("validity_threshold", validity_threshold)
    if iou is not None:
        metrics.log_metric("footprint_iou", iou)
    metrics.log_metric("footprint_iou_threshold", footprint_iou_threshold)
    metrics.log_metric("passed", 1.0 if passed else 0.0)
    return namedtuple("GateOutputs", ["passed", "validity_rate", "reason"])(passed, rate, reason)


def promote(data_dir: str, run_name: str) -> str:
    """Copy the run's adapter to models/production/ (only reached when the gate passed)."""
    from ml_workflow.gate import promote as promote_run

    path = promote_run(data_dir, run_name)
    print(f"promoted {run_name} to production: {path}")
    return str(path)


def build_pipeline(registry: str = DEFAULT_REGISTRY, tag: str = DEFAULT_TAG, accelerator: "str | None" = DEFAULT_ACCELERATOR):
    """Return the @dsl.pipeline function. Images are fixed at compile time (KFP v2 needs a literal image)."""
    img = lambda service: image_uri(service, registry, tag)  # noqa: E731

    def spec(step_name: str, values: dict) -> dsl.ContainerSpec:
        s = STEP_BY_NAME[step_name]
        return dsl.ContainerSpec(image=img(s.service), command=list(s.command), args=s.render(values))

    @dsl.container_component
    def collect(data_dir: str, snapshot_id: str, scrape_limit: int):
        return spec("collect", dict(data_dir=data_dir, snapshot_id=snapshot_id, scrape_limit=scrape_limit))

    @dsl.container_component
    def preprocess(data_dir: str, snapshot_id: str, dataset_version: str, n_procedural: int):
        return spec("preprocess", dict(data_dir=data_dir, snapshot_id=snapshot_id, dataset_version=dataset_version,
                                       n_procedural=n_procedural))

    @dsl.container_component
    def train(data_dir: str, dataset_version: str, run_name: str, max_steps: int, train_config: str):
        return spec("train", dict(data_dir=data_dir, dataset_version=dataset_version, run_name=run_name,
                                  max_steps=max_steps, train_config=train_config))

    @dsl.container_component
    def infer(data_dir: str, dataset_version: str, run_name: str):
        return spec("infer", dict(data_dir=data_dir, dataset_version=dataset_version, run_name=run_name))

    @dsl.container_component
    def evaluate(data_dir: str, dataset_version: str, run_name: str):
        return spec("evaluate", dict(data_dir=data_dir, dataset_version=dataset_version, run_name=run_name))

    gate_op = dsl.component(base_image=img("ml-workflow"), install_kfp_package=False)(deploy_gate)
    promote_op = dsl.component(base_image=img("ml-workflow"), install_kfp_package=False)(promote)

    d = DEFAULT_PARAMS

    @dsl.pipeline(name=PIPELINE_NAME, description="BrickedUp: buildings data -> training set -> LoRA fine-tune -> compiler-validated eval -> deploy gate")
    def brickedup_pipeline(
        data_dir: str = d["data_dir"],
        snapshot_id: str = d["snapshot_id"],
        scrape_limit: int = d["scrape_limit"],
        dataset_version: str = d["dataset_version"],
        n_procedural: int = d["n_procedural"],
        run_name: str = d["run_name"],
        max_steps: int = d["max_steps"],
        train_config: str = d["train_config"],
        validity_threshold: float = d["validity_threshold"],
        footprint_iou_threshold: float = d["footprint_iou_threshold"],
    ):
        c = collect(data_dir=data_dir, snapshot_id=snapshot_id, scrape_limit=scrape_limit)
        c.set_display_name("collect (data-collector)")
        c.set_caching_options(STEP_BY_NAME["collect"].cache)

        p = preprocess(data_dir=data_dir, snapshot_id=snapshot_id, dataset_version=dataset_version,
                       n_procedural=n_procedural).after(c)
        p.set_display_name("preprocess (data-builder)")

        t = train(data_dir=data_dir, dataset_version=dataset_version, run_name=run_name, max_steps=max_steps,
                  train_config=train_config).after(p)
        t.set_display_name("train (LoRA)")
        # no W&B key reaches the pipeline (a pipeline parameter would print it in the console), so log offline:
        # the run still writes models/<R>/wandb/ to the bucket. Same fallback as vertex/submit_job.py.
        t.set_env_variable(name="WANDB_MODE", value="offline")
        t.set_cpu_limit("8").set_memory_limit("32G")
        if accelerator:
            t.set_accelerator_type(accelerator).set_accelerator_limit(1)

        i = infer(data_dir=data_dir, dataset_version=dataset_version, run_name=run_name).after(t)
        i.set_display_name("infer (predictions for the test split)")
        i.set_cpu_limit("8").set_memory_limit("32G")
        if accelerator:
            i.set_accelerator_type(accelerator).set_accelerator_limit(1)

        e = evaluate(data_dir=data_dir, dataset_version=dataset_version, run_name=run_name).after(i)
        e.set_display_name("evaluate (compiler-validated)")

        g = gate_op(data_dir=data_dir, run_name=run_name, validity_threshold=validity_threshold,
                    footprint_iou_threshold=footprint_iou_threshold).after(e)
        g.set_display_name("deploy gate")
        g.set_caching_options(False)

        with dsl.If(g.outputs["passed"] == True, name="gate-passed"):  # noqa: E712 (KFP needs ==)
            m = promote_op(data_dir=data_dir, run_name=run_name)
            m.set_display_name("promote to production")
            m.set_caching_options(False)

    return brickedup_pipeline


def compile_pipeline(package_path: str, **kwargs) -> str:
    compiler.Compiler().compile(build_pipeline(**kwargs), package_path=package_path)
    return package_path
