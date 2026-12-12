"""The retraining triggers: guards, state, submission and the function's event filter, with GCS and Vertex faked."""

import json
from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from google.api_core.exceptions import PreconditionFailed

from ml_workflow import trigger
from ml_workflow.cli import main

NOW = datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc)
BUCKET = "b"


class FakeBlob:
    def __init__(self, bucket, name):
        self.bucket, self.name = bucket, name

    @property
    def generation(self):
        return self.bucket.gen[self.name]

    def download_as_text(self):
        return self.bucket.store[self.name]

    def upload_from_string(self, text, content_type=None, if_generation_match=None):
        if self.bucket.fail_writes:
            self.bucket.fail_writes -= 1
            raise PreconditionFailed("generation mismatch")
        if if_generation_match is not None and if_generation_match != self.bucket.gen.get(self.name, 0):
            raise PreconditionFailed("generation mismatch")
        self.bucket.store[self.name] = text
        self.bucket.gen[self.name] = self.bucket.gen.get(self.name, 0) + 1


class FakeBucket:
    def __init__(self, store):
        self.name, self.store, self.gen, self.fail_writes = BUCKET, dict(store), {k: 1 for k in store}, 0

    def get_blob(self, name):
        return FakeBlob(self, name) if name in self.store else None

    def blob(self, name):
        return FakeBlob(self, name)

    def state(self):
        return json.loads(self.store[trigger.STATE_BLOB]) if trigger.STATE_BLOB in self.store else None


def snapshot(snap="s2"):
    return {trigger.LATEST_BLOB: snap + "\n", f"data/raw/{snap}/manifest.json": "{}",
            f"data/raw/{snap}/buildings/buildings.jsonl": "{}\n"}


class FakeStorage:
    def __init__(self, bucket):
        self.b = bucket

    def bucket(self, name):
        assert name == BUCKET
        return self.b


def fake_aiplatform(active=(), fail_submit=False):
    calls = {"jobs": [], "submitted": [], "init": None}

    class PipelineJob:
        def __init__(self, **kw):
            self.kw, self.resource_name = kw, "projects/p/locations/r/pipelineJobs/new"
            calls["jobs"].append(kw)

        @staticmethod
        def list(filter, project, location):
            assert 'display_name="brickedup-train"' in filter
            return [SimpleNamespace(resource_name=f"job-{s}", state=SimpleNamespace(name=s))
                    for s in ["PIPELINE_STATE_SUCCEEDED", "PIPELINE_STATE_FAILED", *active]]

        def submit(self, service_account=None):
            if fail_submit:
                raise RuntimeError("quota")
            calls["submitted"].append(service_account)

    return SimpleNamespace(PipelineJob=PipelineJob, init=lambda **kw: calls.update(init=kw)), calls


def cfg(**kw):
    return trigger.Config(**{"project": "p", "region": "r", "bucket": BUCKET, "service_account": "sa@x", **kw})


def fire(bucket, aip, source="data", key=None, now=NOW, **kw):
    return trigger.fire(source, cfg(**kw), key=key, storage_client=FakeStorage(bucket), aiplatform=aip, now=now)


# ---- the guards, as a pure function

def test_check_order_and_reasons():
    seen = {"keys": {"s1": {"run_name": "r1", "submitted_at": "2026-12-11T00:00:00+00:00"}},
            "last_submitted_at": (NOW - timedelta(hours=1)).isoformat()}
    assert trigger.check({}, "s1", NOW, 6, ["job-1"]) == (False, "a pipeline run is still active (job-1); one at a time")
    assert trigger.check(seen, "s1", NOW, 6, [], force=True)[0] is True
    assert trigger.check(seen, "s1", NOW, 0, [], force=False)[1].startswith("s1 was already submitted as r1")
    go, reason = trigger.check(seen, "s2", NOW, 6, [])
    assert not go and "cooldown" in reason and "5.0 h" in reason
    assert trigger.check(seen, "s2", NOW, 1, [])[0] is True      # exactly at the end of the cooldown
    assert trigger.check({}, "s2", NOW, 6, [])[0] is True


