"""The deploy gate: a trained model replaces the one in production only if it passes every threshold.

The thresholds (docs/milestone5/THRESHOLDS.md), all on the held-out test split, all read from eval.json:

  1. validity rate  >= validity_threshold       (fraction of programs the compiler accepts: valid AND non-empty)
  2. footprint IoU  >= footprint_iou_threshold  (eval.json mean_footprint_iou: ground plate vs OSM, true scale)
  3. not worse than the model in production on either metric (models/production/eval.json), when there is one

A program that does not compile is worth nothing however plausible it reads, so validity comes first; but
validity alone rewards plain boxes, hence the footprint check; and retraining must never make the live model
worse, hence the comparison. A missing footprint IoU fails the gate (fail closed: no shape, no deploy).

Passing promotes: the run's adapter, run card and eval.json are copied to models/production/, which is what
the qwen serving service loads. The same functions run in the KFP `deploy-gate` and `promote` components
(Vertex), the local runner, and the tests.
"""

from __future__ import annotations

import json
import math
import shutil
from datetime import datetime, timezone
from pathlib import Path

PRODUCTION = "production"
# What promote copies next to the adapter: the run card for whoever serves it, eval.json for the next gate.
PROMOTED_FILES = ("run_card.json", "RUN_CARD.md", "eval.json")


def eval_path(data_dir: str, run_name: str) -> Path:
    return Path(data_dir) / "models" / run_name / "eval.json"


def production_dir(data_dir: str) -> Path:
    return Path(data_dir) / "models" / PRODUCTION


def _unit(value: float, what: str) -> float:
    if math.isnan(value) or not 0.0 <= value <= 1.0:
        raise ValueError(f"{what} {value!r} is not in [0, 1]")
    return value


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
    return _unit(rate, "validity rate")


def footprint_iou(metrics: dict) -> float | None:
    """eval.json mean_footprint_iou, or None when the harness had no scale or no spec to measure it against."""
    v = metrics.get("mean_footprint_iou")
    return None if v is None else _unit(float(v), "footprint IoU")


def _cmp(ok: bool) -> str:
    return ">=" if ok else "<"


def decide(metrics: dict, threshold: float, iou_threshold: float = 0.0,
           production: dict | None = None) -> tuple[bool, float, str]:
    """(passed, validity rate, reason). Every bound is inclusive: rate 0.8 passes threshold 0.8.

    iou_threshold 0 switches the footprint check off (a missing IoU then passes); `production` is the live
    model's eval.json, or None while nothing is in production.
    """
    _unit(threshold, "threshold")
    _unit(iou_threshold, "footprint IoU threshold")
    rate, iou = validity_rate(metrics), footprint_iou(metrics)
    checks = [(rate >= threshold, f"validity rate {rate:.3f} {_cmp(rate >= threshold)} threshold {threshold:.3f}")]
    if iou_threshold > 0:
        if iou is None:
            checks.append((False, "no footprint IoU in eval.json (fail closed)"))
        else:
            ok = iou >= iou_threshold
            checks.append((ok, f"footprint IoU {iou:.3f} {_cmp(ok)} threshold {iou_threshold:.3f}"))
    if production is not None:
        p_rate, p_iou = validity_rate(production), footprint_iou(production)
        checks.append((rate >= p_rate, f"validity {rate:.3f} {_cmp(rate >= p_rate)} production {p_rate:.3f}"))
        if p_iou is not None:
            ok = iou is not None and iou >= p_iou
            checks.append((ok, f"footprint IoU {'none' if iou is None else f'{iou:.3f}'} {_cmp(ok)} production {p_iou:.3f}"))
    return all(ok for ok, _ in checks), rate, "; ".join(msg for _, msg in checks)


def read_production(data_dir: str) -> dict | None:
    path = production_dir(data_dir) / "eval.json"
    return json.loads(path.read_text()) if path.exists() else None


def read_and_decide(data_dir: str, run_name: str, threshold: float,
                    iou_threshold: float = 0.0) -> tuple[bool, float, str]:
    metrics = json.loads(eval_path(data_dir, run_name).read_text())
    return decide(metrics, threshold, iou_threshold, read_production(data_dir))


def promote(data_dir: str, run_name: str) -> Path:
    """Copy models/<run>/adapter and its records to models/production/; write production/promoted.json last.

    promoted.json is the marker the serving side reads (which run, its metrics, what it replaced); it is removed
    first, so a half-finished copy never carries one. The old adapter is deleted rather than overwritten, so no
    file of the previous model survives in the new one. Every run stays in models/<run>/, so rolling back is
    promoting the earlier run again.
    """
    models = Path(data_dir) / "models"
    src, dst = models / run_name, production_dir(data_dir)
    if not (src / "adapter").is_dir():
        raise FileNotFoundError(f"{src / 'adapter'} missing; nothing to promote")
    previous = None
    if (dst / "promoted.json").exists():
        previous = json.loads((dst / "promoted.json").read_text()).get("run_name")
    dst.mkdir(parents=True, exist_ok=True)
    (dst / "promoted.json").unlink(missing_ok=True)
    shutil.rmtree(dst / "adapter", ignore_errors=True)
    shutil.copytree(src / "adapter", dst / "adapter")
    for name in PROMOTED_FILES:
        if (src / name).exists():
            shutil.copy2(src / name, dst / name)
        else:
            (dst / name).unlink(missing_ok=True)   # never leave the previous model's record behind
    metrics = json.loads((src / "eval.json").read_text()) if (src / "eval.json").exists() else {}
    record = {
        "run_name": run_name,
        "validity_rate": metrics.get("validity_rate"),
        "mean_footprint_iou": metrics.get("mean_footprint_iou"),
        "previous": previous,
        "promoted_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }
    out = dst / "promoted.json"
    out.write_text(json.dumps(record, indent=2) + "\n")
    return out
