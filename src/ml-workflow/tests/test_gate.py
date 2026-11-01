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


def test_read_and_mark(tmp_path):
    run = tmp_path / "models" / "r1"
    run.mkdir(parents=True)
    (run / "eval.json").write_text(json.dumps({"validity_rate": 0.92, "mean_score": 81.0}))
    passed, rate, _ = gate.read_and_decide(str(tmp_path), "r1", 0.8)
    assert passed and rate == 0.92
    out = gate.mark_candidate(str(tmp_path), "r1", rate, 0.8)
    assert json.loads(out.read_text())["run_name"] == "r1"
    assert (tmp_path / "models" / "CANDIDATE").read_text().strip() == "r1"
