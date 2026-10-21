# Data-processor walkthrough (read this before the TF meeting)

Josh's container. Turns the LEGO instruction booklets that data-collector scraped into a
ChromaDB collection you can search by building technique.

## In one paragraph

Instruction pages are wordless diagrams — page 12 of Fallingwater extracts eleven
characters of text, which are the part quantities and the page number. There is nothing to
parse, so the corpus has to be *written*: every page is rendered to PNG and captioned by
Claude into structured JSON. Each **parts callout** becomes one chunk, which is the
boundary the booklets themselves use, so a page with two callouts yields two chunks and a
page with one callout over six sub-steps yields one. Those chunks are embedded into
ChromaDB and retrieved with hybrid search — BM25 and cosine fused by reciprocal rank —
with optional query rewriting, re-ranking and Self-RAG reflection on top.

## What it produces (snapshot `20261019-225024`)

```
data/processed/20261019-225024/
  chunks.jsonl     19 chunk records, one per parts callout
  pages.jsonl      31 lines, one per page attempt — the resume log
  chroma/          the persistent collection, or the chromadb service in compose
```

A chunk record carries what the model wrote (`text`, `parts`, `page_type`) and everything
locating it (`set_num`, `name`, `booklet`, `page`, `step`, `snapshot_id`). The split is
deliberate: the model describes, the loop attributes. The model is told nothing about
where the image came from, so it cannot invent provenance.

## One run, end to end

```bash
make pull-data                                          # data-collector's job
export ANTHROPIC_API_KEY=sk-ant-...                     # in the container this comes from .env
export DATA_DIR=./data                                  # /data in the container

uv run data-processor pages                             # what's in the snapshot
uv run data-processor try-page --set 21005-1 --page 12  # one page, ~2.4 cents
uv run pytest -m e2e -s                                 # PDF -> API -> chunk -> retrieve
uv run data-processor caption --set 21005-1 --max-pages 25   # the pass that costs money
uv run data-processor embed                             # free, local
uv run data-processor query "cantilever over a support" # free, local
```

`try-page` before `caption` is the whole point of having it: if the key or the request
shape is wrong you find out for 2.4 cents instead of mid-run.

**Running locally, export the key rather than sourcing `.env`.** That file sets
`CHROMA_HOST=chromadb` and `CHROMA_PORT=8001` for the compose network — the hostname only
resolves inside it, and 8001 is the host-side mapping of the container's 8000. Compose
overrides both correctly for the container (`docker-compose.yml` sets them per service), but
a shell that has sourced `.env` will send `embed` and `query` at a Chroma server that isn't
there: *"Could not connect to a Chroma server. Are you sure it is running?"*. With
`CHROMA_HOST` unset, `store.client()` falls back to the on-disk collection under
`$DATA_DIR/processed/chroma`, which is what you want on a laptop.

Costs about $0.024 a page — a rendered page is ~2,400 image tokens plus a ~1,000-token
system prompt, and roughly 300 tokens come back. A bare `caption` with no `--max-pages` is
all fifteen booklets, 2,376 pages, about $57.

## Decisions and why (likely TF questions)

**Why a vision model and not a PDF text extractor?**
Because there is no text. We checked: `page.get_text()` on page 12 returns eleven
characters. The diagrams carry all the meaning, so the corpus has to be generated rather
than extracted. `pymupdf` is in the dependency list to *rasterise* pages, not to read them.

**Why is the chunk a parts callout rather than a page or a token window?**
A fixed token window would cut mid-step, which is the failure mode Lecture 5 opens with.
A page is closer but wrong in both directions: page 85 carries two independent callouts
that should be two chunks, and page 52 carries one callout over six sub-steps that should
be one. The callout is the unit the booklet itself uses to mean "here is a step", so we
count callouts — not panels, not columns, and explicitly not rules dividing the page.
Validated by hand against pages 12–18, 52, 85, 93–95 and 99.

**What happens to a page with no callout?**
It is a *continuation* — page 53 shows where the module built on 52 attaches, page 95
shows two sub-assemblies merging with an "=" sign. Alone they are unreadable, so the page
is re-sent together with the page before it and the merged caption replaces that earlier
page's record. This is where the cantilever on page 94 actually gets described, because
the cantilever only exists once page 95 shows the merge.

