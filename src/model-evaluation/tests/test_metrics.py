"""Per-building metrics, aggregates and the spec loader."""

import json

import pytest

from model_evaluation.evaluate import aggregate, building_metrics, pct_error
from model_evaluation.spec import find_spec, load_specs


def model(height_plates=30, mps=2.0, side=10):
    bricks = [{"x": 0, "z": 0, "y": p, "w": side, "d": side, "h": 1, "color": 15 if p % 2 else 72} for p in range(height_plates)]
    return {"name": "Box 1:250", "options": {"metersPerStud": mps, "scale": "1:250"}, "bounds": {"width": side + 2, "depth": side + 2}, "bricks": bricks}


SPEC = {"key": "box", "name": "Box", "height_m": 20.0, "footprint_m": [[0, 0], [20, 0], [20, 20], [0, 20]], "footprint_area_m2": 400.0, "aliases": []}


def test_pct_error():
    assert pct_error(110, 100) == pytest.approx(10)
    assert pct_error(None, 100) is None and pct_error(5, None) is None


def test_building_metrics_matches_spec():
    v = {"valid": True, "score": 95, "collisions": 0, "floating": 0, "disconnected": 0, "weak": 1}
    r = building_metrics("box", model(), v, SPEC, target=40, engine="massing")
    # 30 plates * 0.4 * 2 m = 24 m vs 20 m -> +20 %
    assert r["model_height_m"] == pytest.approx(24.0) and r["height_error_pct"] == pytest.approx(20.0)
    assert r["footprint_iou"] == pytest.approx(1.0) and r["area_error_pct"] == pytest.approx(0.0)
    assert r["pieces"] == 30 and r["piece_error_pct"] == pytest.approx(-25.0)
    assert r["colours"] == 2 and r["name"] == "Box"


def test_failed_compile_row_and_aggregate():
    ok = building_metrics("box", model(), {"valid": True, "score": 90, "collisions": 0, "floating": 0, "disconnected": 0, "weak": 0}, SPEC, 30, "massing")
    bad = building_metrics("broken", None, None, None, 30, "massing")
    half = building_metrics("box2", model(height_plates=10), {"valid": False, "score": 50, "collisions": 2, "floating": 1, "disconnected": 0, "weak": 3}, SPEC, 30, "massing")
    a = aggregate([ok, bad, half])
    assert a["n_programs"] == 3 and a["n_compiled"] == 2
    assert a["compile_rate"] == pytest.approx(2 / 3, abs=1e-3)
    assert a["validity_rate"] == pytest.approx(1 / 3, abs=1e-3)
    assert a["mean_score"] == pytest.approx(70)
    assert a["total_collisions"] == 2 and a["total_floating"] == 1 and a["total_weak"] == 3
    # abs height errors: 20 % (24 m) and 60 % (8 m) -> median 40
    assert a["median_abs_height_error_pct"] == pytest.approx(40)
    assert a["mean_footprint_iou"] == pytest.approx(1.0)


def test_spec_loader_formats(tmp_path):
    rows = [{"key": "esb", "name": "Empire State Building", "height_m": 381, "footprint_m": [[0, 0], [1, 0], [1, 1]]},
            {"name": "Willis Tower", "height": "442"}]
    jl = tmp_path / "b.jsonl"
    jl.write_text("# comment\n" + "\n".join(json.dumps(r) for r in rows) + "\nnot json\n")
    specs = load_specs(jl)
    assert [s["key"] for s in specs] == ["esb", "willistower"] and specs[1]["height_m"] == 442.0
    assert find_spec(specs, "willis", "Willis Tower")["height_m"] == 442.0
    assert find_spec(specs, "nope") is None
    lst = tmp_path / "b.json"; lst.write_text(json.dumps(rows))
    assert len(load_specs(lst)) == 2
    one = tmp_path / "one.jsonl"; one.write_text(json.dumps(rows[0]) + "\n")
    assert load_specs(one)[0]["key"] == "esb"
    obj = tmp_path / "o.json"; obj.write_text(json.dumps({"esb": {"height_m": 381}}))
    assert load_specs(obj)[0]["key"] == "esb"
