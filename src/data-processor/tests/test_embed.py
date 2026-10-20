"""Embedding: the word-piece check that says when a chunk is too long to fit its vector."""

import fakes

from data_processor import embed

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

    Those count against the window too, which is why the usable caption length is well
    under the limit -- the check has to measure what the embedder actually receives.
    """
    from data_processor import chunks
    rec = _records("a plate is added")[0]
    rec["parts"] = ["2x tan 1x4 plate", "1x dark grey 2x6 brick"]
    assert words(chunks.document(rec)) > words(rec["text"])


def test_counting_never_breaks_an_embed(monkeypatch):
    """If the tokenizer cannot be loaded the check goes quiet rather than failing."""
    monkeypatch.setattr(embed, "piece_counter", lambda: None)
    assert embed.report_truncation(_records("word " * 500), log=None) == 0
