"""Pipeline mode: --data-dir D evaluate --dataset V --run-name R --split test -> models/R/eval.json."""

import json
import shutil
from pathlib import Path

import pytest

from model_evaluation.cli import main

HERE = Path(__file__).resolve().parent.parent
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="compiler needs node")
TOWER = (HERE.parent / "compiler" / "js" / "examples" / "stepped-tower.js").read_text()


def make_data(tmp_path, predictions=True):
    split = tmp_path / "processed" / "train" / "v1"
    split.mkdir(parents=True)
    rows = [{"id": "ex1", "prompt": "a stepped tower 90 m", "completion": TOWER, "meta": {"building_key": "tower", "engine": "massing"}},
            {"id": "ex2", "prompt": "another", "completion": TOWER, "meta": {"building_key": "tower2", "engine": "massing"}}]
    (split / "test.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    spec = tmp_path / "raw" / "snap1" / "buildings"
    spec.mkdir(parents=True)
    (spec / "buildings.jsonl").write_text(json.dumps({"key": "tower", "name": "Tower", "height_m": 90,
                                                      "footprint_m": [[0, 0], [40, 0], [40, 40], [0, 40]]}) + "\n")
    if predictions:
        pred = tmp_path / "models" / "lora-v1" / "predictions"
        pred.mkdir(parents=True)
        (pred / "test.jsonl").write_text(json.dumps({"id": "ex1", "completion": "```js\n" + TOWER + "```"}) + "\n"
                                         + json.dumps({"id": "ex2", "completion": "module.exports = 42;"}) + "\n")
    return tmp_path


@needs_node
def test_dataset_mode_writes_eval_json(tmp_path):
    d = make_data(tmp_path)
    rc = main(["--data-dir", str(d), "evaluate", "--dataset", "v1", "--run-name", "lora-v1", "--split", "test", "--target", "200", "--no-charts"])
    assert rc == 0
    ev = json.loads((d / "models" / "lora-v1" / "eval.json").read_text())
    assert ev["n"] == 2 and ev["valid"] == 1 and ev["validity_rate"] == 0.5
    assert ev["n_with_spec"] == 1 and ev["mean_footprint_iou"] > 0.5  # spec found under raw/*/buildings
    assert (d / "models" / "lora-v1" / "eval" / "test" / "report.md").exists()


def test_dataset_mode_without_predictions_fails(tmp_path):
    d = make_data(tmp_path, predictions=False)
    assert main(["--data-dir", str(d), "evaluate", "--dataset", "v1", "--run-name", "lora-v1"]) == 3
    assert not (d / "models" / "lora-v1" / "eval.json").exists()
    assert main(["--data-dir", str(d), "evaluate", "--dataset", "nope", "--run-name", "x"]) == 2


@needs_node
def test_dataset_mode_reference(tmp_path):
    d = make_data(tmp_path, predictions=False)
    assert main(["--data-dir", str(d), "evaluate", "--dataset", "v1", "--run-name", "gold", "--reference", "--target", "200", "--no-charts"]) == 0
    ev = json.loads((d / "models" / "gold" / "eval.json").read_text())
    assert ev["predictions"] == "reference" and ev["validity_rate"] == 1.0
