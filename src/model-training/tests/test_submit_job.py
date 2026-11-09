"""Tests for vertex/submit_job.py build_job_spec().

build_job_spec() is a pure function of (args, env): it does no I/O and needs no GCP, so the whole
job spec is checkable offline. The two defaults asserted here (the image tag and the W&B fallback)
both failed silently during the first real Vertex runs on 2026-11-09; see vertex/EVIDENCE.md.
"""

import importlib.util
from argparse import Namespace
from pathlib import Path

import pytest

_SPEC = Path(__file__).resolve().parents[1] / "vertex" / "submit_job.py"
_mod_spec = importlib.util.spec_from_file_location("submit_job", _SPEC)
submit_job = importlib.util.module_from_spec(_mod_spec)
_mod_spec.loader.exec_module(submit_job)

ENV = {"GCP_PROJECT": "p", "GCP_REGION": "us-central1", "GCS_BUCKET": "b"}


def args(**kw):
    base = dict(machine="l4", dataset="spec-v5", run_name="r", config="configs/c.json",
                max_steps=None, extra=[])
    return Namespace(**{**base, **kw})


def container(spec):
    return spec["worker_pool_specs"][0]["container_spec"]


def envmap(spec):
    return {e["name"]: e["value"] for e in container(spec)["env"]}


# ---- image uri -------------------------------------------------------------

def test_image_uri_defaults_to_latest_tag():
    """The default tag is `latest`, NOT the tag Cloud Build pushes (`v1`).

    Vertex only discovers a missing image after ~15 min of GPU provisioning, so callers must set
    TRAINER_IMAGE_URI explicitly. This test pins the default so a change to it is deliberate.
    """
    spec = submit_job.build_job_spec(args(), ENV)
    assert container(spec)["image_uri"] == "us-central1-docker.pkg.dev/p/brickedup/trainer:latest"


def test_explicit_image_uri_wins():
    env = {**ENV, "TRAINER_IMAGE_URI": "us-central1-docker.pkg.dev/p/brickedup/trainer:v1"}
    assert container(submit_job.build_job_spec(args(), env))["image_uri"].endswith(":v1")


# ---- W&B -------------------------------------------------------------------

def test_wandb_key_is_forwarded_when_set():
    spec = submit_job.build_job_spec(args(), {**ENV, "WANDB_API_KEY": "k"})
    e = envmap(spec)
    assert e["WANDB_API_KEY"] == "k" and e["WANDB_PROJECT"] == "brickedup"
    assert "WANDB_MODE" not in e


def test_missing_wandb_key_falls_back_to_offline():
    """Without a key the job still runs, but logs offline and produces no dashboard.

    This is silent at submit time: the failure only shows up as a missing W&B run afterwards.
    """
    e = envmap(submit_job.build_job_spec(args(), ENV))
    assert e["WANDB_MODE"] == "offline" and "WANDB_API_KEY" not in e


# ---- machines --------------------------------------------------------------

@pytest.mark.parametrize("machine,mtype,accel", [
    ("l4", "g2-standard-8", "NVIDIA_L4"),
    ("a100", "a2-highgpu-1g", "NVIDIA_TESLA_A100"),
    ("t4", "n1-standard-8", "NVIDIA_TESLA_T4"),
])
def test_machine_spec(machine, mtype, accel):
    spec = submit_job.build_job_spec(args(machine=machine), ENV)
    ms = spec["worker_pool_specs"][0]["machine_spec"]
    assert ms["machine_type"] == mtype and ms["accelerator_type"] == accel
    assert ms["accelerator_count"] == 1


# ---- container args --------------------------------------------------------

def test_args_match_the_trainer_cli_contract():
    """Image entrypoint is `trainer`: --data-dir D train --dataset V --run-name R --config C."""
    a = container(submit_job.build_job_spec(args(), ENV))["args"]
    assert a[:3] == ["--data-dir", "/gcs/b/data", "train"]
    for flag, value in (("--dataset", "spec-v5"), ("--run-name", "r"), ("--config", "configs/c.json")):
        assert a[a.index(flag) + 1] == value
    assert "--max-steps" not in a


def test_max_steps_and_extra_are_appended():
    a = container(submit_job.build_job_spec(args(max_steps=30, extra=["--lora-r", "8"]), ENV))["args"]
    assert a[a.index("--max-steps") + 1] == "30"
    assert a[-2:] == ["--lora-r", "8"]


def test_data_dir_is_the_fuse_mount_and_matches_env():
    """Outputs land in the bucket because DATA_DIR points at the Cloud Storage FUSE mount."""
    spec = submit_job.build_job_spec(args(), ENV)
    assert envmap(spec)["DATA_DIR"] == "/gcs/b/data"
    assert container(spec)["args"][1] == envmap(spec)["DATA_DIR"]


def test_staging_bucket_defaults_under_the_data_bucket():
    assert submit_job.build_job_spec(args(), ENV)["staging_bucket"] == "gs://b/vertex-staging"
    env = {**ENV, "STAGING_BUCKET": "gs://other/stage"}
    assert submit_job.build_job_spec(args(), env)["staging_bucket"] == "gs://other/stage"


def test_display_name_and_service_account():
    env = {**ENV, "VERTEX_SERVICE_ACCOUNT": "sa@p.iam.gserviceaccount.com"}
    spec = submit_job.build_job_spec(args(), env)
    assert spec["display_name"] == "brickedup-train-r"
    assert spec["service_account"] == "sa@p.iam.gserviceaccount.com"
