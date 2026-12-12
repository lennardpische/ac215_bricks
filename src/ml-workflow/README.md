# ml-workflow: the automated training pipeline (Vertex AI Pipelines)

One pipeline, **collect -> preprocess -> train -> infer -> evaluate -> deploy gate**, written once in the Kubeflow
Pipelines v2 DSL and runnable two ways: on Vertex AI Pipelines (serverless, from the compiled
[`pipeline.yaml`](pipeline.yaml)), or locally with `ml-workflow local`, which runs the same steps in the same
order with `docker compose run` (or `uv run`), no GCP needed.

**Status (Milestone 3).** **Ran end to end on Vertex AI Pipelines, 2026-11-11**: run
`brickedup-train-20261111150917` (`pipeline-smoke-5`) SUCCEEDED in 1 h 12 min on 1x L4: every step that ran succeeded
(preprocess was reused from the cache of an earlier run with the same inputs). The gate then did its job and **rejected** the deliberately under-trained model. Details and numbers:
[evidence/vertex-run.md](evidence/vertex-run.md); a diagram of the run's steps (drawn from that record; console screenshot to be added):
[evidence/vertex-pipeline-graph.png](evidence/vertex-pipeline-graph.png). It is a smoke run (`n_procedural=40`, `max_steps=30`); it
proves the workflow, and the model it trains is not the project's model (that is the `spec-v5` CustomJob in
`src/model-training/vertex/EVIDENCE.md`).

Smoke-run parameters, as submitted (minutes per step, not hours):

    uv run ml-workflow run --project ac215-bricks --region us-central1 \
        --pipeline-root gs://ac215-bricks-data/pipelines \
        --service-account brickedup-trainer@ac215-bricks.iam.gserviceaccount.com \
        --param run_name=<new name> --param scrape_limit=5 --param max_steps=30 --param n_procedural=40

### Handover note (2026-11-10; resolved 2026-11-11, kept for the history)

Two real submissions to Vertex AI Pipelines. **Both got as far as `train` and died there on GPU capacity,
not on anything in this package:**

    jobs 7114113529069699072 and 7112706154186145792
    "Resources are insufficient in region: us-central1. Try a different region."

us-central1 was out of L4s. The same pressure showed up earlier the same day: a CustomJob that did
eventually get a GPU sat PENDING for 30 minutes first (`../model-training/vertex/EVIDENCE.md`).

**What those two runs did prove**, end to end on Vertex:

