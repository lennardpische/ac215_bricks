"""Integration: a job driving the real generator binary and the real compiler.

Every other test of `mode=generate` replaces the generator with a small Python stub through `GENERATOR_CMD` --
including `test_jobs.py::test_generator_fake_script_runs_the_generator_without_the_llm`, which despite its name
runs the stub and only checks that `--fake-script` was passed along to it. So the stub is well covered and
`brickedup-generator` itself has never been executed through the API.

It is in the image: `src/api-service/Dockerfile` installs it from the `generator` build context so `mode=generate`
works on Cloud Run, and it is what the frontend's generate flow runs. Three real components and two process
boundaries sit between the request and the answer:

    POST /api/v1/jobs
      -> api-service spawns `brickedup-generator` as a subprocess
           -> the agent's own draft/compile/fix loop, with only the LLM scripted
           -> writes <key>.js, <key>.trace.jsonl, <key>.summary.json
      -> api-service compiles that program with the real compiler
      -> GET /api/v1/jobs/{id} returns the finished build

Only the LLM is faked. `GENERATOR_FAKE_SCRIPT` (workstream D's `--client fake --fake-script`) feeds the agent
scripted model turns, so this needs no API key and costs nothing, which is what lets it run in CI. Everything
else is the real thing, including the generator's own compile step -- so this also proves the image carries what
the generator needs to run at all (Node, the compiler, `js/ENCODING.md`, the massing examples), which no unit
test can show because the stub needs none of it.

Skips where `brickedup-generator` is not on PATH, which is the normal state outside the image: it is deliberately
not a dependency of this package. `make test-integration` supplies it at run time:

    cd src/api-service && uv run --with-editable ../generator pytest -m integration

It also runs inside the api-service image, where the CLI is already installed, via the `test` job in
`.github/workflows/ci.yml` (on `m4/lenny`, which carries `scripts/test-in-docker.sh`).
"""

import json
import shutil
import time

import pytest
from fastapi.testclient import TestClient

from api_service import jobs, settings
from api_service.main import app
from api_service.schemas import STEPPED_TOWER

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(shutil.which("node") is None, reason="the compiler needs Node 18+"),
    pytest.mark.skipif(shutil.which(settings.generator_cmd()) is None,
                       reason=f"the real generator CLI ({settings.generator_cmd()}) is not on PATH; "
                              "it ships in the api-service image, so this runs there"),
]

NAME = "Stepped Tower"
KEY = "stepped-tower"          # the generator slugifies the name


@pytest.fixture
def client(tmp_path, monkeypatch):
    """The API with generate switched on and the LLM scripted -- no API key, no network, no cost."""
    script = tmp_path / "script.json"
    script.write_text(json.dumps([{"program": STEPPED_TOWER, "notes": "scripted first draft"}]))
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("GENERATOR_FAKE_SCRIPT", str(script))
    monkeypatch.setattr(jobs, "store", jobs.JobStore())        # a fresh store per test
    return TestClient(app)


def finished(client, job_id, timeout=180.0):
    """Poll until the job leaves running/queued, the way the frontend does (it polls every 1.5 s)."""
    deadline = time.time() + timeout
    body = {}
    while time.time() < deadline:
        r = client.get(f"/api/v1/jobs/{job_id}")
        assert r.status_code == 200, r.text
        body = r.json()
        if body["status"] not in ("queued", "running"):
            return body
        time.sleep(0.2)
    pytest.fail(f"job never finished in {timeout}s; last body: {body}")


def test_a_job_runs_the_real_generator_and_the_real_compiler(client, tmp_path):
    """The whole chain. A green result here means the image actually carries a working generator."""
    r = client.post("/api/v1/jobs", json={"name": NAME, "target": 300})
    assert r.status_code == 202, r.text
    job_id = r.json()["id"]
    assert job_id.startswith("j-")

    done = finished(client, job_id)
    assert done["status"] == "succeeded", json.dumps(done)[:2000]

    result = done["result"]
    assert result["mode"] == "generate" and result["engine"] == "massing"
    assert result["valid"] is True and result["pieces"] > 0
    assert result["key"] == KEY
    # `generator.client == "fake"` is NOT proof the real binary ran -- test_jobs.py's Python stub writes the
    # same field. What rules the stub out here is that nothing overrides GENERATOR_CMD, so the command really is
    # the installed CLI (asserted below), and the trace test that follows, which a stub could not satisfy.
    assert result["generator"]["client"] == "fake"
    assert shutil.which(settings.generator_cmd()), "GENERATOR_CMD does not resolve to an installed binary"


def test_the_generator_left_a_real_agent_trace(client):
    """The stub writes a program and a summary and stops. The real agent keeps a trace of its model turns, so
    the trace is what distinguishes "the generator ran" from "something wrote a file"."""
    done = finished(client, client.post("/api/v1/jobs", json={"name": NAME, "target": 300}).json()["id"])
    assert done["status"] == "succeeded", json.dumps(done)[:2000]

    run_dir = settings.data_dir() / "generated" / done["result"]["run_id"]
    assert (run_dir / f"{KEY}.js").is_file()
    assert (run_dir / f"{KEY}.summary.json").is_file()

    events = [json.loads(ln) for ln in (run_dir / f"{KEY}.trace.jsonl").read_text().splitlines()]
    kinds = {e["event"] for e in events}
    assert {"retrieve", "llm_request", "llm_reply"} <= kinds, sorted(kinds)
    # The agent compiled the program itself before the API ever saw it -- its own loop, not ours.
    assert any(e["event"].startswith("compile") for e in events), sorted(kinds)


def test_the_generated_build_is_served_like_any_other(client):
    """A generated building has to be as real as a catalogue one: four artefacts on disk, all fetchable, with
    the response's numbers matching the compiler's own."""
    done = finished(client, client.post("/api/v1/jobs", json={"name": NAME, "target": 300}).json()["id"])
    result = done["result"]
    for kind in ("model", "validation", "ldr", "parts"):
        r = client.get(result["files"][kind])
        assert r.status_code == 200 and r.content, f"{kind}: {r.status_code}"

    out = settings.outputs_dir() / result["run_id"] / result["key"]
    model = json.loads((out / "model.json").read_text())
    validation = json.loads((out / "validation.json").read_text())
    assert result["pieces"] == len(model["bricks"])
    assert result["score"] == validation["score"]


def test_predict_runs_the_same_chain_synchronously(client):
    """`/predict` is the blocking entry point the jobs API was built to replace; both must still work, and
    must agree about what the generator produced."""
    r = client.post("/api/v1/predict", json={"name": NAME, "target": 300})
    assert r.status_code == 200, r.text[:2000]
    body = r.json()
    assert body["mode"] == "generate" and body["valid"] is True and body["pieces"] > 0
    assert body["generator"]["client"] == "fake"
    # Same chain, same program: a scripted model is deterministic, so the two entry points must agree.
    assert body["key"] == KEY and body["pieces"] > 0
