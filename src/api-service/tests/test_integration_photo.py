"""Integration: a visitor's photo through the API, the real generator binary (the designer agent) and the real compiler.

The photo feature crosses two process boundaries, and its unit tests stop at each one:

    POST /api/v1/jobs {"name", "engine": "studio", "photo": "data:image/jpeg;base64,..."}
      -> api-service decodes the photo, writes it to the run folder, spawns `brickedup-generator ... --photo <file>`
           -> the designer agent loads the file and puts the image first in its task message
           -> writes <key>.js, <key>.trace.jsonl, <key>.summary.json
      -> api-service deletes the photo (`finally`), compiles the program with the studio engine
      -> GET /api/v1/jobs/{id} returns the build; the photo is in neither the job nor the result

`test_v1.py` checks the API half with a Python stub in place of the generator; `test_designer.py` calls
`designer.generate()` in-process with a photo path. Nothing ran the two together, so a mismatch in how the file is
handed over (the flag name, the extension, the file being deleted before the agent read it) would pass both.

Only the LLM is scripted (`GENERATOR_FAKE_SCRIPT`), as in test_integration_generate.py: no API key, no network.
Skips where `brickedup-generator` is not on PATH; `make test-integration` supplies it, and the api-service image
has it installed.
"""

import base64
import json
import shutil
import time

import pytest
from fastapi.testclient import TestClient

from api_service import jobs, settings
from api_service.main import app

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(shutil.which("node") is None, reason="the compiler needs Node 18+"),
    pytest.mark.skipif(shutil.which(settings.generator_cmd()) is None,
                       reason=f"the real generator CLI ({settings.generator_cmd()}) is not on PATH; "
                              "it ships in the api-service image, so this runs there"),
]

NAME = "Tower"
KEY = "tower"
# A small Brick Studio program (the one the designer's own tests use): a base, a body and a gable roof.
PROGRAM = """module.exports = { key: 'tower', title: 'Tower', design(B, Math) {
  B.base(16, 16, 'green');
  B.sub('Body', () => { B.box(4, 4, 8, 8, 0, 18, 'tan'); });
  B.sub('Roof', () => { B.gable(4, 4, 8, 8, 18, 'darkred', { axis: 'x' }); });
} };
"""
# What the designer's model does in a run that works: write the program, then stop.
BUILDS = [{"tool": "write_program", "input": {"program": PROGRAM, "notes": "from the visitor's photo"}},
          {"tool": "finish", "input": {"summary": "a small tower"}}]
# The API and the generator both check the first bytes, not the picture: a JPEG header is enough to be a photo.
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 256
PHOTO = "data:image/jpeg;base64," + base64.b64encode(JPEG).decode()


def make_client(tmp_path, monkeypatch, script):
    path = tmp_path / "script.json"
    path.write_text(json.dumps(script))
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("GENERATOR_FAKE_SCRIPT", str(path))
    monkeypatch.setattr(jobs, "store", jobs.JobStore())        # a fresh store per test
    return TestClient(app)


@pytest.fixture
def client(tmp_path, monkeypatch):
    return make_client(tmp_path, monkeypatch, BUILDS)


def finished(client, job_id, timeout=180.0):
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


def trace_of(run_id):
    path = settings.data_dir() / "generated" / run_id / f"{KEY}.trace.jsonl"
    return [json.loads(line) for line in path.read_text().splitlines()]


def photos_on_disk():
    return sorted(str(p) for p in settings.data_dir().rglob("photo.*"))


def test_a_photo_reaches_the_real_designer_and_the_build_succeeds(client):
    r = client.post("/api/v1/jobs", json={"name": NAME, "engine": "studio", "photo": PHOTO})
    assert r.status_code == 202, r.text
    done = finished(client, r.json()["id"])
    assert done["status"] == "succeeded", json.dumps(done)[:2000]

    result = done["result"]
    assert result["mode"] == "generate" and result["engine"] == "studio" and result["key"] == KEY
    assert result["valid"] is True and result["pieces"] > 0
    assert result["generator"]["agent"] == "designer"

    # The agent itself says what it was sent: one photo, in the task message, before it wrote anything.
    events = trace_of(result["run_id"])
    task = next(e for e in events if e["event"] == "llm_request" and e.get("kind") == "task")
    assert task["user_photos"] == 1
    assert "The visitor's photo" in task["text"] and "Start with the visitor's photo" in task["text"]
    assert events.index(task) < next(i for i, e in enumerate(events) if e["event"] == "compile")


def test_without_a_photo_the_designer_is_told_to_find_its_own(client):
    """The control: the same run with no photo, so the test above cannot pass for a reason other than the photo."""
    done = finished(client, client.post("/api/v1/jobs", json={"name": NAME, "engine": "studio"}).json()["id"])
    assert done["status"] == "succeeded", json.dumps(done)[:2000]
    task = next(e for e in trace_of(done["result"]["run_id"]) if e["event"] == "llm_request" and e.get("kind") == "task")
    assert task["user_photos"] == 0
    assert "The visitor's photo" not in task["text"] and "Start by finding photos." in task["text"]


def test_the_photo_is_deleted_and_never_stored_with_the_job(client):
    job_id = client.post("/api/v1/jobs", json={"name": NAME, "engine": "studio", "photo": PHOTO}).json()["id"]
    done = finished(client, job_id)
    assert done["status"] == "succeeded", json.dumps(done)[:2000]

    assert photos_on_disk() == []                      # written for the run, gone after it
    run_dir = settings.data_dir() / "generated" / done["result"]["run_id"]
    assert (run_dir / f"{KEY}.js").is_file()           # the run folder is still there; only the photo is gone

    encoded = PHOTO.split(",", 1)[1]
    assert encoded not in json.dumps(done)             # not in the job the browser polls
    assert encoded not in json.dumps(jobs.store.get(job_id))      # nor in the record the API keeps
    assert "photo" not in jobs.store.get(job_id)["request"]
    # The agent's trace keeps the count, not the picture.
    assert encoded not in (run_dir / f"{KEY}.trace.jsonl").read_text()


def test_the_photo_is_deleted_when_the_generator_fails(tmp_path, monkeypatch):
    """`finally`, not the happy path: a run that writes no program fails the job, and the photo still goes."""
    client = make_client(tmp_path, monkeypatch, [{"text": "I cannot build this."}])
    job_id = client.post("/api/v1/jobs", json={"name": NAME, "engine": "studio", "photo": PHOTO}).json()["id"]
    done = finished(client, job_id)
    assert done["status"] == "failed", json.dumps(done)[:2000]
    assert done["error"]["status"] == 502
    assert photos_on_disk() == []
    # The generator did run and did get the photo, so this is its failure and not a refused request.
    run_dirs = list((settings.data_dir() / "generated").iterdir())
    assert len(run_dirs) == 1
    task = next(e for e in trace_of(run_dirs[0].name) if e["event"] == "llm_request" and e.get("kind") == "task")
    assert task["user_photos"] == 1


def test_the_real_generator_refuses_a_file_that_is_not_an_image(client):
    """The API checks the bytes against the declared type, and the generator checks them again on its side of the
    process boundary. A PNG header declared as a JPEG must not get as far as a subprocess."""
    png_as_jpeg = "data:image/jpeg;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64).decode()
    r = client.post("/api/v1/jobs", json={"name": NAME, "engine": "studio", "photo": png_as_jpeg})
    assert r.status_code == 422, r.text
    assert "not that kind of image" in r.text
    assert photos_on_disk() == []
    assert not (settings.data_dir() / "generated").exists()        # nothing was spawned
