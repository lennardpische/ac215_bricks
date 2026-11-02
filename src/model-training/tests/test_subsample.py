from trainer.subsample import subsample


def test_groups_kept_together_and_fraction_per_source():
    rows = [{"id": f"t{k}-{i}", "meta": {"source": "teacher", "building_key": f"b{k}"}} for k in range(8) for i in range(6)]
    rows += [{"id": f"p{i}", "meta": {"source": "procedural", "building_key": f"p{i}"}} for i in range(20)]
    sub = subsample(rows, 0.25)
    t = [r for r in sub if r["meta"]["source"] == "teacher"]
    assert len({r["meta"]["building_key"] for r in t}) == 2 and len(t) == 12
    assert sum(r["meta"]["source"] == "procedural" for r in sub) == 5
    assert sub == subsample(rows, 0.25)
