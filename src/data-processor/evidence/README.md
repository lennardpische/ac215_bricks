# Evidence

Terminal output from a run over the Fallingwater booklet (`21005-1`), snapshot `20261019-225024`.

| File | What it shows |
|---|---|
| `caption-run.txt` | 29 pages classified and fanned out into 19 chunks |
| `embed-run.txt` | those chunks embedded into ChromaDB |
| `retrieval-example.txt` | the end-to-end retrieval example, with the full text of the top 3 |
| `retrieval-modes.txt` | the same query under dense, BM25 and hybrid, and at two RRF `k` values |
| `tests.txt` | the test suite |

## How these captions were produced — read this before citing them

The captions in `chunks.jsonl` were produced by Claude reading the rendered pages with the
production `SYSTEM` prompt and `SCHEMA` from `caption.py`, **but not by `caption.run()` calling
the Messages API.** The team had no Anthropic API key at the time of this run, so each page was
captioned by a Claude subagent given the same prompt, the same rendered PNG and the same required
output shape, writing the same JSON the API would return.

Every record says so: its `model` field reads
`claude-opus-5 (subagent, production prompt; not via Messages API)`.

**What this run does exercise**, with no substitution: rendering (`render.render_booklet`), the
fan-out from caption to records (`chunks.from_caption`), the continuation merge, `chunks.jsonl`
and `pages.jsonl`, embedding into ChromaDB, and all three retrieval modes.

**What it does not**: `caption.run()` itself, the `output_config` structured-output path, token
accounting and cost. Those are unverified until the first real API run, and `caption-run.txt`
accordingly shows no token counts.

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

**Techniques are named sparingly.** Across 17 ordinary build pages, no structural technique was
named at all — they are plain stacking and tiling, and were described as such. The term
"cantilever" appears once in the corpus, on the page that shows one. That restraint is the point:
if every stacking step claimed to cantilever, the one real cantilever would be unfindable.

## caption-length.txt — does the 120-word cap earn its place?

A controlled comparison rather than a pipeline log: the same 19 pages captioned twice, once with the
cap in the prompt and once without, with word-pieces counted by the tokenizer the embedder itself uses.
Uncapped captions are more complete and measurably less usable — 11 of 19 truncate instead of 1, and
page 94's only mention of a cantilever lands at word-piece 450 of 536, past where the embedder stops
reading. The cap was restored on the strength of this, and the prompt now carries the numbers.

## Known gaps in this run

- One booklet of fifteen, and 29 of its 108 pages.
- Page 52's chunk has a fifteen-part callout and overruns the embedder's 256 word-piece limit by
  roughly 25 pieces. The lost tail is the end of the parts list, which BM25 still matches, but the
  caption length cap is too generous for callout-heavy pages.
- `needs_review` is recorded and nothing filters on it.
