"""Retrieval: tokenizing, the two searches, and how their rankings are fused."""

import fakes

from data_processor import query

DOCS = {
    "a": "Two 1x6 plates span the opening, overhanging each support by two studs.",
    "b": "A curved slope closes the left end of the module.",
    "c": "The cantilevered roof slab is extended outward one stud at a time.",
}


def test_part_sizes_stay_one_token():
    """BM25 exists to match 1x6 exactly; splitting it on the x would defeat that."""
    assert "1x6" in query.tokenize("Two 1x6 plates span the opening")


def test_tokenize_lowercases_and_drops_punctuation():
    assert query.tokenize("Plates, overhanging!") == ["plates", "overhanging"]


def test_bm25_finds_an_exact_part_size():
    hits = query.bm25_search(fakes.FakeCollection(DOCS), "1x6 plate")
    assert hits[0]["id"] == "a"


def test_bm25_returns_nothing_when_no_term_matches():
    assert query.bm25_search(fakes.FakeCollection(DOCS), "zzzz") == []


def test_rrf_prefers_what_both_methods_rank_highly():
    """Agreement beats a single strong vote: y is 2nd in both, x and z are 1st in one."""
    dense = [{"id": "x"}, {"id": "y"}]
    lexical = [{"id": "z"}, {"id": "y"}]
    assert query.rrf({"dense": dense, "bm25": lexical})[0]["id"] == "y"


def test_k_controls_how_much_agreement_counts():
    """At k=0 one first place (1/1) exactly ties two second places (1/2 + 1/2).

    Lecture 5 works its example at k=0; the default k=60 flattens rank differences and so
    weights agreement more. Worth knowing which convention a result came from.
    """
    dense = [{"id": "x"}, {"id": "y"}]
    lexical = [{"id": "z"}, {"id": "y"}]
    at_zero = query.rrf({"dense": dense, "bm25": lexical}, k=0)
    assert at_zero[0]["score"] == at_zero[1]["score"]       # x and y tie
    at_sixty = query.rrf({"dense": dense, "bm25": lexical}, k=60)
    assert at_sixty[0]["id"] == "y"                          # agreement wins


def test_matches_the_lecture_5_worked_example():
    """Reproduces the RRF table on Lecture 5 slide 51 exactly (k=0, w=0.5).

    BM25 ranks the paragraphs 2,1,3 and vector search ranks them 1,3,2; the lecture
    computes 0.75, 0.67, 0.42 and reorders them 1,2,3.
    """
    bm25 = [{"id": "borrow"}, {"id": "riverbank"}, {"id": "swimming"}]
    dense = [{"id": "riverbank"}, {"id": "swimming"}, {"id": "borrow"}]
    fused = query.rrf({"bm25": bm25, "dense": dense}, k=0, weights={"bm25": 0.5, "dense": 0.5})
    assert [h["id"] for h in fused] == ["riverbank", "borrow", "swimming"]
    assert [round(h["score"], 2) for h in fused] == [0.75, 0.67, 0.42]


def test_rrf_records_where_each_hit_came_from():
    fused = query.rrf({"dense": [{"id": "x"}], "bm25": [{"id": "x"}]})
    assert fused[0]["ranks"] == {"dense": 1, "bm25": 1}


def test_hybrid_returns_at_most_n():
    hits = query.search(fakes.FakeCollection(DOCS), "plates span the opening", n=2)
    assert len(hits) == 2


def test_unknown_mode_is_rejected():
    try:
        query.search(fakes.FakeCollection(DOCS), "x", mode="magic")
    except ValueError:
        return
    raise AssertionError("expected ValueError")


def test_expand_to_page_orders_steps_by_number_not_alphabetically():
    """Step 10 comes after step 2. Sorted as strings it would come before it."""
    assert [query._step_order(s) for s in ("2", "10")] == sorted(
        [query._step_order(s) for s in ("2", "10")]
    )
    labels = ["10", "2", "9", "11", "3"]
    assert sorted(labels, key=query._step_order) == ["2", "3", "9", "10", "11"]


def test_step_order_tolerates_labels_that_are_not_numbers():
    """Deduplicated labels like "7-2" and unlabelled "u1" must not raise."""
    assert sorted(["u1", "4", "7-2"], key=query._step_order) == ["4", "7-2", "u1"]
