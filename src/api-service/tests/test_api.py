"""The API end to end against the real compiler, in a temporary data folder."""

import shutil

import pytest
from fastapi.testclient import TestClient

from api_service.main import app

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="the compiler needs Node 18+")


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    return TestClient(app)


def test_buildings_come_from_the_compiler(client):
    keys = {b["key"] for b in client.get("/api/buildings").json()}
    assert {"cctv", "giza", "washington", "lowell"} <= keys


def test_generate_runs_the_compiler_then_serves_from_cache(client, tmp_path):
    r = client.post("/api/generate", json={"building": "giza", "target": 100})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["run_id"] == "app-giza-t100-v0"
    assert body["cached"] is False
    assert body["validation"]["valid"] is True
    assert body["pieces"] > 0
    assert (tmp_path / "outputs" / "app-giza-t100-v0" / "giza" / "giza.ldr").is_file()

    again = client.post("/api/generate", json={"building": "giza", "target": 100}).json()
    assert again["cached"] is True
    assert again["pieces"] == body["pieces"]


def test_generated_files_download(client):
    files = client.post("/api/generate", json={"building": "giza", "target": 100}).json()["files"]
    ldr = client.get(files["ldr"])
    assert ldr.status_code == 200
    assert "attachment" in ldr.headers["content-disposition"]
    assert ldr.text.startswith("0 ")       # LDraw header line
    assert client.get(files["parts"]).text.startswith("part_id,part_name,color_code,quantity")
    assert "bricks" in client.get(files["model"]).json()


def test_runs_lists_what_was_compiled(client):
    client.post("/api/generate", json={"building": "giza", "target": 100})
    runs = client.get("/api/runs").json()
    assert [(r["run_id"], r["building"]) for r in runs] == [("app-giza-t100-v0", "giza")]


def test_unknown_building_is_404(client):
    assert client.post("/api/generate", json={"building": "atlantis"}).status_code == 404


def test_target_outside_the_compiler_range_is_rejected(client):
    assert client.post("/api/generate", json={"building": "giza", "target": 5}).status_code == 422


@pytest.mark.parametrize("path", [
    "/api/outputs/latest/giza/..%2F..%2F.env",
    "/api/outputs/latest/giza/secrets.json",
    "/api/outputs/..%2F..%2Fsecrets/giza/model.json",
    "/api/outputs/Latest/giza/model.json",
])
def test_only_known_output_files_are_served(client, path):
    assert client.get(path).status_code in (400, 404)
