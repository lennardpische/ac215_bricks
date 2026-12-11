"""Per-user and global daily generation limits (api_service/limits.py, docs/milestone5/JOBS-AND-LIMITS.md).

The generator is a stub that exits at once with an error, so a job is accepted (and counted) and then fails quickly;
the limits care only about acceptance."""

import sys
from datetime import datetime, timezone

import fakeredis
import pytest
from fastapi.testclient import TestClient

from api_service import jobs, limits, state
from api_service.main import app
from test_jobs import make_exe, wait

ALICE = {"X-User-Id": "alice-0001"}
BOB = {"X-User-Id": "bob-00000002"}


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("JOBS_MAX_QUEUED", "50")
    exe = make_exe(tmp_path, "gen-fails", f"#!{sys.executable}\nimport sys; sys.exit(1)\n")
    monkeypatch.setenv("GENERATOR_CMD", str(exe))
    store = jobs.JobStore(state.MemoryJobBackend())
    monkeypatch.setattr(jobs, "store", store)
    monkeypatch.setattr(jobs.runner, "supports_engine", lambda engine: True)
    yield TestClient(app)
    drain(store)


def drain(store):
    """Cancel what is still running and wait for the workers, so no thread logs after the test has ended."""
    for job_id in list(store._local):
        try:
            store.cancel(job_id)
        except jobs.JobError:
            pass
    if store._pool is not None:
        store._pool.shutdown(wait=True)


def at(monkeypatch, *ymdhms):
    """Pretend the UTC time is datetime(*ymdhms). Use a future date: the counters expire by the real clock."""
    monkeypatch.setattr(limits, "_now", lambda: datetime(*ymdhms, tzinfo=timezone.utc))


def post(client, headers=None, **body):
    return client.post("/api/v1/jobs", json={"name": "Lowell House", **body}, headers=headers or {})


def quota(client, headers=None):
    r = client.get("/api/v1/limits", headers=headers or {})
    assert r.status_code == 200, r.text
    return r.json()["generators"]


# ---------------------------------------------------------------- per-user limits

def test_under_the_limit_jobs_are_accepted_and_counted(client):
    assert quota(client, ALICE)["claude"] == {"label": "Claude", "limit": 3, "used": 0, "remaining": 3,
                                              "global": {"limit": 100, "used": 0, "remaining": 100}}
    for _ in range(3):
        assert post(client, ALICE).status_code == 202
    q = quota(client, ALICE)["claude"]
    assert q["used"] == 3 and q["remaining"] == 0 and q["global"]["used"] == 3


def test_over_the_limit_is_429_with_retry_after_and_the_quota(client, monkeypatch):
    at(monkeypatch, 2036, 12, 10, 22, 0, 0)
    for _ in range(3):
        post(client, ALICE)
    r = post(client, ALICE)
    assert r.status_code == 429
    body = r.json()
    assert body == {"detail": body["detail"], "limit": "claude_per_user", "generator": "claude", "scope": "user", "max": 3, "used": 3,
                    "remaining": 0, "reset_at": "2036-12-11T00:00:00Z", "retry_after_s": 7200}
    assert r.headers["retry-after"] == "7200" and "3 Claude builds" in body["detail"]
    assert quota(client, ALICE)["claude"]["used"] == 3          # the refused request is not counted
    assert post(client, BOB).status_code == 202                 # other users are not affected
    assert 'brickedup_limit_rejections_total{generator="claude",scope="user"}' in client.get("/metrics").text


def test_claude_and_qwen_have_separate_budgets(client, monkeypatch):
    monkeypatch.setenv("LIMIT_QWEN_PER_DAY", "2")
    for _ in range(3):
        post(client, ALICE)
    assert post(client, ALICE).status_code == 429
    assert post(client, ALICE, engine="brickspec").status_code == 202
    assert post(client, ALICE, generator="qwen-rag").status_code == 202       # qwen-rag is engine=brickspec
    r = post(client, ALICE, generator="qwen-rag")
    assert r.status_code == 429 and r.json()["limit"] == "qwen_per_user" and r.json()["max"] == 2
    q = quota(client, ALICE)
    assert q["qwen"] == {"label": "Qwen + RAG", "limit": 2, "used": 2, "remaining": 0, "global": None}


def test_the_counts_reset_at_utc_midnight(client, monkeypatch):
    at(monkeypatch, 2036, 12, 10, 23, 59, 50)
    for _ in range(3):
        post(client, ALICE)
    r = post(client, ALICE)
    assert r.status_code == 429 and r.headers["retry-after"] == "10"
    at(monkeypatch, 2036, 12, 11, 0, 0, 5)
    assert quota(client, ALICE)["claude"]["remaining"] == 3
    assert post(client, ALICE).status_code == 202


