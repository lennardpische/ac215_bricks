"""The jobs store on Redis (fakeredis): what a second API replica sees and can do. Two JobStore instances on one
fake Redis server stand for two replicas; the HTTP routes use replica A."""

import sys
import time

import fakeredis
import pytest
from fastapi.testclient import TestClient

from api_service import jobs, state
from api_service.main import app
from test_jobs import make_exe, needs_node, wait
from test_limits import drain

SLOW = f"#!{sys.executable}\nimport time; time.sleep(60)\n"
FAILS = f"#!{sys.executable}\nimport sys; print('boom'); sys.exit(3)\n"


@pytest.fixture
def server():
    return fakeredis.FakeServer()


def replica(server) -> jobs.JobStore:
    return jobs.JobStore(state.RedisJobBackend(fakeredis.FakeRedis(server=server, decode_responses=True)))


@pytest.fixture
def stores(server, tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("JOBS_POLL_S", "0.1")
    a, b = replica(server), replica(server)
    monkeypatch.setattr(jobs, "store", a)
    yield a, b
    drain(a)
    drain(b)


@pytest.fixture
def client(stores):
    return TestClient(app)


def use(monkeypatch, tmp_path, text, name="gen"):
    monkeypatch.setenv("GENERATOR_CMD", str(make_exe(tmp_path, f"{name}-{time.monotonic_ns()}", text)))


def running_proc(store, job_id):
    for _ in range(100):
        local = store._local.get(job_id)
        if local is not None and local.proc is not None:
            return local.proc
        time.sleep(0.05)
    raise AssertionError("the generator never started")


def test_submit_get_and_fail_on_redis(client, stores, monkeypatch, tmp_path, server):
    use(monkeypatch, tmp_path, FAILS)
    r = client.post("/api/v1/jobs", json={"name": "Lowell House"})
    assert r.status_code == 202 and r.headers["location"] == f"/api/v1/jobs/{r.json()['id']}"
    done = wait(client, r.json()["id"])
    assert done["status"] == "failed" and done["error"]["status"] == 502 and "exited with 3" in done["error"]["detail"]["error"]
    raw = fakeredis.FakeRedis(server=server, decode_responses=True)
    key = f"brickedup:job:{done['id']}"
    assert raw.hget(key, "status") == '"failed"' and 0 < raw.ttl(key) <= 3600
    assert raw.zcard(state.ACTIVE_KEY) == 0
    assert client.get("/api/v1/health").status_code == 200


def test_a_second_replica_sees_the_job_and_its_progress(client, stores, monkeypatch, tmp_path):
    a, b = stores
    use(monkeypatch, tmp_path, SLOW)
    job = client.post("/api/v1/jobs", json={"name": "Slow"}).json()
    wait(client, job["id"], until=("running",))
    seen = b.get(job["id"])
    assert seen["status"] == "running" and seen["stage"] == "generating" and seen["request"]["name"] == "Slow"
    time.sleep(0.3)
    assert b.get(job["id"])["elapsed_s"] >= 0.2               # wall-clock epoch: right on any replica
    client.delete(f"/api/v1/jobs/{job['id']}")


def test_cancel_from_another_replica_kills_the_owners_subprocess(client, stores, monkeypatch, tmp_path):
    a, b = stores
    use(monkeypatch, tmp_path, SLOW)
    job = client.post("/api/v1/jobs", json={"name": "Slow"}).json()
    wait(client, job["id"], until=("running",))
    proc = running_proc(a, job["id"])
    started = time.monotonic()
    assert b.cancel(job["id"])["status"] == "running"           # B cannot kill it itself; A's watcher does
    done = wait(client, job["id"], timeout=10)
    assert done["status"] == "cancelled" and time.monotonic() - started < 5
    assert proc.wait(timeout=5) is not None                     # the generator process is gone
    with pytest.raises(jobs.JobError) as e:
        b.cancel(job["id"])
    assert e.value.status == 409


def test_cancel_of_a_queued_job_from_another_replica_ends_it_at_once(client, stores, monkeypatch, tmp_path):
    a, b = stores
    monkeypatch.setenv("JOBS_MAX_RUNNING", "1")
    use(monkeypatch, tmp_path, SLOW)
    first = client.post("/api/v1/jobs", json={"name": "One"}).json()
    second = client.post("/api/v1/jobs", json={"name": "Two"}).json()
    wait(client, first["id"], until=("running",))
    assert b.cancel(second["id"])["status"] == "cancelled"
    assert client.get(f"/api/v1/jobs/{second['id']}").json()["status"] == "cancelled"
    client.delete(f"/api/v1/jobs/{first['id']}")
    assert wait(client, first["id"])["status"] == "cancelled"
    time.sleep(0.3)                                             # A's worker picks up `second` and must not run it
    assert a.get(second["id"])["status"] == "cancelled" and second["id"] not in a._local


def test_capacity_counts_jobs_on_every_replica(client, stores, monkeypatch, tmp_path):
    a, b = stores
    monkeypatch.setenv("JOBS_MAX_RUNNING", "1")
    monkeypatch.setenv("JOBS_MAX_QUEUED", "1")
    use(monkeypatch, tmp_path, SLOW)
    req = jobs.PredictRequest(name="Slow")
    one = a.submit(req)
    two = b.submit(req)
    with pytest.raises(jobs.JobError) as e:
        a.submit(req)
    assert e.value.status == 429
    with pytest.raises(jobs.JobError):
        b.submit(req)
    b.cancel(two["id"])                                         # running on B's own pool: ends once its process is killed
    for _ in range(100):
        if a.get(two["id"])["status"] == "cancelled":
            break
        time.sleep(0.05)
    assert a.submit(req)["status"] in ("queued", "running")    # a slot freed up on the other replica
    a.cancel(one["id"])


def test_finished_jobs_expire_after_the_ttl(client, stores, monkeypatch, tmp_path, server):
    monkeypatch.setenv("JOBS_TTL_S", "0.5")
    use(monkeypatch, tmp_path, FAILS)
    job = client.post("/api/v1/jobs", json={"name": "Short-lived"}).json()
    wait(client, job["id"])
    time.sleep(0.7)
    assert client.get(f"/api/v1/jobs/{job['id']}").status_code == 404
    assert not fakeredis.FakeRedis(server=server).exists(f"brickedup:job:{job['id']}")   # Redis forgot it too


def test_a_job_whose_replica_died_is_marked_failed(stores, monkeypatch):
    a, b = stores
    monkeypatch.setenv("JOBS_STALE_S", "5")
    old = state.clock() - 60
    rec = {"id": "j-deadbeef0000", "status": "running", "stage": "generating", "message": "Writing the program",
           "request": {"name": "Orphan", "engine": "massing", "mode": "generate"}, "engine": "massing", "created": old, "updated": old,
           "finished": None, "heartbeat": old, "cancel": False, "result": None, "error": None, "quota": None}
    b.backend.create(rec["id"], rec, 10)
    got = b.get(rec["id"])
    assert got["status"] == "failed" and got["error"]["status"] == 500 and "stopped" in got["error"]["detail"]
    assert b.backend.active_ids() == []


def test_capacity_check_reaps_dead_and_missing_jobs(stores, monkeypatch, tmp_path, server):
    a, b = stores
    monkeypatch.setenv("JOBS_MAX_RUNNING", "1")
    monkeypatch.setenv("JOBS_MAX_QUEUED", "0")
    use(monkeypatch, tmp_path, FAILS)
    fakeredis.FakeRedis(server=server).zadd(state.ACTIVE_KEY, {"j-gone00000000": 1})   # record expired, id left behind
    job = a.submit(jobs.PredictRequest(name="Fresh"))
    assert job["status"] in ("queued", "running")


def test_redis_down_is_503(client, stores, monkeypatch, tmp_path, server):
    use(monkeypatch, tmp_path, FAILS)
    job = client.post("/api/v1/jobs", json={"name": "Before"}).json()
    wait(client, job["id"])
    server.connected = False
    for r in (client.post("/api/v1/jobs", json={"name": "During"}), client.get(f"/api/v1/jobs/{job['id']}"),
              client.delete(f"/api/v1/jobs/{job['id']}")):
        assert r.status_code == 503 and "job store unavailable" in r.json()["detail"]
    assert jobs.limits.limiter.counters.get(["brickedup:limit:claude:" + jobs.limits.day_window()[0] + ":ip:unknown"]) == [1]
    server.connected = True
    assert client.get(f"/api/v1/jobs/{job['id']}").json()["status"] == "failed"


@needs_node
def test_a_job_succeeds_on_redis_with_the_predict_body(client, stores, monkeypatch, tmp_path):
    from test_jobs import FAKE_GENERATOR
    from api_service.schemas import STEPPED_TOWER
    use(monkeypatch, tmp_path, FAKE_GENERATOR.format(python=sys.executable, sleep=0, program=STEPPED_TOWER))
    job = client.post("/api/v1/jobs", json={"name": "Stepped Tower", "target": 300}).json()
    done = wait(client, job["id"])
    assert done["status"] == "succeeded", done
    assert stores[1].get(job["id"])["result"]["run_id"] == done["result"]["run_id"]
    assert done["result"]["valid"] is True
