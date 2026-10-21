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


def test_resuming_does_not_recaption_a_page_the_earlier_run_finished(
        monkeypatch, tmp_path):
    """p52 was captioned and written by an earlier run; the resume reaches p53.

    p53 is a continuation, so the loop would like to re-send p52 with it -- but p52 is
    not buffered any more, so there is nothing to replace. Re-captioning it would pay
    Opus a second time and, if the model relabelled the step at all, leave two records
    for one step. The resume leaves it alone and keeps the unmerged caption.
    """
    c, p = tmp_path / "chunks.jsonl", tmp_path / "pages.jsonl"
    chunks.write(c, chunks.from_caption(
        fakes.caption(steps=[fakes.step("10", "builds a module off-model")]),
        set_num="21005-1", name="Fallingwater", booklet=1, page=52,
        snapshot_id="20261019-225024", model="fake"))
    runlog.log_page(p, set_num="21005-1", booklet=1, page=52, ok=True,
                    page_type="build_instructions", needs_review=False, review_reason="",
                    chunks=1, merged_into=None, input_tokens=1, output_tokens=1)

    monkeypatch.setattr(caption.render, "render_booklet",
                        lambda path, pages=None: iter([(52, b"png"), (53, b"png")]))
    client = fakes.SequenceClient([fakes.CONTINUATION])      # one call only: p53 alone
    caption.run(client, BOOK, NAMES, "20261019-225024", chunks_path=c, pages_path=p,
                log=None)

    assert client.calls == 1, "the finished page was re-captioned"
    recs = chunks.read(c)
    assert len(recs) == 1 and recs[0]["page"] == 52
    assert recs[0]["text"] == "builds a module off-model"


def test_two_continuations_in_a_row_do_not_lose_the_page_before(monkeypatch, tmp_path):
    """p52 builds a step, p53 and p54 are both continuations.

    p53 merges into p52 correctly. p54 cannot: the page it follows is p53, which is not
    what is buffered. Before the guard, replacing the buffer here threw p52's records
    away -- never written, never logged, and still counted as captioned.
    """
    alone = fakes.caption(steps=[fakes.step("10", "builds a module off-model")])
    merged = fakes.caption(steps=[fakes.step("10", "builds a module and attaches it")])
    bogus = fakes.caption(steps=[fakes.step("11", "what a wrong merge would write")])
    recs, pages, _ = _run(monkeypatch,
                          [alone, fakes.CONTINUATION, merged, fakes.CONTINUATION, bogus],
                          [(52, b"png"), (53, b"png"), (54, b"png")], tmp_path)

    assert [r["page"] for r in recs] == [52], f"page 52 was lost: {[r['page'] for r in recs]}"
    assert "attaches it" in recs[0]["text"], "the merged version should still win"
    assert {pg["page"] for pg in pages} == {52, 53, 54}, "every page should be logged"


def test_a_failure_between_a_page_and_its_continuation_does_not_lose_it(
        monkeypatch, tmp_path):
    """p10 captions, p11 fails, p12 is a continuation.

    p12 follows p11, not the buffered p10, so it must not merge. Before the guard p10's
    records were dropped while the run reported success.
    """
    class FailsOnSecondCall(fakes.SequenceClient):
        def create(self, **kw):
            self.calls += 1
            if self.calls == 2:
                raise RuntimeError("504 from the API")
            return fakes.FakeResponse(self._payloads.pop(0))

    monkeypatch.setattr(caption.render, "render_booklet",
                        lambda path, pages=None: iter([(10, b"png"), (11, b"png"),
                                                       (12, b"png")]))
    c, p = tmp_path / "chunks.jsonl", tmp_path / "pages.jsonl"
    bogus = fakes.caption(steps=[fakes.step("7", "what a wrong merge would write")])
    client = FailsOnSecondCall([fakes.caption(steps=[fakes.step("6", "p10 step")]),
                                fakes.CONTINUATION, bogus])
    caption.run(client, BOOK, NAMES, "20261019-225024", chunks_path=c, pages_path=p,
                log=None)

    recs = chunks.read(c)
    assert [r["page"] for r in recs] == [10], f"page 10 was lost: {[r['page'] for r in recs]}"
    assert any(pg["page"] == 11 and not pg.get("ok") for pg in runlog.read(p)), \
        "the failed page should be logged so a rerun retries it"


