# Training on Vertex AI (serverless custom job)

**Status: image built, job blocked on GPU quota (Lenny, 5 Nov 2026).** From an Editor account on `ac215-bricks`:
Cloud Build built and pushed `trainer:v1` (build `91508444`, 15 min 51 s, log in `evidence/cloudbuild-trainer-v1.txt`)
and the v1 training data is at `gs://ac215-bricks-data/data/processed/train/v1/`. `submit_job.py --dry-run` prints the
spec; the real submit (L4, run `qwen15-r16-v1`, W&B online) was refused with
`429 ... custom_model_training_nvidia_l4_gpus` because the project's Vertex training quota is 0 for every GPU type
(checked through the Service Usage API). A quota increase for 1 L4 in us-central1 has been requested; the job runs
unchanged once it is granted. Two things learned: `submit_job.py` needs Application Default Credentials
(`gcloud auth application-default login`), not just `gcloud auth login`; and without a custom service account the
job runs as the default compute service account (`<project-number>-compute@developer.gserviceaccount.com`), which
Editor can use without granting roles.

## What runs

One Vertex AI **CustomJob** with one worker: our trainer image (`../Dockerfile`), entrypoint `trainer` (`trainer --data-dir D train --dataset V --run-name R`),
on a GPU machine. Data and outputs go through the Cloud Storage FUSE mount Vertex provides at `/gcs/<bucket>`, so
the job uses the same paths as a local run:

    reads   /gcs/$GCS_BUCKET/data/processed/train/<dataset>/{train,val}.jsonl
    writes  /gcs/$GCS_BUCKET/data/models/<run-name>/{adapter/, run_card.json, metrics.csv, loss.png, samples.jsonl}

| option | machine | GPU | use | approx on-demand price (us-central1) |
|---|---|---|---|---|
| `--machine l4` (default) | g2-standard-8 | 1x L4 24 GB | Qwen2.5-Coder-1.5B LoRA bf16 (or 7B QLoRA) | ~$0.85/h |
| `--machine a100` | a2-highgpu-1g | 1x A100 40 GB | Qwen2.5-Coder-7B QLoRA/LoRA, longer contexts | ~$3.70/h |
| `--machine t4` | n1-standard-8 | 1x T4 16 GB | fallback if L4 quota is missing (no bf16; slower) | ~$0.73/h |