- all four `:m3` images pull and run as `brickedup-trainer` (that SA needs `roles/artifactregistry.reader`
  on the repo, granted 2026-11-09; Pipelines components pull as the job's SA, unlike CustomJobs, which
  pull with Vertex's own service agent)
- `collect` scrapes OSM + Wikipedia live from inside the pipeline and writes
  `data/raw/<snapshot>/buildings/buildings.jsonl`
- `preprocess` builds a dataset and compiler-filters it
- the Cloud Storage FUSE mount and the `data_dir` layout are right -- output landed under `data/`, where
  everything else looks

So the DAG, the images, the IAM and the storage contract are all exercised. Only the GPU was unavailable.

**Options for whoever picks this up**, roughly in order of effort:

1. **Retry.** Capacity fluctuates and off-peak is better. Costs nothing to try.
2. **Dynamic Workload Scheduler** -- queue the job until a GPU frees up instead of failing immediately:
   https://cloud.google.com/vertex-ai/docs/training/schedule-jobs-dws
3. **Another region.** Needs the four images pushed to a repo in that region *and* L4 quota there; the
   current quota grant is us-central1 only.
4. **`ml-workflow compile --no-gpu`** and train on CPU. Fine for proving the DAG at `max_steps=30`,
   useless for a real model.

**Done (cf535a8): `n_procedural` is now a pipeline parameter; smoke runs pass 40.** The original note:
**before the next test run, pass a small `--n` to preprocess.** This is the one thing that made these
attempts slow and it is not yet a pipeline parameter: `data-builder build` defaults to `--n 1500`
procedural programs and compiles every one through the real compiler (each doing an internal scale
search, ~15 s per program at 4 workers). That step took **83 minutes** on both attempts. `scrape_limit`
does not cap it -- it caps the scrape only. Adding `n_procedural` to `DEFAULT_PARAMS` and the preprocess
step, exactly as `train_config` was added, would make a smoke run minutes instead of an hour and a half.

**Do not point `dataset_version` at a curated corpus.** `preprocess` *writes* `processed/train/<version>/`.
Setting it to `spec-v5` overwrote the 4280-row hand-built corpus in the bucket with a 5-building rebuild;
it was restored from `docs/milestone3/data/spec-v5/`. The default is now `pipeline-v1` and a test guards
it, but an explicit `--param dataset_version=spec-v5` would still clobber it. The durable fix belongs in
`data_builder`: refuse to overwrite a non-empty version without a flag.

### Blockers fixed before the first run

| # | blocker | size | state |
|---|---|---|---|
| 1 | default registry was the US multi-region host, not the regional repo the images live in | 10 min | **done** (2032097) |
| 2 | pipeline asks for `model-training:<tag>`; the published image was `trainer:<tag>` | 15 min | **done**: `cloudbuild.yaml` takes `_IMAGE`; `model-training:m3` published 2026-11-09 |
| 3 | three more images have never been built: `data-collector`, `ml-workflow`, `model-evaluation` | 45-60 min | **done**: published `:m3` by [cloudbuild.yaml](cloudbuild.yaml); `model-training:m3` comes from `../model-training/vertex/cloudbuild.yaml`. All four pulled and run to check their entrypoints, and `/compiler/js/run.js` confirmed inside model-evaluation |
| 4 | the DAG has no inference step | 1-1.5 h | **done**: new `infer` step between train and evaluate |
| 5 | the `train` step passes no `--config` | 20 min | **done**: new `train_config` pipeline parameter |
| 6 | `DEFAULT_PARAMS` still points at `dataset_version: v1`, `max_steps: 300` | 10 min | **done**: now `pipeline-v1`, a namespace the pipeline owns. Do **not** set it to `spec-v5` -- see the handover note above |
| 7 | `data_dir` was `/gcs/<bucket>`, but processed/ and models/ live under `<bucket>/data` | 10 min | **done**: a second tree at the bucket root would have ignored every existing dataset |
| 8 | `DEFAULT_ACCELERATOR` was `NVIDIA_TESLA_T4`; the project holds L4 quota and no T4 quota | 10 min | **done**: now `NVIDIA_L4`, and cpu 8 / memory 32G is exactly g2-standard-8 |
| 9 | preprocess always compiled 1500 procedural programs (83 min) | 15 min | **done** (cf535a8): `n_procedural` parameter, default 1500 |
| 10 | `train` died in `wandb.init`: no W&B key reaches the pipeline | 10 min | **done** (8bae0d6): train sets `WANDB_MODE=offline`, logs go to `models/<run_name>/wandb/` |
| 11 | `collect` was skipped as a cache hit: `run` passed `enable_caching=True`, which overrides every task's own option | 10 min | **done** (8bae0d6): `run` passes `None` (per-task settings) unless `--no-cache` |

**(3) Building the other images — done.** `cloudbuild.yaml` in this directory builds all three; run it with
`gcloud builds submit src --config src/ml-workflow/cloudbuild.yaml --substitutions=_TAG=m3`.

`data-collector` and `ml-workflow` are ordinary builds whose context is their own directory.
**`model-evaluation` is not**: its Dockerfile takes a second, named build context for the compiler
(`COPY --from=compiler ...`), which compose supplies as `additional_contexts: compiler: ./src/compiler`.
`DOCKER_BUILDKIT=1` is *not* enough — the builder image ships Docker 20.10.24, whose `docker build` rejects
`--build-context` as an unknown flag. It does ship **buildx v0.23**, which supports it, so that step runs
`docker buildx build --build-context compiler=compiler` on the `docker-container` driver. Because that driver
keeps the result out of the local daemon, the step pushes itself and the image is absent from `images:`.
`api-service` and `generator` share this two-context shape and will need the same treatment.

**(4) The inference step — done.** `trainer train` writes an adapter but no predictions, while
`model-evaluation` reads `models/<R>/predictions/<split>.jsonl` and returns 3 when it is absent, so the gate
could not pass on nothing. The DAG is now:

    collect -> preprocess -> train -> infer -> evaluate -> deploy-gate -> [passed] mark-candidate

`trainer evaluate` already produces exactly the right rows -- `{id, prompt, program, gen_seconds}`, and
`model-evaluation` keys on `id` and accepts the program under `program` (`dataset.py: PROGRAM_FIELDS`) -- but
writes them to `<out-dir>/results.jsonl`. The only mismatch is the filename, so the step generates and then
moves the file to where the contract says it lives.

The step overrides the image entrypoint with `sh -c` because that move has to happen in the same container.
Its three paths are passed positionally (`$1..$3`) so each argument stays an exact `{param}` token for
`Step.render`, and the paths are absolute because `trainer evaluate` takes no `--data-dir` (`cli.py` routes
that subcommand straight to `infer.main`). It asks for the same GPU as `train`.

**(5) — done.** A `train_config` pipeline parameter, defaulting to `configs/vertex-l4-qwen1.5b.json`, the
config the three completed CustomJobs used. Without it the trainer fell back to `TrainConfig` dataclass
defaults, a recipe with no evidence behind it.

**Cheap first run.** Leave `max_steps` low (30) and `n_procedural` small (40). The DAG still executes every
step on Vertex Pipelines, which is what the requirement asks for, without hours of data building and training
inside it. What was run: `ml-workflow compile` (the committed spec), `ml-workflow local --dry-run`
([evidence/local-dry-run.txt](evidence/local-dry-run.txt)), the 35 offline tests (`uv run pytest -q`), which also
run the local runner end to end with a fake step runner, and a full Vertex run with `max_steps=30
n_procedural=40` ([evidence/vertex-run.md](evidence/vertex-run.md)).

## The DAG

```mermaid
flowchart LR
  C["collect<br/>data-collector<br/>scrape --sources buildings"] --> P["preprocess<br/>model-training<br/>data-builder build"]
  P --> T["train<br/>model-training<br/>trainer train (GPU)"]
  T --> I["infer<br/>model-training<br/>trainer evaluate (GPU)"]
  I --> E["evaluate<br/>model-evaluation<br/>evaluate --split test"]
  E --> G{"deploy-gate<br/>validity >= 0.8, footprint IoU >= 0.7,<br/>not worse than production?"}
  G -- passed --> M["promote<br/>models/production/"]
  G -- failed --> X["stop: production unchanged"]
```

| Task | Image (Artifact Registry) | Reads | Writes |
|---|---|---|---|
| `collect` | `data-collector` | OSM + Wikipedia (skipped when `raw/<snapshot_id>/` is already a complete snapshot: reused, not scraped over) | `raw/<snapshot_id>/buildings/buildings.jsonl` |
| `preprocess` | `model-training` (`data-builder`) | the buildings snapshot | `processed/train/<dataset_version>/{train,val,test}.jsonl` (every example compiler-validated) |
| `train` | `model-training` (`trainer`), 1x L4 | the train/val split | `models/<run_name>/` (LoRA adapter, metrics; W&B **offline** in the pipeline -> `models/<run_name>/wandb/`) |
| `infer` | `model-training` (`trainer evaluate`), 1x L4 | the adapter + the test split | `models/<run_name>/predictions/test.jsonl` |
| `evaluate` | `model-evaluation` | the predictions + the test split | `models/<run_name>/eval.json` |
| `deploy-gate` | `ml-workflow` | `eval.json`, `models/production/eval.json` | KFP outputs `passed`, `validity_rate`, `reason`; a `Metrics` artifact (shown in the Vertex UI) |
| `promote` (only if `passed`) | `ml-workflow` | `models/<run_name>/` | `models/production/{adapter/, run_card.json, eval.json, promoted.json}` |

All paths are under `data_dir`. **How data moves.** Like `make run`, the steps hand off files, not KFP
artifacts: on Vertex AI each container sees the team bucket at `/gcs/<bucket>` (Cloud Storage FUSE, which
Vertex mounts into every pipeline step), so `data_dir=/gcs/ac215-bricks-data` gives every step the same
`raw/`, `processed/`, `models/` layout it sees at `/data` under docker compose. Order is therefore declared
explicitly (`.after(...)`), and the tests check it in the compiled spec. KFP's own records (task outputs, the
gate's metrics, caches) go to `pipeline_root = gs://<bucket>/pipelines`.

**The gate.** Three checks on the held-out test split, all from `eval.json`
([docs/milestone5/THRESHOLDS.md](../../docs/milestone5/THRESHOLDS.md) says why these numbers):
validity rate (the fraction of programs the compiler accepts) `>= validity_threshold` (0.8); mean footprint IoU
against OpenStreetMap `>= footprint_iou_threshold` (0.7; a missing IoU fails); and not worse than the model in
production (`models/production/eval.json`) on either, when there is one. A model that writes plausible but
uncompilable programs is useless, so these, not loss, decide. A `dsl.If` runs `promote` only on a pass:
it copies `models/<run>/adapter`, `run_card.json` and `eval.json` to `models/production/` and writes
`promoted.json` (run, metrics, the run it replaced) last. That folder is what the `qwen` serving service loads
(`src/model-deploy`); restart its pods to pick up a new model. Rolling back is promoting an earlier run again
(every run stays in `models/<run>/`). The logic is [`ml_workflow/gate.py`](ml_workflow/gate.py); the pipeline
components import it, so the tested code is the code that runs.

**Caching.** Vertex caches a step when its inputs are unchanged. `collect` (network) and the gate (reads a file
KFP cannot see change) are never cached; re-running with the same `dataset_version` and `run_name` reuses the
preprocess/train/infer/evaluate results, so bump `run_name` to retrain, or pass `--no-cache`, which disables
caching on every task. Without `--no-cache`, `run` leaves each task's compiled setting in force (a job-level
`enable_caching=True` would override it and cache `collect` too).

