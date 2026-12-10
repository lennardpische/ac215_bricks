"""POST/GET/DELETE /api/v1/jobs (docs/milestone4/GENERATE-JOBS.md), with fake generator executables and, where a
build has to finish, the real compiler."""

import os
import shutil
import stat
import sys
import time

import pytest
from fastapi.testclient import TestClient

from api_service import jobs
from api_service.main import app
from api_service.schemas import STEPPED_TOWER

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="the compiler needs Node 18+")

# Writes DIR/<key>.js and DIR/<key>.summary.json like workstream D's generator; records the flags it was given.
FAKE_GENERATOR = '''#!{python}
import json, os, sys, time
args = sys.argv[1:]
opt = {{args[i]: args[i + 1] for i in range(1, len(args) - 1, 2)}}
time.sleep({sleep})
out, key = opt["--out"], "stepped-tower"
open(os.path.join(out, key + ".js"), "w").write({program!r})
json.dump({{"key": key, "client": opt.get("--client"), "fake_script": opt.get("--fake-script")}},
          open(os.path.join(out, key + ".summary.json"), "w"))
'''


def make_exe(tmp_path, name, text):
    path = tmp_path / name
    path.write_text(text)
    path.chmod(path.stat().st_mode | stat.S_IEXEC)
    return path


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setattr(jobs, "store", jobs.JobStore())     # a fresh store per test
    return TestClient(app)


@pytest.fixture
def generator(tmp_path, monkeypatch):
    """Turns generate on with a fake generator; returns a function that rewrites it (sleep seconds, program)."""
    monkeypatch.setenv("ENABLE_GENERATE", "1")

    def use(sleep=0, program=STEPPED_TOWER, text=None):
        exe = make_exe(tmp_path, f"gen-{time.monotonic_ns()}", text or FAKE_GENERATOR.format(python=sys.executable, sleep=sleep, program=program))
        monkeypatch.setenv("GENERATOR_CMD", str(exe))
        return exe
    return use


def wait(client, job_id, until=jobs.FINAL, timeout=60):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        job = client.get(f"/api/v1/jobs/{job_id}").json()
        if job["status"] in until:
            return job
        time.sleep(0.1)
    raise AssertionError(f"job {job_id} still {job['status']} after {timeout} s")


# ---------------------------------------------------------------- errors that come back before the 202

def test_only_generate_runs_as_a_job(client):
    r = client.post("/api/v1/jobs", json={"building": "giza"})
    assert r.status_code == 422 and "mode=generate" in r.json()["detail"]


def test_invalid_body_is_422(client):
    assert client.post("/api/v1/jobs", json={"name": "x", "engine": "lego"}).status_code == 422


def test_generate_off_is_501_with_the_models_reason(client, monkeypatch):
    monkeypatch.delenv("ENABLE_GENERATE", raising=False)
    r = client.post("/api/v1/jobs", json={"name": "Lowell House"})
    assert r.status_code == 501 and "ENABLE_GENERATE" in r.json()["detail"]


def test_missing_generator_cli_is_501(client, monkeypatch):
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("GENERATOR_CMD", "no-such-generator-cli")
    r = client.post("/api/v1/jobs", json={"name": "Lowell House"})
    assert r.status_code == 501 and "not installed" in r.json()["detail"]


def test_engine_missing_from_this_build_is_501(client, generator, monkeypatch):
    generator()
    monkeypatch.setattr(jobs.runner, "supports_engine", lambda engine: engine == "massing")
    r = client.post("/api/v1/jobs", json={"name": "Lowell House", "engine": "studio"})
    assert r.status_code == 501 and "studio" in r.json()["detail"]


def test_unknown_job_is_404(client):
    assert client.get("/api/v1/jobs/j-000000000000").status_code == 404
    assert client.delete("/api/v1/jobs/j-000000000000").status_code == 404


# ---------------------------------------------------------------- the job lifecycle

@needs_node
def test_job_runs_generator_then_compiler_and_returns_the_predict_body(client, generator):
    generator()
    r = client.post("/api/v1/jobs", json={"mode": "generate", "name": "Stepped Tower", "target": 300})
    assert r.status_code == 202, r.text
    job = r.json()
    assert job["id"].startswith("j-") and r.headers["location"] == f"/api/v1/jobs/{job['id']}"
    assert job["status"] in ("queued", "running") and job["request"]["name"] == "Stepped Tower"
    done = wait(client, job["id"])
    assert done["status"] == "succeeded", done
    assert done["stage"] is None and done["error"] is None and done["elapsed_s"] >= 0
    result = done["result"]
    assert result["mode"] == "generate" and result["valid"] is True and result["pieces"] > 0
    assert result["run_id"].startswith("v1-massing-g-stepped-tower-") and "prism" in result["program_source"]
    assert set(result) >= {"files", "validation", "score", "generator", "compile_seconds"}


def test_job_reports_the_generating_stage_while_the_generator_runs(client, generator):
    generator(sleep=30)
    job = client.post("/api/v1/jobs", json={"name": "Slow Tower"}).json()
    running = wait(client, job["id"], until=("running",))
    assert running["stage"] == "generating" and running["message"]
    client.delete(f"/api/v1/jobs/{job['id']}")


def test_generator_failure_ends_failed_with_502(client, generator, tmp_path):
    generator(text=f"#!{sys.executable}\nimport sys; print('boom'); sys.exit(3)\n")
    job = client.post("/api/v1/jobs", json={"name": "Anything"}).json()
    done = wait(client, job["id"])
    assert done["status"] == "failed" and done["result"] is None
    assert done["error"]["status"] == 502 and "exited with 3" in done["error"]["detail"]["error"]


