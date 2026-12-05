# Model Deploy

Serves trained models for online and batch inference.

Follow the standard service layout described in the [root README](../../README.md#project-structure).

## Milestone 5: Qwen serving (planned, see `notes/M5_PLAN.md`)

Loads base Qwen + the LoRA adapter the deploy gate promoted (`models/production/` in the bucket) and answers the
API's `brickspec` engine over HTTP, so the API image never needs torch. Runs on the GKE L4 pool.

| Endpoint | Request | Response |
|---|---|---|
| `GET /health` | | `{"ok": true, "base": "...", "adapter_run": "<run id>", "device": "cuda"}` |
| `POST /v1/spec` | `{"prompt": "...", "n": 4, "max_new_tokens": 1024}` | `{"samples": ["<BrickSpec JSON>", ...], "seconds": 3.2}` |

The prompt is built by the generator (building facts + retrieved LEGO-manual techniques for "Qwen + RAG") in the
exact training format; this service only samples.
