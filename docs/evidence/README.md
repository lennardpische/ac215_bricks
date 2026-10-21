# Evidence

## The end-to-end run (2026-10-20)

A **fresh clone from GitHub** (`milestone2` at `3ac9775`) on a MacBook with Docker Desktop. The only setup was
`cp .env.example .env`, an `ANTHROPIC_API_KEY`, and a GCS key at `~/secrets/brickedup-sa.json`. Docker
Compose's `Container … Created / Started` lines are left out of the logs; everything else is verbatim.

| File | What it shows |
|---|---|
| [01-build-pull.txt](01-build-pull.txt) | `make build` (all four images), then `make pull-data`: snapshot `20261019-225024`, 46 files, from `gs://ac215-bricks-data` |
| [02-make-run.txt](02-make-run.txt) | **`make run`, one command, 4 min 7 s:** pull-data (46 files already there, md5-checked) → caption (31 Fallingwater pages → 19 chunks through the real Claude API, 145,582 input and 8,352 output tokens, about $0.75) → embed (19 chunks into ChromaDB `manual_steps`) → query (the retrieval example, below) → compile, validate and export of the 12 benchmark buildings |
| [03-running-instances.txt](03-running-instances.txt) | the running instances: `docker compose ps` with chromadb and api-service both **healthy**, image sizes, and both health endpoints |
| [running-instances.png](running-instances.png) | screenshot of the running instances (2026-10-20, `milestone2` at `620e9ee`): `docker compose ps` with api-service and chromadb both **healthy**, both health endpoints answering, and `docker stats` |
| [app-running.png](app-running.png) | the app from that clone: Lowell House compiled and drawn in 3D, the validator panel, and the gallery listing `make run`'s 12 buildings |
| [04-make-test.txt](04-make-test.txt) | `make test`: every container's tests inside its own image. 113 passed (compiler 7, data-collector 21, data-processor 74, api-service 11) |
| [05-e2e-live-api-test.txt](05-e2e-live-api-test.txt) | data-processor's live test: one real page, rendered, captioned by the API, embedded and retrieved first, ahead of the decoys |

### The retrieval example (from 02-make-run.txt)

Query: *"how do I support a slab that projects past its support"* (the overhang problem that makes the compiler
drop 221 cells on CCTV and 426 on Taipei 101). Hybrid retrieval over the 19 chunks returns:

1. Fallingwater p94, step 5 (dense #1, BM25 #2): a plate sub-assembly pressed up under the long tiled slab,
   "whose long slab arm projects well beyond the sub-assembly". This is the cantilever technique.
2. Fallingwater p52, step 10 (dense #2, BM25 #4): a corner module built flat, then attached to the terrace.

Every chunk records the model that wrote it (`claude-opus-5-5`, through the Messages API) and the raw
snapshot it came from (`20261019-225024`).

### Sample input and output

| File | What it is |
|---|---|
| [sample-output/manifest-excerpt.txt](sample-output/manifest-excerpt.txt) | the start of the raw snapshot's manifest (source URL, sha256, size and licence per file) |
| [sample-output/chunks-20261019-225024.jsonl](sample-output/chunks-20261019-225024.jsonl) | the 19 RAG chunks the run produced (our captions, one build step per line) |
| [sample-output/metrics.csv](sample-output/metrics.csv) | the benchmark table: identical pieces, dropped cells and scores to [milestone1/baseline/metrics.csv](../../milestone1/baseline/metrics.csv) |
| [sample-output/washington.ldr](sample-output/washington.ldr), [washington-parts.csv](sample-output/washington-parts.csv) | one compiled model (opens in BrickLink Studio) and its parts list |

### Two things the run surfaced, and what we did

- **data-processor's live-API test had never run**, because nobody had a key, and it had drifted: it read
  `page_type` off the `{caption, usage, model}` wrapper that `caption_pages` returns. Fixed, and it now passes (05).
- **2 of 19 chunks are slightly longer than the embedder's 256-word-piece window** (the two pages merged with
  their facing page). The embed step reports it, as designed, and BM25 still reads the full text. A 512-token
  embedder is the planned fix (data-processor README).

## Per-container evidence

| Where | What it shows |
|---|---|
| [src/data-collector/evidence/](../../src/data-collector/evidence/) | two real scrapes (snapshots `20261019-213000` and `20261019-225024`), a manifest excerpt, and a byte-identical pull from the bucket |
| [src/data-processor/evidence/](../../src/data-processor/evidence/) | the first caption run (through a subagent, before the team had a key), embedding, and retrieval under three modes |
| [src/api-service/evidence/](../../src/api-service/evidence/) | the app's API from a fresh `make app`, its server log, and a screenshot |
