"""Finished builds' files shared through Redis (fakeredis): a replica without the files on its disk, or a pod that
restarted, still serves them; without REDIS_URL nothing changes; a Redis error never fails a build."""

import fakeredis
import pytest
from fastapi.testclient import TestClient

from api_service import outputs, state
from api_service.main import app

RUN, KEY = "v1-brickspec-g-lowell-house-6a7f4c8f", "lowell-house"
FILES = {"model.json": '{"bricks": []}', "validation.json": '{"valid": true}', f"{KEY}.ldr": "0 FILE lowell", f"{KEY}-parts.csv": "part,qty\n"}


@pytest.fixture
def fake(monkeypatch):
    r = fakeredis.FakeRedis(server=fakeredis.FakeServer(), decode_responses=True)
    monkeypatch.setenv("REDIS_URL", "redis://fake:6379/0")
    monkeypatch.setattr(state, "redis_client", lambda url: r)
    return r


def write_build(data_dir):
    d = data_dir / "outputs" / RUN / KEY
    d.mkdir(parents=True)
    for name, text in FILES.items():
        (d / name).write_text(text)
    return d


def test_share_copies_all_four_files_with_an_expiry(fake, tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    write_build(tmp_path)
    outputs.share(RUN, KEY)
    for name, text in FILES.items():
        key = outputs.shared_key(RUN, KEY, name)
        assert fake.get(key) != text                       # stored compressed
        assert outputs.shared_text(RUN, KEY, name) == text
        assert 0 < fake.ttl(key) <= outputs.SHARED_TTL_S


def test_a_large_model_is_stored_much_smaller(fake, tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    d = write_build(tmp_path)
    big = '{"parts": [' + ",".join('{"id": "3001", "x": %d, "y": 0, "z": 0, "color": 4}' % i for i in range(20000)) + "]}"
    (d / "model.json").write_text(big)
    outputs.share(RUN, KEY)
    assert len(fake.get(outputs.shared_key(RUN, KEY, "model.json"))) < len(big) / 5
    assert outputs.shared_text(RUN, KEY, "model.json") == big


def test_a_replica_without_the_files_serves_the_shared_copy(fake, tmp_path, monkeypatch):
    # Replica A built it and shared it; replica B has an empty disk.
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "a"))
    write_build(tmp_path / "a")
    outputs.share(RUN, KEY)
    monkeypatch.setenv("DATA_DIR", str(tmp_path / "b"))
    client = TestClient(app)
    r = client.get(f"/api/outputs/{RUN}/{KEY}/model.json")
    assert r.status_code == 200 and r.json() == {"bricks": []}
    assert r.headers["content-type"].startswith("application/json")
    r = client.get(f"/api/outputs/{RUN}/{KEY}/{KEY}.ldr")
    assert r.status_code == 200 and r.text == "0 FILE lowell"
    assert r.headers["content-disposition"] == f'attachment; filename="{KEY}.ldr"'


def test_not_on_disk_and_not_shared_is_404(fake, tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    assert TestClient(app).get(f"/api/outputs/{RUN}/{KEY}/model.json").status_code == 404


def test_bad_paths_are_still_refused(fake, tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    client = TestClient(app)
    assert client.get(f"/api/outputs/{RUN}/{KEY}/secrets.txt").status_code == 400
    assert client.get(f"/api/outputs/Bad.Run/{KEY}/model.json").status_code == 400
    with pytest.raises(outputs.BadPath):
        outputs.shared_text(RUN, KEY, "../../.env")


def test_without_redis_share_and_lookup_do_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("REDIS_URL", raising=False)
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    write_build(tmp_path)
    outputs.share(RUN, KEY)                     # no Redis: no error, nothing to do
    assert outputs.shared_text(RUN, KEY, "model.json") is None


def test_a_redis_error_never_fails_the_build(tmp_path, monkeypatch):
    class Broken:
        def pipeline(self, **_):
            raise ConnectionError("redis is down")

        def get(self, _):
            raise ConnectionError("redis is down")

    monkeypatch.setenv("REDIS_URL", "redis://down:6379/0")
    monkeypatch.setattr(state, "redis_client", lambda url: Broken())
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    write_build(tmp_path)
    outputs.share(RUN, KEY)                     # logged, not raised
    assert outputs.shared_text(RUN, KEY, "model.json") is None
