"""Integration: embed -> ChromaDB -> query, against a real Chroma with real vectors.

The rest of this suite stubs the store out, which proves the logic around it but never the store itself. Three
things only exist once a real Chroma is on the other end:

  - **Chroma computes the vectors.** `embed_records` hands over documents, not embeddings, so whether a query
    actually retrieves its own chunk depends on the model Chroma picks (all-MiniLM-L6-v2) and on
    `chunks.document()` having folded the building name, step and parts into the embedded text. A fake collection
    returns whatever it was told to.
  - **Chroma coerces metadata.** Values must be str/int/float/bool, which is why `chunks.metadata()` joins
    `parts` into a string and casts booklet and page to int. A dict that round-trips through a fake dict is no
    evidence that it round-trips through Chroma.
  - **`upsert` and `where` are Chroma's, not ours.** Re-embedding must replace rather than duplicate, and
    `expand_to_page` filters on `$and` of set_num, booklet and page -- the booklet clause exists because every
    booklet restarts at page 1, and only a real query can show it working.

The corpus below is small but not trivial: eight chunks over two sets and two booklets. Size is deliberate.
Retrieval into a collection of one is vacuous -- everything matches -- and `rank_bm25` scores a term appearing in
most of a tiny corpus at or below zero, so under about four documents BM25 returns nothing and hybrid quietly
degrades to dense. The decoys give the lexical half a corpus, and make "it came back first" mean something.

Marked `integration`. No API key, and no network once the embedding model is cached (the image bakes it in;
on a host Chroma downloads it on first use). Most run against an on-disk Chroma under tmp_path; the four at the
bottom of the file use the HTTP transport when CHROMA_HOST points at a server, in a collection of their own.
Run them with

    uv run pytest -m integration
"""

import uuid

import pytest

from data_processor import chunks, embed, query, store

pytestmark = pytest.mark.integration

SNAPSHOT = "test-snapshot"


@pytest.fixture(scope="module")
def monkeypatch_module():
    """pytest's own `monkeypatch` is function-scoped; the HTTP fixture below is module-scoped."""
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()


def rec(set_num, name, booklet, page, step, text, parts=()):
    return {"set_num": set_num, "name": name, "booklet": booklet, "page": page, "step": step,
            "text": text, "parts": list(parts), "snapshot_id": SNAPSHOT, "source": "step",
            "model": "test", "page_type": "step", "needs_review": False}


FW = ("21005-1", "Fallingwater")
OPERA = ("10234-1", "Sydney Opera House")

# Booklet 1 page 12 is the page under test; the two decoy sets and Fallingwater's own booklet 2 share its
# page number precisely so a missing booklet filter would pull them in.
RECORDS = [
    rec(*FW, 1, 10, "1", "Place the tan baseplate on the table with the long edge facing you.",
        ["Plate 16 x 16 Tan"]),
    rec(*FW, 1, 12, "2", "Add the cantilevered terrace slab over the stream, flush with the left wall.",
        ["Plate 6 x 12 White", "4211085"]),
    rec(*FW, 1, 12, "10", "Fit the chimney stack to the rear of the upper terrace.",
        ["Brick 1 x 2 Dark Tan"]),
    rec(*FW, 1, 12, "4a", "Press the glazing strip into the channel along the terrace edge.",
        ["Panel 1 x 2 x 2 Trans-Clear"]),
    rec(*FW, 2, 12, "1", "Begin the second booklet with the guest house footings.",
        ["Plate 4 x 8 Tan"]),
    rec(*OPERA, 1, 12, "1", "Attach the first shell rib to the podium using the hinge plates.",
        ["Hinge Plate 1 x 4 White"]),
    rec(*OPERA, 1, 13, "2", "Repeat the rib assembly for the second shell, mirrored.",
        ["Hinge Plate 1 x 4 White"]),
    rec(*OPERA, 1, 14, "3", "Close the shell with the curved roof wedges.",
        ["Wedge 4 x 2 White"]),
]


