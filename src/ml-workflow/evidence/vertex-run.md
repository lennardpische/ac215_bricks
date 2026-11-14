# Vertex AI Pipelines run: evidence (Milestone 3, objective 3)

Project `ac215-bricks`, region `us-central1`, service account `brickedup-trainer`, images `:m3` from
`us-central1-docker.pkg.dev/ac215-bricks/brickedup`, spec `pipeline.yaml` from commit `8bae0d6` (branch `m3/nate`; later commits change only docs).

## The run that completed

| | |
|---|---|
| pipeline job | `brickedup-train-20261111150917` |
| run name | `pipeline-smoke-5` |
| state | **SUCCEEDED**, 20:09 to 21:21 UTC on 2026-11-11 (1 h 12 min) |
| console | [console screenshot of the run](vertex-pipeline-console.png) (runtime graph, 7/8 steps, 1 h 12 min, `validity-gate` branch not triggered); [drawn graph](vertex-pipeline-graph.png) from the step table below |
| parameters | `scrape_limit=5`, `n_procedural=40`, `max_steps=30`, `dataset_version=pipeline-v1`, `train_config=configs/vertex-l4-qwen1.5b.json`, `validity_threshold=0.8` |

| step | state | UTC | notes |
|---|---|---|---|
| collect | SUCCEEDED | 20:09-20:14 | live OSM + Wikipedia scrape -> `raw/m3-buildings/buildings/buildings.jsonl` |
| preprocess | SKIPPED (cache hit) | - | same inputs as `pipeline-smoke-3`, which built it in 8 min: 158 train / 16 val examples. The fresh collect output was therefore not re-preprocessed |
| train | SUCCEEDED | 20:14-20:45 | Qwen2.5-Coder-1.5B LoRA, 30 steps, 1x L4; W&B offline -> `models/pipeline-smoke-5/wandb/` |
| infer | SUCCEEDED | 20:45-21:06 | 31 test prompts -> `models/pipeline-smoke-5/predictions/test.jsonl` |
| evaluate | SUCCEEDED | 21:06-21:20 | every prediction compiled by the real compiler -> `eval.json` |
| deploy gate | SUCCEEDED | 21:20-21:21 | `passed: false`, "validity rate 0.742 < threshold 0.800" |
| mark candidate | NOT_TRIGGERED | - | correct: no `models/CANDIDATE` was written |

## What the 30-step model scored (`models/pipeline-smoke-5/eval.json`, 31 held-out prompts)

| metric | value |
|---|---|
| compile rate | 0.806 (25 / 31) |
| validity rate | **0.742** (23 / 31), under the 0.8 gate |
| mean score of valid programs | 96.8 |
| mean shape IoU / footprint IoU | 0.752 / 0.467 |
| mean height error | 60.5% |
| collisions / floating parts | 0 / 0 |

This model trained on **massing-engine** programs (`eval.json` `engine: massing`; 158 examples, 30 steps), not on
the BrickSpec `spec-v5` data (4280 examples, 804 steps) behind the CustomJob's 8/8 in
`src/model-training/vertex/EVIDENCE.md`. The two sets of numbers are not comparable.

All 31 test outputs next to their reference programs (compiled again with the real compiler from
`models/pipeline-smoke-5/predictions/test.jsonl` in the bucket, 2026-11-13; same 23/31 valid). The 30-step model
gets plain boxes and towers at roughly the right size; it has not learnt the landmarks' shapes:

![pipeline-smoke-5 outputs vs reference](vertex-pipeline-smoke5.png)

Why the 8 failures failed (each program re-run through the compiler):

| output | failure |
|---|---|
| `pantheon#p1`, `brandenburg-gate#p2` | the program is cut off mid-line (`SyntaxError: Unexpected end of input`): generation hit the token cap |
| `gherkin#p1`, `pisa#p1` | calls an API that does not exist (`p.width is not a function`) |
| `proc-dome-0001` | invents a primitive (`domedHemisphere is not a function`) |
| `taj-mahal#p2` | the massing never reaches the ground, so no brick can be placed at any scale |
| `pantheon#p2`, `pisa#p0` | runs, but the shapes come out at the wrong size: the compiler lands on scale 1:5000 and places 0 bricks |

The gate rejecting this model is the intended outcome: 30 steps on 158 examples is a smoke test, and a
model that misses the validity bar must not become the candidate the API reads.

## The attempts before it

| run | outcome | cause | fix |
|---|---|---|---|
| `pipeline-smoke-1`, `-2` (2026-11-09) | train FAILED | L4 stockout in us-central1; preprocess took 83 min | `n_procedural` parameter (default 1500, smoke 40) |
| `pipeline-smoke-3` (2026-11-11) | train FAILED | `wandb.init`: no API key in the pipeline | train sets `WANDB_MODE=offline` |
| `pipeline-smoke-3` | collect SKIPPED | job-level `enable_caching=True` overrode the step's never-cache option | `run` passes `None` unless `--no-cache` |
| `pipeline-smoke-4` (2026-11-11) | train FAILED | L4 stockout ("Resources are insufficient") | retried |