def test_force_never_overrides_an_active_run():
    assert trigger.check({}, "k", NOW, 6, ["job"], force=True)[0] is False


def test_run_name_is_a_safe_folder_name():
    assert trigger.run_name_for("data", "M5 Buildings/Extra", NOW) == "auto-data-m5-buildings-extra-20261212-1000"
    assert trigger.run_name_for("code", "0123456789abcdef0123456789abcdef", NOW) == "auto-code-0123456789abcdef01234567-20261212-1000"


# ---- fire: state, dedupe, submission

def test_new_snapshot_submits_and_records():
    bucket, (aip, calls) = FakeBucket(snapshot("s2")), fake_aiplatform()
    r = fire(bucket, aip)
    assert r["action"] == "submitted" and r["key"] == "s2"
    job = calls["jobs"][0]
    assert job["template_path"] == "gs://b/pipelines/templates/pipeline.yaml"
    assert job["pipeline_root"] == "gs://b/pipelines"
    assert job["parameter_values"] == {"snapshot_id": "s2", "run_name": "auto-data-s2-20261212-1000"}
    assert job["labels"] == {"app": "brickedup", "trigger": "data"} and job["enable_caching"] is None
    assert calls["submitted"] == ["sa@x"] and calls["init"]["project"] == "p"
    state = bucket.state()
    assert state["keys"]["s2"]["run_name"] == "auto-data-s2-20261212-1000"
    assert state["last_submitted_at"] == NOW.isoformat(timespec="seconds")


def test_same_snapshot_twice_submits_once():
    """The pipeline's own collect rewrites LATEST with the snapshot it was given; that must not loop."""
    bucket, (aip, calls) = FakeBucket(snapshot("s2")), fake_aiplatform()
    fire(bucket, aip)
    r = fire(bucket, aip, now=NOW + timedelta(days=2))
    assert r["action"] == "skipped" and "already submitted" in r["reason"]
    assert len(calls["submitted"]) == 1


def test_burst_of_new_snapshots_is_held_by_the_cooldown():
    bucket, (aip, calls) = FakeBucket(snapshot("s2")), fake_aiplatform()
    fire(bucket, aip)
    bucket.store.update(snapshot("s3"))
    r = fire(bucket, aip, now=NOW + timedelta(minutes=5))
    assert r["action"] == "skipped" and "cooldown" in r["reason"]
    assert fire(bucket, aip, now=NOW + timedelta(hours=7))["action"] == "submitted"
    assert len(calls["submitted"]) == 2


def test_active_run_skips():
    bucket, (aip, calls) = FakeBucket(snapshot()), fake_aiplatform(active=["PIPELINE_STATE_RUNNING"])
    r = fire(bucket, aip)
    assert r["action"] == "skipped" and "job-PIPELINE_STATE_RUNNING" in r["reason"]
    assert calls["jobs"] == [] and bucket.state() is None


def test_dry_run_submits_and_records_nothing():
    bucket, (aip, calls) = FakeBucket(snapshot()), fake_aiplatform()
    r = fire(bucket, aip, dry_run=True)
    assert r["action"] == "dry-run" and "would submit" in r["reason"]
    assert calls["jobs"] == [] and bucket.state() is None


def test_incomplete_snapshot_is_skipped():
    store = snapshot("s2")
    del store["data/raw/s2/buildings/buildings.jsonl"]
    bucket, (aip, calls) = FakeBucket(store), fake_aiplatform()
    r = fire(bucket, aip)
    assert r["action"] == "skipped" and "buildings/buildings.jsonl" in r["reason"]
    assert fire(FakeBucket({}), aip)["reason"].endswith("no snapshot published")
    assert calls["jobs"] == []


def test_losing_the_race_skips():
    """Two events at once: the state write of the second fails its generation precondition."""
    bucket, (aip, calls) = FakeBucket(snapshot()), fake_aiplatform()
    bucket.fail_writes = 1
    r = fire(bucket, aip)
    assert r["action"] == "skipped" and "another trigger" in r["reason"]
    assert calls["jobs"] == []