## Files

```
src/ml-workflow/
├── ml_workflow/
│   ├── steps.py       # the five container steps (image, command, args) -- the single source both runners use
│   ├── pipeline.py    # KFP v2 pipeline: container components + gate components + dsl.If
│   ├── gate.py        # deploy gate (validity, footprint IoU, vs production) and promote
│   ├── trigger.py     # automatic retraining: guards (active run, dedupe, cooldown) + submit
│   ├── local.py       # local runner (docker compose / uv), DAG order, gate in-process
│   └── cli.py         # ml-workflow compile | run | trigger | local
├── trigger_function/  # new-data trigger: Cloud Run function (main.py) and its deploy.sh
├── pipeline.yaml      # the compiled spec (committed; a test fails if it is stale)
├── cloudbuild.yaml    # builds data-collector, ml-workflow, model-evaluation
├── evidence/          # local-dry-run.txt, vertex-run.md (the Vertex run), vertex-pipeline-graph.png
├── tests/             # compile, DAG tasks + dependencies, gate, local runner, Vertex submit (faked)
├── Dockerfile         # pipeline submitter + base image of the gate steps
└── pyproject.toml, uv.lock
```

## Compile

```bash
make pipeline-compile                       # = cd src/ml-workflow && uv run ml-workflow compile
# or with your registry and tag (images are baked in at compile time; KFP v2 needs literal images):
uv run ml-workflow compile --registry <region>-docker.pkg.dev/<project>/<repo> --tag <tag> [--no-gpu] [--out pipeline.yaml]
```

