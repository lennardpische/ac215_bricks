"""The run log: what counts as done, and what a resumed run retries."""

from data_processor import runlog

KEY = ("21005-1", 1, 95)


def test_a_page_is_done_only_once_it_succeeds(tmp_path):
    p = tmp_path / "pages.jsonl"
    runlog.log_page(p, set_num="21005-1", booklet=1, page=95, ok=False, reason="timeout")
    assert runlog.done(p) == set()
    runlog.log_page(p, set_num="21005-1", booklet=1, page=95, ok=True, chunks=0)
    assert KEY in runlog.done(p)


def test_pages_that_made_no_chunks_still_count_as_done(tmp_path):
    """The reason this file exists: covers and continuations leave no trace in chunks.jsonl."""
    p = tmp_path / "pages.jsonl"
    runlog.log_page(p, set_num="21005-1", booklet=1, page=1, ok=True,
                    page_type="non_instruction", chunks=0)
    assert ("21005-1", 1, 1) in runlog.done(p)


def test_attempts_accumulate_so_a_bad_page_is_eventually_given_up_on(tmp_path):
    p = tmp_path / "pages.jsonl"
    for _ in range(3):
        runlog.log_page(p, set_num="21005-1", booklet=1, page=95, ok=False, reason="bad json")
    assert runlog.attempts(p)[KEY] == 3


def test_a_truncated_last_line_does_not_break_resume(tmp_path):
    """A run killed mid-write leaves a partial line; the lines before it must survive."""
    p = tmp_path / "pages.jsonl"
    runlog.log_page(p, set_num="21005-1", booklet=1, page=12, ok=True, chunks=1)
    with p.open("a") as fh:
        fh.write('{"set_num": "21005-1", "booklet": 1, "pa')
    assert ("21005-1", 1, 12) in runlog.done(p)


def test_missing_log_means_nothing_is_done(tmp_path):
    assert runlog.done(tmp_path / "nope.jsonl") == set()
