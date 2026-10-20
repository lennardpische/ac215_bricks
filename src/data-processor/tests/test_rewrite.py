"""Query manipulation: the pre-retrieval rewrite, and the guard against it inventing things."""

import fakes

from data_processor import rewrite


def test_a_cluttered_question_is_reduced_to_the_question():
    client = fakes.FakeClient({"rewritten": "supporting a section that steps out past the wall",
                               "changed": True, "why": "stripped the surrounding story"})
    out = rewrite.rewrite_query(client, "I'm building the Empire State Building and the "
                                        "compiler keeps dropping cells, what do I do")
    assert out["changed"] and "steps out" in out["rewritten"]


def test_an_already_clear_question_is_left_alone():
    """The lecture's own example shows rewriting can invent detail, so not rewriting is valid."""
    client = fakes.FakeClient({"rewritten": "how to span a gap with plates",
                               "changed": False, "why": "already a technique question"})
    assert rewrite.rewrite_query(client, "how to span a gap with plates")["changed"] is False


def test_an_empty_rewrite_falls_back_to_the_original():
    """A blank rewrite would search for nothing; the original is always better than that."""
    client = fakes.FakeClient({"rewritten": "   ", "changed": True, "why": "oops"})
    out = rewrite.rewrite_query(client, "how do I span a gap")
    assert out["rewritten"] == "how do I span a gap" and out["changed"] is False


def test_the_reason_is_returned_so_drift_can_be_seen():
    client = fakes.FakeClient({"rewritten": "x", "changed": True, "why": "named the problem"})
    assert rewrite.rewrite_query(client, "q")["why"] == "named the problem"