def test_the_merge_sends_the_earlier_page_first_and_both_images(monkeypatch, tmp_path):
    """The whole argument for the merge path is that a continuation is unreadable alone.

    Nothing checked what the second call actually contained, so sending one image, or
    the two in the wrong order, left every test green.
    """
    alone = fakes.caption(steps=[fakes.step("10", "builds a module off-model")])
    merged = fakes.caption(steps=[fakes.step("10", "builds a module and attaches it")])
    monkeypatch.setattr(caption.render, "render_booklet",
                        lambda path, pages=None: iter([(52, b"page52"), (53, b"page53")]))
    client = fakes.SequenceClient([alone, fakes.CONTINUATION, merged])
    caption.run(client, BOOK, NAMES, "20261019-225024",
                chunks_path=tmp_path / "c.jsonl", pages_path=tmp_path / "p.jsonl", log=None)

    content = client.last["messages"][0]["content"]
    images = [b for b in content if b["type"] == "image"]
    assert len(images) == 2, f"the merge call sent {len(images)} image(s), not two"
    import base64
    assert base64.b64decode(images[0]["source"]["data"]) == b"page52", "earlier page first"
    assert base64.b64decode(images[1]["source"]["data"]) == b"page53"


def test_pages_beyond_the_booklet_are_dropped_not_fatal(monkeypatch):
    monkeypatch.setattr(caption.render, "page_count", lambda path: 40)
    assert caption.select_pages("unused", max_pages=100) == list(range(1, 41))
    assert caption.select_pages("unused", pages=[1, 39, 52, 99]) == [1, 39]
    assert caption.select_pages("unused") is None          # no selection: every page


def test_an_explicit_page_list_reaches_the_renderer(monkeypatch, tmp_path):
    asked = {}

    def render_booklet(path, pages=None):
        asked["pages"] = pages
        return iter([(n, b"png") for n in pages])

    monkeypatch.setattr(caption.render, "page_count", lambda path: 104)
    monkeypatch.setattr(caption.render, "render_booklet", render_booklet)
    caption.run(fakes.SequenceClient([fakes.TWO_CALLOUTS, fakes.COVER]), BOOK, NAMES, "20261019-225024",
                chunks_path=tmp_path / "c.jsonl", pages_path=tmp_path / "p.jsonl", pages=[85, 104], log=None)
    assert asked["pages"] == [85, 104]


def test_a_continuation_only_merges_into_the_facing_page(monkeypatch, tmp_path):
    """With --pages 85,95 the page before 95 in the walk is 85, which is not the facing page."""
    recs, pages, _ = _run(monkeypatch, [fakes.TWO_CALLOUTS, fakes.CONTINUATION],
                          [(85, b"png"), (95, b"png")], tmp_path)
    assert [r["page"] for r in recs] == [85, 85]
    assert not any(p.get("merged_into") for p in pages)


def test_the_merged_page_is_on_disk_before_its_continuation_is_marked_done(
        monkeypatch, tmp_path):
    """Ordering is the whole guarantee here, so it is asserted as ordering.

    The continuation's `ok` line says "this page is finished, never do it again". If it
    lands while the page it merged into is still buffered in memory, a crash in that
    window loses the merged text permanently: the resume skips the continuation forever
    and re-captions the earlier page alone, with nothing reporting the downgrade.
    """
    alone = fakes.caption(steps=[fakes.step("10", "builds a module off-model")])
    merged = fakes.caption(steps=[fakes.step("10", "builds a module and attaches it")])
    recs, pages, _ = _run(monkeypatch, [alone, fakes.CONTINUATION, merged],
                          [(52, b"png"), (53, b"png")], tmp_path)

    order = [pg["page"] for pg in pages]
    assert order == [52, 53], f"the continuation was logged first: {order}"
    assert [r["page"] for r in recs] == [52]
    assert "attaches it" in recs[0]["text"]


def test_a_merged_page_bills_for_both_of_its_calls(monkeypatch, tmp_path):
    """A continuation costs two calls: the page alone, then the pair.

    The merge reassigns `result`, so reading usage off it afterwards counted the merge
    and silently dropped the solo call -- every continuation under-reported by one call,
    and the earlier page's own call was logged nowhere.
    """
    alone = fakes.caption(steps=[fakes.step("10", "builds a module off-model")])
    merged = fakes.caption(steps=[fakes.step("10", "builds a module and attaches it")])
    recs, pages, stats = _run(monkeypatch, [alone, fakes.CONTINUATION, merged],
                              [(52, b"png"), (53, b"png")], tmp_path)

    # the fake bills 1 in / 1 out per call; three calls were made
    assert stats["input_tokens"] == 3, f"stats counted {stats['input_tokens']} of 3 calls"
    by_page = {pg["page"]: pg for pg in pages}
    assert by_page[52]["input_tokens"] == 2, "p52's own call and the merge call"
    assert by_page[53]["input_tokens"] == 1, "p53's solo call only"