**What does query manipulation actually do, and why is it off by default?**
Lecture 5 names two problems with a raw query: *cluttered* (the question buried in
irrelevant context) and *ambiguous* (too little to search on). For this corpus the useful
rewrite is a translation, because the chunks are written in builder's vocabulary and a
question arrives in other terms -- *"the compiler keeps dropping cells where the tower
steps out"* has no words in common with *"a slab projecting past its support"*, and that
gap is exactly what dense retrieval is worst at closing.

Slide 41 is the warning, not the recipe: its rewritten query invents specifics the user
never mentioned and ends up "completely made up by the LLM". So the prompt forbids adding
constraints -- no part sizes, no building names, no counts that were not in the question --
and the CLI prints both versions so drift is visible rather than silent. It is off by
default because it costs a call and because a question already in build vocabulary needs
no rewriting at all. In `evidence/` you can see it decline: given a clear construction
question it returned `changed: false` with the reason *"already a clear technique question
in builder terms"*, which is the behaviour slide 41 asks for. `evidence/llm-stages.txt`
has both cases: a cluttered query stripped down, and a clear one left alone.

**Why Claude for re-ranking instead of a cross-encoder?**
Lecture 5's re-ranker is a BERT-like cross-encoder. The size argument people reach for
does not hold here: an ONNX cross-encoder (ms-marco-MiniLM-L-6-v2, ~90 MB) would run on
the `onnxruntime` this image already carries for the bi-encoder, with no PyTorch at all.
The real reason is that nothing in this corpus can validate a trained ranker — the chunks
are model-written prose about technique, not a labelled ranking set — so Claude supplies
judgement we have no way to train, in one call per query, on a stage that is off by
default. The ONNX route belongs in the M3 comparison rather than being argued away.

**Why both BM25 and vectors?**
They fail in different places. Dense matches meaning: "overhang" finds "cantilever" with
no shared words. BM25 matches tokens: "1x6 plate" finds exactly that, where an embedding
puts 1x4, 1x6 and 1x8 almost on top of each other because they are all small flat tan
rectangles. Fusion is by rank rather than score, because a cosine distance of 0.57 and a
BM25 score of 8.7 are not on comparable scales and normalising them is guesswork.
`rrf()` implements slide 50's formula and is unit-tested against slide 51's worked
example (0.75 / 0.67 / 0.42).

**What is Self-RAG doing here if nothing generates text?**
Two of the four reflection tokens apply to a retrieval-only pipeline. `Retrieve` decides
whether the store is needed at all — an architecture question about Wright is not a
build-step question. `IsREL` drops candidates that share vocabulary without bearing on the
query. `IsSUP` and `IsUSE` grade a generated answer, so they belong in M3, with the
compiler.

**Why does `document()` put the parts list last?**
Because the embedder reads 256 word-pieces and silently drops the rest, so whatever sits
at the end is what gets lost. Chroma stores the full untruncated text, which is what BM25
reads, so part names stay matchable even when they fall out of the vector. The narrative
does not have that fallback — losing it would be unrecoverable. So the cheap thing goes
last on purpose.

## How it fits the rest of the repo

```
data-collector  ->  /data/raw/<snapshot>/manuals/*.pdf
                    /data/raw/LATEST
                         |
data-processor  ->  reads LATEST, writes /data/processed/<snapshot>/
                    and the ChromaDB collection "manual_steps"
                         |
M3: compiler    ->  queries that collection for technique context
```

`config.py` reads `LATEST` rather than globbing, so this container always processes the
version data-collector last finished, and every chunk records which one. `store.py` talks
to the `chromadb` service over HTTP when `CHROMA_HOST` is set and to a local folder
otherwise, so `embed` in the container and `query` on a laptop address the same collection.

Two changes in `docker-compose.yml` are mine, 13 lines over three surviving commits. The chroma volume
was mounted at `/chroma/chroma` but `chromadb:latest` writes to `/data`, so nothing survived
`compose down`. And the healthcheck shelled out to `curl` against `/api/v1/heartbeat` — that
image ships no curl, no wget and no python, and v1 answers 410 on Chroma 1.x, so the probe
exited 127 every time and chromadb was permanently unhealthy. Every service with
`condition: service_healthy`, mine and api-service both, refused to start. It now uses bash's
`/dev/tcp` against v2, which needs no binaries at all. Both are separate commits so they can
be reviewed or reverted on their own.

