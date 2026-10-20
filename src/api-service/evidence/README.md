# api-service evidence

Recorded on 2026-10-20 from a fresh `make app` (app outputs deleted first), on branch `m2/elvin`.

| File | What it shows |
|---|---|
| `api-run.txt` | `/health`, the building catalogue, one Generate (Washington Monument, 1500 pieces) with the compiler log, the same request served from the cache, the downloads, two error paths, and the files on disk. The result matches the Milestone 1 baseline row: 1455 pieces, 95/100 |
| `uvicorn.log.txt` | The server's request log for the same session |
| `app-cctv.png` | The page after Generate for CCTV Headquarters: the 3D model, the validator panel (92/100, 221 dropped cells), the compiler log and the gallery, which includes `make pipeline`'s `latest` run |

Reproduce: `make build && make app`, then run the `curl` commands in `api-run.txt`, or open http://localhost:8000.
