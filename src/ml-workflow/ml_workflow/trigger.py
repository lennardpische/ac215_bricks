"""Automatic retraining: submit the pipeline when new data lands or the training code changes, once per event.

Two callers, one guard:

  new data  a Cloud Run function (trigger_function/main.py) on a Pub/Sub notification for gs://<bucket>/data/raw/LATEST.
            LATEST is written after a snapshot is complete (the collector's own contract, and the documented way
            to publish one by hand), so one snapshot is one event, not one event per file.
  code      .github/workflows/retrain.yml -> `ml-workflow trigger --source code --key <commit sha>`, after it has
            rebuilt the images and uploaded the compiled template.

Before anything is submitted, in this order:
  1. one at a time: a brickedup-train run is still queued or running -> skip (the project holds one L4 anyway)
  2. dedupe: this key (snapshot id, commit sha) was submitted before -> skip. The pipeline's own collect step
     rewrites LATEST with the snapshot it was given, and this is what stops that from triggering another run.
  3. cooldown: the last automatic submission was under cooldown_hours ago -> skip
--force skips 2 and 3, never 1. --dry-run (DRY_RUN=1 for the function) decides and logs; it submits and records
nothing.

The record is gs://<bucket>/pipelines/triggers/state.json, written with a generation precondition: of two events
at the same moment only one write succeeds, and the other event is skipped instead of launching a second run.
Both triggers train on the newest complete snapshot (collect reuses it, see steps.py), with the template in
gs://<bucket>/pipelines/templates/pipeline.yaml, which retrain.yml keeps current. The gate decides what deploys.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta, timezone

from google.api_core.exceptions import PreconditionFailed

from .cli import parse_params
from .steps import PIPELINE_NAME

LATEST_BLOB = "data/raw/LATEST"
STATE_BLOB = "pipelines/triggers/state.json"
TEMPLATE_BLOB = "pipelines/templates/pipeline.yaml"
ACTIVE_STATES = {"PIPELINE_STATE_QUEUED", "PIPELINE_STATE_PENDING", "PIPELINE_STATE_RUNNING",
                 "PIPELINE_STATE_CANCELLING", "PIPELINE_STATE_PAUSED"}


@dataclass
class Config:
    project: str
    region: str
    bucket: str
    service_account: str | None = None
    template: str | None = None          # default gs://<bucket>/pipelines/templates/pipeline.yaml
    cooldown_hours: float = 6.0
    params: dict = field(default_factory=dict)
    dry_run: bool = False
    force: bool = False

    @property
    def template_uri(self) -> str:
        return self.template or f"gs://{self.bucket}/{TEMPLATE_BLOB}"

    @classmethod
    def from_env(cls, env=os.environ) -> "Config":
        """The function's settings (deploy.sh sets them)."""
        return cls(
            project=env["GCP_PROJECT_ID"],
            region=env.get("GCP_REGION", "us-central1"),
            bucket=env["GCS_BUCKET_DATA"],
            service_account=env.get("PIPELINE_SA") or None,
            template=env.get("PIPELINE_TEMPLATE") or None,
            cooldown_hours=float(env.get("COOLDOWN_HOURS", "6")),
            params=parse_params(env.get("PIPELINE_PARAMS", "").split()),   # "max_steps=30 n_procedural=40"
            dry_run=env.get("DRY_RUN", "1") != "0",   # armed only when deploy.sh says so explicitly
        )


def run_name_for(source: str, key: str, now: datetime) -> str:
    """auto-data-m5-buildings-20261212-1003: unique per submission, and a valid folder name under models/."""
    slug = re.sub(r"[^a-z0-9]+", "-", key.lower()).strip("-")[:24].strip("-")
    return f"auto-{source}-{slug}-{now:%Y%m%d-%H%M}"


def check(state: dict, key: str, now: datetime, cooldown_hours: float, active: list[str],
          force: bool = False) -> tuple[bool, str]:
    """(go, reason): the three guards in the module docstring, as a pure function."""
    if active:
        return False, f"a pipeline run is still active ({active[0]}); one at a time"
    if force:
        return True, "forced"
    seen = state.get("keys", {}).get(key)
    if seen:
        return False, f"{key} was already submitted as {seen['run_name']} at {seen['submitted_at']}"
    last = state.get("last_submitted_at")
    if last:
        wait = datetime.fromisoformat(last) + timedelta(hours=cooldown_hours) - now
        if wait > timedelta(0):
            return False, f"cooldown: last automatic run at {last}, next allowed in {wait.total_seconds() / 3600:.1f} h"
    return True, "new key, nothing running, cooldown over"


