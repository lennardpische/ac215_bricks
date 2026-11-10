# data-processor container

> **Need to search the build-step index? (teammates and AI assistants: read this first)**
>
> Do **not** re-caption the manuals — that is the one expensive step in this pipeline. The captions are
> committed at `src/data-processor/evidence/chunks-20261019-225024.jsonl`; `make restore-corpus` puts them
> under `data/processed/<snapshot-id>/` (that directory is gitignored, so a fresh clone starts without it)
> and `make embed` then rebuilds the whole vector store in seconds with no API calls. Then:
>
> ```python
> import chromadb
> client = chromadb.HttpClient(host="chromadb", port=8000)      # inside compose
> col = client.get_collection("manual_steps")
> hits = col.query(query_texts=["supporting a cantilevered overhang"], n_results=5)
> ```
>
> For hybrid search (BM25 + vectors), import ours instead of rolling your own:
> `from data_processor import query, store; query.search(store.collection(), "...", n=5)`.
> Every chunk carries `set_num`, `name`, `page`, `step` and `snapshot_id` in its metadata, so a result
> traces back to one page of one booklet of one scrape.

Step 2 of the pipeline. Turns the instruction PDFs `data-collector` pulled into a searchable index of
**build techniques**, so Milestone 3's massing-program LLM can be shown how human designers solve the
problems our compiler currently cannot — Milestone 1 measured 221–426 cells dropped on CCTV and Taipei 101
because overhangs "can't be bridged".

The pages are wordless. Page 12 of Fallingwater extracts eleven characters of text: the part quantities and
the page number. So the corpus has to be *written* before it can be indexed, and that is what this container
does.

What the corpus contains, where it came from, and what it cannot support: **[DATASET.md](DATASET.md)**.

| Stage | Command | Cost | What it does |
|---|---|---|---|
| caption | `make caption` | **API calls** | every page → PNG → Claude → `chunks.jsonl` |
| embed | `make embed` | free, local | `chunks.jsonl` → ChromaDB |
| query | `make query Q="spanning a gap"` | free, local | hybrid search over the index |

`make run` chains all of them: `pull-data → caption → embed → query → compile → validate → export`.
Captioning is the only step that costs money, so it is bounded by default to the 31 pages this corpus was
built from (`CAPTION_ARGS = --set 21005-1 --pages 1-17,20-25,52-53,85,93-95,99,104`). Widen with
`make caption SETS="--set 21005-1 --set 21010-1" MAX_PAGES=100`.

## Run

From the repo root, after `make build`, `cp .env.example .env` and `make pull-data ONLY=manuals,rebrickable`:

```
docker compose run --rm data-processor try-page --set 21005-1 --page 52   # one page, ~2.4 cents
docker compose run --rm data-processor caption --set 21005-1              # one booklet (108 pages), ~$2.60
docker compose run --rm data-processor caption                            # all 15 (2,376 pages), ~$57
docker compose run --rm data-processor embed                              # chunks.jsonl -> ChromaDB
docker compose run --rm data-processor query "how do I support an overhang"
docker compose run --rm data-processor pages                              # list booklets, no API calls
```

`caption` is **resumable**: kill it and run it again and it picks up where it stopped. Pages that failed are
retried; pages that succeeded are skipped. Nothing is captioned twice.

Locally, without Docker: `DATA_DIR=./data uv run data-processor <command>` from this directory, with
`ANTHROPIC_API_KEY` exported. Compose injects that from `.env`.

**Export the key; do not `source .env` for a local run.** `.env` also sets `CHROMA_HOST=chromadb` and
`CHROMA_PORT=8001`, which are for the compose network — that hostname only resolves inside it, and 8001 is
the host-side mapping of the container's 8000. A shell that has sourced `.env` sends `embed` and `query` at
a Chroma server that isn't there (`Could not connect to a Chroma server`). With `CHROMA_HOST` unset,
`store.client()` uses the on-disk collection under `$DATA_DIR/processed/chroma` instead, which is what you
want on a laptop. Inside the container compose sets both correctly, so this only bites locally.

## Output