def test_a_truncated_response_is_named_as_max_tokens_not_as_bad_json():
    """Truncated JSON and malformed JSON are indistinguishable to json.loads.

    One is fixed by raising max_tokens and the other is not, and pages.jsonl keeps only
    the exception text -- so if this surfaces as "JSONDecodeError: Unterminated string"
    the run log sends whoever reads it after the wrong problem, three times over, at full
    price, before giving the page up.
    """
    import pytest
    from data_processor import caption as cap

    class Truncated(fakes.FakeClient):
        def create(self, **kw):
            r = fakes.FakeResponse(fakes.TWO_CALLOUTS)
            r.stop_reason = "max_tokens"
            return r

    with pytest.raises(RuntimeError, match="max_tokens"):
        cap.caption_pages(Truncated(None), [(85, b"png")],
                          set_num="21005-1", building="Fallingwater")


def test_a_response_with_no_text_block_says_so(monkeypatch):
    """`next(...)` over an empty generator raises a bare StopIteration with no message,
    which the caller logs as an empty reason string."""
    import pytest
    from data_processor import caption as cap

    class NoText(fakes.FakeClient):
        def create(self, **kw):
            r = fakes.FakeResponse(fakes.TWO_CALLOUTS)
            r.content = []
            return r

    with pytest.raises(RuntimeError, match="no text block"):
        cap.caption_pages(NoText(None), [(85, b"png")],
                          set_num="21005-1", building="Fallingwater")


def test_an_abort_still_writes_the_page_already_captioned(monkeypatch, tmp_path):
    """Ten failures in a row stop the run. The page before them was already paid for.

    The end-of-booklet flush sits after the page loop, but every abort leaves from inside
    it -- the two SystemExits and a Ctrl-C alike -- so the buffered page used to be
    discarded with no chunk and no ok line, and a resume paid for it again. README
    promises the opposite: "kill it and run it again... Nothing is captioned twice."
    """
    import pytest

    class OneThenFailures(fakes.SequenceClient):
        def create(self, **kw):
            self.calls += 1
            if self.calls == 1:
                return fakes.FakeResponse(self._payloads[0])
            raise RuntimeError("503 from the API")

    monkeypatch.setattr(caption.render, "render_booklet",
                        lambda path, pages=None: iter([(n, b"png") for n in range(10, 25)]))
    c, p = tmp_path / "chunks.jsonl", tmp_path / "pages.jsonl"
    client = OneThenFailures([fakes.caption(steps=[fakes.step("6", "p10 step")])])

    with pytest.raises(SystemExit):
        caption.run(client, BOOK, NAMES, "20261019-225024",
                    chunks_path=c, pages_path=p, log=None)

    assert [r["page"] for r in chunks.read(c)] == [10], "the captioned page was discarded"
    assert any(pg["page"] == 10 and pg.get("ok") for pg in runlog.read(p)), \
        "p10 has no ok line, so a resume would pay for it twice"


def test_a_page_that_keeps_failing_is_given_up_on(monkeypatch, tmp_path):
    """MAX_ATTEMPTS is one of two things bounding what a bad run can spend."""
    class AlwaysFails(fakes.SequenceClient):
        def create(self, **kw):
            self.calls += 1
            raise RuntimeError("503")

    c, p = tmp_path / "chunks.jsonl", tmp_path / "pages.jsonl"
    for _ in range(caption.MAX_ATTEMPTS):
        monkeypatch.setattr(caption.render, "render_booklet",
                            lambda path, pages=None: iter([(12, b"png")]))
        caption.run(AlwaysFails([]), BOOK, NAMES, "s", chunks_path=c, pages_path=p, log=None)

    client = AlwaysFails([])
    stats = caption.run(client, BOOK, NAMES, "s", chunks_path=c, pages_path=p, log=None)
    assert client.calls == 0, "a page past MAX_ATTEMPTS was retried anyway"
    assert stats.get("given up") == 1
