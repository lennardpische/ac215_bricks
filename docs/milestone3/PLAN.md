# Milestone 3 plan (BrickedUp): integration and deployment

Due Nov 12, 10 PM ET (commit hash of branch `milestone3` on Canvas). Requirements (harvard-iacs.github.io/2026-AC215/milestone3):
1. Advanced training workflows: experiment tracking (W&B or equivalent); serverless training on Vertex AI, documented, reproducible.
2. Serverless deployment on Cloud Run (or Cloud Functions), reachable by staff; deploy + redeploy docs.
3. ML workflow: at least one automated pipeline (preprocess -> train -> evaluate), Vertex AI Pipelines or equivalent.
4. Production monitoring: Cloud Logging (or equivalent), error and performance metrics, documented dashboards.
5. Working API exposing model predictions, documented (endpoints, I/O, examples), tested.
Evidence: W&B run screenshot, deployed service responding. README: reproduce training, deploy, run pipeline, call API.

## The shift: from model 0 (massing) to model 1 (Brick Studio engine + agent)

Model 0 (M1/M2): an LLM-written *massing program* (solids in metres) is voxelised and tiled with bricks. Valid but
massing only: 2-6 colours, no facade, no setting, overhangs dropped. Brick Studio (`../studio/`, built alongside the
course repo) is a richer engine: a design language with facades, roofs, windows, setting, people and trees, real parts,
connectivity checks, liveliness metrics, a manual and supplier exports; its 371 gallery models were made by an agent
loop (research -> design -> compile -> render -> critique -> fix). M3 brings that engine into the pipeline as
`--engine studio`, adds the program-writing agent (generator), a small fine-tuned open model for the massing language,
evaluation, a pipeline, and a deployed API.

## Components and owners (agent workstreams; each on branch `m3/gf-<name>`)

| # | Workstream | Where | Output |
|---|---|---|---|
| A | Studio engine in the compiler container (`--engine studio`) | `src/compiler/` | CLI + outputs below; tests |
| B | 12 benchmark landmarks rebuilt in the studio language; before/after renders | `src/compiler/studio/programs/`, `docs/milestone3/compare/` | programs + PNGs |
| C | Brick Studio quality: render-feedback design loop + critique (the agent design) | `../studio/` (outside repo) | app improvements, notes |
| D | generator: the program-writing agent | `src/generator/` | uv container, CLI, fake + Anthropic clients, tests |
| E | buildings dataset (OSM + Wikipedia) | `src/data-collector/` (`buildings` source) | `raw/<id>/buildings/buildings.jsonl` |
| F | training data: procedural + curated programs, compiler-filtered | `src/data-processor/` or `src/model-training/data/` | `processed/train/<v>/{train,val,test}.jsonl` |
| G | fine-tuning: LoRA on a small open code model, W&B, Vertex AI custom job | `src/model-training/` | train script, Dockerfile, job config, smoke run |
| H | Vertex AI pipeline: preprocess -> train -> evaluate | `src/ml-workflow/` | KFP pipeline + compiled spec + local runner |
| I | evaluation harness + before/after report | `src/model-evaluation/` (new) | metrics, report |
| J | API v1, Cloud Run deploy, logging and monitoring | `src/api-service/`, `src/deployment/` | endpoints, tests, deploy scripts, docs |

## Contracts (everyone codes against these; do not change them without saying so in your report)

**Compiler CLI** (`src/compiler`, `compiler` command; JS engines run by `node js/run.js`):
```
compiler pipeline --engine massing|studio (--buildings k1,k2 | --program FILE) [--target N] [--version V] --run-id R [--data-dir D]
compiler compile|validate|export ... (same flags)
```
- `--engine` defaults to `massing` (M2 behaviour must stay byte-identical; the 7 existing tests keep passing).
- Studio program file: a CommonJS module exporting `{ key, title, design(B, Math) { ... } }` (the body is Brick Studio
  design language, documented in `src/compiler/studio/LANGUAGE.md`, copied from `studio/src/claude.js`'s DSL text).
  Known studio programs live in `src/compiler/studio/programs/<key>.js`; `--buildings` resolves keys there for the studio engine.
- Outputs, both engines: `$DATA_DIR/outputs/<run-id>/<key>/` with `model.json`, `validation.json`, `<key>.ldr`,
  `<key>-parts.csv`, and `$DATA_DIR/outputs/<run-id>/metrics.csv`.
- `validation.json` keys (both engines): `valid` (bool), `score` (0-100), `collisions`, `floating`, `disconnected`,
  `weak`, `errors` (list of strings), `warnings` (list); studio adds `lively` (object of the --lively metrics), `pieces`.
- `metrics.csv` gains an `engine` column (appended last, so old readers keep working).

**Generator** (`src/generator`, `generator` command):
```
generator generate --name "Lowell House" [--spec SPEC.json] --engine studio|massing [--model M] [--max-fix 5] [--max-critique 0..6] --out DIR
```
Writes `DIR/<key>.js` (the program), `DIR/<key>.trace.jsonl` (every LLM turn, tool call, compile result, scores),
`DIR/<key>.summary.json`. Uses the compiler by subprocess (`python -m compiler.cli` installed as a path dependency, like
api-service). LLM behind an interface with `AnthropicClient` (env `ANTHROPIC_API_KEY`) and `FakeClient` (tests).

**Buildings dataset** (`raw/<snapshot>/buildings/buildings.jsonl`, one per line):
`{key, name, city, country, type, lat, lon, height_m, levels, footprint_m: [[x,z],...] (local metres, origin at
min corner), footprint_area_m2, orientation_deg, wiki_title, summary (<= 80 words), osm: {type,id}, sources, license}`.

**Training data** (`processed/train/<version>/{train,val,test}.jsonl`):
`{id, prompt, completion, meta: {source: procedural|curated, building_key, engine: "massing", valid, score, pieces}}`.
`prompt` = a short building spec in words + numbers; `completion` = a massing program file (see `src/compiler/js/ENCODING.md`).
Every example compiled and validated by the compiler before inclusion. Test split = held-out buildings.

**Models**: adapters and metrics under `/data/models/<run-name>/`; W&B project `brickedup`.

## Rules for every workstream
- Work only in your own worktree/branch and your own folders; never edit another workstream's folder.
- Machine safety: at most ONE heavy job at a time per agent; renders only through `studio/tools/render-queue.js`
  (headless Chrome crashed this Mac when run in parallel). No Docker unless your brief says so. No downloads over ~1 GB.
- No credentials exist on this machine (no ANTHROPIC_API_KEY, no W&B, no GCP). Build everything so it runs locally with
  fakes/offline mode, and document the exact commands a teammate with keys runs. Never invent results: label anything
  not actually run as "not run".
- Tests: offline pytest per container (`uv run pytest -q`), like M2.
- Commit to your branch with clear messages; end each commit with
  `Co-Authored-By: Claude Opus 5.5 (1M context) <noreply@anthropic.com>`. Do not push.
- Stop any server you start; do not delete or move files you did not create; no lettering on brick models.
