import json

from generator import spec as S


def test_slug():
    assert S.slug("Lowell House") == "lowell-house"
    assert S.slug("  Château  d'Eau!! ") == "ch-teau-d-eau"
    assert S.slug("???") == "building"


def test_resolve_order(tmp_path, obelisk):
    spec_file, _ = obelisk
    s = S.resolve("Anything", spec_file)
    assert s["key"] == "obelisk" and s["height_m"] == 169.3
    fake = S.FakeSpecSource({"lowell house": {"name": "Lowell House", "height_m": 50}})
    assert S.resolve("Lowell House", None, [fake])["spec_source"] == "FakeSpecSource"
    s = S.resolve("Nowhere Hall", None, [fake])
    assert s["spec_source"] == "name-only" and s["key"] == "nowhere-hall"


def test_dataset_source(tmp_path):
    snap = tmp_path / "raw" / "2026-11-01"
    (snap / "buildings").mkdir(parents=True)
    (tmp_path / "raw" / "LATEST").write_text("2026-11-01\n")
    rows = [{"key": "lowell", "name": "Lowell House", "height_m": 48}, {"key": "esb", "name": "Empire State Building"}]
    (snap / "buildings" / "buildings.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    src = S.DatasetSpecSource.default(tmp_path)
    assert src.lookup("lowell house")["height_m"] == 48
    assert src.lookup("esb")["name"] == "Empire State Building"
    assert src.lookup("Nope") is None
    assert S.DatasetSpecSource(tmp_path / "missing.jsonl").lookup("x") is None


def test_describe_and_bbox(obelisk):
    s = S.resolve("x", obelisk[0])
    text = S.describe(s)
    assert "height (m): 169.3" in text and "16.8 x 16.8" not in text and "17 x 17 m" in text
    assert S.footprint_bbox(s) == (16.8, 16.8)


def test_local_metres_origin_at_min_corner():
    pts = S.local_metres([(42.0, -71.0), (42.0, -70.999), (42.001, -70.999), (42.001, -71.0)])
    assert min(p[0] for p in pts) == 0 and min(p[1] for p in pts) == 0
    assert 80 < max(p[0] for p in pts) < 85 and 105 < max(p[1] for p in pts) < 115