def test_zero_means_unlimited(client, monkeypatch):
    monkeypatch.setenv("LIMIT_CLAUDE_PER_DAY", "0")
    monkeypatch.setenv("LIMIT_CLAUDE_GLOBAL_PER_DAY", "0")
    for _ in range(5):
        assert post(client, ALICE).status_code == 202
    q = quota(client, ALICE)["claude"]
    assert q["limit"] is None and q["remaining"] is None and q["used"] == 5 and q["global"] is None


# ---------------------------------------------------------------- global cap

def test_the_global_claude_cap_stops_everyone(client, monkeypatch):
    monkeypatch.setenv("LIMIT_CLAUDE_GLOBAL_PER_DAY", "2")
    assert post(client, ALICE).status_code == 202
    assert post(client, BOB).status_code == 202
    r = post(client, {"X-User-Id": "carol-0003"})
    assert r.status_code == 429
    assert r.json()["limit"] == "claude_global" and r.json()["scope"] == "global" and r.json()["used"] == 2
    q = quota(client, {"X-User-Id": "carol-0003"})["claude"]
    assert q["used"] == 0 and q["remaining"] == 0 and q["global"] == {"limit": 2, "used": 2, "remaining": 0}
    assert post(client, {"X-User-Id": "carol-0003"}, engine="brickspec").status_code == 202   # no global cap on qwen


# ---------------------------------------------------------------- who the user is

def test_without_a_user_id_the_client_ip_is_the_user(client):
    for _ in range(3):
        assert post(client, {"X-Forwarded-For": "203.0.113.7, 10.0.0.1"}).status_code == 202
    assert post(client, {"X-Forwarded-For": "203.0.113.7"}).status_code == 429      # first hop is what counts
    assert post(client, {"X-Forwarded-For": "198.51.100.2, 203.0.113.7"}).status_code == 202
    r = client.get("/api/v1/limits", headers={"X-Forwarded-For": "203.0.113.7"})
    assert r.json()["user_source"] == "ip" and r.json()["generators"]["claude"]["remaining"] == 0
    assert client.get("/api/v1/limits", headers=ALICE).json()["user_source"] == "header"


def test_no_header_and_no_parsable_address_share_one_bucket(client):
    # TestClient's peer address is "testclient", not an IP: it falls back to one shared bucket
    for _ in range(3):
        assert post(client).status_code == 202
    assert post(client).status_code == 429
    assert post(client, {"X-Forwarded-For": "not-an-ip"}).status_code == 429


@pytest.mark.parametrize("bad", ["short", "x" * 65, "has space1", "semi;colon1", "ünïcode-id"])
def test_a_malformed_user_id_is_400(client, bad):
    r = client.post("/api/v1/jobs", json={"name": "X"}, headers={"X-User-Id": bad.encode("utf-8")})
    assert r.status_code == 400 and "X-User-Id" in r.json()["detail"]
    assert client.get("/api/v1/limits", headers={"X-User-Id": bad.encode("utf-8")}).status_code == 400


# ---------------------------------------------------------------- what does and does not cost quota

def test_requests_refused_before_the_job_starts_cost_nothing(client, monkeypatch, tmp_path):
    assert post(client, ALICE, mode="generate", building="x").status_code == 422        # invalid body
    assert client.post("/api/v1/jobs", json={"building": "giza"}, headers=ALICE).status_code == 422
    monkeypatch.delenv("ENABLE_GENERATE")
    assert post(client, ALICE).status_code == 501
    monkeypatch.setenv("ENABLE_GENERATE", "1")
    monkeypatch.setenv("JOBS_MAX_QUEUED", "0")
    monkeypatch.setenv("JOBS_MAX_RUNNING", "1")
    slow = make_exe(tmp_path, "gen-slow", f"#!{sys.executable}\nimport time; time.sleep(60)\n")
    monkeypatch.setenv("GENERATOR_CMD", str(slow))
    first = post(client, BOB).json()
    assert post(client, ALICE).status_code == 429                                        # queue full: not counted
    assert quota(client, ALICE)["claude"]["used"] == 0
    client.delete(f"/api/v1/jobs/{first['id']}")


def test_a_job_cancelled_while_queued_gives_its_count_back(client, monkeypatch, tmp_path):
    monkeypatch.setenv("JOBS_MAX_RUNNING", "1")
    monkeypatch.setenv("GENERATOR_CMD", str(make_exe(tmp_path, "gen-slow", f"#!{sys.executable}\nimport time; time.sleep(60)\n")))
    first = post(client, ALICE).json()
    second = post(client, ALICE).json()
    wait(client, first["id"], until=("running",))
    assert quota(client, ALICE)["claude"]["used"] == 2
    assert client.delete(f"/api/v1/jobs/{second['id']}").json()["status"] == "cancelled"
    assert quota(client, ALICE)["claude"]["used"] == 1           # never started: given back
    client.delete(f"/api/v1/jobs/{first['id']}")
    assert wait(client, first["id"])["status"] == "cancelled"
    assert quota(client, ALICE)["claude"]["used"] == 1           # started, then cancelled: still counts


def test_an_accepted_job_that_fails_still_counts(client):
    job = post(client, ALICE).json()
    assert wait(client, job["id"])["status"] == "failed"
    assert quota(client, ALICE)["claude"]["used"] == 1