@pytest.fixture(scope="module")
def collection(tmp_path_factory):
    """A real on-disk Chroma holding the corpus above, built through the production embed path.

    `store.client()` falls back to a PersistentClient under DATA_DIR when CHROMA_HOST is unset, so pointing
    DATA_DIR at tmp_path exercises `store.client` and `store.collection` -- including the cosine-space metadata
    -- rather than constructing a collection by hand.

    The patched environment is released before yielding, not held for the life of the module: the collection
    object carries its own client, so nothing below needs DATA_DIR, and a module-scoped fixture that kept
    CHROMA_HOST deleted would silently skip every HTTP test further down this file.
    """
    data_dir = tmp_path_factory.mktemp("data")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATA_DIR", str(data_dir))
        mp.delenv("CHROMA_HOST", raising=False)
        try:
            col = store.collection()
        except Exception as e:                      # chromadb itself unusable here
            pytest.skip(f"a real ChromaDB is not available here: {e}")
        # Past this point a failure is a real one. Embedding is the code under test, so it must not come back
        # as a skip -- only the first use of the model can fail for an environmental reason (it is downloaded
        # on demand), and that is the one case converted below.
        try:
            n = embed.embed_records(RECORDS, collection=col, log=None)
        except Exception as e:
            if "onnx" in str(e).lower() or "download" in str(e).lower() or isinstance(e, (OSError, ConnectionError)):
                pytest.skip(f"the embedding model is not available here: {e}")
            raise
        assert n == len(RECORDS)
    return col


def ids(hits):
    return [h["id"] for h in hits]


TERRACE = chunks.chunk_id("21005-1", 1, 12, "2")


def test_the_corpus_went_in_once_per_record(collection):
    assert collection.count() == len(RECORDS)


def test_dense_search_finds_a_chunk_from_a_paraphrase(collection):
    """No shared rare token with the stored text, so only the vectors can make this match -- which is the
    half of hybrid that BM25 cannot do."""
    hits = query.search(collection, "balcony jutting out above the water", n=3, mode="dense")
    assert hits, "dense search returned nothing"
    assert TERRACE in ids(hits)


def test_bm25_finds_an_exact_part_number(collection):
    """`chunks.document()` appends the parts list precisely so exact tokens like a part number are searchable.
    An embedding of a bare number is close to meaningless; the lexical half is what makes this work."""
    hits = query.search(collection, "4211085", n=3, mode="bm25")
    assert ids(hits)[:1] == [TERRACE], f"expected the terrace chunk first, got {ids(hits)}"


def test_the_building_name_is_searchable_although_it_lives_in_metadata(collection):
    """Metadata is filterable but invisible to the embedder, so `document()` folds the name into the text.
    If it ever stopped doing that, a query naming the building would match nothing in particular."""
    hits = query.search(collection, "Sydney Opera House shell rib", n=3)
    assert hits
    assert all(h["metadata"]["set_num"] == "10234-1" for h in hits[:2])


def test_hybrid_returns_the_target_for_either_kind_of_query(collection):
    for q in ("4211085", "cantilevered terrace over the stream"):
        assert TERRACE in ids(query.search(collection, q, n=5)), f"hybrid lost the target for {q!r}"


def test_metadata_round_trips_through_chroma_with_its_types(collection):
    """Chroma accepts only str/int/float/bool, so this is where `chunks.metadata()`'s casting and joining is
    actually tested: a list left in `parts` would have been rejected on the way in."""
    got = collection.get(ids=[TERRACE], include=["metadatas"])
    m = got["metadatas"][0]
    assert m["set_num"] == "21005-1" and m["name"] == "Fallingwater"
    assert m["booklet"] == 1 and isinstance(m["booklet"], int)
    assert m["page"] == 12 and isinstance(m["page"], int)
    assert m["step"] == "2"
    assert m["parts"] == "Plate 6 x 12 White, 4211085"      # joined, not a list
    assert m["needs_review"] is False
    assert m["snapshot_id"] == SNAPSHOT


def test_expand_to_page_keeps_to_one_booklet_and_sorts_steps_numerically(collection):
    """Three things at once, all of them Chroma's `where` and our sort key: the whole page comes back, the
    other booklet's page 12 and the other set's page 12 stay out, and step 10 sorts after step 2."""
    hit = query.search(collection, "4211085", n=1, mode="bm25")[0]
    page = query.expand_to_page(collection, hit)
    assert [r["metadata"]["step"] for r in page] == ["2", "4a", "10"]
    assert {r["metadata"]["set_num"] for r in page} == {"21005-1"}
    assert {r["metadata"]["booklet"] for r in page} == {1}


def test_re_embedding_the_same_records_replaces_rather_than_duplicates(collection):
    """The pipeline re-runs `embed` over a snapshot that mostly has not changed. `upsert` keyed on
    `chunk_id` is what keeps that from growing the index every time."""
    before = collection.count()
    assert embed.embed_records(RECORDS, collection=collection, log=None) == len(RECORDS)
    assert collection.count() == before


