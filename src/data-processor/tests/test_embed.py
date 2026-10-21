"""Embedding: the word-piece check that says when a chunk is too long to fit its vector."""

import io

import fakes

from data_processor import chunks, embed

CTX = dict(set_num="21005-1", name="Fallingwater", booklet=1,
           snapshot_id="20261019-225024", model="claude-opus-5-5")


# Counts words, standing in for the real tokenizer so these tests need no model.
def words(text):
    return len(text.split())


def _records(*texts):
    from data_processor import chunks
    return [chunks.from_caption(
        fakes.caption(steps=[fakes.step(str(i), t)]), page=10 + i, **CTX)[0]
        for i, t in enumerate(texts)]


def test_a_short_chunk_is_not_reported():
    recs = _records("a plate is added")
    assert embed.over_limit(recs, words, limit=50) == []


def test_an_over_long_chunk_is_reported_with_its_id_and_size():
    recs = _records("word " * 100)
    over = embed.over_limit(recs, words, limit=50)
    assert len(over) == 1
    cid, n = over[0]
    assert cid == "21005-1/b1/p010/s0"
    assert n > 50


def test_only_the_over_long_chunks_are_reported():
    recs = _records("short", "word " * 100, "also short")
    assert [cid for cid, _ in embed.over_limit(recs, words, limit=50)] == [
        "21005-1/b1/p011/s1"
    ]


def test_the_limit_counts_the_whole_document_not_just_the_caption():
    """document() prepends the building name and appends the parts list.

    Those count against the embedder's window too, so a chunk whose caption fits can
    still overflow once the head and tail are added. Measured through over_limit, not
    by comparing two strings -- the earlier version of this test asserted that
    head+body+tail is longer than body, which is true however over_limit counts.
    """
    rec = _records("word " * 20)[0]
    rec["parts"] = ["2x tan 1x4 plate"] * 10
    # caption 20 words; document 65 once the head and the ten-part tail are added.

    over = embed.over_limit([rec], words, limit=30)
    assert over, "a 20-word caption in a 65-word document was not reported at limit 30"
    assert over[0][1] == words(chunks.document(rec)) == 65, \
        "it measured the caption rather than the document"
    assert embed.over_limit([rec], words, limit=70) == [], \
        "reported a document that fits"


def test_report_truncation_names_each_over_long_chunk_and_counts_them(monkeypatch):
    """The body of report_truncation, which no earlier test executed.

    The previous version passed log=None, and the guard `if not count or not log`
    returns 0 before the counter is ever consulted -- so it passed with the counter
    left unpatched and the counting, the warning lines and the summary all unrun.
    """
    monkeypatch.setattr(embed, "piece_counter", lambda: words)
    out = io.StringIO()
    recs = _records("short", "word " * 100, "also short")

    n = embed.report_truncation(recs, log=out, limit=50)

    assert n == 1
    printed = out.getvalue()
    assert "21005-1/b1/p011/s1" in printed, "the over-long chunk was not named"
    assert "1/3 chunks exceed 50 word-pieces" in printed
    assert "p010" not in printed and "p012" not in printed, "a chunk that fits was named"


def test_counting_never_breaks_an_embed(monkeypatch):
    """If the tokenizer cannot be loaded the check goes quiet rather than failing."""
    monkeypatch.setattr(embed, "piece_counter", lambda: None)
    out = io.StringIO()
    assert embed.report_truncation(_records("word " * 500), log=out, limit=5) == 0
    assert out.getvalue() == "", "it printed despite having no counter"


def test_embed_records_upserts_the_document_not_the_bare_caption():
    """The vector must carry what document() builds, not just rec["text"].

    document() prepends the building name and step and appends the parts list, and
    nothing connected it to embed_records -- so the two could drift and the whole index
    would quietly lose every building name and part number with all tests still green.
    """
    import fakes
    col = fakes.FakeCollection({})
    recs = _records("a plate is added")
    recs[0]["parts"] = ["2x tan 1x4 plate"]

    assert embed.embed_records(recs, collection=col, log=None) == 1
    assert col.count() == 1
    doc = col.get()["documents"][0]
    assert doc == chunks.document(recs[0])
    assert "Fallingwater" in doc and "2x tan 1x4 plate" in doc


def test_embed_records_batches_without_dropping_any():
    """BATCH is 100; a corpus larger than one batch must still arrive whole."""
    import fakes
    col = fakes.FakeCollection({})
    recs = _records(*[f"step {i}" for i in range(250)])

    assert embed.embed_records(recs, collection=col, batch=100, log=None) == 250
    assert col.count() == 250, "a batch past the first was dropped"


def test_embed_records_keys_on_the_chunk_id_so_a_rerun_updates():
    """upsert, not add: re-running after a re-caption must replace, never duplicate."""
    import fakes
    col = fakes.FakeCollection({})
    rec = _records("the first caption")[0]
    embed.embed_records([rec], collection=col, log=None)

    rec["text"] = "the better caption"
    embed.embed_records([rec], collection=col, log=None)
    assert col.count() == 1, "the rerun duplicated the row instead of updating it"
    assert "better" in col.get()["documents"][0]
