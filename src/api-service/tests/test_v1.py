"""/api/v1: schema validation, the three modes, limits and error codes, against the real compiler."""

import json
import os
import shutil
import stat
import sys

import pytest
from fastapi.testclient import TestClient

from api_service import outputs, predict, runner
from api_service.main import app
from api_service.schemas import STEPPED_TOWER, PredictRequest

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="the compiler needs Node 18+")


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    return TestClient(app)


# ---------------------------------------------------------------- schema (no compiler needed)

@pytest.mark.parametrize("body, mode", [
    ({"building": "giza"}, "catalogue"),
    ({"program": "module.exports = {}"}, "program"),
    ({"name": "Lowell House"}, "generate"),
    ({"name": "Lowell House", "spec": {"height_m": 40}, "engine": "studio"}, "generate"),
])
def test_mode_is_inferred_from_the_inputs(body, mode):
    assert PredictRequest(**body).mode == mode


@pytest.mark.parametrize("body", [
    {},                                                         # nothing to build
    {"building": "giza", "program": "x"},                       # two inputs
    {"mode": "program", "building": "giza"},                    # mode without its input
    {"mode": "generate", "name": "x", "building": "giza"},
    {"building": "giza", "engine": "lego"},                     # unknown engine
    {"building": "giza", "target": 5},                          # under the compiler range
    {"building": "giza", "target": 50000},
    {"building": "giza", "version": "../x"},
    {"building": "giza", "colour": "red"},                      # unknown field
    {"building": "giza", "engine": "brickspec"},                # brickspec is generate-only
    {"name": "x", "agent": {"n": 4}},                           # agent options need engine=brickspec
    {"name": "x", "engine": "brickspec", "agent": {"n": 40}},   # over the sample cap
    {"name": "x", "engine": "brickspec", "agent": {"fallback": "gpt"}},
    {"name": "x", "engine": "brickspec", "agent": {"repair_rounds": 9}},
])
def test_bad_requests_are_422(client, body):
    r = client.post("/api/v1/predict", json=body)
    assert r.status_code == 422, r.text


def test_openapi_documents_v1(client):
    spec = client.get("/openapi.json").json()
    assert {"/api/v1/predict", "/api/v1/models", "/metrics", "/health"} <= set(spec["paths"])
    post = spec["paths"]["/api/v1/predict"]["post"]
    examples = post["requestBody"]["content"]["application/json"]["examples"]
    assert {"catalogue", "studio", "program", "generate"} <= set(examples)
    assert {"404", "413", "422", "501", "504"} <= set(post["responses"])
    assert "PredictResponse" in spec["components"]["schemas"]


# ---------------------------------------------------------------- the real compiler

@needs_node
def test_models_lists_programs_per_engine(client):
    body = client.get("/api/v1/models").json()
    massing = body["engines"]["massing"]
    assert massing["available"] is True
    assert {"cctv", "giza", "washington"} <= {p["key"] for p in massing["programs"]}
    assert set(body["engines"]) == {"massing", "studio"}
    assert body["modes"]["catalogue"] and body["modes"]["program"]
    assert body["limits"]["program_max_bytes"] == 200000


@needs_node
def test_predict_catalogue_massing_then_cached(client, tmp_path):
    r = client.post("/api/v1/predict", json={"building": "giza", "target": 100})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["run_id"] == "v1-massing-giza-t100-v0"
    assert (body["mode"], body["engine"], body["key"], body["cached"]) == ("catalogue", "massing", "giza", False)
    assert body["valid"] is True and body["score"] > 0 and body["pieces"] > 0
    assert body["lively"] is None
    assert body["request_id"] == r.headers["x-request-id"]
    assert (tmp_path / "outputs" / body["run_id"] / "giza" / "giza.ldr").is_file()
    assert client.get(body["files"]["ldr"]).status_code == 200
    again = client.post("/api/v1/predict", json={"building": "giza", "target": 100}).json()
    assert again["cached"] is True and again["pieces"] == body["pieces"]


@needs_node
def test_unknown_building_is_404(client):
    assert client.post("/api/v1/predict", json={"building": "atlantis"}).status_code == 404


