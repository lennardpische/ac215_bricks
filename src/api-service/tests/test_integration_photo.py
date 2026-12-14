"""Integration: a visitor's photo through the API, the real generator CLI (the designer agent) and the real compiler.

The photo feature crosses two process boundaries, and its unit tests stop at each one:

    POST /api/v1/jobs {"name", "engine": "studio", "photo": "data:image/jpeg;base64,..."}
      -> api-service decodes the photo, writes it to the run folder, spawns `generator generate ... --photo <file>`
           -> the designer agent reads the file as an image and counts it in its task message
           -> writes <key>.js, <key>.trace.jsonl, <key>.summary.json
      -> api-service deletes the photo (`finally`), compiles the program with the studio engine
      -> GET /api/v1/jobs/{id} returns the build; the photo is in neither the job nor the result

`test_v1.py` checks the API half with a Python stub in place of the generator; `test_designer.py` calls
`designer.generate()` in-process with a photo path, and the same file checks that the client sends an image before
the text. Nothing ran the two together, so a mismatch in how the file is handed over (the flag name, the
file being deleted before the agent read it) would pass both.

What they do not show: that the picture arrives intact. The generator only looks at the first bytes, so a photo
with the right header and a damaged body would pass every test here.

What these tests can see of the agent is its trace: `user_photos` is the number of files it loaded as images
before it sent the task. The picture itself is not in the trace, by design.

Only the LLM is scripted (`GENERATOR_FAKE_SCRIPT`), as in test_integration_generate.py: no API key, no network.
Skips where the generator CLI (`generator`, or $GENERATOR_CMD) is not on PATH; `make test-integration` supplies it,
and the api-service image has it installed.
"""

import base64
import json
import shutil
import time

import pytest
from fastapi.testclient import TestClient

from api_service import jobs, predict, settings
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
# Both sides look at the first bytes, not the picture: the API checks them against the declared type, the generator
# only asks whether they are any image it knows. A JPEG header and a recognisable tail are enough to be a photo.
JPEG = b"\xff\xd8\xff\xe0" + b"visitor-photo-bytes-" * 12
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


def files_holding_the_photo():
    """Every file under DATA_DIR that contains the photo, as bytes or as base64, whatever it is called."""
    encoded = PHOTO.split(",", 1)[1].encode()
    return sorted(str(p) for p in settings.data_dir().rglob("*")
                  if p.is_file() and p.name != "script.json" and (JPEG in (data := p.read_bytes()) or encoded in data))


def task_of(run_id):
    return next(e for e in trace_of(run_id) if e["event"] == "llm_request" and e.get("kind") == "task")


def only_run():
    run_dirs = list((settings.data_dir() / "generated").iterdir())
    assert len(run_dirs) == 1, run_dirs
    return run_dirs[0].name


def test_a_photo_is_loaded_by_the_real_designer_and_the_build_succeeds(client):
    r = client.post("/api/v1/jobs", json={"name": NAME, "engine": "studio", "photo": PHOTO})
    assert r.status_code == 202, r.text
    done = finished(client, r.json()["id"])
    assert done["status"] == "succeeded", json.dumps(done)[:2000]

    result = done["result"]
    assert result["mode"] == "generate" and result["engine"] == "studio" and result["key"] == KEY
    assert result["valid"] is True and result["pieces"] > 0
    assert result["generator"]["agent"] == "designer"

    # The agent itself says what it got: one file that loaded as an image, and a task written around it.
    task = task_of(result["run_id"])
    assert task["user_photos"] == 1
    assert "The visitor's photo" in task["text"] and "Start with the visitor's photo" in task["text"]


def test_without_a_photo_the_designer_is_told_to_find_its_own(client):
    """The control: the same run with no photo, so the test above cannot pass for a reason other than the photo."""
    done = finished(client, client.post("/api/v1/jobs", json={"name": NAME, "engine": "studio"}).json()["id"])
    assert done["status"] == "succeeded", json.dumps(done)[:2000]
    task = task_of(done["result"]["run_id"])
    assert task["user_photos"] == 0
    assert "The visitor's photo" not in task["text"] and "Start by finding photos." in task["text"]