def test_failed_submit_gives_the_key_back():
    bucket, (aip, _) = FakeBucket(snapshot()), fake_aiplatform(fail_submit=True)
    with pytest.raises(RuntimeError):
        fire(bucket, aip)
    assert bucket.state() == {}
    aip_ok, calls = fake_aiplatform()
    assert fire(bucket, aip_ok)["action"] == "submitted"


def test_code_trigger_trains_on_the_latest_snapshot_with_extra_params():
    bucket, (aip, calls) = FakeBucket(snapshot("s2")), fake_aiplatform()
    r = fire(bucket, aip, source="code", key="abc1234", params={"max_steps": 30}, template="gs://b/t.yaml")
    assert r["action"] == "submitted"
    job = calls["jobs"][0]
    assert job["parameter_values"] == {"max_steps": 30, "snapshot_id": "s2", "run_name": "auto-code-abc1234-20261212-1000"}
    assert job["template_path"] == "gs://b/t.yaml" and job["labels"]["trigger"] == "code"
    assert "abc1234" in bucket.state()["keys"]


# ---- the Cloud Run function's body

ENV = {"GCP_PROJECT_ID": "p", "GCS_BUCKET_DATA": BUCKET, "PIPELINE_SA": "sa@x", "DRY_RUN": "0",
       "PIPELINE_PARAMS": "max_steps=30 n_procedural=40"}


def event(object_id, event_type="OBJECT_FINALIZE", bucket=BUCKET):
    return SimpleNamespace(data={"message": {"attributes": {"eventType": event_type, "bucketId": bucket,
                                                            "objectId": object_id}}})


def test_config_from_env_defaults_to_dry_run():
    c = trigger.Config.from_env({"GCP_PROJECT_ID": "p", "GCS_BUCKET_DATA": BUCKET})
    assert c.dry_run is True and c.region == "us-central1" and c.cooldown_hours == 6 and c.params == {}
    assert trigger.Config.from_env(ENV).params == {"max_steps": 30, "n_procedural": 40}


@pytest.mark.parametrize("ev", [event("data/raw/s2/manifest.json"), event("data/raw/LATEST", "OBJECT_DELETE"),
                                event("data/raw/LATEST", bucket="other"), event("data/raw/LATEST.tmp")])
def test_event_filter_ignores_everything_but_latest(ev):
    bucket, (aip, calls) = FakeBucket(snapshot()), fake_aiplatform()
    r = trigger.handle_pubsub_event(ev, storage_client=FakeStorage(bucket), aiplatform=aip, env=ENV)
    assert r["action"] == "ignored" and calls["jobs"] == []


def test_latest_event_submits_with_the_functions_params():
    bucket, (aip, calls) = FakeBucket(snapshot("s2")), fake_aiplatform()
    r = trigger.handle_pubsub_event(event("data/raw/LATEST"), storage_client=FakeStorage(bucket), aiplatform=aip, env=ENV)
    assert r["action"] == "submitted"
    assert calls["jobs"][0]["parameter_values"]["n_procedural"] == 40


# ---- the CLI the GitHub workflow calls

def test_cli_trigger_code(monkeypatch, capsys):
    bucket, (aip, calls) = FakeBucket(snapshot("s2")), fake_aiplatform()
    import ml_workflow.cli as cli

    real = cli.cmd_trigger
    monkeypatch.setattr(cli, "cmd_trigger", lambda a: real(a, storage_client=FakeStorage(bucket), aiplatform=aip))
    assert main(["trigger", "--source", "code", "--key", "abc", "--project", "p", "--bucket", BUCKET,
                 "--param", "max_steps=30", "--dry-run"]) == 0
    out = json.loads(capsys.readouterr().out.strip().splitlines()[-1])
    assert out["action"] == "dry-run" and out["params"]["max_steps"] == 30 and calls["jobs"] == []


def test_cli_trigger_code_needs_a_key():
    with pytest.raises(SystemExit):
        main(["trigger", "--source", "code", "--project", "p", "--bucket", BUCKET])
