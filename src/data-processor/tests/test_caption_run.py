"""The caption pass: how pages become records, and what a continuation does to them."""

import fakes

from data_processor import caption, chunks, runlog

BOOK = [{"set_num": "21005-1", "booklet": 1, "of": 1, "path": "unused"}]
NAMES = {"21005-1": {"name": "Fallingwater"}}


def _run(monkeypatch, payloads, page_images, tmp_path):
    monkeypatch.setattr(caption.render, "render_booklet",
                        lambda path, pages=None: iter(page_images))
    c, p = tmp_path / "chunks.jsonl", tmp_path / "pages.jsonl"
    stats = caption.run(fakes.SequenceClient(payloads), BOOK, NAMES, "20261019-225024",
                        chunks_path=c, pages_path=p, log=None)
    return chunks.read(c), runlog.read(p), stats


def test_a_plain_page_writes_its_steps(monkeypatch, tmp_path):
    recs, pages, _ = _run(monkeypatch, [fakes.TWO_CALLOUTS],
                          [(85, b"png")], tmp_path)
    assert [r["step"] for r in recs] == ["3", "4"]
    assert pages[0]["page"] == 85 and pages[0]["chunks"] == 2


def test_a_continuation_does_not_duplicate_the_page_it_merges_into(monkeypatch, tmp_path):
    """p52 is captioned alone, then re-captioned with p53. Only the merged version is kept.

    Writing both would put two records under the same id in chunks.jsonl.
    """
    alone = fakes.caption(steps=[fakes.step("10", "builds a module off-model")])
    merged = fakes.caption(steps=[fakes.step("10", "builds a module and attaches it")])
    recs, pages, _ = _run(monkeypatch,
                          [alone, fakes.CONTINUATION, merged],
                          [(52, b"png"), (53, b"png")], tmp_path)

    assert len(recs) == 1, f"expected one record, got {[r['step'] for r in recs]}"
    assert recs[0]["page"] == 52 and recs[0]["step"] == "10"
    assert "attaches it" in recs[0]["text"], "the merged text should win"


def test_the_continuation_page_is_logged_but_contributes_no_chunks(monkeypatch, tmp_path):
    alone = fakes.caption(steps=[fakes.step("10", "a module")])
    merged = fakes.caption(steps=[fakes.step("10", "a module, attached")])
    _, pages, _ = _run(monkeypatch, [alone, fakes.CONTINUATION, merged],
                       [(52, b"png"), (53, b"png")], tmp_path)
    by_page = {p["page"]: p for p in pages}
    assert by_page[53]["chunks"] == 0 and by_page[53]["merged_into"] == 52
    assert by_page[52]["chunks"] == 1


def test_the_merged_page_keeps_its_own_page_type_not_the_continuation_s(monkeypatch, tmp_path):
    """p52 has a callout; stamping it 'continuation' would make the metadata wrong."""
    alone = fakes.caption(steps=[fakes.step("10", "a module")])
    merged = fakes.caption(steps=[fakes.step("10", "a module, attached")])
    recs, pages, _ = _run(monkeypatch, [alone, fakes.CONTINUATION, merged],
                          [(52, b"png"), (53, b"png")], tmp_path)
    assert recs[0]["page_type"] != "continuation"
    assert {p["page"]: p["page_type"] for p in pages}[52] == "build_instructions"


def test_every_page_is_logged_even_when_it_makes_no_chunks(monkeypatch, tmp_path):
    """Resume reads pages.jsonl, so a cover must leave a trace or it is re-captioned."""
    _, pages, _ = _run(monkeypatch, [fakes.COVER], [(1, b"png")], tmp_path)
    assert len(pages) == 1 and pages[0]["chunks"] == 0 and pages[0]["ok"] is True


def test_a_second_run_skips_what_the_first_finished(monkeypatch, tmp_path):
    monkeypatch.setattr(caption.render, "render_booklet",
                        lambda path, pages=None: iter([(85, b"png")]))
    c, p = tmp_path / "chunks.jsonl", tmp_path / "pages.jsonl"
    kw = dict(chunks_path=c, pages_path=p, log=None)
    caption.run(fakes.SequenceClient([fakes.TWO_CALLOUTS]), BOOK, NAMES, "s", **kw)
    client = fakes.SequenceClient([])          # no payloads: a second call would IndexError
    stats = caption.run(client, BOOK, NAMES, "s", **kw)
    assert stats.get("already done") == 1 and client.calls == 0
