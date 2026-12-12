import io
import json
import subprocess
from argparse import Namespace
from pathlib import Path

import pytest

from ml_workflow import cli
from ml_workflow.local import run_local, step_command, topo_order
from ml_workflow.steps import DEFAULT_PARAMS, STEPS, Step


def fake_repo(tmp_path: Path) -> Path:
    (tmp_path / "src").mkdir()
    (tmp_path / "docker-compose.yml").write_text("services: {}\n")
    return tmp_path


def test_topo_order_and_errors():
    assert [s.name for s in topo_order(list(reversed(STEPS)))] == ["collect", "preprocess", "train", "infer", "evaluate"]
    with pytest.raises(ValueError):
        topo_order([Step("a", "x", ["x"], [], after=["b"]), Step("b", "x", ["x"], [], after=["a"])])
    with pytest.raises(ValueError):
        topo_order([Step("a", "x", ["x"], [], after=["missing"])])


def test_compose_command(tmp_path):
    cmd = step_command(STEPS[2], {**DEFAULT_PARAMS, "data_dir": "/data"}, "compose", tmp_path)
    assert cmd[:7] == ["docker", "compose", "run", "--rm", "--entrypoint", "trainer", "model-training"]
    assert cmd[cmd.index("--run-name") + 1] == "lora-v1"


def test_dry_run_runs_nothing(tmp_path):
    out = io.StringIO()
    calls = []
    rc = run_local(dry_run=True, repo=fake_repo(tmp_path), out=out, runner=lambda *a, **k: calls.append(a))
    assert rc == 0 and calls == []
    log = out.getvalue()
    assert log.count("$ docker compose run") == 5
    steps = [line.split()[3] for line in log.splitlines() if " step " in line]
    assert steps == ["collect", "preprocess", "train", "infer", "evaluate"]


def runner_writing_eval(repo: Path, rate: float, fail_at: str | None = None):
    calls = []

    def run(cmd, cwd=None):
        calls.append(cmd)
        if fail_at and fail_at in cmd:
            return subprocess.CompletedProcess(cmd, 2)
        if "model-evaluation" in cmd:
            d = repo / "data" / "models" / "lora-v1"
            (d / "adapter").mkdir(parents=True, exist_ok=True)   # what train would have written
            (d / "eval.json").write_text(json.dumps({"validity_rate": rate, "mean_footprint_iou": 0.8}))
        return subprocess.CompletedProcess(cmd, 0)

    return run, calls


@pytest.mark.parametrize("rate,promoted", [(0.9, True), (0.5, False)])
def test_full_local_run_and_gate(tmp_path, rate, promoted):
    repo = fake_repo(tmp_path)
    run, calls = runner_writing_eval(repo, rate)
    out = io.StringIO()
    assert run_local(repo=repo, out=out, runner=run) == 0
    assert len(calls) == 5
    assert (repo / "data" / "models" / "production" / "promoted.json").exists() is promoted
    assert ("PASSED" if promoted else "FAILED") in out.getvalue()


def test_failure_stops_the_run(tmp_path):
    repo = fake_repo(tmp_path)
    run, calls = runner_writing_eval(repo, 0.9, fail_at="data-builder")
    assert run_local(repo=repo, out=io.StringIO(), runner=run) == 2
    assert len(calls) == 2  # collect, then the failing preprocess; train never starts
    assert not (repo / "data" / "models").exists()


def test_uv_mode_uses_host_data_dir(tmp_path):
    repo = fake_repo(tmp_path)
    out = io.StringIO()
    run_local(mode="uv", dry_run=True, repo=repo, out=out)
    assert f"--data-dir {repo / 'data'}" in out.getvalue()
    assert f"uv run --directory {repo / 'src' / 'data-collector'} sh -c" in out.getvalue()


