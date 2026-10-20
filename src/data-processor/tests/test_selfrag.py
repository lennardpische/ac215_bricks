"""Self-RAG reflection tokens, scoped to the two a retrieval-only pipeline can use."""

import fakes

from data_processor import selfrag


def test_retrieve_token_can_decline_to_search():
    """Lecture 5: retrieving when it isn't needed adds latency and irrelevant context."""
    client = fakes.FakeClient({"retrieve": False, "reason": "general knowledge"})
    assert selfrag.should_retrieve(client, "who designed Fallingwater")["retrieve"] is False


def test_retrieve_token_asks_for_build_questions():
    client = fakes.FakeClient({"retrieve": True, "reason": "a construction technique"})
    assert selfrag.should_retrieve(client, "how do I span a gap")["retrieve"] is True


def test_isrel_splits_kept_from_dropped():
    client = fakes.FakeClient({"grades": [
        {"index": 0, "relevant": True, "why": "spans an opening"},
        {"index": 1, "relevant": False, "why": "only mentions plates in passing"}]})
    out = selfrag.filter_relevant(client, "spanning", fakes.hits("spans", "mentions"))
    assert [h["document"] for h in out["kept"]] == ["spans"]
    assert [h["document"] for h in out["dropped"]] == ["mentions"]


def test_every_hit_carries_the_reason_it_was_judged():
    client = fakes.FakeClient({"grades": [{"index": 0, "relevant": True, "why": "because"}]})
    out = selfrag.filter_relevant(client, "q", fakes.hits("a"))
    assert out["kept"][0]["isrel_why"] == "because"


def test_an_ungraded_hit_is_kept_rather_than_silently_lost():
    client = fakes.FakeClient({"grades": []})
    out = selfrag.filter_relevant(client, "q", fakes.hits("a"))
    assert len(out["kept"]) == 1


def test_no_hits_means_no_call():
    client = fakes.FakeClient({"grades": []})
    assert selfrag.filter_relevant(client, "q", [])["kept"] == [] and client.calls == 0