def test_the_photo_is_deleted_and_never_stored_with_the_job(client):
    job_id = client.post("/api/v1/jobs", json={"name": NAME, "engine": "studio", "photo": PHOTO}).json()["id"]
    done = finished(client, job_id)
    assert done["status"] == "succeeded", json.dumps(done)[:2000]

    # Written for the run, gone after it: no file under DATA_DIR holds the picture, under any name. That covers
    # the run folder, the agent's trace and summary, and the compiled outputs.
    assert files_holding_the_photo() == []
    run_dir = settings.data_dir() / "generated" / done["result"]["run_id"]
    assert (run_dir / f"{KEY}.js").is_file()           # the run folder is still there; only the photo is gone
    assert task_of(done["result"]["run_id"])["user_photos"] == 1     # and the agent did have it while it ran

    encoded = PHOTO.split(",", 1)[1]
    assert encoded not in json.dumps(done)             # not in the job the browser polls
    record = jobs.store.backend.get(job_id)            # nor in the record the store keeps (not the route's view of it)
    assert record is not None and encoded not in json.dumps(record, default=str)
    assert "photo" not in record["request"] and record["request"]["name"] == NAME


def test_the_photo_is_deleted_when_the_generator_fails(tmp_path, monkeypatch):
    """Not only on the happy path: a run that writes no program exits non-zero, the job fails, the photo still goes."""
    client = make_client(tmp_path, monkeypatch, [{"text": "I cannot build this."}])
    job_id = client.post("/api/v1/jobs", json={"name": NAME, "engine": "studio", "photo": PHOTO}).json()["id"]
    done = finished(client, job_id)
    assert done["status"] == "failed", json.dumps(done)[:2000]
    assert done["error"]["status"] == 502
    assert "generator exited with 1" in done["error"]["detail"]["error"]
    assert files_holding_the_photo() == []
    # The generator did run and did get the photo, so this is its failure and not a refused request.
    assert task_of(only_run())["user_photos"] == 1


def test_the_photo_is_deleted_when_the_generator_times_out(client, monkeypatch):
    """The path the `finally` in run_generator is for: the generator is killed, an exception leaves the call, and the
    photo must not be left behind in a run folder nobody will look at again."""
    monkeypatch.setenv("GENERATOR_TIMEOUT", "0.01")      # the CLI is killed before it can do anything
    job_id = client.post("/api/v1/jobs", json={"name": NAME, "engine": "studio", "photo": PHOTO}).json()["id"]
    done = finished(client, job_id)
    assert done["status"] == "failed", json.dumps(done)[:2000]
    assert done["error"]["status"] == 504 and "timed out" in json.dumps(done["error"])
    only_run()                                           # the run folder was made; run_generator writes the photo into it before it starts the CLI
    assert files_holding_the_photo() == []


def test_the_real_generator_refuses_a_file_that_is_not_an_image(client, monkeypatch):
    """The generator's own check, on its side of the process boundary. The API's validator would never let these
    bytes through, so the second decode (the one that writes the file) is made to hand over something that is not an
    image: the CLI must refuse it, the job must fail as an upstream error, and the file must still be deleted."""
    not_an_image = b"this is not a picture, whatever the request said. " * 4
    monkeypatch.setattr(predict, "decode_photo", lambda _url: ("image/jpeg", not_an_image))
    job_id = client.post("/api/v1/jobs", json={"name": NAME, "engine": "studio", "photo": PHOTO}).json()["id"]
    done = finished(client, job_id)
    assert done["status"] == "failed", json.dumps(done)[:2000]
    assert done["error"]["status"] == 502
    assert "generator exited with 2" in done["error"]["detail"]["error"]
    assert "not a JPEG, PNG, GIF or WebP image" in done["error"]["detail"]["log"]
    run_dir = settings.data_dir() / "generated" / only_run()
    assert not list(run_dir.glob("*.js"))                # it stopped before the agent wrote a program
    assert [str(p) for p in settings.data_dir().rglob("*") if p.is_file() and not_an_image in p.read_bytes()] == []


def test_the_api_refuses_a_mistyped_photo_before_it_spawns_anything(client):
    """The API's check comes first: a PNG header declared as a JPEG is a 422, and no run folder is ever made."""
    png_as_jpeg = "data:image/jpeg;base64," + base64.b64encode(b"\x89PNG\r\n\x1a\n" + b"\x00" * 64).decode()
    r = client.post("/api/v1/jobs", json={"name": NAME, "engine": "studio", "photo": png_as_jpeg})
    assert r.status_code == 422, r.text
    assert "not that kind of image" in r.text
    assert not (settings.data_dir() / "generated").exists()        # nothing was written, nothing was spawned
