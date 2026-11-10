# Training evidence (workstream G)

Real local smoke run, Apple Silicon Mac (17 GB), MPS, `WANDB_MODE=offline`. Reproduce: `src/model-training/README.md`.

| | |
|---|---|
| base model | `HuggingFaceTB/SmolLM2-135M-Instruct` (smoke stand-in for `Qwen/Qwen2.5-Coder-1.5B-Instruct`) |
| method | LoRA r=16, alpha=32, dropout 0.05, all q/k/v/o/gate/up/down projections; 4.88M trainable of 139.4M |
| data | `smoke-sample/` : 60 procedural programs (6 families), all compiled + validated by the compiler; 48 train / 6 val / 6 test. **Smoke sample, not workstream F's dataset.** |
| steps | 48 (1 epoch, batch 1, lr 5e-4 cosine) |
| loss | train 1.518 -> 0.176; val 1.540 -> 0.194 |
| time | 31.5 s training; 99 s wall for the whole command (load, 2 evals + 6 periodic evals, 3 generations, saves) |
| memory | peak process RSS 0.83 GB; MPS driver allocation 5.09 GB; no swap growth |
| samples | 3 greedy val generations compiled: 1/3 valid (score 99), 2/3 syntax errors |

Files: `smoke-loss.png` (loss curve), `smoke-run/RUN_CARD.md` + `run_card.json` (config, data sha256, versions),
`smoke-run/metrics.{csv,jsonl}`, `smoke-run/samples.jsonl`, `smoke-run/train-stdout.log`,
`smoke-run/wandb-offline-output.log` (the console log captured inside the W&B offline run; the run dir itself,
`wandb/offline-run-20261101_112844-b6h3f121`, stays with the adapter outside git and can be uploaded with `wandb sync`).
Adapter weights are not committed. Vertex AI training: **run on 2026-11-09** -- three CustomJobs on 1x L4,
online W&B, 804-step full run on `spec-v5` (see `src/model-training/vertex/EVIDENCE.md`). The local run
below stays as the offline/MPS reference point.
