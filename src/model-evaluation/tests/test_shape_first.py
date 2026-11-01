"""Shape-first evaluation: empty models are invalid, silhouette profile error, BrickSpec predictions, report order."""

import json
import shutil
from pathlib import Path

import pytest

from model_evaluation import geometry as G
from model_evaluation.cli import main
from model_evaluation.evaluate import aggregate, building_metrics

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="compiler needs node")
SPEC = {"key": "box", "name": "Box", "height_m": 20.0, "footprint_m": [[0, 0], [20, 0], [20, 20], [0, 20]], "aliases": []}


def stack(widths, mps=2.0):
    """A massing model: one square slab per plate, side widths[p] studs, centred."""
    n = max(widths)
    bricks = [{"x": (n - w) // 2, "z": (n - w) // 2, "y": p, "w": w, "d": w, "h": 1, "color": 15} for p, w in enumerate(widths)]
    return {"name": "Stack 1:250", "options": {"metersPerStud": mps}, "bounds": {"width": n + 2, "depth": n + 2}, "bricks": bricks}


def test_empty_model_is_not_valid():
    empty = {"name": "Empty", "options": {"metersPerStud": 2.0}, "bricks": []}
    r = building_metrics("box", empty, {"valid": True, "score": 100, "weak": 0}, SPEC, target=40, engine="massing")
    assert r["valid"] is False and r["nonempty"] is False and r["compiled"] is True
    ok = building_metrics("box", stack([10] * 30), {"valid": True, "score": 95, "weak": 0}, SPEC, target=40, engine="massing")
    assert ok["valid"] is True and ok["nonempty"] is True
    a = aggregate([r, ok])
    assert a["validity_rate"] == 0.5 and a["nonempty_rate"] == 0.5 and a["compile_rate"] == 1.0


def test_silhouette_profile_and_error():
    slab = G.silhouette_profile(stack([10] * 40))
    assert slab == [1.0] * 10
    pyramid = G.silhouette_profile(stack([max(1, 20 - p // 2) for p in range(40)]))
    assert pyramid[0] == 1.0 and all(a >= b for a, b in zip(pyramid, pyramid[1:])) and pyramid[-1] < 0.6
    assert G.silhouette_error(slab, slab) == 0.0
    assert 0.1 < G.silhouette_error(slab, pyramid) < 1.0
    assert G.silhouette_error(None, slab) is None
    assert G.silhouette_profile({"bricks": []}) is None


def test_report_puts_shape_before_validity(tmp_path):
    from model_evaluation.report import write_report

    rows = [building_metrics("box", stack([10] * 30), {"valid": True, "score": 95, "weak": 0}, SPEC, target=40, engine="massing")]
    res = {"meta": {"label": "x", "engine": "massing", "target": 40, "programs": "p", "run_id": "r", "created": "now"},
           "aggregate": aggregate(rows), "per_building": rows}
    write_report(res, tmp_path / "report.md", [])
    md = (tmp_path / "report.md").read_text()
    assert md.index("mean shape IoU") < md.index("mean silhouette profile error") < md.index("validity rate")
    header = next(line for line in md.splitlines() if line.startswith("| building"))
    assert header.index("shape IoU") < header.index("silhouette err") < header.index("valid")


FOOT = [[0, 0], [60, 0], [60, 30], [0, 30]]
GOLD = {"tiers": [{"top_m": 20}, {"top_m": 80, "inset_m": 5}, {"top_m": 110, "scale": 0.5}], "roof": {"type": "pyramid", "height_m": 10}}
SLAB = {"tiers": [{"top_m": 120}]}


@needs_node
def test_dataset_mode_brickspec_predictions(tmp_path):
    split = tmp_path / "processed" / "train" / "bs1"
    split.mkdir(parents=True)
    meta = {"engine": "brickspec", "height_m": 120, "footprint_m": FOOT, "name": "Block"}
    rows = [{"id": f"e{i}", "prompt": "Building: Block ...", "completion": json.dumps(GOLD), "meta": dict(meta, building_key=f"b{i}")}
            for i in range(4)]
    (split / "test.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    pred = tmp_path / "models" / "student" / "predictions"
    pred.mkdir(parents=True)
    preds = [json.dumps(GOLD),                                   # perfect
             "```json\n" + json.dumps(SLAB) + "\n```",          # fenced, valid, wrong massing
             '{"tiers": [{"top_m": 50}, {"top_m": 40}]}',        # schema error
             '{"tiers": [{"top_m": 50}']                         # not JSON
    (pred / "test.jsonl").write_text("".join(json.dumps({"id": f"e{i}", "completion": p}) + "\n" for i, p in enumerate(preds)))
    rc = main(["--data-dir", str(tmp_path), "evaluate", "--dataset", "bs1", "--run-name", "student", "--target", "300", "--no-charts"])
    assert rc == 0
    ev = json.loads((tmp_path / "models" / "student" / "eval.json").read_text())
    assert ev["prediction_kinds"] == {"program": 0, "brickspec": 4}
    assert ev["n"] == 4 and ev["valid"] == 2 and ev["n_compiled"] == 2
    res = json.loads((tmp_path / "models" / "student" / "eval" / "test" / "metrics.json").read_text())
    by = {r["key"]: r for r in res["per_building"]}
    assert by["b0"]["shape_iou"] >= 0.9 and by["b0"]["silhouette_error"] == pytest.approx(0.0, abs=1e-6)
    assert by["b1"]["shape_iou"] >= 0.9 and by["b1"]["silhouette_error"] > 0.1   # right footprint, wrong massing
    assert "strictly increasing" in by["b2"]["error"] and "not valid JSON" in by["b3"]["error"]
    assert all(r["input_kind"] == "brickspec" for r in res["per_building"])