@pytest.mark.parametrize("manifest,buildings,scrapes", [
    ('{"sources": {"buildings": {"status": "ok"}}}', "{}\n", False),     # complete: reused (new-data trigger)
    ('{"sources": {"buildings": {"status": "failed"}}}', "{}\n", True),  # a failed scrape is not a snapshot
    (None, "{}\n", True),                                               # half-written: no manifest yet
    ('{"sources": {"buildings": {"status": "ok"}}}', "", True),         # empty buildings file
    (None, None, True),                                                 # new snapshot id: scrape
])
def test_collect_reuses_a_complete_snapshot(tmp_path, manifest, buildings, scrapes):
    """Runs collect's real shell command, with a fake data-collector on PATH that records its arguments."""
    bin_dir, snap = tmp_path / "bin", tmp_path / "data" / "raw" / "s1"
    bin_dir.mkdir()
    (bin_dir / "data-collector").write_text(f'#!/bin/sh\necho "$@" > {tmp_path}/scraped\n')
    (bin_dir / "data-collector").chmod(0o755)
    if buildings is not None:
        (snap / "buildings").mkdir(parents=True)
        (snap / "buildings" / "buildings.jsonl").write_text(buildings)
    if manifest is not None:
        snap.mkdir(parents=True, exist_ok=True)
        (snap / "manifest.json").write_text(json.dumps(json.loads(manifest), indent=2))
    collect = STEPS[0]
    args = [str(a) for a in collect.render({"data_dir": str(tmp_path / "data"), "snapshot_id": "s1", "scrape_limit": 7})]
    env = {"PATH": f"{bin_dir}:/usr/bin:/bin"}
    subprocess.run([*collect.command, *args], check=True, env=env, capture_output=True)
    scraped = tmp_path / "scraped"
    assert scraped.exists() is scrapes
    if scrapes:
        assert scraped.read_text().split() == ["--data-dir", str(tmp_path / "data"), "scrape", "--sources", "buildings",
                                               "--snapshot-id", "s1", "--limit", "7"]


def test_parse_params_types():
    p = cli.parse_params(["max_steps=10", "validity_threshold=0.5", "run_name=x"])
    assert p == {"max_steps": 10, "validity_threshold": 0.5, "run_name": "x"}
    with pytest.raises(SystemExit):
        cli.parse_params(["nope=1"])


class FakeAiplatform:
    def __init__(self):
        self.inits, self.jobs = [], []
        outer = self

        class PipelineJob:
            def __init__(self, **kw):
                self.kw, self.submitted, self.schedule = kw, None, None
                outer.jobs.append(self)

            def submit(self, service_account=None):
                self.submitted = ("submit", service_account)

            def run(self, service_account=None):
                self.submitted = ("run", service_account)

            def create_schedule(self, **kw):
                self.schedule = kw
                return "schedule-1"

        self.PipelineJob = PipelineJob

    def init(self, **kw):
        self.inits.append(kw)


def run_args(tmp_path, **over):
    spec = tmp_path / "pipeline.yaml"
    spec.write_text("x: 1\n")
    a = dict(project="p", region="us-central1", pipeline_root="gs://b/pipelines", spec=spec, service_account="sa@x",
             param=["run_name=r2"], no_cache=False, wait=False, schedule=None)
    a.update(over)
    return Namespace(**a)


def test_run_submits_pipeline_job(tmp_path):
    ai = FakeAiplatform()
    assert cli.cmd_run(run_args(tmp_path), aiplatform=ai) == 0
    assert ai.inits == [{"project": "p", "location": "us-central1", "staging_bucket": "gs://b"}]
    job = ai.jobs[0]
    assert job.kw["pipeline_root"] == "gs://b/pipelines"
    assert job.kw["parameter_values"] == {"run_name": "r2"}
    assert job.submitted == ("submit", "sa@x")
    assert job.kw["enable_caching"] is None  # per-task caching applies; True would cache collect too


def test_run_no_cache_disables_every_task(tmp_path):
    ai = FakeAiplatform()
    assert cli.cmd_run(run_args(tmp_path, no_cache=True), aiplatform=ai) == 0
    assert ai.jobs[0].kw["enable_caching"] is False


def test_run_schedule(tmp_path):
    ai = FakeAiplatform()
    cli.cmd_run(run_args(tmp_path, schedule="0 6 * * 1"), aiplatform=ai)
    assert ai.jobs[0].schedule["cron"] == "0 6 * * 1" and ai.jobs[0].submitted is None