Prices are list-price estimates (machine + GPU, Vertex training surcharge included) as of late 2026; check the
[Vertex pricing page](https://cloud.google.com/vertex-ai/pricing#custom-trained_models) before relying on them.

**Cost estimate.** With ~5k examples x ~500 tokens x 3 epochs (~7.5M tokens), Qwen2.5-Coder-1.5B LoRA on one L4
runs at roughly 2-3k tokens/s, so ~1 h of training plus ~10 min of image pull and model download: **~$1-1.5 per
run**. The 7B QLoRA option on an A100 is ~2-3 h: **~$8-12 per run**. Artifact Registry storage for the ~8 GB image
is ~$0.10/GB-month. The smoke config (`--max-steps 30`) costs a few cents beyond startup.

## One-time setup

```bash
export GCP_PROJECT=<your-project> GCP_REGION=us-central1 GCS_BUCKET=<your-bucket>
export TRAINER_IMAGE_URI=$GCP_REGION-docker.pkg.dev/$GCP_PROJECT/brickedup/trainer:v1
export VERTEX_SERVICE_ACCOUNT=brickedup-trainer@$GCP_PROJECT.iam.gserviceaccount.com

gcloud config set project $GCP_PROJECT
gcloud services enable aiplatform.googleapis.com artifactregistry.googleapis.com cloudbuild.googleapis.com
gcloud artifacts repositories create brickedup --repository-format=docker --location=$GCP_REGION
gcloud iam service-accounts create brickedup-trainer
gcloud storage buckets add-iam-policy-binding gs://$GCS_BUCKET \
    --member=serviceAccount:$VERTEX_SERVICE_ACCOUNT --role=roles/storage.objectAdmin
gcloud projects add-iam-policy-binding $GCP_PROJECT \
    --member=serviceAccount:$VERTEX_SERVICE_ACCOUNT --role=roles/aiplatform.user
# upload the training data (workstream F's output) to the bucket
gcloud storage cp -r data/processed/train/v1 gs://$GCS_BUCKET/data/processed/train/
```

## Build and push the image (linux/amd64)

From the repo root (the build context is `src/`, so the compiler JS is copied in for sample compilation):

```bash
# Cloud Build (no local Docker needed; builds amd64 natively)
gcloud builds submit src --config src/model-training/vertex/cloudbuild.yaml \
    --substitutions=_REGION=$GCP_REGION,_REPO=brickedup,_TAG=v1

# or locally with buildx (Apple Silicon must cross-build for amd64)
gcloud auth configure-docker $GCP_REGION-docker.pkg.dev
docker buildx build --platform linux/amd64 -f src/model-training/Dockerfile -t $TRAINER_IMAGE_URI --push src
```

## Submit the job

```bash
cd src/model-training
export WANDB_API_KEY=<key>      # optional; without it the job logs W&B offline into the run folder
uv run --extra vertex python vertex/submit_job.py --dry-run --machine l4 --dataset v1 --run-name qwen15-r16-v1
uv run --extra vertex python vertex/submit_job.py --machine l4 \
    --config configs/vertex-l4-qwen1.5b.json --dataset v1 --run-name qwen15-r16-v1
# 7B option
uv run --extra vertex python vertex/submit_job.py --machine a100 \
    --config configs/vertex-a100-qwen7b-qlora.json --dataset v1 --run-name qwen7b-qlora-r32-v1
```

Equivalent without Python, straight from gcloud (`--env-vars` is not a flag of `custom-jobs create`, so the
container env goes in a YAML spec):

```bash
cat > /tmp/job.yaml <<EOF
workerPoolSpecs:
  - machineSpec: {machineType: g2-standard-8, acceleratorType: NVIDIA_L4, acceleratorCount: 1}
    replicaCount: 1
    diskSpec: {bootDiskType: pd-ssd, bootDiskSizeGb: 100}
    containerSpec:
      imageUri: $TRAINER_IMAGE_URI
      args: ["--data-dir", "/gcs/$GCS_BUCKET/data", "train", "--dataset", "v1", "--run-name", "qwen15-r16-v1", "--config", "configs/vertex-l4-qwen1.5b.json"]
      env:
        - {name: DATA_DIR, value: /gcs/$GCS_BUCKET/data}
        - {name: WANDB_PROJECT, value: brickedup}
        - {name: HF_HUB_ENABLE_HF_TRANSFER, value: "0"}
        - {name: WANDB_API_KEY, value: "$WANDB_API_KEY"}
serviceAccount: $VERTEX_SERVICE_ACCOUNT
scheduling: {timeout: 21600s}
EOF
gcloud ai custom-jobs create --region=$GCP_REGION --display-name=brickedup-train-qwen15-r16-v1 --config=/tmp/job.yaml
```

For a real project, keep the W&B key in Secret Manager instead of an env var: `gcloud secrets create wandb-api-key
--data-file=-`, grant the service account `roles/secretmanager.secretAccessor`, and read it at job start.

## Watch it

```bash
gcloud ai custom-jobs list --region=$GCP_REGION --filter="displayName~brickedup-train" --limit=5
gcloud ai custom-jobs stream-logs <JOB_ID> --region=$GCP_REGION          # live stdout ([train] lines)
gcloud logging read 'resource.type="ml_job" AND resource.labels.job_id="<JOB_ID>"' --limit=100 --format='value(textPayload)'
gcloud storage ls gs://$GCS_BUCKET/data/models/qwen15-r16-v1/
gcloud storage cat gs://$GCS_BUCKET/data/models/qwen15-r16-v1/RUN_CARD.md
```

The W&B run (project `brickedup`, same run name) shows the loss curves, eval loss, the generated-samples table and
the run card artifact. If the job ran offline, sync afterwards: `wandb sync /gcs/$GCS_BUCKET/data/models/<run>/wandb/offline-run-*`
(from a machine with the bucket copied down).
