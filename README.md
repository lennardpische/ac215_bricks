# BrickedUp: agentic brick building

> **Work in progress.** Milestone 3 is being assembled on the `m3/*` branches and merged into `milestone3`.
> Milestone 2 is on `milestone2`; the Milestone 1 baseline is in `milestone1/`. This branch holds the project overview.

A user names a building and gets back a buildable brick model: a 3D view, a validator score, a parts list, an LDraw
file and a step-by-step build. A deterministic **compiler** is the referee: every program is compiled, checked for
collisions, floating parts and connectivity, scored out of 100, and only then exported.

Two model tracks write the programs:

- **Track A, fine-tuning**: a small open code model (Qwen2.5-Coder, LoRA) trained on compiler-filtered programs,
  distilled from a Claude teacher with correction rounds. Trained on Vertex AI, tracked in W&B, evaluated on
  held-out landmarks against their real OpenStreetMap footprints, and chained by a Vertex AI pipeline.
- **Track B, agent**: a Claude agent that retrieves similar programs and build techniques (a RAG index over LEGO
  instruction manuals), drafts a Brick Studio design program, and iterates on compile errors and renders.

Serving: a FastAPI service on Cloud Run (`POST /api/v1/predict`, Swagger at `/docs`) with structured logs,
log-based metrics, a Cloud Monitoring dashboard and alerts, and a frontend with a brick-by-brick build view.

![system design](docs/system-diagram.svg)

Everything between steps is a file under `/data` (the GCS bucket in the cloud, `./data` on a laptop). Containers
never call each other; only the API is a service.