The committed spec uses `us-central1-docker.pkg.dev/ac215-bricks/brickedup/<service>:m3`, the project's
regional repo, where all four images are published. Recompile with your registry before submitting if it
differs. (Vertex accepts the YAML IR directly; no JSON copy is needed.)

## Run on Vertex AI (ran 2026-11-11; see [evidence/vertex-run.md](evidence/vertex-run.md))

One-time setup, by a teammate with the project:

The repo, the images and the service account already exist for `ac215-bricks`; this is what was done.

```bash
export GCP_PROJECT_ID=ac215-bricks GCP_REGION=us-central1
gcloud artifacts repositories create brickedup --repository-format=docker --location=$GCP_REGION
gcloud auth configure-docker $GCP_REGION-docker.pkg.dev
```

Build and push the four images with Cloud Build, not a `docker build` loop. Three of the four cannot be built
by `docker build -t ... src/<service>`:

- **model-training** needs `src/` as its context, not `src/model-training` (it does `COPY model-training/...`
  and `COPY compiler/js ...`).
- **model-evaluation** needs a second, named build context for the compiler, which `docker build` cannot
  express; see [cloudbuild.yaml](cloudbuild.yaml).
- only **data-collector** and **ml-workflow** take their own directory as context.

```bash
# data-collector, ml-workflow, model-evaluation
gcloud builds submit src --config src/ml-workflow/cloudbuild.yaml \
    --substitutions=_REGION=$GCP_REGION,_REPO=brickedup,_TAG=m3
# model-training (same Dockerfile as the trainer image, published under the name the pipeline uses)
gcloud builds submit src --config src/model-training/vertex/cloudbuild.yaml \
    --substitutions=_REGION=$GCP_REGION,_REPO=brickedup,_IMAGE=model-training,_TAG=m3
```

A service account for the pipeline needs `roles/aiplatform.user` and `roles/storage.objectAdmin` on the
bucket; `brickedup-trainer@ac215-bricks.iam.gserviceaccount.com` already has both.