def test_blocking_predict_generate_counts_too(client):
    for _ in range(3):
        assert client.post("/api/v1/predict", json={"mode": "generate", "name": "X"}, headers=ALICE).status_code == 502
    r = client.post("/api/v1/predict", json={"mode": "generate", "name": "X"}, headers=ALICE)
    assert r.status_code == 429 and r.headers["retry-after"]
    # catalogue and program builds are not limited
    assert client.post("/api/v1/predict", json={"building": "no-such-key"}, headers=ALICE).status_code == 404


def test_predict_generate_when_off_costs_nothing(client, monkeypatch):
    monkeypatch.delenv("ENABLE_GENERATE")
    assert client.post("/api/v1/predict", json={"mode": "generate", "name": "X"}, headers=ALICE).status_code == 501
    assert quota(client, ALICE)["claude"]["used"] == 0


# ---------------------------------------------------------------- the generator field

def test_generator_field_maps_onto_engines(client):
    job = post(client, ALICE, generator="qwen-rag").json()
    assert job["request"]["engine"] == "brickspec" and job["request"]["generator"] == "qwen-rag"
    assert post(client, ALICE, generator="claude", engine="studio").status_code == 202
    assert post(client, ALICE, generator="claude", engine="brickspec").status_code == 422
    assert post(client, ALICE, generator="qwen-rag", engine="studio").status_code == 422
    assert post(client, ALICE, generator="gpt").status_code == 422
    assert client.post("/api/v1/predict", json={"building": "giza", "generator": "claude"}).status_code == 422


# ---------------------------------------------------------------- Redis

def test_limits_on_redis_count_across_replicas_and_expire_after_the_day(client, monkeypatch):
    r = fakeredis.FakeRedis(server=fakeredis.FakeServer(), decode_responses=True)
    replica_a, replica_b = limits.Limiter(state.RedisCounters(r)), limits.Limiter(state.RedisCounters(r))
    at(monkeypatch, 2036, 12, 10, 12, 0, 0)
    for lim in (replica_a, replica_b, replica_a):
        lim.reserve("u:alice-0001", "claude")
    with pytest.raises(limits.LimitError) as e:
        replica_b.reserve("u:alice-0001", "claude")
    assert e.value.status == 429 and e.value.body["used"] == 3
    key = "brickedup:limit:claude:20361210:u:alice-0001"
    assert r.get(key) == "3" and r.get("brickedup:limit:claude:20361210:global") == "3"
    assert r.expiretime(key) == int(datetime(2036, 12, 11, 1, tzinfo=timezone.utc).timestamp())
    assert replica_b.remaining("u:alice-0001")["generators"]["claude"]["remaining"] == 0


def test_redis_down_fails_closed_for_claude_and_open_for_qwen(client, monkeypatch):
    server = fakeredis.FakeServer()
    monkeypatch.setattr(limits, "limiter", limits.Limiter(state.RedisCounters(fakeredis.FakeRedis(server=server, decode_responses=True))))
    server.connected = False
    r = post(client, ALICE)
    assert r.status_code == 503 and "Claude builds are paused" in r.json()["detail"]
    assert post(client, ALICE, engine="brickspec").status_code == 202          # qwen runs, uncounted
    assert client.get("/api/v1/limits", headers=ALICE).status_code == 503
    server.connected = True
    assert post(client, ALICE).status_code == 202
    assert quota(client, ALICE)["qwen"]["used"] == 0 and quota(client, ALICE)["claude"]["used"] == 1


def test_a_count_from_yesterday_is_not_given_back_today(monkeypatch):
    lim = limits.Limiter(state.MemoryCounters())
    at(monkeypatch, 2036, 12, 10, 23, 59, 0)
    ticket = lim.reserve("u:alice-0001", "claude")
    at(monkeypatch, 2036, 12, 11, 0, 1, 0)
    lim.release(ticket)
    assert lim.counters.get(["brickedup:limit:claude:20361211:u:alice-0001"]) == [0]


def test_openapi_documents_the_limits(client):
    spec = client.get("/openapi.json").json()
    assert "get" in spec["paths"]["/api/v1/limits"]
    params = {p["name"] for p in spec["paths"]["/api/v1/jobs"]["post"]["parameters"]}
    assert "X-User-Id" in params and "429" in spec["paths"]["/api/v1/jobs"]["post"]["responses"]


def test_browser_may_send_the_user_id_and_read_retry_after(client):
    r = client.options("/api/v1/jobs", headers={"Origin": "http://localhost:3000", "Access-Control-Request-Method": "POST",
                                                "Access-Control-Request-Headers": "content-type,x-user-id"})
    assert r.status_code == 200 and "x-user-id" in r.headers["access-control-allow-headers"].lower()
    r = post(client, {**ALICE, "Origin": "http://localhost:3000"})
    assert "retry-after" in r.headers["access-control-expose-headers"].lower()
