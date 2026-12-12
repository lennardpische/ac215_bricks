"""The pipeline compiles, and the compiled DAG has the expected tasks, order, images and gate."""

from pathlib import Path

import pytest
import yaml

from ml_workflow.cli import main
from ml_workflow.pipeline import DEFAULT_ACCELERATOR, DEFAULT_REGISTRY, compile_pipeline
from ml_workflow.steps import DEFAULT_PARAMS, STEPS

COMMITTED = Path(__file__).resolve().parents[1] / "pipeline.yaml"


@pytest.fixture(scope="module")
def spec(tmp_path_factory):
    out = tmp_path_factory.mktemp("spec") / "pipeline.yaml"
    compile_pipeline(str(out))
    return yaml.safe_load(out.read_text())


def root_tasks(spec):
    return spec["root"]["dag"]["tasks"]


def test_compiles_with_all_parameters(spec):
    assert spec["pipelineInfo"]["name"] == "brickedup-train"
    params = spec["root"]["inputDefinitions"]["parameters"]
    assert set(params) == set(DEFAULT_PARAMS)
    assert params["validity_threshold"]["defaultValue"] == 0.8
    assert params["footprint_iou_threshold"]["defaultValue"] == 0.7


def test_dag_tasks_and_dependencies(spec):
    tasks = root_tasks(spec)
    assert set(tasks) == {"collect", "preprocess", "train", "infer", "evaluate", "deploy-gate", "condition-1"}
    deps = {name: sorted(t.get("dependentTasks", [])) for name, t in tasks.items()}
    assert deps == {
        "collect": [],
        "preprocess": ["collect"],
        "train": ["preprocess"],
        "infer": ["train"],
        "evaluate": ["infer"],
        "deploy-gate": ["evaluate"],
        "condition-1": ["deploy-gate"],
    }


def test_gate_condition_wraps_promote(spec):
    cond = root_tasks(spec)["condition-1"]
    assert cond["taskInfo"]["name"] == "gate-passed"
    assert "deploy-gate-passed" in cond["triggerPolicy"]["condition"]
    assert cond["triggerPolicy"]["condition"].strip().endswith("== true")
    inner = spec["components"]["comp-condition-1"]["dag"]["tasks"]
    assert list(inner) == ["promote"]
    run = inner["promote"]["inputs"]["parameters"]["run_name"]
    assert run["componentInputParameter"] == "pipelinechannel--run_name"
    gate_in = root_tasks(spec)["deploy-gate"]["inputs"]["parameters"]
    assert gate_in["footprint_iou_threshold"]["componentInputParameter"] == "footprint_iou_threshold"


def test_container_steps_use_service_images_and_commands(spec):
    ex = spec["deploymentSpec"]["executors"]
    for step in STEPS:
        c = ex[f"exec-{step.name}"]["container"]
        assert c["image"].endswith(f"/{step.service}:m3")
        assert c["command"] == step.command
        # collect and infer override the entrypoint with a shell and take their paths positionally, so they
        # carry no --data-dir flag; every other step passes one.
        if step.name not in ("collect", "infer"):
            assert "--data-dir" in c["args"]
    collect = ex["exec-collect"]["container"]["command"][2]
    assert "scrape --sources buildings" in collect
    # against the constant, not a literal: a change of default should not need a test edit to stay honest
    assert ex["exec-train"]["container"]["resources"]["accelerator"]["resourceType"] == DEFAULT_ACCELERATOR
    assert ex["exec-deploy-gate"]["container"]["image"].endswith("/ml-workflow:m3")


def test_default_registry_is_the_projects_regional_repo(spec):
    """The default registry host is what a plain `ml-workflow compile` bakes in, so it must be the repo the
    images are actually pushed to. Nothing asserted this, so pointing it at the wrong host was invisible."""
    assert DEFAULT_REGISTRY.startswith("us-central1-docker.pkg.dev/"), DEFAULT_REGISTRY
    for ex_name, c in spec["deploymentSpec"]["executors"].items():
        assert c["container"]["image"].startswith(DEFAULT_REGISTRY + "/"), (ex_name, c["container"]["image"])


CURATED_DATASETS = {"v1", "train-v1", "spec-v3", "spec-v4", "spec-v5", "distill-r1"}


def test_default_dataset_version_does_not_clobber_a_curated_corpus():
    """preprocess WRITES processed/train/<dataset_version>/. If that name is a hand-built corpus, a run
    silently replaces it with whatever it just scraped -- which is how the 4280-row spec-v5 in the bucket
    got overwritten by a 5-building rebuild. The pipeline keeps its own namespace."""
    assert DEFAULT_PARAMS["dataset_version"] not in CURATED_DATASETS, DEFAULT_PARAMS["dataset_version"]


def test_default_data_dir_matches_the_bucket_layout(spec):
    """processed/ and models/ live under data/ in the bucket, which is also what vertex/submit_job.py passes.
    Dropping the /data suffix makes every step build a second tree at the bucket root."""
    assert DEFAULT_PARAMS["data_dir"].endswith("/data"), DEFAULT_PARAMS["data_dir"]


def test_preprocess_passes_n_procedural(spec):
    """data-builder's own --n default (1500, ~83 min of compiling on Vertex) is not capped by scrape_limit,
    so a smoke run needs this parameter to reach the preprocess container."""
    pre = spec["deploymentSpec"]["executors"]["exec-preprocess"]["container"]["args"]
    i = pre.index("--n")
    assert "n_procedural" in pre[i + 1], pre
    assert "n_procedural" in spec["root"]["inputDefinitions"]["parameters"]


def test_train_logs_wandb_offline(spec):
    """The pipeline passes no W&B key, and wandb.init raises without one (pipeline-smoke-3 died on it)."""
    env = spec["deploymentSpec"]["executors"]["exec-train"]["container"].get("env", [])
    assert {"name": "WANDB_MODE", "value": "offline"} in env, env


def test_collect_and_gate_are_not_cached(spec):
    tasks = root_tasks(spec)
    assert tasks["collect"]["cachingOptions"] == {}
    assert tasks["deploy-gate"]["cachingOptions"] == {}
    assert tasks["preprocess"]["cachingOptions"] == {"enableCache": True}


def test_cli_compile_registry_and_no_gpu(tmp_path):
    out = tmp_path / "p.yaml"
    assert main(["compile", "--out", str(out), "--registry", "europe-docker.pkg.dev/x/y", "--tag", "t1", "--no-gpu"]) == 0
    spec = yaml.safe_load(out.read_text())
    train = spec["deploymentSpec"]["executors"]["exec-train"]["container"]
    assert train["image"] == "europe-docker.pkg.dev/x/y/model-training:t1"
    assert "accelerator" not in train.get("resources", {})


def test_committed_spec_is_current(spec):
    """pipeline.yaml in git must match the code; re-run `ml-workflow compile` (make pipeline-compile) if not."""
    committed = yaml.safe_load(COMMITTED.read_text())
    for d in (committed, spec):
        d.pop("sdkVersion", None)
    assert committed == spec