def test_an_edited_chunk_overwrites_the_old_text(collection):
    """Same id, new document: the old text must be gone, not sitting alongside the new one."""
    edited = dict(RECORDS[0], text="Place the DARK tan baseplate with the long edge facing you.")
    embed.embed_records([edited], collection=collection, log=None)
    got = collection.get(ids=[chunks.chunk_id("21005-1", 1, 10, "1")], include=["documents"])
    assert "DARK tan baseplate" in got["documents"][0]
    assert collection.count() == len(RECORDS)


# ---------------------------------------------------------------- the HTTP transport

# `store.client()` has two branches: CHROMA_HOST set -> HttpClient (what docker compose gives every service),
# otherwise a PersistentClient on disk (everything above). They are different Chroma clients talking to
# different implementations, so exercising one says nothing about the other -- and compose, Cloud Run and the
# Vertex pipeline all use the HTTP one.
#
# These run against whatever CHROMA_HOST points at and skip when nothing is listening, so they run in a
# compose-backed CI job and stay quiet on a laptop. To run them by hand:
#
#     uv run chroma run --path /tmp/chroma --port 8111 &
#     CHROMA_HOST=localhost CHROMA_PORT=8111 uv run pytest -m integration

def _http_collection():
    """The collection over HTTP, or None if CHROMA_HOST is unset or nothing answers there."""
    import os
    if not os.environ.get("CHROMA_HOST"):
        return None
    try:
        import chromadb
        c = chromadb.HttpClient(host=os.environ["CHROMA_HOST"], port=int(os.environ.get("CHROMA_PORT", "8000")))
        c.heartbeat()
        return c
    except Exception:
        return None


@pytest.fixture(scope="module")
def served(monkeypatch_module):
    """The same corpus, embedded through store.collection()'s HTTP branch.

    Into a collection of its own, never `manual_steps`. A server reached over CHROMA_HOST is somebody's real
    index -- the compose stack holds the corpus `make embed` built -- and this fixture both seeds and drops what
    it works in. Writing to the default name destroyed that corpus once already. `CHROMA_COLLECTION` keeps the
    production code path (`store.collection()` and its cosine metadata) while pointing it somewhere disposable,
    and the collection is dropped again afterwards so the server is left as it was found.
    """
    client = _http_collection()
    if client is None:
        pytest.skip("no CHROMA_HOST, or nothing listening there (set CHROMA_HOST/CHROMA_PORT to run these)")
    name = f"test_integration_{uuid.uuid4().hex[:12]}"
    monkeypatch_module.setenv("CHROMA_COLLECTION", name)
    # Deliberately outside a try: past this point a failure is a real one, and must not come back as a skip.
    col = store.collection(client)
    assert col.name == name, f"the override did not take: working in {col.name!r}"
    embed.embed_records(RECORDS, collection=col, log=None)
    try:
        yield col
    finally:
        try:
            client.delete_collection(name)
        except Exception as e:
            print(f"warning: could not drop the test collection {name}: {e}")


def test_the_http_transport_holds_the_whole_corpus(served):
    assert served.count() == len(RECORDS)


def test_search_works_the_same_way_over_http(served):
    """Retrieval must not depend on the transport: same corpus, same query, same chunk first."""
    assert ids(query.search(served, "4211085", n=3, mode="bm25"))[:1] == [TERRACE]
    assert TERRACE in ids(query.search(served, "balcony jutting out above the water", n=3, mode="dense"))


def test_the_where_filter_works_over_http(served):
    """`expand_to_page`'s $and filter is server-side here rather than in-process, so it is a different code
    path on Chroma's side than the on-disk client's."""
    hit = query.search(served, "4211085", n=1, mode="bm25")[0]
    page = query.expand_to_page(served, hit)
    assert [r["metadata"]["step"] for r in page] == ["2", "4a", "10"]
    assert {r["metadata"]["booklet"] for r in page} == {1}


def test_store_collection_picks_the_http_client_when_chroma_host_is_set(monkeypatch, tmp_path):
    """The branch itself: with CHROMA_HOST set, `store.client()` must not fall back to a local folder, even
    when DATA_DIR points somewhere perfectly writable."""
    if _http_collection() is None:
        pytest.skip("no CHROMA_HOST, or nothing listening there")
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    client = store.client()
    assert type(client).__name__ != "PersistentClient"
    assert client.heartbeat() > 0
    assert not (tmp_path / "processed" / "chroma").exists(), "it created a local index despite CHROMA_HOST"
