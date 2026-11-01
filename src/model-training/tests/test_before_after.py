from trainer.before_after import pick_subset, summarize


def test_pick_subset_is_stratified_and_deterministic():
    rows = [{"id": f"{r}-{i}", "meta": {"split_reason": r}} for r in ("a", "b") for i in range(20)]
    s1 = pick_subset(rows, {"a": 3, "b": 50})
    assert [r["meta"]["split_reason"] for r in s1].count("a") == 3 and len(s1) == 23
    assert [r["id"] for r in s1] == [r["id"] for r in pick_subset(list(reversed(rows)), {"a": 3, "b": 50})]


def test_summarize_rates():
    res = [{"split_reason": "a", "m": {"compiled": True, "valid": True, "score": 90, "pieces": 100}},
           {"split_reason": "a", "m": {"compiled": True, "valid": False, "score": 0, "pieces": 0}}]
    t = summarize(res, "m")
    assert t["ALL"]["valid_rate"] == 0.5 and t["a"]["compile_rate"] == 1.0 and t["a"]["mean_score_valid"] == 90
