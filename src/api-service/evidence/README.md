# api-service evidence

Recorded on 2026-10-20 from a fresh `make app` (app outputs deleted first), on branch `m2/elvin`.

| File | What it shows |
|---|---|
| `api-run.txt` | `/health`, the building catalogue, one Generate (Washington Monument, 1500 pieces) with the compiler log, the same request served from the cache, the downloads, two error paths, and the files on disk. The result matches the Milestone 1 baseline row: 1455 pieces, 95/100 |
| `uvicorn.log.txt` | The server's request log for the same session |
| `app-cctv.png` | The page after Generate for CCTV Headquarters: the 3D model, the validator panel (92/100, 221 dropped cells), the compiler log and the gallery, which includes `make pipeline`'s `latest` run |

Reproduce: `make build && make app`, then run the `curl` commands in `api-run.txt`, or open http://localhost:8000.

## Milestone 3 (recorded 2026-11-01 on branch `m3/gf-api`, local run without Docker)

`DATA_DIR=<scratch>/m3data PORT=8810 GOOGLE_CLOUD_PROJECT=ac215-bricks uv run api-service`, then curl:

| File | What it shows |
|---|---|
| `m3-health.txt` | `/health` (with the `x-request-id` header) and `/api/v1/health` (node, engines, modes) |
| `m3-predict-massing.txt` | `POST /api/v1/predict` for Washington Monument, massing, 1500 pieces: 1455 pieces, 95/100, valid (the M1 baseline row), then the cache hit and the `.ldr` download |
| `m3-predict-program-and-errors.txt` | `/api/v1/models`; a submitted massing program (the stepped-tower example); and the error paths: 404 unknown key, 422 bad target, 413 program over 200 KB, 422 program that throws, 501 studio engine not installed, 501 generate off; the M2 `/api/generate` still working |
| `m3-metrics.txt` | `/metrics` after those requests: per-route counters, latency histograms, error and prediction counters |
| `m3-server-log.jsonl` | The server's stdout for the same session: one Cloud Logging JSON object per line |
| `m3-container-cloudrun-sim.txt` | The image built for `linux/amd64` (exit 0, 55 tests pass inside it as uid 10001), run the way Cloud Run runs it (`PORT=8080`, no volume): `/health`, one prediction, JSON logs, Docker healthcheck `healthy`. This is a local simulation, not a Cloud Run deploy |

Not run: anything on GCP (Cloud Run, Cloud Logging, Monitoring); see `src/deployment/cloudrun/README.md`.
