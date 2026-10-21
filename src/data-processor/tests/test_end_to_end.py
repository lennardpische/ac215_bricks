"""The one test that calls the real Anthropic API.

Everything else in this suite stubs the model out, which proves the loop around it but
never the call itself: a wrong field in `output_config` would pass every offline test and still fail
on the first real page. This renders one real page, captions it through the live API,
embeds it and retrieves it -- the whole chain, one page, one call.

Skipped unless ANTHROPIC_API_KEY is set and the snapshot is on disk, so the default
`pytest` run stays offline and free. To run it:

    DATA_DIR=./data ANTHROPIC_API_KEY=sk-... uv run pytest -m e2e -s

The captioned page is embedded alongside four decoy chunks from other buildings. That is
not padding: retrieval into a collection of one is vacuous (everything matches), and
rank_bm25 scores a term that appears in most of a tiny corpus at or below zero, so below
about four documents BM25 returns nothing at all and hybrid quietly degrades to dense.
The decoys give the lexical half a corpus and make "it came back first" mean something.
"""

import os
from pathlib import Path

import pytest

from data_processor import caption, chunks, config, embed, query, render

pytestmark = pytest.mark.e2e

SET_NUM = "21005-1"          # Fallingwater
PAGE = 12                    # a plain build_instructions page: one callout, one chunk

DECOYS = [
    ("21010-1", "Robie House", 1, 8, "1", "Two tan 1x6 bricks extend the low garden wall."),
    ("21010-1", "Robie House", 1, 9, "2", "A dark grey 2x4 plate caps the chimney stack."),
    ("21017-1", "Imperial Hotel", 1, 14, "3", "Four 1x2 tiles smooth the entrance terrace."),
    ("21017-1", "Imperial Hotel", 1, 15, "4", "A 1x4 brick closes the far side of the lobby."),
]


# Returns a chunk record for a decoy, shaped exactly like a captioned one.
def _decoy(set_num, name, booklet, page, step, text) -> dict:
    return {
        "set_num": set_num, "name": name, "booklet": booklet, "page": page, "step": step,
        "text": text, "parts": ["2x tan 1x4 plate"], "snapshot_id": "decoy",
        "page_type": "build_instructions", "needs_review": False,
        "source": "step", "model": "decoy",
    }


# Returns the Fallingwater booklet from the snapshot, or skips if the data is not pulled.
def _booklet(root: Path) -> dict:
    if not (root / "raw" / "LATEST").exists():
        pytest.skip(f"no snapshot under {root} -- run `make pull-data` first")
    for b in config.booklets(root):
        if b["set_num"] == SET_NUM and b["booklet"] == 1:
            return b
    pytest.skip(f"{SET_NUM} booklet 1 not in this snapshot")


@pytest.mark.skipif(not os.environ.get("ANTHROPIC_API_KEY"), reason="no ANTHROPIC_API_KEY")
def test_one_page_from_pdf_to_retrieved_chunk():
    import anthropic
    import chromadb

    root = Path(os.environ.get("DATA_DIR", "/data"))
    booklet = _booklet(root)
    name = config.set_names(root).get(SET_NUM, {}).get("name", SET_NUM)

    # 1. render
    png = render.render_page(booklet["path"], PAGE)
    assert png[:8] == b"\x89PNG\r\n\x1a\n", "render did not return a PNG"

    # 2. caption -- the live call, the only thing here not already covered offline.
    # caption_pages wraps the model's JSON: {"caption": ..., "usage": ..., "model": ...}
    result = caption.caption_pages(
        anthropic.Anthropic(), [(PAGE, png)], set_num=SET_NUM, building=name,
    )
    assert result.keys() >= {"caption", "usage", "model"}, f"unexpected shape: {list(result)}"
    cap = result["caption"]
    assert cap["page_type"] in {
        "build_instructions", "continuation", "non_instruction", "mixed", "uncertain",
    }, f"model returned an off-schema page_type: {cap['page_type']!r}"
    assert cap["steps"], "a build page captioned as zero steps"
    assert result["usage"]["input_tokens"] > 0, "no input tokens reported"

    # 3. fan out to chunk records
    records = chunks.from_caption(
        cap, set_num=SET_NUM, name=name, booklet=1, page=PAGE,
        snapshot_id=config.snapshot_id(root), model=result["model"],
    )
    assert records, "caption produced no chunk records"
    rec = records[0]
    assert rec["text"].strip(), "chunk has an empty body"
    assert rec["parts"], "chunk lists no parts"

    # 4. embed into a throwaway collection, so a test never touches the real DB
    col = chromadb.EphemeralClient().get_or_create_collection(
        name="end-to-end", metadata={"hnsw:space": "cosine"},
    )
    assert embed.embed_records(records + [_decoy(*d) for d in DECOYS], collection=col)
    assert col.count() == len(records) + len(DECOYS)

    # 5a. retrieve by name and step. Deterministic -- it matches the head document()
    # writes -- so it tests the plumbing: hybrid runs, both retrievers fire, the real
    # chunk beats every decoy.
    want = chunks.chunk_id(SET_NUM, 1, PAGE, rec["step"])
    hits = query.search(col, f"{name} step {rec['step']}", n=3)
    assert hits, "hybrid search returned nothing"
    assert hits[0]["id"] == want, f"decoy outranked the real chunk: {hits[0]['id']}"
    assert hits[0]["ranks"].keys() >= {"dense", "bm25"}, "only one retriever contributed"

    # 5b. retrieve by what the page shows, which the query above never touches: it
    # matches metadata the pipeline wrote rather than anything the model said. This asks
    # whether the caption itself is findable. The query describes page 12 rather than
    # quoting the caption, so it stays honest across re-captions; top 3 rather than top 1
    # because the wording varies between runs and the point is that it is retrievable.
    found = query.search(col, "the first plates laid on the baseplate", n=3)
    assert want in [h["id"] for h in found], (
        f"the caption was not retrievable by its content: {[h['id'] for h in found]}")

    u = result["usage"]
    print(f"\n{result['model']}  in={u['input_tokens']} out={u['output_tokens']}")
    print(f"{cap['page_type']}, {len(cap['steps'])} step(s) -> {len(records)} chunk(s)")
    print(f"{want}\n{hits[0]['document'][:300]}")