def test_generator_timeout_ends_failed_with_504(client, generator, monkeypatch):
    generator(sleep=30)
    monkeypatch.setenv("GENERATOR_TIMEOUT", "1")
    done = wait(client, client.post("/api/v1/jobs", json={"name": "Slow"}).json()["id"])
    assert done["status"] == "failed" and done["error"]["status"] == 504


@needs_node
def test_a_program_that_does_not_compile_ends_failed_with_502(client, generator):
    generator(program="module.exports = () => { throw new Error('nope'); };")
    done = wait(client, client.post("/api/v1/jobs", json={"name": "Broken"}).json()["id"])
    assert done["status"] == "failed" and done["error"]["status"] == 502


def test_cancel_kills_the_running_generator(client, generator):
    generator(sleep=60)
    job = client.post("/api/v1/jobs", json={"name": "Slow"}).json()
    wait(client, job["id"], until=("running",))
    for _ in range(50):                             # wait until the worker has started the subprocess
        proc = jobs.store._local[job["id"]].proc
        if proc is not None:
            break
        time.sleep(0.05)
    started = time.monotonic()
    assert client.delete(f"/api/v1/jobs/{job['id']}").status_code == 200
    done = wait(client, job["id"], timeout=10)
    assert done["status"] == "cancelled" and time.monotonic() - started < 10
    assert proc.poll() is not None                  # the generator process is gone
    assert client.delete(f"/api/v1/jobs/{job['id']}").status_code == 409


def test_jobs_past_the_running_limit_wait_queued_and_can_be_cancelled(client, generator, monkeypatch):
    monkeypatch.setenv("JOBS_MAX_RUNNING", "1")
    generator(sleep=60)
    first = client.post("/api/v1/jobs", json={"name": "One"}).json()
    second = client.post("/api/v1/jobs", json={"name": "Two"}).json()
    wait(client, first["id"], until=("running",))
    assert client.get(f"/api/v1/jobs/{second['id']}").json()["status"] == "queued"
    assert client.delete(f"/api/v1/jobs/{second['id']}").json()["status"] == "cancelled"
    client.delete(f"/api/v1/jobs/{first['id']}")
    assert wait(client, first["id"])["status"] == "cancelled"


def test_too_many_jobs_is_429(client, generator, monkeypatch):
    monkeypatch.setenv("JOBS_MAX_RUNNING", "1")
    monkeypatch.setenv("JOBS_MAX_QUEUED", "0")
    generator(sleep=60)
    first = client.post("/api/v1/jobs", json={"name": "One"}).json()
    r = client.post("/api/v1/jobs", json={"name": "Two"})
    assert r.status_code == 429
    client.delete(f"/api/v1/jobs/{first['id']}")


def test_finished_jobs_are_forgotten_after_the_ttl(client, generator, monkeypatch):
    generator(text=f"#!{sys.executable}\nimport sys; sys.exit(1)\n")
    job = client.post("/api/v1/jobs", json={"name": "Short-lived"}).json()
    wait(client, job["id"])
    monkeypatch.setenv("JOBS_TTL_S", "0")
    assert client.get(f"/api/v1/jobs/{job['id']}").status_code == 404


@needs_node
def test_generator_fake_script_runs_the_generator_without_the_llm(client, generator, monkeypatch, tmp_path):
    generator()
    script = tmp_path / "script.json"
    script.write_text("[]")
    monkeypatch.setenv("GENERATOR_FAKE_SCRIPT", str(script))
    done = wait(client, client.post("/api/v1/jobs", json={"name": "Stepped Tower", "target": 300}).json()["id"])
    assert done["status"] == "succeeded", done
    assert done["result"]["generator"]["client"] == "fake" and done["result"]["generator"]["fake_script"] == str(script)


def test_job_metrics_are_exported(client, generator):
    generator(text=f"#!{sys.executable}\nimport sys; sys.exit(1)\n")
    wait(client, client.post("/api/v1/jobs", json={"name": "Metric"}).json()["id"])
    text = client.get("/metrics").text
    assert 'brickedup_jobs_total{engine="massing",status="failed"}' in text


# ---------------------------------------------------------------- root and CORS

def test_root_points_to_the_docs_and_the_frontend(client):
    body = client.get("/").json()
    assert body["docs"] == "/docs" and body["health"] == "/health" and body["frontend"]


def test_root_shows_a_browser_the_work_in_progress_page(client):
    r = client.get("/", headers={"Accept": "text/html,application/xhtml+xml"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    assert "Work in progress" in r.text and 'href="/docs"' in r.text


def test_browser_may_cancel_from_the_frontend_origin(client):
    r = client.options("/api/v1/jobs/j-1", headers={"Origin": os.environ.get("ALLOWED_ORIGINS", "http://localhost:3000").split(",")[0],
                                                   "Access-Control-Request-Method": "DELETE"})
    assert r.status_code == 200 and "DELETE" in r.headers["access-control-allow-methods"]


def test_m2_routes_answer_but_are_hidden_from_the_docs(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert not {"/api/buildings", "/api/generate", "/api/runs"} & set(paths)
    assert client.get("/api/buildings").status_code == 200


def test_openapi_documents_the_jobs_routes(client):
    paths = client.get("/openapi.json").json()["paths"]
    assert {"post"} <= set(paths["/api/v1/jobs"]) and {"get", "delete"} <= set(paths["/api/v1/jobs/{job_id}"])
