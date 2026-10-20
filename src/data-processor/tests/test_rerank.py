"""Re-ranking: the second, slower pass over what the retriever found."""

import fakes

from data_processor import rerank


def test_reorders_by_judged_relevance_not_retrieval_order():
    """The whole point: the retriever's order is lossy, so the re-ranker may overturn it."""
    client = fakes.FakeClient({"scores": [{"index": 0, "relevance": 20},
                                          {"index": 1, "relevance": 90}]})
    out = rerank.rerank(client, "how do I span a gap", fakes.hits("a brick", "a span"), n=2)
    assert [h["document"] for h in out] == ["a span", "a brick"]


def test_keeps_only_the_top_n():
    client = fakes.FakeClient({"scores": [{"index": i, "relevance": 100 - 10 * i} for i in range(5)]})
    assert len(rerank.rerank(client, "q", fakes.hits(*"abcde"), n=2)) == 2


def test_scores_every_candidate_in_one_call():
    """50 separate calls would cost 50x; the candidates go in one request."""
    client = fakes.FakeClient({"scores": [{"index": i, "relevance": 50} for i in range(4)]})
    rerank.rerank(client, "q", fakes.hits(*"abcd"))
    assert client.calls == 1


def test_an_ungraded_candidate_sinks_rather_than_crashing():
    client = fakes.FakeClient({"scores": [{"index": 0, "relevance": 70}]})
    out = rerank.rerank(client, "q", fakes.hits("graded", "ignored"), n=2)
    assert out[0]["document"] == "graded" and out[1]["relevance"] == 0


def test_no_hits_means_no_call():
    client = fakes.FakeClient({"scores": []})
    assert rerank.rerank(client, "q", []) == [] and client.calls == 0