```
data/processed/<snapshot-id>/
├── chunks.jsonl        one JSON object per build step -- the artifact that matters
├── pages.jsonl         one line per page attempted, whatever the outcome -- the run log
└── chroma/             the vector store (local runs only; in compose it lives in a Docker volume)
```

One chunk:

```json
{
 "set_num": "21005-1",
 "name": "Fallingwater",
 "booklet": 1,
 "page": 85,
 "step": "3",
 "parts": [
  "1x tan 1x6 plate"
 ],
 "text": "One tan 1x6 plate is laid into the near row of the long arm of the L-shaped tan base, beginning at the inside corner where the short return branches off and running six studs out along the arm. It sits flush beside the row already there and level with it, widening that stretch of the arm by one stud.",
 "snapshot_id": "20261019-225024",
 "page_type": "build_instructions",
 "needs_review": false,
 "source": "step",
 "model": "claude-opus-5 (subagent, production prompt; not via Messages API)"
}
```

That is a real record, trimmed only of the last sentence of `text`. The `model` field is what
every stored chunk carries: this corpus was captioned by a subagent given the production prompt,
not through the Messages API. `evidence/README.md` explains why and what it does and does not
change.

`chunks.jsonl` is the only file worth protecting, so a copy of it is committed:
`evidence/chunks-20261019-225024.jsonl` (17 KB) and the matching run log. `data/` is
gitignored, so on a fresh clone `make restore-corpus` puts them back and `make embed` then
works with **no API key and no GCS credentials** — which is what makes every retrieval
result in `evidence/` checkable by someone who is not me. ChromaDB is a derived cache — delete it and `make embed`
rebuilds it. Lose `chunks.jsonl` and you are paying to re-caption 2,376 pages.

## What a chunk is, and why

**One chunk per parts callout**, not per page and not per sub-step. The callout — the box listing parts with
quantity labels — is the boundary, because it is the one visual object that marks exactly one step's worth of
work. Four real pages from Fallingwater:

| Page | What is on it | Chunks |
|---|---|---|
| 12–18 | one callout, one large numeral | 1 each |
| 85 | **two** callouts side by side, numerals 3 and 4 | **2** |
| 52, 99 | one callout over a numbered sub-sequence (6 and 5 sub-steps) | **1**, sub-steps folded into the text |
| 53, 95 | **no** callout — a module attaching, or two assemblies merging with an `=` | **0**, see below |

Sub-steps fold into their parent because a sub-step alone is a move, not a technique: *"a raised lip is added
along the back-left"* answers nothing on its own and competes for matches it cannot satisfy. The whole
sub-assembly — build it flat, give it a rim and a recess, flip it, attach it — is the technique.

**Continuation pages** (53, 95) carry no callout because they add no parts; they show where a module attaches
or which two sub-assemblies merge. Alone they are uninterpretable, so they are re-sent together with the page
before them and described as part of *that* page's step. That attachment information is exactly the modular
composition our compiler cannot do, so it is worth the extra call. Two such pages per booklet.

**Step numbers restart** for every sub-assembly — Fallingwater has five separate runs and five "step 10"s — so
the chunk id is built from the page, which is unique: `21005-1/b1/p085/s3`.

## Retrieval

Hybrid, following Lecture 5:

```
query → BM25 + vector search (cosine) → reciprocal rank fusion → top n
```

The two halves fail in different places. Dense embeddings match *meaning*: "overhang" finds "cantilever" with
no shared words. BM25 matches *tokens*: `1x6 plate` finds exactly that, where an embedding puts 1x4, 1x6 and
1x8 almost on top of each other. Fusion is by rank rather than score, because a cosine distance of 0.57 and a
BM25 score of 8.7 are not on comparable scales.

`k` and the per-retriever weights are flags (`--rrf-k`, `--w-dense`, `--w-bm25`). At `k=0, w=0.5` the
implementation reproduces the worked example on slide 51 exactly; there is a test asserting it.

BM25 is built in memory at query time from the documents Chroma already stores, so there is no second index to
keep in sync and it can never go stale.

Three optional stages, all off by default and all costing API calls:

| Flag | Lecture stage | What it does |
|---|---|---|
| `--rewrite` | pre-retrieval, query manipulation | rewrites the question into the vocabulary the captions use; prints both versions so drift is visible |
| `--rerank` | post-retrieval | Claude scores all 50 candidates in one call and keeps the best 5 |
| `--self-rag` | Self-RAG | the **Retrieve** token (is a search worth doing?) and **IsREL** (drop chunks that don't bear on the query) |

Re-ranking uses Claude rather than a cross-encoder. The honest reason is not image size: an ONNX
cross-encoder (ms-marco-MiniLM-L-6-v2, ~90 MB) would run on the `onnxruntime` already locked here for the
bi-encoder. It is that this corpus has nothing to validate a trained ranker against — the chunks are
model-written prose, not a ranking benchmark — and the stage is off by default. Trying the ONNX route is an
M3 comparison, not a closed question.

Query rewriting follows slide 41's *warning* rather than its example: that rewrite invents specifics the user
never mentioned, so this prompt forbids adding constraints and the CLI prints both versions. It is free to
decline, and does — on a query already in build vocabulary it returns `changed: false`.

Self-RAG's other two tokens, **IsSUP** and **IsUSE**, grade a *generated* answer against its context —
Milestone 2 has no generation step, so they arrive in Milestone 3 with the massing-program prompt.

## Embeddings

`all-MiniLM-L6-v2`, 384 dimensions, run through `onnxruntime` — the model `.env.example` already specifies.
Chroma embeds both the stored chunks and the query with it, which is what makes the two comparable.

The collection is created with `{"hnsw:space": "cosine"}`. Chroma's default is squared L2; for normalised
sentence embeddings that ranks the same, but cosine distance is bounded 0–2 and reads as a similarity.

The model is **baked into the image at build time**. Chroma otherwise downloads 90 MB of ONNX on first use and
caches it under `$HOME`, and containers run with `--rm`, so every `make embed` would fetch it again.

**Measured truncation:** the embedder stops at 256 word-pieces, which for this text is about **170 words**
of document, or about **120 words of caption** once the building name, step number and parts list are added.
`embed` counts what the embedder actually receives and names any chunk that overflows:

```
truncated  21005-1/b1/p052/s10  324 word-pieces, 68 past the 256 the embedder reads
1/19 chunks exceed 256 word-pieces -- the tail of each is missing from its vector (BM25 still reads it in full)
```

What overflows is the tail, and `document()` puts the parts list there deliberately. That is the cheapest
thing to lose: Chroma stores the untruncated text, so BM25 matches every part name regardless, and only the
dense vector gives them up.

### Why the caption prompt caps length at 120 words

This was tested rather than assumed. The cap was removed, the same 19 pages re-captioned, and the result
measured:

| | with the cap | without it |
|---|---:|---:|
| median caption | 100 words | **185 words** |
| longest caption | 119 words | **424 words** |
| chunks truncated by the embedder | 1 of 19 | **11 of 19** |

The descriptions were genuinely more complete without the cap. They were also unusable, and page 94 shows
why. Its merged caption runs 536 word-pieces, and because a merged caption narrates the first page's
sub-steps before describing what the facing page does to them, the payoff sentence always lands last:

```
p094 document: 536 word-pieces, MiniLM reads the first 256
"cantilever" first appears at ~piece 450  ->  TRUNCATED AWAY
```

The only page in the booklet that shows a cantilever stopped being retrievable for the word *cantilever*.
A query for `cantilever over a support` no longer returned it at all.

So the cap stays, and the prompt now carries the measurement as its justification. The real fix is a wider
window rather than shorter captions — at 512 word-pieces only 2 of those 19 chunks would truncate, and the
cantilever sentence would survive. `bge-small-en-v1.5` offers that at the same 384 dimensions, and
`jina-embeddings-v2-small-en` offers 8192 at a similar parameter count. The one-line route to either is
`SentenceTransformerEmbeddingFunction`, which costs a PyTorch dependency (+555 MB, roughly doubling the
image); both also publish ONNX exports that would run on the `onnxruntime` already locked here, at the cost
of writing the embedding function by hand. Either way the whole index is re-embedded, since query and chunks
must share a model. Deferred rather than done because the right moment to spend it is when a captioning run
over the full corpus says the cap is costing real description, not on the strength of 19 pages.

## Data versioning

Every chunk carries the `snapshot_id` it was built from (`20261019-225024`), read from `data/raw/LATEST`.
Outputs are namespaced by it too, so captions from two different scrapes never mix and any retrieved result
traces back to an exact set of input files.

## How it works

1. **config** reads `raw/LATEST` and `manifest.json`, so paths come from data-collector's own record rather
   than from globbing, and joins `rebrickable/theme-252/sets.csv` to get real building names.
2. **render** rasterises each page to PNG at 1400 px on the long edge. Under Anthropic's 1568 px resample threshold, and
   enough to count studs on the parts in the callout — checked by eye on page 52.
3. **caption** sends one page to Claude with a strict JSON schema, and re-sends a continuation page together
   with its predecessor. Results append to `chunks.jsonl` and `pages.jsonl` as they arrive.
4. **chunks** turns one caption into zero or more records, attaching set, page and snapshot — the model
   describes, the loop attributes.
5. **embed** upserts into ChromaDB in batches, keyed by chunk id, so re-running updates rather than duplicates.
6. **query** runs the two retrievers and fuses them.

Failures are reported and skipped, never fatal — except a bad API key, a rejected schema, or ten failures in a
row, which stop the run rather than burning money proving the same point 2,000 times. A page that fails three
times across runs is given up on.

## Test

```
docker compose run --rm --no-deps --entrypoint pytest data-processor -q
```

The suite runs offline — no network and no API key; `evidence/tests.txt` carries the current count and
the per-file breakdown, generated rather than typed. They cover the fan-out (two callouts → two records, sub-steps → one, a cover →
none), id uniqueness across the step-number resets, the continuation merge producing exactly one record rather
than a duplicate, resume skipping finished pages, `1x6` surviving tokenisation, and RRF reproducing the
lecture's worked example.

## Evidence

Run logs and a sample retrieval in [evidence/](evidence/).

## Looking ahead

**The embedding model is the ceiling.** Everything else in this container is a knob you can turn;
this is the one choice that bounds what the rest can achieve. `all-MiniLM-L6-v2` reads 256
word-pieces — about 120 words of caption once the building name and parts list are added — and that
limit is currently enforced by *asking the model to write less*. That is the wrong end of the
problem: we are shortening descriptions to fit an encoder rather than choosing an encoder that fits
the descriptions.

| | tokens | dims | what it would take |
|---|---:|---:|---|
| all-MiniLM-L6-v2 (current) | 256 | 384 | — |
| bge-small-en-v1.5 | 512 | 384 | ONNX export, or +PyTorch; query-side prefix; 2 of 19 still truncate |
| jina-embeddings-v2-small-en | 8192 | 512 | ONNX export, or +PyTorch; nothing truncates; no prefix |

Any swap invalidates the index: query and chunks must be encoded by the same model, so everything
is re-embedded. That is free and local, but it is a full re-run, and `COLLECTION` has to change or
be deleted first — Chroma refuses to open a collection with a different embedding function.
`embed` reports the truncation count on every run, so the number that decides this will be there
after the first full-corpus pass.

**Supplementary: the prompts.** Five system prompts (captioning, query rewriting, re-ranking, and the
two Self-RAG checks), written once and tuned by hand. Three concrete improvements: put the
reasoning fields *before* the verdicts they are meant to inform, since JSON is generated in schema
order and a trailing `why` is post-hoc narration; delimit injected documents with XML tags rather
than `[0]`/`[1]` markers, which model-written prose can forge; and cache the ~1,000-token caption
system prompt, which is identical across every call of a ~2,400-call corpus run.

`WALKTHROUGH.md` has the measurements behind both.

## Known limitations

- Only 15 of the 66 Architecture sets have manuals in this snapshot, so the corpus is 15 booklets.
- `needs_review` is recorded on every chunk but nothing filters on it yet.
- The caption prompt is unvalidated against a golden set; the pages it is most likely to get wrong are the
  ones with an ambiguous divider (99) or a forward-pointing connector line.