@needs_node
def test_predict_program_source(client):
    r = client.post("/api/v1/predict", json={"program": STEPPED_TOWER, "name": "Stepped Tower", "target": 300})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mode"] == "program" and body["key"] == "stepped-tower" and body["run_id"].startswith("v1-massing-p")
    assert body["valid"] is True and body["pieces"] > 0
    # the same source again is served from the content-addressed cache
    assert client.post("/api/v1/predict", json={"program": STEPPED_TOWER, "name": "Stepped Tower", "target": 300}).json()["cached"] is True


@needs_node
def test_program_that_throws_is_422_with_log(client, tmp_path):
    r = client.post("/api/v1/predict", json={"program": "module.exports = { build() { throw new Error('boom') } }"})
    assert r.status_code == 422
    detail = r.json()["detail"]
    assert "compiler exited" in detail["error"]
    assert str(tmp_path.resolve()) not in detail["log"]     # server paths are redacted


def test_program_over_the_size_limit_is_413(client, monkeypatch):
    monkeypatch.setenv("PROGRAM_MAX_BYTES", "1000")
    r = client.post("/api/v1/predict", json={"program": "// " + "x" * 2000})
    assert r.status_code == 413
    assert "limit is 1000" in r.json()["detail"]


def test_default_size_limit_is_200kb(client):
    r = client.post("/api/v1/predict", json={"program": "// " + "x" * 200_001})
    assert r.status_code == 413


def test_body_over_max_body_is_413(client, monkeypatch):
    monkeypatch.setenv("MAX_BODY_BYTES", "500")
    r = client.post("/api/v1/predict", json={"program": "x" * 1000})
    assert r.status_code == 413


@needs_node
def test_program_that_loops_is_killed(client, monkeypatch):
    monkeypatch.setenv("PROGRAM_TIMEOUT", "2")
    r = client.post("/api/v1/predict", json={"program": "while (true) {}"})
    assert r.status_code == 504
    assert "timed out" in r.json()["detail"]["error"]


