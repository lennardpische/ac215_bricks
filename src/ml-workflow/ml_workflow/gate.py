"""The deploy gate: a trained model becomes the *candidate* only if enough of its programs compile and validate.

"Validity rate" = fraction of held-out test prompts whose generated program the compiler accepts
(validation.json `valid == true`). It is the metric the whole project is built around: a program that does not
compile is worth nothing, however plausible it reads.

The same functions run in three places: the KFP `deploy-gate` and `mark-candidate` components (Vertex), the
local runner, and the tests.
"""

from __future__ import annotations

import json
import math
from datetime import datetime, timezone
from pathlib import Path


def eval_path(data_dir: str, run_name: str) -> Path:
    return Path(data_dir) / "models" / run_name / "eval.json"


def validity_rate(metrics: dict) -> float:
    """Accepts {"validity_rate": r} or {"n": N, "valid": k} (the evaluation harness may write either)."""
    if "validity_rate" in metrics:
        rate = float(metrics["validity_rate"])
    elif "n" in metrics and "valid" in metrics:
        n = int(metrics["n"])
        if n <= 0:
            raise ValueError("eval metrics report n = 0 test examples")
        rate = int(metrics["valid"]) / n
    else:
        raise ValueError(f"eval metrics have neither validity_rate nor n/valid: keys {sorted(metrics)}")
    if math.isnan(rate) or not 0.0 <= rate <= 1.0:
        raise ValueError(f"validity rate {rate!r} is not in [0, 1]")
    return rate


def decide(metrics: dict, threshold: float) -> tuple[bool, float, str]:
    """(passed, rate, reason). Passing is rate >= threshold, so threshold 0.8 and rate 0.8 passes."""
    if not 0.0 <= threshold <= 1.0:
        raise ValueError(f"threshold {threshold!r} is not in [0, 1]")
    rate = validity_rate(metrics)
    passed = rate >= threshold
    reason = f"validity rate {rate:.3f} {'>=' if passed else '<'} threshold {threshold:.3f}"
    return passed, rate, reason


def read_and_decide(data_dir: str, run_name: str, threshold: float) -> tuple[bool, float, str]:
    path = eval_path(data_dir, run_name)
    metrics = json.loads(path.read_text())
    return decide(metrics, threshold)


def mark_candidate(data_dir: str, run_name: str, rate: float, threshold: float) -> Path:
    """Record the run as the deploy candidate: models/<run>/candidate.json and the models/CANDIDATE pointer.

    Promotion to the serving API stays a human step (or a later pipeline): the pointer is what it reads.
    """
    record = {
        "run_name": run_name,
        "validity_rate": rate,
        "threshold": threshold,
        "marked_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    models = Path(data_dir) / "models"
    (models / run_name).mkdir(parents=True, exist_ok=True)
    out = models / run_name / "candidate.json"
    out.write_text(json.dumps(record, indent=2) + "\n")
    (models / "CANDIDATE").write_text(run_name + "\n")
    return out
