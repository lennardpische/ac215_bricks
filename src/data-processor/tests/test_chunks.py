"""The record format: how a caption fans out, and what makes an id unique."""

import json

import fakes

from data_processor import chunks

CTX = dict(set_num="21005-1", name="Fallingwater", booklet=1,
           snapshot_id="20261019-225024", model="claude-opus-5-5")


def test_two_callouts_make_two_records():
    recs = chunks.from_caption(fakes.TWO_CALLOUTS, page=85, **CTX)
    assert [r["step"] for r in recs] == ["3", "4"]


def test_sub_steps_make_one_record():
    """A callout over a numbered sequence is one step, not six."""
    recs = chunks.from_caption(fakes.SUB_STEPS, page=52, **CTX)
    assert len(recs) == 1 and recs[0]["step"] == "10"


def test_pages_without_a_callout_make_none():
    assert chunks.from_caption(fakes.CONTINUATION, page=95, **CTX) == []
    assert chunks.from_caption(fakes.COVER, page=1, **CTX) == []


def test_step_without_text_is_dropped():
    cap = fakes.caption(steps=[fakes.step("7", "   ")])
    assert chunks.from_caption(cap, page=20, **CTX) == []


def test_repeated_labels_do_not_collide():
    """Two entries claiming the same number would otherwise share an id and overwrite."""
    cap = fakes.caption(steps=[fakes.step("3"), fakes.step("3")])
    recs = chunks.from_caption(cap, page=85, **CTX)
    ids = {chunks.chunk_id(r["set_num"], r["booklet"], r["page"], r["step"]) for r in recs}
    assert len(ids) == 2


def test_ids_survive_the_step_number_resets():
    """Fallingwater restarts its numbering five times; the page keeps ids unique."""
    a = chunks.chunk_id("21005-1", 1, 52, "10")
    b = chunks.chunk_id("21005-1", 1, 85, "10")
    assert a != b and a == "21005-1/b1/p052/s10"


def test_document_carries_name_and_parts_into_the_embedded_text():
    """Metadata is invisible to the embedder, so both have to be in the string itself."""
    rec = chunks.from_caption(fakes.TWO_CALLOUTS, page=85, **CTX)[0]
    doc = chunks.document(rec)
    assert "Fallingwater" in doc and "step 3" in doc and "1x tan 2x3 plate" in doc


def test_metadata_has_no_lists():
    """Chroma metadata takes str/int/float/bool only -- a list raises at upsert time."""
    rec = chunks.from_caption(fakes.TWO_CALLOUTS, page=85, **CTX)[0]
    for k, v in chunks.metadata(rec).items():
        assert isinstance(v, (str, int, float, bool)), f"{k} is {type(v)}"


def test_write_appends_and_reads_back(tmp_path):
    p = tmp_path / "chunks.jsonl"
    chunks.write(p, chunks.from_caption(fakes.SUB_STEPS, page=52, **CTX))
    chunks.write(p, chunks.from_caption(fakes.TWO_CALLOUTS, page=85, **CTX))
    assert len(chunks.read(p)) == 3
    assert all(json.loads(l) for l in p.read_text().splitlines())


def test_read_of_a_missing_file_is_empty_not_an_error(tmp_path):
    assert chunks.read(tmp_path / "nope.jsonl") == []


def test_a_truncated_last_line_does_not_lose_the_file(tmp_path):
    """A killed run leaves half a line. The captions before it must still load."""
    path = tmp_path / "chunks.jsonl"
    chunks.write(path, chunks.from_caption(fakes.TWO_CALLOUTS, page=85, **CTX))
    with path.open("a") as fh:
        fh.write('{"set_num": "21005-1", "booklet": 1, "pa')   # process died mid-write

    recs = chunks.read(path)
    assert [r["step"] for r in recs] == ["3", "4"]


def test_a_rewritten_record_replaces_the_earlier_one(tmp_path):
    """The file is append-only, so the same id can appear twice. The last write wins.

    That is what upsert does when these records reach Chroma, so reading the file the
    same way keeps the two from drifting apart.
    """
    path = tmp_path / "chunks.jsonl"
    first = fakes.caption(steps=[fakes.step("10", "builds a module off-model")])
    again = fakes.caption(steps=[fakes.step("10", "builds a module and attaches it")])
    chunks.write(path, chunks.from_caption(first, page=52, **CTX))
    chunks.write(path, chunks.from_caption(again, page=52, **CTX))

    recs = chunks.read(path)
    assert len(recs) == 1
    assert recs[0]["text"] == "builds a module and attaches it"
