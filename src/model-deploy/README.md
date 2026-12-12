# Model Deploy

Serves the fine-tuned Qwen student (Qwen2.5-Coder-1.5B-Instruct + our LoRA adapter) over HTTP. It is what the app's
"Qwen + RAG" generator (API engine `brickspec`, request `"generator": "qwen-rag"`) samples from on GKE: the API
image has no torch, so the generator calls this server instead of loading the model itself.

Follow the standard service layout described in the [root README](../../README.md#project-structure).

## Contract

```
GET  /health    200 {"ok": true, "base": "Qwen/Qwen2.5-Coder-1.5B-Instruct", "adapter_run": "qwen15-r16-spec-v5-fix", "device": "cpu"}
                503 {"ok": false, "loading": true, "error": null} while the model loads (or "error" if loading failed)
POST /v1/spec   {"prompt": "...", "n": 4, "max_new_tokens": 384, "temperature": 0.8, "top_p": 0.95}
                -> {"samples": ["{\"tiers\": ...}", ...], "seconds": 41.3}
```

Only `prompt` is required (`n` 1..16, default 4; `max_new_tokens` defaults to and is capped at `MAX_NEW_TOKENS`).
The generator builds the prompt (the exact training format), compiles and scores every sample, and runs the repair
rounds (`src/generator/generator/brickspec_agent.py`); this server only samples. One request samples at a time:
more would only share the same cores.

## How it works

- `model_deploy/server.py`: FastAPI. At startup a thread loads the model; `/health` answers 503 until it is done,
  so Kubernetes only sends traffic to a loaded pod.
- The model code is the trainer's, not a copy: `trainer.infer.load_model` (base + adapter) and
  `trainer.best_of_n.sample_completions` (the chat template the adapter was trained with), from
  `src/model-training/trainer` (copied into the image from the `model-training` build context). After loading, the
  LoRA weights are merged into the base layers, which makes each forward pass cheaper on CPU.
- `ADAPTER_URI=gs://.../<run>/adapter` is downloaded at startup with google-cloud-storage (the pod's Workload
  Identity, the `qwen` service account, can read the bucket), with the run's `run_card.json`, which names the base
  model. The base weights (~3 GB) come from Hugging Face at startup. Neither is baked into the image (~1 GB, CPU
  torch wheels, no CUDA base).
- On the generator side, `RemoteStudent` (`src/generator/generator/student.py`) posts to `$QWEN_URL/v1/spec`; the
  CLI picks it whenever `--student-url` / `QWEN_URL` is set. The API reports `brickspec` available only when it has
  somewhere to sample from (`QWEN_URL`, or torch installed next to it), and with `QWEN_URL` it defaults to 4 samples
  per round and one repair round instead of two (CPU time).

| Env | Default | What |
|---|---|---|
| `ADAPTER_URI` | unset (bare base model) | `gs://BUCKET/.../<run>/adapter` or a local adapter folder |
| `BASE_MODEL` | the run card's `config.base_model` | Hugging Face id of the base model |
| `DEVICE` / `DTYPE` | `auto` / `auto` | cuda, then mps, then cpu; bf16 on cuda, fp32 elsewhere |
| `MAX_NEW_TOKENS` | 384 | default and cap per sample. BrickSpec answers are ~100-200 tokens; the cap only stops a runaway sample |
| `TORCH_THREADS` | torch's pick | set to the pod's CPU request (the GKE stack does) |
| `MODEL_DIR`, `HF_HOME` | `/tmp/models`, `/tmp/hf` | where the adapter and the base weights are downloaded |
| `PORT` | 8080 | |

## Which adapter

`gs://ac215-bricks-data/data/models/` has four runs with an adapter. All are LoRA r=16 on Qwen2.5-Coder-1.5B-Instruct:

| Run | Data | Steps | Eval loss | Training-time samples | Use |
|---|---|---|---|---|---|
| **`qwen15-r16-spec-v5-fix`** | spec-v5 (4,280 BrickSpec rows) | 804 (3 epochs) | **0.171** | **8/8 compile and validate** | **served** |
| `qwen15-r16-spec-v5` | spec-v5 | 804 | 0.176 | 0/8 (a bug in the sample check, not the model) | same training, worse card |
| `qwen15-smoke` | spec-v5 | 30 | 0.237 | 0/8 | smoke test |
| `pipeline-smoke-5` | pipeline-v1 (158 massing-JS rows) | 30 | 0.676 | 8/8 | writes JS programs, not BrickSpec; smoke test |

`qwen15-r16-spec-v5-fix` is the full training run on the BrickSpec dataset that the `brickspec` engine's prompts come
from, with the lowest eval loss and every training-time sample building (docs/milestone3/PRELIMINARY-RESULTS.md).
Its twin `qwen15-r16-spec-v5` trained identically; its 0/8 came from the sample check routing BrickSpec to the wrong
compiler engine. The GKE stack serves it by default (config `qwenAdapter` changes it).

## Run locally

Tests (the model is faked: no torch, no download):

```bash
cd src/model-deploy
uv run pytest -q
```

The real server (downloads ~3 GB of base weights on first start; needs ~8 GB of free RAM in fp32):

```bash
gcloud storage cp -r gs://ac215-bricks-data/data/models/qwen15-r16-spec-v5-fix/adapter \
  gs://ac215-bricks-data/data/models/qwen15-r16-spec-v5-fix/run_card.json /tmp/qwen15/
uv run --extra model env ADAPTER_URI=/tmp/qwen15/adapter TORCH_THREADS=4 PORT=8090 model-deploy
curl localhost:8090/health
curl -X POST localhost:8090/v1/spec -H 'Content-Type: application/json' -d '{"prompt": "Building: Washington Monument, Washington DC (type: monument)\nHeight: 169.3 m\nFootprint (local metres, x east, z south, simplified): [[0,0],[0,17],[17,17],[17,0]]\nWrite the BrickSpec JSON.", "n": 2}'
```

Or in Docker (`docker compose --profile qwen up model-deploy`, port 8090), and point the API or the generator at it
with `QWEN_URL=http://localhost:8090`.

## Deploy (GKE)

```bash
src/model-deploy/build.sh build                          # Cloud Build -> .../brickedup/model-deploy:<git short sha>
cd src/deployment/gke
pulumi config set qwenImage model-deploy:<tag>
pulumi up                                                # qwen Deployment + Service; the API gets QWEN_URL
kubectl -n brickedup rollout status deployment/qwen --timeout 20m
kubectl -n brickedup port-forward svc/qwen 8090:80       # then curl localhost:8090/health
```

The API image must be one built from this branch or later (it carries the trainer's scoring code for engine
brickspec). Cost: one CPU pod (4 vCPU, 16 GiB on Autopilot) is about $0.2/h, ~$5/day, whether or not anyone
generates. Stop it with `pulumi config rm qwenImage && pulumi up`.

GPU later: the project's GPU quota (`GPUS_ALL_REGIONS`) is 0 today, so the stack serves on CPU. With quota,
`pulumi config set qwenGpu true` puts the pod on an L4 node, but the image must then carry CUDA torch: point the
`pytorch-cpu` index in `pyproject.toml` at a CUDA wheel index (e.g. `https://download.pytorch.org/whl/cu128`),
`uv lock`, and rebuild.

## Known gap: the building's footprint

The student writes BrickSpec for a building whose footprint and height are given, so the generator needs a spec
with `footprint_m` and `height_m`: from the request's `spec`, or a row of `$DATA_DIR/raw/<LATEST>/buildings/buildings.jsonl`.
The frontend sends only the name, and on GKE `/data` is an empty volume, so a "Qwen + RAG" request for a name alone
fails with 502 ("engine brickspec needs the building's footprint_m and height_m"). The online lookup
(`--lookup online`) did not help when tried: Nominatim returned heights but no outlines for the Empire State
Building, the Eiffel Tower, the Flatiron Building or Lowell House. Fix options: put the committed buildings dataset
(`docs/milestone3/data/buildings*.jsonl`, ~450 buildings) in the API image and point the generator at it, or have the
frontend send the catalogue building's spec.

## Latency

Not measured on the target hardware. A local run in Docker (4 CPUs) had to be stopped before the model finished
loading: the laptop ran out of disk. Estimate: 1.5B parameters in fp32 on 4 vCPU decode at a few tokens per second,
and a BrickSpec answer is ~100-200 tokens (the 8 training-time samples took 5-10 s each on an L4), so one round of 4
samples (sampled as one batch) should take roughly 1-2 minutes, and a default generation (2 rounds, plus compiling
8 candidates) 2-5 minutes, inside the API's 900 s `GENERATOR_TIMEOUT`. Measure with the curl above
(`"seconds"` in the answer) and lower `MAX_NEW_TOKENS` or the API's default rounds if it is slower.