@needs_node
def test_program_cannot_read_service_secrets(client, monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-test-not-for-programs")
    src = "console.log('ENV=' + JSON.stringify(process.env)); module.exports = { build() { throw new Error('stop') } }"
    r = client.post("/api/v1/predict", json={"program": src})
    log = r.json()["detail"]["log"]
    assert "ENV=" in log and "sk-test-not-for-programs" not in log and "ANTHROPIC" not in log


def test_studio_without_the_engine_is_501(client, monkeypatch):
    monkeypatch.setattr(runner, "supports_engine", lambda e: e == "massing")
    r = client.post("/api/v1/predict", json={"building": "lowell", "engine": "studio"})
    assert r.status_code == 501
    assert "studio" in r.json()["detail"]


def test_generate_disabled_is_501(client, monkeypatch):
    monkeypatch.delenv("ENABLE_GENERATE", raising=False)
    r = client.post("/api/v1/predict", json={"name": "Lowell House"})
    assert r.status_code == 501 and "ENABLE_GENERATE" in r.json()["detail"]


def test_generate_without_the_cli_is_501(client, monkeypatch):
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("GENERATOR_CMD", "brickedup-generator-that-does-not-exist")
    r = client.post("/api/v1/predict", json={"name": "Lowell House"})
    assert r.status_code == 501 and "not installed" in r.json()["detail"]


FAKE_GENERATOR = '''#!{python}
# Stands in for workstream D's `generator generate --name N --engine E --out DIR`: writes DIR/<key>.js and
# DIR/<key>.summary.json, as the contract says.
import json, os, sys
args = sys.argv[1:]
assert args[0] == "generate"
opt = {{args[i]: args[i + 1] for i in range(1, len(args) - 1, 2)}}
out, key = opt["--out"], "stepped-tower"
open(os.path.join(out, key + ".js"), "w").write({program!r})
json.dump({{"key": key, "name": opt["--name"], "engine": opt["--engine"], "has_spec": "--spec" in opt, "fix_rounds": 0}},
          open(os.path.join(out, key + ".summary.json"), "w"))
print("fake generator wrote", key)
'''


@needs_node
def test_generate_runs_the_generator_then_the_compiler(client, monkeypatch, tmp_path):
    fake = tmp_path / "fake-generator"
    fake.write_text(FAKE_GENERATOR.format(python=sys.executable, program=STEPPED_TOWER))
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("GENERATOR_CMD", str(fake))
    assert client.get("/api/v1/models").json()["modes"]["generate"] is True
    r = client.post("/api/v1/predict", json={"name": "Stepped Tower", "spec": {"height_m": 90}, "target": 300})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["mode"] == "generate" and body["run_id"].startswith("v1-massing-g-stepped-tower-")
    assert body["generator"] == {"key": "stepped-tower", "name": "Stepped Tower", "engine": "massing", "has_spec": True, "fix_rounds": 0}
    assert "prism" in body["program_source"]
    assert body["valid"] is True


@needs_node
def test_generator_failure_is_502(client, monkeypatch, tmp_path):
    fake = tmp_path / "broken-generator"
    fake.write_text(f"#!{sys.executable}\nimport sys; print('no key'); sys.exit(3)\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("GENERATOR_CMD", str(fake))
    r = client.post("/api/v1/predict", json={"name": "Anything"})
    assert r.status_code == 502 and "exited with 3" in r.json()["detail"]["error"]


ESB_SPEC = {"tiers": [{"top_m": 25, "inset_m": 0}, {"top_m": 90, "inset_m": 8}, {"top_m": 320, "scale": 0.45}, {"top_m": 381, "scale": 0.25}],
            "roof": {"type": "spire", "height_m": 62, "scale": 0.08}}

# Stands in for `generator generate --engine brickspec --client student ...`: writes DIR/<key>.spec.json (compiler
# --spec-input) and DIR/<key>.summary.json, and echoes the agent flags it got into the summary.
FAKE_STUDENT_AGENT = '''#!{python}
import json, os, sys
args = sys.argv[1:]
assert args[0] == "generate"
opt = {{args[i]: args[i + 1] for i in range(1, len(args) - 1, 2)}}
assert opt["--engine"] == "brickspec" and opt["--client"] == "student"
out, key = opt["--out"], "esb"
spec = json.load(open(opt["--spec"]))
json.dump({{"name": opt["--name"], "height_m": spec["height_m"], "footprint_m": spec["footprint_m"], "spec": {spec!r}}},
          open(os.path.join(out, key + ".spec.json"), "w"))
json.dump({{"key": key, "engine": "brickspec", "brickspec": {spec!r}, "candidates_tried": 9, "rounds": 2, "student_samples": 8,
           "best_score": 0.81, "shape_iou": 0.97, "silhouette_error": 0.05, "winner": "teacher", "escalated": True,
           "escalation_accepted": True, "stop_reason": "escalated_accepted", "defects": [],
           "flags": {{k: opt.get(k) for k in ("--n", "--repair-rounds", "--fallback", "--target")}}}},
          open(os.path.join(out, key + ".summary.json"), "w"))
'''


@needs_node
def test_generate_brickspec_runs_the_student_agent_then_compiles_the_spec(client, monkeypatch, tmp_path):
    fake = tmp_path / "fake-student-agent"
    fake.write_text(FAKE_STUDENT_AGENT.format(python=sys.executable, spec=ESB_SPEC))
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("GENERATOR_CMD", str(fake))
    monkeypatch.setenv("QWEN_URL", "http://qwen.test")     # brickspec is offered only with a student to sample from
    r = client.post("/api/v1/predict", json={"mode": "generate", "engine": "brickspec", "name": "Empire State Building", "target": 300,
                                             "spec": {"height_m": 443, "footprint_m": [[0, 0], [129, 0], [129, 57], [0, 57]]},
                                             "agent": {"n": 8, "repair_rounds": 1, "fallback": "teacher"}})
    assert r.status_code == 200, r.text
    b = r.json()
    assert b["engine"] == "brickspec" and b["run_id"].startswith("v1-brickspec-g-empire-state-building-") and b["key"] == "esb"
    assert b["valid"] is True and b["pieces"] > 0 and b["brickspec"] == ESB_SPEC and b["program_source"] is None
    assert b["agent"] == {"candidates_tried": 9, "rounds": 2, "student_samples": 8, "best_score": 0.81, "shape_iou": 0.97,
                          "silhouette_error": 0.05, "winner": "teacher", "escalated": True, "escalation_accepted": True,
                          "stop_reason": "escalated_accepted", "defects": []}
    assert b["generator"]["flags"] == {"--n": "8", "--repair-rounds": "1", "--fallback": "teacher", "--target": "300"}
    assert "--spec-input" in b["log"]


@needs_node
def test_generate_brickspec_defaults_and_missing_spec_is_502(client, monkeypatch, tmp_path):
    fake = tmp_path / "agent-writes-nothing"
    fake.write_text(f"#!{sys.executable}\nimport sys, json; a = sys.argv; print(json.dumps(a))\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("GENERATOR_CMD", str(fake))
    monkeypatch.setenv("QWEN_URL", "http://qwen.test")
    r = client.post("/api/v1/predict", json={"engine": "brickspec", "name": "Somewhere"})
    assert r.status_code == 502 and "spec.json" in r.json()["detail"]["error"]
    argv = r.json()["detail"]["log"]
    # with the Qwen server (CPU) the default is one repair round, not two
    assert '"--n", "4"' in argv and '"--repair-rounds", "1"' in argv and '"--fallback", "none"' in argv


def test_v1_command_brickspec_uses_spec_input(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    cmd = runner.v1_command("r", "brickspec", 600, "0", spec_input=tmp_path / "esb.spec.json")
    assert "--engine" not in cmd and cmd[cmd.index("--spec-input") + 1] == str((tmp_path / "esb.spec.json").resolve())
    assert runner.compiler_supports("brickspec") is True


def test_brickspec_is_available_only_with_a_student_to_sample_from(client, monkeypatch):
    """The compiler takes --spec-input everywhere; without QWEN_URL (or torch here) the agent could not sample, so
    health must say brickspec is unavailable and a request must get a 501 that says why."""
    monkeypatch.delenv("QWEN_URL", raising=False)
    monkeypatch.delenv("GENERATOR_FAKE_SCRIPT", raising=False)
    find_spec = runner.importlib.util.find_spec
    monkeypatch.setattr(runner.importlib.util, "find_spec", lambda name, *a: None if name in ("torch", "peft") else find_spec(name, *a))
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("GENERATOR_CMD", sys.executable)
    assert runner.supports_engine("brickspec") is False and runner.brickspec_student() is None
    assert client.get("/api/v1/health").json()["engines"]["brickspec"] is False
    r = client.post("/api/v1/predict", json={"engine": "brickspec", "name": "Somewhere"})
    assert r.status_code == 501 and "QWEN_URL" in r.json()["detail"]
    monkeypatch.setenv("QWEN_URL", "http://qwen.brickedup.svc.cluster.local")
    assert runner.supports_engine("brickspec") is True and runner.brickspec_student() == "qwen-server"
    assert client.get("/api/v1/health").json()["engines"]["brickspec"] is True


# ---------------------------------------------------------------- units

def test_studio_summary_passes_lively_through(tmp_path, monkeypatch):
    """A studio-shaped output folder (per the M3 contract) summarises without massing-only fields."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    d = tmp_path / "outputs" / "v1-studio-lowell-t3000-v0" / "lowell"
    d.mkdir(parents=True)
    (d / "model.json").write_text(json.dumps({"title": "Lowell House"}))
    (d / "validation.json").write_text(json.dumps({"valid": True, "score": 88, "collisions": 0, "floating": 0, "disconnected": 0, "weak": 3,
                                                   "errors": [], "warnings": [], "pieces": 2950, "lively": {"people": 12, "trees": 7}}))
    for f in ("lowell.ldr", "lowell-parts.csv"):
        (d / f).write_text("0\n")
    assert outputs.complete_key("v1-studio-lowell-t3000-v0") == "lowell"
    s = outputs.summary("v1-studio-lowell-t3000-v0", "lowell")
    assert (s["name"], s["pieces"], s["lively"]) == ("Lowell House", 2950, {"people": 12, "trees": 7})


def test_v1_command_keeps_the_m2_command_for_massing(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    massing = runner.v1_command("r", "massing", 1500, "0", building="giza")
    assert "--engine" not in massing and massing[massing.index("--buildings") + 1] == "giza"
    studio = runner.v1_command("r", "studio", 3000, "0", program=tmp_path / "x.js")
    assert studio[studio.index("--engine") + 1] == "studio" and studio[studio.index("--program") + 1] == str((tmp_path / "x.js").resolve())


@pytest.mark.parametrize("text, expected", [("Lowell House", "lowell-house"), ("  ../../etc  ", "etc"), ("", "program"), ("CCTV 中央", "cctv")])
def test_slug_is_a_safe_id(text, expected):
    assert predict.slug(text) == expected
    assert outputs.ID.match(predict.slug(text))


def test_sandbox_env_has_no_secrets(monkeypatch):
    monkeypatch.setenv("ANTHROPIC_API_KEY", "sk-x")
    monkeypatch.setenv("GOOGLE_APPLICATION_CREDENTIALS", "/secrets/key.json")
    env = runner._sandbox_env()
    assert "ANTHROPIC_API_KEY" not in env and "GOOGLE_APPLICATION_CREDENTIALS" not in env
    assert env["NODE_OPTIONS"].startswith("--max-old-space-size=") and os.path.isabs(env["DATA_DIR"])


@needs_node
def test_generate_passes_generator_lookup_unless_a_spec_is_given(client, monkeypatch, tmp_path):
    fake = tmp_path / "agent-writes-nothing"
    fake.write_text(f"#!{sys.executable}\nimport sys, json; print(json.dumps(sys.argv))\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("GENERATOR_CMD", str(fake))
    monkeypatch.setenv("GENERATOR_LOOKUP", "online")
    r = client.post("/api/v1/predict", json={"engine": "studio", "mode": "generate", "name": "Mather House"})
    assert r.status_code == 502 and '"--lookup", "online"' in r.json()["detail"]["log"]
    r = client.post("/api/v1/predict", json={"engine": "studio", "mode": "generate", "name": "Mather House",
                                             "spec": {"name": "Mather House"}})
    assert r.status_code == 502 and "--lookup" not in r.json()["detail"]["log"]
    monkeypatch.delenv("GENERATOR_LOOKUP")
    r = client.post("/api/v1/predict", json={"engine": "studio", "mode": "generate", "name": "Mather House"})
    assert r.status_code == 502 and "--lookup" not in r.json()["detail"]["log"]


JPEG_URL = "data:image/jpeg;base64," + __import__("base64").b64encode(b"\xff\xd8\xff\xe0" + b"\x00" * 64).decode()


@pytest.mark.parametrize("body, why", [
    ({"engine": "massing", "mode": "generate", "name": "X", "photo": JPEG_URL}, "engine=studio"),
    ({"generator": "qwen-rag", "name": "X", "photo": JPEG_URL}, "engine=studio"),
    ({"engine": "studio", "building": "harvard-hall", "photo": JPEG_URL}, "mode=generate"),
    ({"engine": "studio", "name": "X", "photo": "data:text/plain;base64,aGk="}, "data URL of a JPEG"),
    ({"engine": "studio", "name": "X", "photo": "data:image/jpeg;base64,!!!"}, "not valid base64"),
    ({"engine": "studio", "name": "X", "photo": "data:image/png;base64,aGVsbG8="}, "not that kind of image"),
])
def test_bad_photos_are_422(client, body, why):
    r = client.post("/api/v1/predict", json=body)
    assert r.status_code == 422 and why in json.dumps(r.json())


def test_photo_reaches_the_generator_and_is_deleted_after(client, monkeypatch, tmp_path):
    fake = tmp_path / "agent-sees-photo"
    fake.write_text(f"#!{sys.executable}\nimport sys, json, pathlib\n"
                    "p = pathlib.Path(sys.argv[sys.argv.index('--photo') + 1])\n"
                    "print(json.dumps({'photo': p.name, 'bytes': p.read_bytes()[:3].hex()}))\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("GENERATOR_CMD", str(fake))
    r = client.post("/api/v1/predict", json={"engine": "studio", "name": "Mather House", "photo": JPEG_URL})
    log = r.json()["detail"]["log"]          # the fake writes no program, so 502 with its output
    assert r.status_code == 502 and '"photo": "photo.jpg"' in log and '"bytes": "ffd8ff"' in log
    assert not list((predict.settings.data_dir() / "generated").glob("*/photo.*"))


def test_jobs_never_store_the_photo(client, monkeypatch, tmp_path):
    fake = tmp_path / "agent-writes-nothing"
    fake.write_text(f"#!{sys.executable}\nprint('nothing')\n")
    fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("GENERATOR_CMD", str(fake))
    r = client.post("/api/v1/jobs", json={"engine": "studio", "mode": "generate", "name": "Mather House", "photo": JPEG_URL})
    assert r.status_code in (200, 201, 202) and "photo" not in r.json()["request"]
    for _ in range(100):                     # let the job end before the test tears the app down
        job = client.get(f"/api/v1/jobs/{r.json()['id']}").json()
        if job["status"] in ("succeeded", "failed", "cancelled"):
            break
        __import__("time").sleep(0.05)
    assert job["status"] == "failed" and "photo" not in job["request"]