## Evidence

`evidence/` has the terminal output. Start with `e2e-run.txt` — one page from PDF through
the live API to a retrieved chunk. `caption-length.txt` is a controlled experiment rather
than a log: the same 19 pages captioned with and without the prompt's word cap, measured
against the embedder's window.

## Known limits (honest answers)

- **One booklet of fifteen, 31 of its 108 pages.** This demonstrates the pipeline; it is
  not a processed corpus. Scaling it is a cost decision, not an engineering one.
- **The 19 stored captions came from a subagent, not the Messages API.** Same prompt, same
  schema, same images, but built before we had a key. Every record says so in its `model`
  field, and `evidence/README.md` compares the two on the page they share. The API path
  itself is now verified by `pytest -m e2e`.
- **One chunk truncates.** Page 52 runs 324 word-pieces against the embedder's 256. `embed`
  reports it per chunk; what is lost is the parts tail that BM25 still reads.
- **`needs_review` is written and nothing filters on it.** The model flags pages it could
  not read confidently and no consumer uses the flag yet.
- **Hybrid degrades to dense-only below about four chunks.** `rank_bm25` scores a term that
  appears in most of a tiny corpus at or below zero, so BM25 returns nothing. Harmless at
  real scale, and the end-to-end test embeds decoys specifically to avoid testing inside
  that regime.

## Next (Milestone 3)

**The embedding model is the one that matters.** Everything else here is a knob; this is a
ceiling. `all-MiniLM-L6-v2` reads 256 word-pieces, which is about 120 words of caption once
the building name and parts list are added. That limit is currently enforced by *asking the
model to write less*, which is the wrong end of the problem — we are shortening descriptions
to fit an encoder rather than choosing an encoder that fits the descriptions.

We measured the cost. Removing the cap and re-captioning the same 19 pages produced
materially better descriptions — median 185 words against 100 — and made 11 of 19 chunks
truncate instead of 1. The clearest casualty: page 94's merged caption runs 536 word-pieces
and the word "cantilever" lands at piece 450, past where the embedder stops reading, so the
only page in the booklet showing a cantilever stopped being retrievable for the word.

| | tokens | dims | notes |
|---|---:|---:|---|
| all-MiniLM-L6-v2 (current) | 256 | 384 | Chroma's default, bundled ONNX, no torch |
| bge-small-en-v1.5 | 512 | 384 | 2 of 19 would still truncate; wants a query prefix |
| jina-embeddings-v2-small-en | 8192 | 512 | nothing would truncate; no prefix needed |

Both publish ONNX exports that would run on the onnxruntime already here, or can be reached
in one line through sentence-transformers at the cost of PyTorch. Either way both invalidate the whole
index — query and chunks must be encoded by the same model, so everything is re-embedded
(free, but a full re-run). The asymmetric-prefix models are also an awkward fit for Chroma,
which applies one embedding function to both sides.

The decision should be made on a full-corpus run rather than on 19 pages, and `embed` now
reports the truncation count on every run so the number will be there when it is time.

**Supplementary: the prompts for each LLM call.** There are five system prompts: captioning, plus four
query-time calls — captioning, query
rewriting, re-ranking and the two Self-RAG checks — and they were written once and tuned by
hand. Three concrete improvements, in order of expected value:

1. **Put reasoning before verdicts.** JSON is generated in schema order, so a `why` field
   placed after `relevant` cannot inform it — we are paying for reasoning tokens and getting
   post-hoc narration. Reordering is a one-line change per schema. The re-ranker has no
   reasoning field at all and scores 0–100 cold.
2. **Delimit injected documents with XML tags.** The re-ranker and `IsREL` build their user
   turn by concatenating retrieved documents with `[0]`, `[1]` markers. Those documents are
   model-written prose; one containing `[3]` corrupts the parse. This is also the standard
   mitigation for injection through retrieved content.
3. **Cache the caption system prompt.** It is ~1,000 tokens, identical on every call, and a
   full-corpus run is ~2,400 calls.

**Also open:** a filterable technique field on each chunk, so the compiler can ask for
"techniques for spanning an overhang" as an exact filter rather than a fuzzy search. The
risk is that a `techniques: []` field in the schema reads as a checklist and gets filled —
the over-application problem the current prompt was rewritten to fix. Deriving it from the
finished caption instead of asking the model for it avoids that.