def latest_snapshot(bucket) -> str:
    """The snapshot id in data/raw/LATEST, if that snapshot is complete (manifest and buildings present)."""
    blob = bucket.get_blob(LATEST_BLOB)
    if blob is None:
        raise ValueError(f"gs://{bucket.name}/{LATEST_BLOB} missing; no snapshot published")
    snap = blob.download_as_text().strip()
    for rel in ("manifest.json", "buildings/buildings.jsonl"):
        if bucket.get_blob(f"data/raw/{snap}/{rel}") is None:
            raise ValueError(f"snapshot {snap!r} has no {rel}; not a complete buildings snapshot")
    return snap


def load_state(bucket) -> tuple[dict, int]:
    """(state, generation); generation 0 means "does not exist yet", which is also the precondition to create it."""
    blob = bucket.get_blob(STATE_BLOB)
    if blob is None:
        return {}, 0
    return json.loads(blob.download_as_text()), blob.generation


def save_state(bucket, state: dict, generation: int | None) -> None:
    bucket.blob(STATE_BLOB).upload_from_string(json.dumps(state, indent=2) + "\n", content_type="application/json",
                                               if_generation_match=generation)


def active_runs(aiplatform, cfg: Config) -> list[str]:
    jobs = aiplatform.PipelineJob.list(filter=f'display_name="{PIPELINE_NAME}"', project=cfg.project,
                                       location=cfg.region)
    return [j.resource_name for j in jobs if j.state.name in ACTIVE_STATES]


def fire(source: str, cfg: Config, key: str | None = None, storage_client=None, aiplatform=None,
         now: datetime | None = None) -> dict:
    """Decide and (unless dry run) submit. source "data": key = the snapshot; "code": key = the commit sha."""
    if storage_client is None:
        from google.cloud import storage
        storage_client = storage.Client(project=cfg.project)
    if aiplatform is None:
        from google.cloud import aiplatform
    now = now or datetime.now(timezone.utc)
    bucket = storage_client.bucket(cfg.bucket)
    result = {"source": source, "key": key, "dry_run": cfg.dry_run}

    params = dict(cfg.params)
    try:
        params.setdefault("snapshot_id", latest_snapshot(bucket))
    except ValueError as e:
        return log({**result, "action": "skipped", "reason": str(e)})
    key = key or params["snapshot_id"]
    params.setdefault("run_name", run_name_for(source, key, now))
    result.update(key=key, run_name=params["run_name"], params=params)

    state, generation = load_state(bucket)
    go, reason = check(state, key, now, cfg.cooldown_hours, active_runs(aiplatform, cfg), cfg.force)
    if not go:
        return log({**result, "action": "skipped", "reason": reason})
    if cfg.dry_run:
        return log({**result, "action": "dry-run", "reason": f"{reason}; would submit"})

    entry = {"source": source, "run_name": params["run_name"], "submitted_at": now.isoformat(timespec="seconds")}
    claimed = {**state, "last_submitted_at": entry["submitted_at"], "keys": {**state.get("keys", {}), key: entry}}
    try:
        save_state(bucket, claimed, generation)
    except PreconditionFailed:
        return log({**result, "action": "skipped", "reason": "another trigger updated the state first"})

    try:
        aiplatform.init(project=cfg.project, location=cfg.region, staging_bucket=f"gs://{cfg.bucket}")
        job = aiplatform.PipelineJob(
            display_name=PIPELINE_NAME,
            template_path=cfg.template_uri,
            pipeline_root=f"gs://{cfg.bucket}/pipelines",
            parameter_values=params,
            enable_caching=None,   # each task's compiled setting, as `ml-workflow run` does
            labels={"app": "brickedup", "trigger": source},
        )
        job.submit(service_account=cfg.service_account)
    except Exception:
        # give the key and the cooldown back, so the next event (or a re-run of the workflow) can try again
        save_state(bucket, state, None)
        raise
    return log({**result, "action": "submitted", "reason": reason, "job": getattr(job, "resource_name", None)})


def log(result: dict) -> dict:
    print(json.dumps(result, default=str), flush=True)   # one JSON line: Cloud Logging and Actions both show it
    return result


def handle_pubsub_event(event, storage_client=None, aiplatform=None, env=os.environ) -> dict | None:
    """The function's body: a Cloud Storage notification (via Pub/Sub) for data/raw/LATEST -> fire("data").

    The bucket notification is already filtered to that object name; checking again here costs nothing and
    keeps a mis-scoped notification from turning every file write into a retraining attempt.
    """
    data = getattr(event, "data", event)
    attrs = (data.get("message") or {}).get("attributes") or {}
    cfg = Config.from_env(env)
    if (attrs.get("eventType"), attrs.get("bucketId"), attrs.get("objectId")) != ("OBJECT_FINALIZE", cfg.bucket, LATEST_BLOB):
        return log({"action": "ignored", "object": f"{attrs.get('bucketId')}/{attrs.get('objectId')}",
                    "event": attrs.get("eventType")})
    return fire("data", cfg, storage_client=storage_client, aiplatform=aiplatform)
