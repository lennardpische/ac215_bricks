# Milestone 5 plan: Kubernetes, a public app, automated retraining

Spec: https://harvard-iacs.github.io/2026-AC215/milestone5/
**Showcase Mon 14 Dec** (1-hour booth: visitors use the app at a public URL, QR code on the table).
**Due Tue 15 Dec 2026, 10:00 PM ET**, no late submissions: GitHub link (`main` branch), 6-minute MP4 video (720p+),
blog post link (600-800 words, general audience), self and peer review forms.

Grading (24 pts): video 50%, blog 30%, repository 10% (code quality, 70% coverage, ML workflow validation),
group flair 5%, peer review 5%. The video and the blog are 80% of the grade: they get real time, not the last night.

This branch starts from `main` (e48596c), which is the Milestone 4 submission.

## Where Milestone 4 left us

| M5 asks for | What we have | Gap |
|---|---|---|
| App on Kubernetes, public URL | API on Cloud Run (`brickedup-api`, max 1 instance); frontend runs only with `make up` on localhost | No cluster. Frontend never deployed. No domain, no HTTPS ingress, no QR code |
| Scaling demo | Cloud Run 0-3 instances | Jobs live in one process's memory, so we can't run more than one API replica. Needs a shared job store before replicas mean anything |
| CI: unit tests in every container | `ci.yml` runs each service's tests in its own image | Already done. Keep it green |
| CI: integration tests against the exposed API on every PR | `integration.yml` runs against a local ChromaDB and the in-process API | Must call the API over HTTP (a deployed preview, or the compose stack's port) |
| CD: deploy to K8s on merge to `main` | `deploy.sh` by hand | Everything |
| 70% line coverage on API + backend, gaps documented | api-service 95, compiler 96, generator 90, ml-workflow 90, model-evaluation 91, data-collector 82, data-processor 72; model-training not measured | model-training (PyTorch) is the hole. data-processor is close. Write the list of untested modules |
| Automated retraining + gated deployment | Vertex pipeline: collect -> preprocess -> train -> infer -> evaluate -> gate (validity >= 0.8). Only a 30-step smoke model went through, and the gate rejected it | No trigger (new data / code). No full-length run in the pipeline. A passing model is not deployed anywhere |
| README: prerequisites, deployment, usage, known issues | M4 README | Deployment + known-issues sections |
| Video, blog, showcase | M4 demo GIF, screenshots | Everything |

Product changes the team agreed on:

1. **Claude through Vertex AI, not an Anthropic key.** The generator calls Claude with `AnthropicVertex`
   (project `ac215-bricks`, region `global`, model `claude-opus-5-5`, auth from the pod's Google service account).
   The `anthropic-api-key` secret and `ANTHROPIC_API_KEY` go away. One bill (GCP), one identity (IAM), no key to leak.
   Needs: Claude enabled in Model Garden, `roles/aiplatform.user` on the runtime service account. Note: server-side
   refusal fallbacks are Claude API only; on Vertex the generator uses the SDK's client-side fallback middleware
   (the existing `--no-fallbacks` path is the starting point).
2. **The user picks the generator in the app: "Claude" or "Qwen + RAG".** Qwen is our fine-tuned student
   (`engine=brickspec`) served from the cluster; RAG means the retrieved LEGO-manual techniques go into its prompt.
   Today the student prompt has no retrieval, so the training data has to include it (spec-v6) or the model sees a
   prompt shape it was never trained on.
3. **Per-user request limits.** No accounts: a user is an anonymous id the frontend keeps in `localStorage`, plus
   the client IP as a fallback. Separate budgets per generator, because Claude costs money and Qwen costs GPU time:
   starting point Claude 3 / day / user, Qwen 10 / day / user, and a global daily Claude cap. Over the limit the API
   answers 429 with `Retry-After` and the remaining quota; the frontend shows it. Counters in Redis so every replica
   sees the same numbers.

## Deliverables and owners

Owners follow what each of us built in M3 and M4. Work on `m5/<name>`, PR into `milestone5`; `milestone5` merges
to `main`, and a merge to `main` deploys.

### Lenny: cluster, deployment, Claude on Vertex
- GKE cluster as code with **Pulumi** (Python) in `src/deployment/gke/`: VPC, Autopilot or Standard cluster in
  `us-central1`, an L4 GPU node pool that scales to zero for Qwen, Artifact Registry access, Workload Identity.
  Ask for Compute Engine L4 quota on day 1: it is separate from the Vertex training quota we already have.
- Kubernetes resources (Pulumi-managed): `api` and `frontend` Deployments + Services, `qwen` Deployment on the GPU
  pool, Redis, an HTTPS Ingress with a managed certificate on one public hostname (`/` frontend, `/api` API),
  HorizontalPodAutoscaler on the API.
- **CD:** `.github/workflows/deploy.yml`: on merge to `main`, build the changed images, push them tagged with the
  commit, `pulumi up` (or a rollout) against the cluster, wait for the rollout, smoke-test the public URL. GitHub
  authenticates to GCP with Workload Identity Federation (no JSON key in GitHub secrets).
- Claude on Vertex: switch `generator/llm.py` and `data-processor` to `AnthropicVertex`, bind the API's Kubernetes
  service account to a Google one with `roles/aiplatform.user`, delete the Secret Manager key path from deploy.
- Scaling demo for the spec: scale the API up and down by hand (`kubectl scale`) and under load with the HPA (a short
  `hey`/`locust` run), with commands, screenshots and logs in `docs/milestone5/scaling.md`.
- Monitoring carried over: the log metrics, dashboard and alerts pointed at the GKE workloads.
- QR code for the booth; README sections: prerequisites and setup, deployment, known issues and limitations.
- Merge the `m5/*` branches; keep `milestone5` and `main` green.

### Gianfranco: Qwen serving, jobs on Redis, limits in the API
- `src/model-deploy`: a small service that loads base Qwen + the LoRA adapter from the bucket and answers
  `POST /v1/spec` (prompt in, n BrickSpec samples out). The API's `brickspec` engine calls it over HTTP instead of
  importing torch, so the API image stays small. Health check reports which adapter (run id) is loaded.
- RAG in the student prompt: retrieval from the same LEGO-manual index the Claude path uses, and spec-v6 training
  rows that include it.
- `generator` field on the request (`claude` | `qwen-rag`), mapped onto the existing engines.
- Move the jobs store from process memory to Redis so the API can run more than one replica.
- Per-user and global limits (above), with tests: under limit, over limit, reset, missing user id, Redis down.

### Elvin: frontend for the public app
- Generator choice in the Generate panel: Claude / Qwen + RAG, with one line on what each costs and how long it takes.
- Anonymous user id, remaining quota shown before Generate, a clear 429 state ("you've used today's 3 Claude
  builds; Qwen is still available").
- Production build pointed at the public URL (same origin, `/api`); booth-ready layout on a monitor; QR landing.
- Playwright tests for the toggle and the 429 state; demo capture for the video.

### Josh: tests, coverage and integration against the live API
- 70% line coverage on API and backend services, measured in CI, with model-training included (CPU-only tests with
  a tiny model or fakes for the training loop).
- Integration tests that call the **exposed** API over HTTP on every PR (the compose stack's port in CI), including
  limits and the generator choice with fakes.
- `docs/milestone5/COVERAGE.md`: per-service numbers and the modules and functions that are not tested, and why.
- Blog post owner (600-800 words, general audience, with the system diagram and before/after renders).

### Nate: automated retraining and the deploy gate
- Trigger the Vertex pipeline automatically: on new data in the bucket (a new snapshot under `data/raw`, via a
  Cloud Storage notification) and on changes to `src/model-training` or the dataset spec merged to `main`.
- A full-length training run inside the pipeline (the 804-step config), not only the smoke run.
- Thresholds, written down in `docs/milestone5/THRESHOLDS.md`: held-out validity >= 0.8 (already in the gate) plus
  a shape metric from the evaluation harness (footprint IoU) and "no worse than the model in production".
- Gate passes -> the adapter is copied to `models/production/` with its run card, and the `qwen` Deployment is rolled
  to it (the hand-off point with the cluster). Gate fails -> nothing changes, and the run says why.
- Video owner: script and edit (problem, architecture, live demo, challenges), everyone records their part.

## Dates

| When | What |
|---|---|
| Sat 5 - Sun 6 Dec | Plan agreed, skeletons committed, `m5/*` branches. L4 quota requested. Claude enabled in Model Garden |
| Wed 9 Dec | Cluster up from Pulumi; API + frontend reachable at the public URL; deploy-on-merge green once |
| Thu 10 Dec | Qwen serving on the GPU pool; generator toggle and limits working end to end |
| Fri 11 Dec | Retraining triggers fire; a gated model reaches the `qwen` Deployment |
| Sat 12 Dec | Feature freeze. Coverage >= 70% in CI. README sections, scaling evidence |
| Sun 13 Dec | Record the video, blog draft final, booth dry run on the public URL |
| Mon 14 Dec | Showcase |
| Tue 15 Dec, 10 PM | Submit: `main` link, video, blog link, review forms |

## Definition of done

- The app is at a public HTTPS URL on GKE; the booth QR code opens it.
- Merging to `main` deploys to the cluster without anyone running a command.
- A user can choose Claude or Qwen + RAG, and sees their remaining quota; over the limit they get a clear message.
- Claude is called through Vertex AI with the workload's identity; no Anthropic key exists anywhere.
- New data or a training-code change retrains; only a model that passes the documented thresholds is deployed.
- API + backend coverage >= 70% in CI; untested modules listed.
- Scaling up and down shown with commands and screenshots.
- README has prerequisites/setup, deployment, usage, known issues. Video and blog submitted.

Risks: L4 quota for GKE (fallback: Qwen on CPU with n=1 and no repair rounds, slower but working); Claude cost at the
showcase (the global cap protects it); RAG in the student prompt needs retraining before it helps, so the first
"Qwen + RAG" build may be no better than plain Qwen.
