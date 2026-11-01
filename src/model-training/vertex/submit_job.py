"""Submit the BrickedUp LoRA fine-tune as a Vertex AI CustomJob (custom container). NOT RUN: no GCP on the dev Mac.

    uv run --extra vertex python vertex/submit_job.py --machine l4 --config configs/vertex-l4-qwen1.5b.json \
        --dataset v1 --run-name qwen15-r16-v1 [--max-steps K] [--sync] [--dry-run]

Environment (all required unless --dry-run):
    GCP_PROJECT            project id
    GCP_REGION             default us-central1 (L4 + A100 both available there)
    GCS_BUCKET             bucket holding data/ ; mounted in the job at /gcs/<bucket> by Cloud Storage FUSE
    STAGING_BUCKET         gs://... for Vertex staging (default gs://$GCS_BUCKET/vertex-staging)
    TRAINER_IMAGE_URI      default $GCP_REGION-docker.pkg.dev/$GCP_PROJECT/brickedup/trainer:latest
    VERTEX_SERVICE_ACCOUNT service account the job runs as (needs storage.objectAdmin on the bucket)
    WANDB_API_KEY          optional: passed as an env var so the job logs online to W&B project `brickedup`
                           (prefer a Secret Manager secret in production; see vertex/README.md)

No base_output_dir is set (so no $AIP_MODEL_DIR): outputs already land in the bucket through the FUSE mount.
The job reads $DATA_DIR/processed/train/<dataset>/ and writes $DATA_DIR/models/<run-name>/ with
DATA_DIR=/gcs/<bucket>/data, i.e. straight into the bucket. That is the same contract as the local run.
"""

from __future__ import annotations

import argparse
import json
import os
import sys

MACHINES = {
    # name: (machine_type, accelerator_type, accelerator_count, approx on-demand USD/hour incl. GPU, us-central1)
    "l4": ("g2-standard-8", "NVIDIA_L4", 1, 0.85),
    "a100": ("a2-highgpu-1g", "NVIDIA_TESLA_A100", 1, 3.70),
    "t4": ("n1-standard-8", "NVIDIA_TESLA_T4", 1, 0.73),
}


def build_job_spec(args, env) -> dict:
    project = env.get("GCP_PROJECT", "<project>")
    region = env.get("GCP_REGION", "us-central1")
    bucket = env.get("GCS_BUCKET", "<bucket>")
    image = env.get("TRAINER_IMAGE_URI") or f"{region}-docker.pkg.dev/{project}/brickedup/trainer:latest"
    machine_type, accel, count, usd = MACHINES[args.machine]
    data_dir = f"/gcs/{bucket}/data"
    # image entrypoint is `trainer`: trainer --data-dir D train --dataset V --run-name R [...]
    cmd_args = ["--data-dir", data_dir, "train", "--dataset", args.dataset, "--run-name", args.run_name,
                "--config", args.config]
    if args.max_steps:
        cmd_args += ["--max-steps", str(args.max_steps)]
    cmd_args += args.extra
    env_vars = [{"name": "DATA_DIR", "value": data_dir}, {"name": "WANDB_PROJECT", "value": "brickedup"},
                {"name": "HF_HUB_ENABLE_HF_TRANSFER", "value": "0"}]
    if env.get("WANDB_API_KEY"):
        env_vars.append({"name": "WANDB_API_KEY", "value": env["WANDB_API_KEY"]})
    else:
        env_vars.append({"name": "WANDB_MODE", "value": "offline"})
    return {
        "display_name": f"brickedup-train-{args.run_name}",
        "project": project, "location": region,
        "staging_bucket": env.get("STAGING_BUCKET") or f"gs://{bucket}/vertex-staging",
        "service_account": env.get("VERTEX_SERVICE_ACCOUNT"),
        "worker_pool_specs": [{
            "machine_spec": {"machine_type": machine_type, "accelerator_type": accel, "accelerator_count": count},
            "replica_count": 1,
            "disk_spec": {"boot_disk_type": "pd-ssd", "boot_disk_size_gb": 100},
            "container_spec": {"image_uri": image, "args": cmd_args, "env": env_vars},
        }],
        "approx_usd_per_hour": usd,
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--machine", choices=sorted(MACHINES), default="l4")
    p.add_argument("--config", default="configs/vertex-l4-qwen1.5b.json", help="path inside the image")
    p.add_argument("--dataset", required=True, help="processed/train/<dataset>")
    p.add_argument("--run-name", required=True)
    p.add_argument("--max-steps", type=int)
    p.add_argument("--timeout-hours", type=float, default=6)
    p.add_argument("--sync", action="store_true", help="block until the job finishes")
    p.add_argument("--dry-run", action="store_true", help="print the job spec and exit")
    p.add_argument("extra", nargs="*", help="extra brickedup-train flags after --")
    a = p.parse_args(argv)
    spec = build_job_spec(a, os.environ)
    if a.dry_run:
        print(json.dumps(spec, indent=2))
        return 0
    for k in ("GCP_PROJECT", "GCS_BUCKET"):
        if not os.environ.get(k):
            p.error(f"${k} is not set")

    from google.cloud import aiplatform

    aiplatform.init(project=spec["project"], location=spec["location"], staging_bucket=spec["staging_bucket"])
    job = aiplatform.CustomJob(display_name=spec["display_name"], worker_pool_specs=spec["worker_pool_specs"],
                               labels={"app": "brickedup", "stage": "train"})
    job.run(service_account=spec["service_account"], timeout=int(a.timeout_hours * 3600), sync=a.sync,
            restart_job_on_worker_restart=False)
    if not a.sync:
        job.wait_for_resource_creation()
    print(json.dumps({"job": job.resource_name, "state": str(job.state),
                      "console": f"https://console.cloud.google.com/vertex-ai/training/custom-jobs?project={spec['project']}"}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