Submit (from `src/ml-workflow`, or inside the ml-workflow image with credentials mounted). The SDK reads
Application Default Credentials, so run `gcloud auth application-default login` first (`gcloud auth login`
alone is not enough). This is the command that produced the evidence run, with a fresh `run_name`:

```bash
REG=us-central1-docker.pkg.dev/ac215-bricks/brickedup
uv run ml-workflow compile --registry $REG --tag m3       # only if the code changed; pipeline.yaml is committed
uv run ml-workflow run --project $GCP_PROJECT_ID --region $GCP_REGION \
    --pipeline-root gs://ac215-bricks-data/pipelines \
    --service-account brickedup-trainer@$GCP_PROJECT_ID.iam.gserviceaccount.com \
    --param run_name=<new name> --param scrape_limit=5 --param n_procedural=40 --param max_steps=30 [--wait]
```

Leave `dataset_version` at its default (`pipeline-v1`): preprocess *writes* that dataset (see the handover
note). For a full-size run drop `n_procedural` and `max_steps` (about 3 h or more). If train fails with
"Resources are insufficient in region", us-central1 is out of L4s: resubmit later, it costs nothing.

`run` is `aiplatform.PipelineJob(template_path=pipeline.yaml, pipeline_root=..., parameter_values=...).submit()`,
as in Lecture 15. Watch it at console.cloud.google.com/vertex-ai/pipelines/runs. Parameters: `data_dir`,
`snapshot_id`, `scrape_limit`, `dataset_version`, `n_procedural`, `run_name`, `max_steps`, `train_config`,
`validity_threshold` (defaults in [`steps.py`](ml_workflow/steps.py)).

## Run locally (no GCP)

```bash
make pipeline-local PIPELINE_ARGS=--dry-run          # print the five step commands + the gate, run nothing
make pipeline-local                                  # run them via docker compose, stop at the first failure
uv run ml-workflow local --mode uv --dry-run         # same, with `uv run` in each src/<service> (no Docker)
uv run ml-workflow local --steps train,evaluate --param run_name=lora-v2   # a subset, e.g. retrain on existing data
```

