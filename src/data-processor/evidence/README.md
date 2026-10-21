# Evidence

Terminal output from the data-processor, over the Fallingwater booklet (`21005-1`),
snapshot `20261019-225024`.

| File | What it shows |
|---|---|
| `e2e-run.txt` | **the live API run** — one page from PDF to retrieved chunk, through the real Messages API |
| `caption-run.txt` | 31 pages classified and fanned out into 19 chunks |
| `caption-length.txt` | the controlled test behind the caption prompt's 120-word limit |
| `container-run.txt` | the containerized pipeline: chromadb healthy, embed, query, and the index surviving a restart |
| `retrieval-example.txt` | the end-to-end retrieval example, with the full text of the top 3 |
| `retrieval-modes.txt` | the same query under dense, BM25 and hybrid, and at two RRF `k` values |
| `llm-stages.txt` | `--rewrite`, `--rerank` and `--self-rag` running, on a cluttered query and a clear one |
| `tests.txt` | the test suite |
| `chunks-20261019-225024.jsonl` | the corpus itself, 19 chunks — `make restore-corpus` puts it back on a fresh clone |
| `pages-20261019-225024.jsonl` | the per-page run log for the same snapshot |

## The pipeline is verified against the real API

`e2e-run.txt` is a live `claude-opus-5-5` call: a rendered page in, structured JSON out,
fanned out to a chunk, embedded, and retrieved ahead of four decoys on both retrievers —
and retrieved a second time by *what the caption says* rather than by the metadata the
pipeline attached. 4542 input tokens, 277 out, about 2.4 cents.

That covers the one thing the offline suite cannot: `output_config` with a strict schema,
the image block, the `page_type` enum, and token accounting. It caught a real bug on its
first run (see the note at the bottom of that file).

## Provenance of the 19 stored chunks

The corpus in `chunks.jsonl` predates that API run. Those captions were produced by Claude
reading the same rendered pages against the `SCHEMA` in `caption.py`, as a subagent rather
than through the Messages API, because no API key was available when the corpus was built.
Every record says so in its `model` field.

They also predate the current `SYSTEM` prompt, which matters more. The prompt now forbids
reporting the *absence* of a technique; three stored captions do exactly that, and p85's
"nothing spans an opening and nothing projects past its support" is why that chunk is
BM25 #1 in `retrieval-modes.txt` for a query about things projecting past their support.
That is the failure the rule was added to prevent, visible in the corpus that predates it.
One capped re-caption run (~$0.75 for these 31 pages) would clear it.

Stated plainly because it is checkable either way: the two agree closely where they
overlap. The subagent's caption of page 12 and the live API's caption of page 12 describe
the same pieces in the same positions — the 1x4 plate at the left corner, the 2x2 corner
plate beside it, the three trans-clear tiles along the front edge.

Re-captioning the corpus through the API is a single command (`caption --set 21005-1`) and
roughly $0.024 a page.

## What the run shows

**The page classifier works.** All 12 front-matter pages — cover, photographs, contents, Wright's
drawings, the facts table, the "Building Instructions" divider, the artist's note — produced zero
chunks. Two pages came back `mixed` (13 and 25) where a Wright quotation shares the page with a
build diagram; only the instructions were described.

**One chunk per parts callout, not per page.** Pages 85 and 93 each produced two chunks, because
each has two quantity-labelled callouts with their own numerals. Pages 52, 94 and 99 each produced
one, because a single callout governs a numbered sub-sequence — even though 99 has a vertical rule
down the middle that looks exactly like 85's.

**The continuation merge recovers what page-wise captioning would lose.** Pages 53 and 95 have no
callout and produced no chunk of their own; each was re-sent with the page before it, and the
result replaced that page's record. The payoff is visible in `retrieval-example.txt`: the top two
hits are both merged chunks, and the second ends

> "red arrows lift this module onto the underside of the long tiled terrace slab at two studs;
> '=' shows them merged, the slab projecting far past its support - a cantilever."

Page 94 alone is "build a flat module and flip it". Page 95 alone is uninterpretable. Only the
pair says what the module is for.

**Techniques are named sparingly.** Of the 17 chunk-producing pages, one is p94, the cantilever page. Across the other 16 the
technique vocabulary is sparse but not absent -- p52 has "locking them together" and
"overhanging at both ends", p99 has "bridging the seam" -- and three report an absence
rather than staying silent. The claim that survives checking is the narrow one:
"cantilever" appears exactly once in the corpus, on p94.

## caption-length.txt — does the 120-word cap earn its place?

A controlled comparison rather than a pipeline log: the same 19 pages captioned twice, once with the
cap in the prompt and once without, with word-pieces counted by the tokenizer the embedder itself uses.
Uncapped captions are more complete and measurably less usable — 11 of 19 truncate instead of 1, and
page 94's only mention of a cantilever lands at word-piece 450 of 536, past where the embedder stops
reading. The cap was restored on the strength of this, and the prompt now carries the numbers.

## Known gaps in this run

- One booklet of fifteen, and 31 of its 108 pages.
- Page 52's chunk runs 324 word-pieces against the embedder's 256, so the tail of its parts list
  is missing from the vector. BM25 still matches those part names from the untruncated document.
  `embed` now reports this per chunk; `caption-length.txt` has the measurement behind the cap.
- `needs_review` is recorded and nothing filters on it.
