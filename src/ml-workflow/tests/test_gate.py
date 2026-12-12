import json

import pytest

from ml_workflow import gate


@pytest.mark.parametrize("metrics,threshold,passed", [
    ({"validity_rate": 0.9}, 0.8, True),
    ({"validity_rate": 0.8}, 0.8, True),        # boundary passes (>=)
    ({"validity_rate": 0.79}, 0.8, False),
    ({"n": 20, "valid": 17}, 0.85, True),       # 0.85 computed from counts
    ({"n": 20, "valid": 16}, 0.85, False),
    ({"validity_rate": 0.0}, 0.0, True),
])
def test_decide(metrics, threshold, passed):
    ok, rate, reason = gate.decide(metrics, threshold)
    assert ok is passed
    assert 0.0 <= rate <= 1.0
    assert ("<" in reason) != passed


@pytest.mark.parametrize("metrics", [{}, {"n": 0, "valid": 0}, {"validity_rate": 1.5}, {"validity_rate": float("nan")}])
def test_bad_metrics_raise(metrics):
    with pytest.raises(ValueError):
        gate.decide(metrics, 0.8)


def test_bad_threshold_raises():
    with pytest.raises(ValueError):
        gate.decide({"validity_rate": 0.9}, 80)


GOOD = {"validity_rate": 0.92, "mean_footprint_iou": 0.85}


@pytest.mark.parametrize("metrics,passed,why", [
    (GOOD, True, "footprint IoU 0.850 >= threshold 0.700"),
    ({"validity_rate": 0.92, "mean_footprint_iou": 0.7}, True, ">= threshold 0.700"),     # boundary passes
    ({"validity_rate": 0.92, "mean_footprint_iou": 0.467}, False, "footprint IoU 0.467 < threshold"),  # pipeline-smoke-5
    ({"validity_rate": 0.92, "mean_footprint_iou": None}, False, "fail closed"),          # no scale, no shape check
    ({"validity_rate": 0.92}, False, "fail closed"),
    ({"validity_rate": 0.75, "mean_footprint_iou": 0.9}, False, "validity rate 0.750 < threshold"),
])
def test_footprint_threshold(metrics, passed, why):
    ok, _, reason = gate.decide(metrics, 0.8, 0.7)
    assert ok is passed and why in reason


def test_zero_iou_threshold_switches_the_check_off():
    assert gate.decide({"validity_rate": 0.9}, 0.8, 0.0)[0] is True


@pytest.mark.parametrize("production,passed,why", [
    (None, True, ""),
    ({"validity_rate": 0.92, "mean_footprint_iou": 0.85}, True, "validity 0.920 >= production 0.920"),  # ties pass
    ({"validity_rate": 0.96, "mean_footprint_iou": 0.80}, False, "validity 0.920 < production 0.960"),
    ({"validity_rate": 0.90, "mean_footprint_iou": 0.92}, False, "footprint IoU 0.850 < production 0.920"),
    ({"validity_rate": 0.90}, True, "validity 0.920 >= production 0.900"),   # production without IoU: validity only
])
def test_not_worse_than_production(production, passed, why):
    ok, _, reason = gate.decide(GOOD, 0.8, 0.7, production)
    assert ok is passed and why in reason


def test_missing_iou_loses_to_a_production_iou():
    ok, _, reason = gate.decide({"validity_rate": 0.95}, 0.8, 0.0, {"validity_rate": 0.9, "mean_footprint_iou": 0.5})
    assert not ok and "footprint IoU none < production 0.500" in reason


def test_bad_iou_raises():
    with pytest.raises(ValueError):
        gate.decide({"validity_rate": 0.9, "mean_footprint_iou": 1.2}, 0.8, 0.7)
    with pytest.raises(ValueError):
        gate.decide(GOOD, 0.8, 7)


def make_run(data_dir, name, metrics, adapter_files=("adapter_model.safetensors",)):
    run = data_dir / "models" / name
    (run / "adapter").mkdir(parents=True)
    for f in adapter_files:
        (run / "adapter" / f).write_text(f"{name} weights")
    (run / "eval.json").write_text(json.dumps(metrics))
    (run / "run_card.json").write_text(json.dumps({"run": name}))
    return run


def test_read_decide_promote_then_compare_with_production(tmp_path):
    make_run(tmp_path, "r1", GOOD, ("adapter_model.safetensors", "old_only.json"))
    passed, rate, reason = gate.read_and_decide(str(tmp_path), "r1", 0.8, 0.7)
    assert passed and rate == 0.92 and "production" not in reason    # nothing in production yet
    out = gate.promote(str(tmp_path), "r1")
    prod = tmp_path / "models" / "production"
    record = json.loads(out.read_text())
    assert out == prod / "promoted.json"
    assert record["run_name"] == "r1" and record["previous"] is None and record["mean_footprint_iou"] == 0.85
    assert (prod / "adapter" / "adapter_model.safetensors").read_text() == "r1 weights"
    assert json.loads((prod / "run_card.json").read_text()) == {"run": "r1"}

    # a worse model is now measured against r1 and rejected
    make_run(tmp_path, "r2", {"validity_rate": 0.9, "mean_footprint_iou": 0.95})
    passed, _, reason = gate.read_and_decide(str(tmp_path), "r2", 0.8, 0.7)
    assert not passed and "validity 0.900 < production 0.920" in reason

    # a better one replaces it completely: no file of r1's adapter survives, no stale RUN_CARD.md either
    (prod / "RUN_CARD.md").write_text("r1 card")
    make_run(tmp_path, "r3", {"validity_rate": 0.95, "mean_footprint_iou": 0.9})
    assert gate.read_and_decide(str(tmp_path), "r3", 0.8, 0.7)[0]
    record = json.loads(gate.promote(str(tmp_path), "r3").read_text())
    assert record["run_name"] == "r3" and record["previous"] == "r1"
    assert sorted(p.name for p in (prod / "adapter").iterdir()) == ["adapter_model.safetensors"]
    assert not (prod / "RUN_CARD.md").exists()
    assert gate.read_production(str(tmp_path))["validity_rate"] == 0.95


def test_promote_without_adapter_raises(tmp_path):
    (tmp_path / "models" / "r1").mkdir(parents=True)
    with pytest.raises(FileNotFoundError):
        gate.promote(str(tmp_path), "r1")
