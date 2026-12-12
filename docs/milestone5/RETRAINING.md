# Automatic retraining

The model retrains by itself when the training code changes or new data lands, and only a model that passes
the deploy gate ([THRESHOLDS.md](THRESHOLDS.md)) replaces the one in production.

```
 code change merged to main ──> .github/workflows/retrain.yml ──┐  build the 4 step images (Cloud Build, tag = sha)
   (trainer, data builder,       tests, build, compile,         │  compile, upload pipelines/templates/pipeline.yaml
    eval, collector, pipeline)   upload template                │
                                                                ▼
                                                     ml_workflow/trigger.py  ── skip if: a run is active,
 new snapshot published ──> GCS notification ──> Cloud Run      (one guard,       this key was seen,
   (data/raw/LATEST written    Pub/Sub topic      function       both callers)     or cooldown (6 h)
    after the snapshot)                                         │
                                                                ▼ submit (unless dry run)
                                       Vertex AI pipeline: collect -> preprocess -> train -> infer -> evaluate
                                                                │
                                                                ▼
                                       deploy gate: validity >= 0.8, footprint IoU >= 0.7,
                                                    not worse than production on either
                                          │ fail                          │ pass
                                          ▼                               ▼
                                 production unchanged;          promote: models/<run>/adapter, run card and
                                 the run says why               eval.json -> models/production/ (+ promoted.json)
                                                                          │
                                                                          ▼
                                                                qwen serving loads models/production/
```

## The two triggers

| | Code change | New data |
|---|---|---|
| Fires on | a push to `main` touching what a pipeline step runs (trainer, data builder, configs, model-evaluation, data-collector, compiler JS, pipeline/steps/gate), or Actions -> Retrain -> Run workflow | `gs://ac215-bricks-data/data/raw/LATEST` written (a GCS notification filtered to that one object) |
| Runs | [`.github/workflows/retrain.yml`](../../.github/workflows/retrain.yml) | [`src/ml-workflow/trigger_function/`](../../src/ml-workflow/trigger_function/) (Cloud Run function, 2nd gen) |
| Dedupe key | the commit sha | the snapshot id |
| Trains on | the newest complete snapshot | the new snapshot |
| Code | this commit's images, freshly built | the template the last Retrain run uploaded |

Both go through `ml_workflow/trigger.py`, so the guards are the same code:

- **One at a time.** A `brickedup-train` run still queued or running blocks a new one, even with `--force` (the
  project holds one L4).
- **Dedupe.** A key already submitted is skipped. This is also what stops a loop: the pipeline's `collect` step
  writes `LATEST` when it scrapes, with the snapshot id it was given, which was already submitted.
- **Cooldown.** No automatic run within 6 hours of the last one, so a burst of merges or snapshots costs one GPU run.
- **Race-safe.** The record (`gs://ac215-bricks-data/pipelines/triggers/state.json`) is written with a generation
  precondition, and the function runs at most one instance; of two simultaneous events only one submits.
- **Dry run.** The function deploys disarmed (`DRY_RUN=1`: it logs what it would submit); manual Retrain runs
  default to dry run.

Why one snapshot is one event: `LATEST` is written after the snapshot's files (the collector's contract), so the
function never sees a half-uploaded snapshot, and the notification never fires for the hundreds of files a
snapshot or a pipeline run writes. It still checks that the snapshot has `manifest.json` and
`buildings/buildings.jsonl` before submitting. A snapshot is immutable, so `collect` reuses a complete one
instead of scraping over it; to scrape afresh, run with a new `snapshot_id`.

## Turning it on (once)

1. `src/deployment/gke/setup-github-wif.sh` (re-run: it now also grants Vertex AI user, Cloud Build editor and
   Service Usage consumer to `github-deployer`).
2. Actions -> Retrain -> Run workflow, `dry_run` ticked: builds the images, uploads the template, submits nothing.
3. `src/ml-workflow/trigger_function/deploy.sh` (disarmed), publish a snapshot, read the function's log; then
   `DRY_RUN=0 src/ml-workflow/trigger_function/deploy.sh` to arm it.

Publishing a snapshot by hand (the files first, then the pointer):

```bash
gcloud storage cp -r data/raw/<id> gs://ac215-bricks-data/data/raw/
echo <id> | gcloud storage cp - gs://ac215-bricks-data/data/raw/LATEST
```

Details, commands and permissions: [src/ml-workflow/README.md](../../src/ml-workflow/README.md#automatic-retraining).
