# Dataset card: BrickedUp build-step corpus (snapshot `20261019-225024`)

A small corpus of **written descriptions of LEGO building steps**, produced so that a retrieval system can
answer questions like *"how is a cantilevered overhang supported?"* with real technique from real
instruction booklets. It is the index behind `data_processor.query.search` and the ChromaDB collection
`manual_steps`.

The defining fact about this corpus is that **it could not be extracted, only written**. LEGO instruction
pages are wordless: page 12 of Fallingwater yields eleven characters of machine-readable text, being the
part quantities and the page number. Every row here is a vision-model description of a rendered page image,
not OCR output.

## At a glance

| | |
|---|---|
| rows (chunks) | **19** |
| page records | **31** |
| sets | **1** — `21005-1`, *Fallingwater* (LEGO Architecture), booklet 1 |
| pages captioned | 31 (`--pages 1-17,20-25,52-53,85,93-95,99,104`) |
| pages yielding chunks | 17 (pages 12-99) |
| caption model | `claude-opus-5` |
| snapshot id | `20261019-225024` (2026-10-19) |
| committed at | `src/data-processor/evidence/chunks-20261019-225024.jsonl` (17 KB), `pages-...jsonl` (5 KB) |
| splits | none — this is a retrieval index, not a train/test dataset |

## Schema

`chunks.jsonl`, one JSON object per build step:

| field | type | notes |
|---|---|---|
| `set_num` | str | Rebrickable set id, e.g. `21005-1` |
| `name` | str | set name, e.g. `Fallingwater` |
| `booklet`, `page` | int | locate the step in the printed booklet |
| `step` | **str** | step number as printed, stored as a string (values here are plain numerals `"1"`-`"14"`); step numbers restart per page, so `step` is unique only together with `page` and `booklet` |
| `text` | str | the written description — the field that is embedded |
| `parts` | list[str] | parts used, as phrases, e.g. `"2x tan 1x4 plate"` |
| `page_type` | str | `build_instructions` (17) or `mixed` (2) |
| `source` | str | `step` for all 19 rows |
| `needs_review` | bool | `False` for all 19 rows |
| `snapshot_id` | str | ties every row to one scrape |
| `model` | str | `claude-opus-5 (subagent, production prompt; not via Messages API)` |

`pages.jsonl`, one object per page attempted — it records pages that produced *nothing*, which is what makes
the yield auditable:

| `page_type` | count |
|---|---|
| `non_instruction` | 12 (covers, parts lists, marketing) |
| `build_instructions` | 15 |
| `mixed` | 2 |
| `continuation` | 2 (merged into the preceding step via `merged_into`) |

All 31 pages have `ok: true`, and no page carries a `review_reason`.

## Statistics

| | min | median | max |
|---|---|---|---|
| words per `text` | 70 | 100 | 119 |
| parts per chunk | 1 | 5 | 15 |

Mean description length is 95 words. The narrow 70-119 band is a consequence of the captioning prompt, which
asks for a fixed level of detail per step; it is not a property of the pages.

## Provenance and licence

- **Source**: building-instruction PDFs from `lego.com` (no login), fetched by `src/data-collector` with
  `--sources manuals`. Set selection comes from the Rebrickable catalogue, theme 252 (Architecture).
- **The PDFs are not redistributed.** They are not in this repository and are not in the bucket as a
  derivative work. What is committed is the *written description* of each page, which is new text produced
  by this project.
- **The descriptions are model output.** They describe LEGO's copyrighted instructional artwork. Treat them
  as project-internal research data; do not publish them as an independent dataset without checking LEGO's
  terms.
- Every row carries `snapshot_id`, `set_num`, `booklet` and `page`, so any claim traces back to one page of
  one booklet of one scrape. The collector's manifest records the sha256, size, source URL and licence of
  every fetched file.

## How it was built

```
scrape (data-collector)  ->  PDF per set
caption (data-processor) ->  page -> PNG -> vision model -> chunks.jsonl   [the only paid step]
embed   (data-processor) ->  chunks.jsonl -> ChromaDB collection `manual_steps`
```

Captioning classifies each page first (`non_instruction` / `build_instructions` / `mixed` / `continuation`),
emits one chunk per build step, and merges `continuation` pages into the step they continue. Pages that are
not instructions produce no rows by design rather than producing empty ones.

Captioning is **bounded on purpose**: it is the only step that costs API money, so the default
`CAPTION_ARGS` pins one set and an explicit page list. Re-running `make caption` re-spends; `make
restore-corpus` replays the committed captions into `data/processed/<snapshot-id>/` for free, and `make
embed` rebuilds the vector store from them in seconds with no API calls.

## Limitations

These are the reasons not to over-trust this corpus, in rough order of how much they matter.

1. **n = 1 set.** Every row describes *Fallingwater*. Technique coverage is whatever that one model happens
   to use. Retrieval will look confident on cantilevers and flat-plate work and has nothing at all on, say,
   curved walls or SNOT-heavy facades. **This is a demonstrator corpus, not a representative one.**
2. **No ground truth, so no retrieval metric.** There is no held-out set of (query -> correct chunk) pairs,
   which means hybrid search, reranking and the Self-RAG filter are unmeasured — their behaviour has been
   inspected by hand, not scored. A gold query set is the single highest-value addition.
3. **Caption quality is unverified.** `needs_review` is `False` on all 19 rows, but that flag is set by the
   captioner itself. No independent human pass has confirmed that a description matches its page.
4. **Caption provenance is awkward to reproduce.** The `model` field records
   `claude-opus-5 (subagent, production prompt; not via Messages API)`, i.e. these captions were produced
   through an agent session rather than a scripted API call. Re-running the documented pipeline will produce
   *similar* captions, not these captions.
5. **`parts` is uncontrolled text.** `"2x tan 1x4 plate"` mixes quantity, colour and part name in one string
   and is not reconciled against the Rebrickable catalogue, so it cannot be joined to part numbers without
   parsing.
6. **No versioning beyond the snapshot id.** A re-caption writes a new `snapshot_id` but nothing diffs
   snapshots or pins which snapshot a downstream result used.

## Intended use

**In scope**: retrieving human build technique to condition program generation; qualitative inspection of how
designers solve problems the compiler cannot (overhangs, bridging, staggered seams).

**Out of scope**: training a model directly on these 19 rows; any quantitative claim about retrieval quality;
any claim about LEGO sets in general from a single set.

## Rebuild

```bash
# free: replay the committed captions and rebuild the index
make restore-corpus && make embed
make query Q="supporting a cantilevered overhang"

# paid: re-caption from the PDFs (needs ANTHROPIC_API_KEY and a manuals scrape)
make pull-data ONLY=manuals,rebrickable
make caption                                    # default: set 21005-1, 31 pages
make caption SETS="--set 21005-1 --set 21010-1" MAX_PAGES=100    # widen
```

Evidence for the build that produced this snapshot is in `src/data-processor/evidence/`:
`caption-run.txt` (per-page classification and chunk yield), `caption-length.txt` (length distribution),
`llm-stages.txt` (the query-side stages against the real API), `retrieval-example.txt` and `e2e-run.txt`.