Each step becomes `docker compose run --rm --entrypoint <cmd> <service> <args>` with `data_dir=/data` (the
repo's `./data`), then the gate runs in-process on `data/models/<run_name>/eval.json` and, on a pass, writes
`data/models/production/`. For the compose mode, `model-training` and `model-evaluation` need entries in
`docker-compose.yml` (the workstreams that own those containers add them); `--mode uv` needs only their
`pyproject.toml`.

## Automatic retraining

Overview and diagram: [docs/milestone5/RETRAINING.md](../../docs/milestone5/RETRAINING.md). Two triggers, one
guard ([`ml_workflow/trigger.py`](ml_workflow/trigger.py)), and the gate above decides what deploys.

- **Code change.** [`.github/workflows/retrain.yml`](../../.github/workflows/retrain.yml) on a push to `main` that
  touches what a step runs (trainer, data builder, configs, model-evaluation, data-collector, compiler JS,
  `pipeline.py`/`steps.py`/`gate.py`), or by hand. It runs these tests, builds the four images with Cloud Build
  (tag = short sha), compiles against them, uploads the template to
  `gs://ac215-bricks-data/pipelines/templates/pipeline.yaml` (and `pipeline-<sha>.yaml`), then
  `ml-workflow trigger --source code --key <sha>`. Trains on the newest complete snapshot.
- **New data.** A Cloud Storage notification on `data/raw/LATEST` only (OBJECT_FINALIZE, `--object-prefix`) ->
  Pub/Sub -> the Cloud Run function in [`trigger_function/`](trigger_function/) -> `trigger.fire("data")` with the
  snapshot id in `LATEST` as the key and as `snapshot_id`. It checks the snapshot has `manifest.json` and
  `buildings/buildings.jsonl`, then submits the uploaded template. `collect` reuses a complete snapshot, so the run
  trains on exactly what was published.
- **Guards** (both triggers, in order): a `brickedup-train` run still queued/running -> skip; this key already
  submitted -> skip; less than 6 h (`--cooldown-hours`, `COOLDOWN_HOURS`) since the last automatic run -> skip.
  `--force` skips the last two, never the first. The record is `gs://ac215-bricks-data/pipelines/triggers/state.json`,
  written with a generation precondition so two simultaneous events submit once; the function runs at most one
  instance. A failed submit gives the key back. Dedupe is also what stops a loop: `collect` rewrites `LATEST`
  when it scrapes, with a snapshot id that was already submitted.
- **Dry run.** `ml-workflow trigger --dry-run`, `DRY_RUN=1` on the function (its default), `dry_run` on the
  workflow (default for manual runs): decide and log one JSON line, submit and record nothing.

Try it locally (needs Application Default Credentials; reads the bucket and lists runs, submits nothing):

```bash
uv run ml-workflow trigger --source data --project ac215-bricks --bucket ac215-bricks-data --dry-run
```

**Permissions.** The workflow signs in as `github-deployer` (WIF): `roles/aiplatform.user`,
`roles/cloudbuild.builds.editor`, `roles/serviceusage.serviceUsageConsumer` (added to
`src/deployment/gke/setup-github-wif.sh`), plus what it already had: `roles/iam.serviceAccountUser` (to run the
pipeline as `brickedup-trainer`) and `roles/storage.admin` on the bucket (template, state, build staging). The
function runs as `brickedup-retrain`: `roles/aiplatform.user`, `roles/storage.objectAdmin` on the bucket,
`roles/iam.serviceAccountUser` on `brickedup-trainer` only, and invoker on itself (for Eventarc);
[`trigger_function/deploy.sh`](trigger_function/deploy.sh) grants all of it, creates the topic and the
notification, and deploys.

**Turning it on** (once, by someone with Owner):

```bash
src/deployment/gke/setup-github-wif.sh                     # re-run: adds the roles above
# GitHub: Actions -> Retrain -> Run workflow (dry_run ticked): builds images, uploads the template
src/ml-workflow/trigger_function/deploy.sh                 # function deployed disarmed (DRY_RUN=1)
DRY_RUN=0 src/ml-workflow/trigger_function/deploy.sh       # armed, once its logs look right
```

A recurring schedule is still available (`ml-workflow run ... --schedule "0 6 * * 1"`), but not set up: with
both triggers it would only retrain on unchanged code and data.

## Assumptions (the step CLIs)

The step CLIs are owned by other workstreams (see `docs/milestone3/PLAN.md`) and did not exist when this was
written, so the invocations below were assumed. **All of them now exist and match** (checked 2026-11-09:
`data_collector/cli.py`, `model-training/data_builder/cli.py`, `trainer/cli.py`,
`model_evaluation/cli.py`). If one changes, edit that step in [`steps.py`](ml_workflow/steps.py) and
recompile (one place for both runners):

| Step | Assumed command | Contract it relies on |
|---|---|---|
| collect | `data-collector --data-dir D scrape --sources buildings --snapshot-id S --limit N` | existing CLI (`--data-dir` is a top-level flag) plus the new `buildings` source (E) |
| preprocess | `data-builder --data-dir D build --snapshot-id S --version V --n N` | console script in the model-training image (F) writing `processed/train/V/` |
| train | `trainer --data-dir D train --dataset V --run-name R --max-steps K --config C` | console script in the model-training image (G) writing `models/R/` |
| infer | `trainer evaluate --adapter D/models/R/adapter --split D/processed/train/V/test.jsonl --out-dir D/models/R/predictions`, then rename `results.jsonl` to `test.jsonl` | same image; writes `models/R/predictions/test.jsonl` |
| evaluate | `model-evaluation --data-dir D evaluate --dataset V --run-name R --split test` | (I) writes `models/R/eval.json` with `validity_rate` or `n`/`valid` |

Every image needs its console script on `PATH` (our Dockerfiles put `/app/.venv/bin` first), because Vertex runs
the `command` from the spec, not the image's `ENTRYPOINT`.

## Tests

```bash
uv run pytest -q     # offline, no GCP, no Docker
```

They compile the pipeline and check the compiled IR: the seven tasks, each dependency edge, the `gate-passed`
condition wrapping `promote`, images, commands, the GPU request, caching, that the committed
`pipeline.yaml` is current; the gate's thresholds, the production comparison, bad inputs and a promote that
replaces production completely; collect's real shell command reusing or scraping a snapshot; the local runner's
order, failure stop, and gate pass/fail (with a fake subprocess runner); that `run` builds the right
`PipelineJob` and schedule (with a fake `aiplatform`); and the triggers' guards, state precondition, rollback
on a failed submit, dry run and the function's event filter (with fake GCS and Vertex clients).
