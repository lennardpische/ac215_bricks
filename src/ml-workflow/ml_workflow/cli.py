"""ml-workflow: compile, submit, schedule or locally run the BrickedUp training pipeline.

    ml-workflow compile [--out pipeline.yaml] [--registry REG] [--tag TAG] [--no-gpu]
    ml-workflow run --project P --region R --pipeline-root gs://BUCKET/pipelines [--param k=v ...] [--schedule CRON]
    ml-workflow trigger --source code|data [--key SHA] --project P --bucket B [--dry-run] [--force] [--param k=v ...]
    ml-workflow local [--mode compose|uv] [--dry-run] [--steps collect,preprocess] [--param k=v ...]

Pipeline parameters (--param): data_dir, snapshot_id, scrape_limit, dataset_version, n_procedural, run_name,
max_steps, train_config, validity_threshold, footprint_iou_threshold. See steps.py for defaults and README.md for what each step reads and writes.
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from .steps import DEFAULT_PARAMS

HERE = Path(__file__).resolve().parent.parent  # src/ml-workflow
DEFAULT_SPEC = HERE / "pipeline.yaml"


def parse_params(pairs: list[str]) -> dict:
    out: dict = {}
    for pair in pairs:
        if "=" not in pair:
            raise SystemExit(f"--param expects key=value, got {pair!r}")
        k, v = pair.split("=", 1)
        if k not in DEFAULT_PARAMS:
            raise SystemExit(f"unknown pipeline parameter {k!r}; known: {', '.join(DEFAULT_PARAMS)}")
        out[k] = type(DEFAULT_PARAMS[k])(v)  # int/float/str like the default
    return out


def build_parser() -> argparse.ArgumentParser:
    from .pipeline import DEFAULT_ACCELERATOR, DEFAULT_REGISTRY, DEFAULT_TAG

    ap = argparse.ArgumentParser(prog="ml-workflow", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="command", required=True)

    c = sub.add_parser("compile", help="write the KFP v2 pipeline spec (YAML, the format Vertex AI accepts)")
    c.add_argument("--out", type=Path, default=DEFAULT_SPEC)
    c.add_argument("--registry", default=os.environ.get("ARTIFACT_REGISTRY", DEFAULT_REGISTRY),
                   help=f"<region>-docker.pkg.dev/<project>/<repo> (default $ARTIFACT_REGISTRY or {DEFAULT_REGISTRY})")
    c.add_argument("--tag", default=os.environ.get("IMAGE_TAG", DEFAULT_TAG))
    c.add_argument("--accelerator", default=DEFAULT_ACCELERATOR, help="GPU for the train step (default %(default)s)")
    c.add_argument("--no-gpu", action="store_true", help="train on CPU (smoke runs)")

    r = sub.add_parser("run", help="submit the compiled spec to Vertex AI Pipelines (needs GCP credentials)")
    r.add_argument("--project", default=os.environ.get("GCP_PROJECT_ID"), required=os.environ.get("GCP_PROJECT_ID") is None)
    r.add_argument("--region", default=os.environ.get("GCP_REGION", "us-central1"))
    r.add_argument("--pipeline-root", required=True, help="gs://<bucket>/pipelines")
    r.add_argument("--spec", type=Path, default=DEFAULT_SPEC)
    r.add_argument("--service-account", default=os.environ.get("PIPELINE_SA"))
    r.add_argument("--param", action="append", default=[], metavar="KEY=VALUE")
    r.add_argument("--no-cache", action="store_true")
    r.add_argument("--wait", action="store_true", help="block until the run finishes (default: submit and return)")
    r.add_argument("--schedule", metavar="CRON", help='create a recurring schedule instead, e.g. "0 6 * * 1"')

    t = sub.add_parser("trigger", help="automatic retraining: submit a run unless one is active, the key was seen "
                                       "or the cooldown is on (see trigger.py)")
    t.add_argument("--source", choices=["code", "data"], required=True)
    t.add_argument("--key", help="what makes this event unique: the commit sha (code); default the snapshot in data/raw/LATEST")
    t.add_argument("--project", default=os.environ.get("GCP_PROJECT_ID"), required=os.environ.get("GCP_PROJECT_ID") is None)
    t.add_argument("--region", default=os.environ.get("GCP_REGION", "us-central1"))
    t.add_argument("--bucket", default=os.environ.get("GCS_BUCKET_DATA"), required=os.environ.get("GCS_BUCKET_DATA") is None)
    t.add_argument("--service-account", default=os.environ.get("PIPELINE_SA"))
    t.add_argument("--template", help="compiled spec, gs:// or a file (default gs://<bucket>/pipelines/templates/pipeline.yaml)")
    t.add_argument("--cooldown-hours", type=float, default=6.0)
    t.add_argument("--param", action="append", default=[], metavar="KEY=VALUE")
    t.add_argument("--force", action="store_true", help="ignore dedupe and cooldown (never the one-run-at-a-time check)")
    t.add_argument("--dry-run", action="store_true", help="decide and print, submit and record nothing")

    lo = sub.add_parser("local", help="run the same steps locally in DAG order, no GCP")
    lo.add_argument("--mode", choices=["compose", "uv"], default="compose")
    lo.add_argument("--dry-run", action="store_true", help="print the commands, run nothing")
    lo.add_argument("--steps", help="comma-separated subset of collect,preprocess,train,infer,evaluate")
    lo.add_argument("--param", action="append", default=[], metavar="KEY=VALUE")
    lo.add_argument("--repo", type=Path, help="repo root (default: found from the working directory)")
    return ap


def cmd_compile(a) -> int:
    from .pipeline import compile_pipeline

    a.out.parent.mkdir(parents=True, exist_ok=True)
    compile_pipeline(str(a.out), registry=a.registry, tag=a.tag, accelerator=None if a.no_gpu else a.accelerator)
    print(f"wrote {a.out}")
    return 0


def cmd_run(a, aiplatform=None) -> int:
    if aiplatform is None:
        from google.cloud import aiplatform
    from .pipeline import PIPELINE_NAME

    if not a.spec.exists():
        raise SystemExit(f"{a.spec} not found; run `ml-workflow compile` first")
    params = parse_params(a.param)
    aiplatform.init(project=a.project, location=a.region, staging_bucket=a.pipeline_root.rsplit("/pipelines", 1)[0])
    job = aiplatform.PipelineJob(
        display_name=PIPELINE_NAME,
        template_path=str(a.spec),
        pipeline_root=a.pipeline_root,
        parameter_values=params,
        # None, not True: a job-level True overrides every task's own setting, so collect -- compiled as
        # never-cached -- was skipped on a re-run with the same snapshot. None leaves the per-task choices.
        enable_caching=False if a.no_cache else None,
        labels={"app": "brickedup", "milestone": "m3"},
    )
    if a.schedule:
        sched = job.create_schedule(cron=a.schedule, display_name=f"{PIPELINE_NAME}-schedule",
                                    max_concurrent_run_count=1, service_account=a.service_account)
        print(f"created schedule {getattr(sched, 'resource_name', sched)} ({a.schedule})")
        return 0
    if a.wait:
        job.run(service_account=a.service_account)
    else:
        job.submit(service_account=a.service_account)
    print(f"submitted {getattr(job, 'resource_name', PIPELINE_NAME)}")
    return 0


def cmd_trigger(a, storage_client=None, aiplatform=None) -> int:
    from .trigger import Config, fire

    if a.source == "code" and not a.key:
        raise SystemExit("--source code needs --key (the commit sha)")
    cfg = Config(project=a.project, region=a.region, bucket=a.bucket, service_account=a.service_account,
                 template=a.template, cooldown_hours=a.cooldown_hours, params=parse_params(a.param),
                 dry_run=a.dry_run, force=a.force)
    fire(a.source, cfg, key=a.key, storage_client=storage_client, aiplatform=aiplatform)
    return 0   # a skip is a decision, not a failure


def cmd_local(a) -> int:
    from .local import run_local

    only = [s.strip() for s in a.steps.split(",")] if a.steps else None
    return run_local(params=parse_params(a.param), mode=a.mode, dry_run=a.dry_run, only=only, repo=a.repo)


def main(argv: list[str] | None = None) -> int:
    a = build_parser().parse_args(argv)
    return {"compile": cmd_compile, "run": cmd_run, "trigger": cmd_trigger, "local": cmd_local}[a.command](a)


if __name__ == "__main__":
    sys.exit(main())
