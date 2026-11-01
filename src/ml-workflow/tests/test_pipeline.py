"""The pipeline compiles, and the compiled DAG has the expected tasks, order, images and gate."""

from pathlib import Path

import pytest
import yaml

from ml_workflow.cli import main
from ml_workflow.pipeline import compile_pipeline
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


def test_dag_tasks_and_dependencies(spec):
    tasks = root_tasks(spec)
    assert set(tasks) == {"collect", "preprocess", "train", "evaluate", "deploy-gate", "condition-1"}
    deps = {name: sorted(t.get("dependentTasks", [])) for name, t in tasks.items()}
    assert deps == {
        "collect": [],
        "preprocess": ["collect"],
        "train": ["preprocess"],
        "evaluate": ["train"],
        "deploy-gate": ["evaluate"],
        "condition-1": ["deploy-gate"],
    }


def test_gate_condition_wraps_mark_candidate(spec):
    cond = root_tasks(spec)["condition-1"]
    assert cond["taskInfo"]["name"] == "validity-gate"
    assert "deploy-gate-passed" in cond["triggerPolicy"]["condition"]
    assert cond["triggerPolicy"]["condition"].strip().endswith("== true")
    inner = spec["components"]["comp-condition-1"]["dag"]["tasks"]
    assert list(inner) == ["mark-candidate"]
    rate = inner["mark-candidate"]["inputs"]["parameters"]["validity_rate"]
    assert rate["componentInputParameter"] == "pipelinechannel--deploy-gate-validity_rate"


def test_container_steps_use_service_images_and_commands(spec):
    ex = spec["deploymentSpec"]["executors"]
    for step in STEPS:
        c = ex[f"exec-{step.name}"]["container"]
        assert c["image"].endswith(f"/{step.service}:m3")
        assert c["command"] == step.command
        assert "--data-dir" in c["args"]
    collect = ex["exec-collect"]["container"]["args"]
    assert collect[collect.index("--sources") + 1] == "buildings"
    assert ex["exec-train"]["container"]["resources"]["accelerator"]["resourceType"] == "NVIDIA_TESLA_T4"
    assert ex["exec-deploy-gate"]["container"]["image"].endswith("/ml-workflow:m3")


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
