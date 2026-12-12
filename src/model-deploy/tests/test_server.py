"""The HTTP contract with the model faked: no torch, no download."""

import json
import threading
import time

import pytest
from fastapi.testclient import TestClient

from model_deploy import server


class FakeModel:
    info = {"base": "Qwen/Qwen2.5-Coder-1.5B-Instruct", "adapter_run": "qwen15-r16-spec-v5-fix", "device": "cpu"}

    def __init__(self):
        self.calls = []

    def sample(self, prompt, n, max_new_tokens, temperature, top_p):
        self.calls.append({"prompt": prompt, "n": n, "max_new_tokens": max_new_tokens, "temperature": temperature, "top_p": top_p})
        return [json.dumps({"tiers": [{"top_m": 10 + i}]}) for i in range(n)]


def ready_client(model):
    client = TestClient(server.make_app(lambda: model))
    client.__enter__()          # runs the lifespan, which starts the load thread
    for _ in range(100):
        if client.get("/health").status_code == 200:
            return client
        time.sleep(0.01)
    raise AssertionError("model never loaded")


def test_health_reports_the_loaded_adapter():
    client = ready_client(FakeModel())
    assert client.get("/health").json() == {"ok": True, **FakeModel.info}


def test_spec_returns_n_samples_and_passes_the_request_through():
    model = FakeModel()
    client = ready_client(model)
    r = client.post("/v1/spec", json={"prompt": "Building: X\nWrite the BrickSpec JSON.", "n": 3, "max_new_tokens": 200})
    assert r.status_code == 200
    body = r.json()
    assert len(body["samples"]) == 3 and isinstance(body["seconds"], float)
    assert model.calls == [{"prompt": "Building: X\nWrite the BrickSpec JSON.", "n": 3, "max_new_tokens": 200,
                            "temperature": 0.8, "top_p": 0.95}]


def test_max_new_tokens_defaults_to_and_is_capped_at_the_env_value(monkeypatch):
    monkeypatch.setenv("MAX_NEW_TOKENS", "256")
    model = FakeModel()
    client = ready_client(model)
    client.post("/v1/spec", json={"prompt": "p"})
    client.post("/v1/spec", json={"prompt": "p", "max_new_tokens": 5000})
    assert [c["max_new_tokens"] for c in model.calls] == [256, 256]
    assert model.calls[0]["n"] == 4


@pytest.mark.parametrize("body", [{}, {"prompt": ""}, {"prompt": "p", "n": 0}, {"prompt": "p", "n": 17}, {"prompt": "p", "temperature": 0}])
def test_bad_requests_are_422(body):
    assert ready_client(FakeModel()).post("/v1/spec", json=body).status_code == 422


def test_503_while_loading_then_ready():
    gate = threading.Event()

    def slow():
        gate.wait(5)
        return FakeModel()

    with TestClient(server.make_app(slow)) as client:
        r = client.get("/health")
        assert r.status_code == 503 and r.json()["loading"] is True
        assert client.post("/v1/spec", json={"prompt": "p"}).status_code == 503
        gate.set()
        for _ in range(100):
            if client.get("/health").status_code == 200:
                break
            time.sleep(0.01)
        assert client.post("/v1/spec", json={"prompt": "p", "n": 1}).status_code == 200


def test_a_failed_load_stays_unready_and_says_why():
    def broken():
        raise FileNotFoundError("no adapter files under gs://b/x/adapter")

    with TestClient(server.make_app(broken)) as client:
        for _ in range(100):
            body = client.get("/health").json()
            if not body["loading"]:
                break
            time.sleep(0.01)
        assert body == {"ok": False, "loading": False, "error": "FileNotFoundError: no adapter files under gs://b/x/adapter"}
        assert "no adapter files" in client.post("/v1/spec", json={"prompt": "p"}).json()["detail"]


def test_run_name_from_the_run_card_or_the_folder(tmp_path):
    adapter = tmp_path / "qwen15-x" / "adapter"
    adapter.mkdir(parents=True)
    assert server.run_name(adapter) == "qwen15-x"
    (adapter.parent / "run_card.json").write_text(json.dumps({"config": {"run_name": "qwen15-r16-spec-v5-fix"}}))
    assert server.run_name(adapter) == "qwen15-r16-spec-v5-fix"
    assert server.run_name(None) is None


def test_download_adapter_lays_out_run_and_card(tmp_path, monkeypatch):
    """gs://b/data/models/R/adapter -> DEST/R/adapter/* and DEST/R/run_card.json, through a fake storage client."""
    files = {"data/models/R/adapter/adapter_config.json": "{}", "data/models/R/adapter/adapter_model.safetensors": "w",
             "data/models/R/run_card.json": "{\"config\": {\"run_name\": \"R\"}}"}

    class Blob:
        def __init__(self, name):
            self.name = name

        def exists(self):
            return self.name in files

        def download_to_filename(self, path):
            open(path, "w").write(files[self.name])

    class Bucket:
        def list_blobs(self, prefix):
            return [Blob(n) for n in files if n.startswith(prefix)]

        def blob(self, name):
            return Blob(name)

    class Client:
        def bucket(self, name):
            assert name == "b"
            return Bucket()

    from google.cloud import storage
    monkeypatch.setattr(storage, "Client", Client)
    adapter = server.download_adapter("gs://b/data/models/R/adapter/", tmp_path)
    assert adapter == tmp_path / "R" / "adapter"
    assert sorted(p.name for p in adapter.iterdir()) == ["adapter_config.json", "adapter_model.safetensors"]
    assert server.run_name(adapter) == "R"
    with pytest.raises(FileNotFoundError):
        server.download_adapter("gs://b/data/models/missing/adapter", tmp_path)
