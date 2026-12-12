# Test coverage

Target: at least 70% of lines in the API and backend services, measured in CI. CI fails any service under 70%.

| Service | M4 | M5 | Gate |
|---|---|---|---|
| api-service | 95% | 95% | 70% |
| compiler | 96% | 96% | 70% |
| generator | 90% | 88% | 70% |
| ml-workflow | 90% | 90% | 70% |
| model-evaluation | 91% | 91% | 70% |
| data-collector | 82% | 82% | 70% |
| data-processor | 72% | 73% | 70% |
| model-training | not measured | 93% | 70% |
| model-deploy | new | no code on milestone5 yet (Qwen serving is on its own branch) | |

M5 figures measured on 12 Dec 2026 at the milestone5 merge, with the commands below. Line coverage of each
service's own package (`--cov=<package>`); tests are not counted.

## How it is measured

**In each service's own image.** `scripts/test-in-docker.sh <service> <package> <min> <out>` builds the service's
Docker image (the one `make up` and the deployment run) and runs its pytest suite inside it with `pytest-cov`. The
tests see the same Python, dependencies, Node and compiler the service has in production, so a test cannot pass
because of something that only exists on a laptop. Reproduce one locally (needs Docker):

    scripts/test-in-docker.sh api-service api_service 70

**Subprocesses count.** Several suites run their code the way users do, as a CLI in a subprocess (`python -m
compiler.cli ...`, the generator CLI the API calls). The repo's `.coveragerc` sets `[run] patch = subprocess`,
so coverage follows into those child processes; without it, code exercised only through the CLI would count as
uncovered.

**model-training is the exception.** Its image is CUDA torch on an NVIDIA base (several GB), built by Cloud Build
for Vertex GPUs, too heavy for a CI runner. The code is the same with CPU torch, so the `test-model-training` job
runs it on the runner: `uv pip install --torch-backend cpu -e .`, then pytest over `trainer` and `data_builder`.
Most tests fake the model: a fake tokenizer and `generate()` stand in for transformers, and `load_model` /
`generate_programs` are swapped out, so best-of-N selection, prompt building, before/after tables, single-shot
predictions, the student distillation step and the dataset builder run in milliseconds. Programs are compiled by
the real compiler (Node). One test (`test_train_tiny.py`) does a real 2-step LoRA train and generation on a tiny
random Llama (a few MB from Hugging Face); without network it skips and coverage is about 86%. Locally:

    cd src/model-training && uv sync && uv run --with pytest-cov pytest --cov=trainer --cov=data_builder --cov-config=../../.coveragerc

## Where to see it in CI

GitHub Actions, workflow **CI**, on every push and pull request that changes more than docs:

- `test (<service>)`: one matrix job per service. The run's **Summary** page has a coverage table per service
  (file by file, gate in the heading); `coverage-<service>` artifacts hold `coverage.xml`.
- `test-model-training`: the same for model-training (artifact `coverage-model-training`).
- The job fails when tests fail or coverage is under its gate (`--cov-fail-under`, `min-cov` in `.github/workflows/ci.yml`).

The **Integration** workflow (`integration.yml`) runs the suites that need a real ChromaDB or a second package;
it fails if any of them skip. See [docs/milestone4/TESTING.md](../milestone4/TESTING.md).

## Integration tests against the deployed API

`tests/integration/test_live_api.py` checks a running deployment over HTTP, from outside, with only pytest and the
standard library:

- `GET /api/v1/health` is `ok`, with Node present and the massing engine on;
- `GET /api/v1/models` lists the catalogue (giza, washington, esb, ...) and the target range;
- `POST /api/v1/predict` for a quick catalogue build (Giza, massing, 100 pieces, as in the Playwright suite)
  returns a valid model, and the `model.json` and `.ldr` it links to are served; an unknown building is a 4xx;
- `GET /api/v1/limits` answers for the caller (counted by `X-User-Id`);
- `/docs` and `/openapi.json` are served.

It never calls generate or `/jobs`: those make an LLM call (money) and count against the daily limits. With no
`API_URL` it skips, so it cannot run by accident.

    API_URL=https://8-232-61-217.sslip.io uvx pytest tests/integration -v

In CI it is the manual workflow **Live API** (Actions > Live API > Run workflow, input `api_url`, default the
GKE deployment). Manual on purpose: a deployment being down should not fail someone's pull request. Run against
https://8-232-61-217.sslip.io on 12 Dec 2026: 6 passed in 5 s.

## Not tested, and why

- **model-training's Vertex submit script** (`vertex/submit_job.py`): the job spec it builds is tested
  (`test_submit_job.py`), the `aiplatform` call that submits it is not, as it would start a paid GPU job. It sits
  outside the measured packages.
- **Training on a real base model** (Qwen, GPU, QLoRA/bitsandbytes): only the tiny random model runs in CI. Real
  runs are recorded in `src/model-training/vertex/EVIDENCE.md`.
- **The frontend** has its own Vitest suite (run in the image build, `test-frontend` job) and the Playwright
  end-to-end suite (`system` job); its line coverage is not measured.
