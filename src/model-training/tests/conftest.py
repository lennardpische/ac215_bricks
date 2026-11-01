import json
from pathlib import Path

import pytest

PROGRAM = (Path(__file__).resolve().parents[2] / "compiler" / "js" / "examples" / "stepped-tower.js").read_text()


@pytest.fixture
def contract_dir(tmp_path):
    """A tiny dataset in the training-data contract layout: processed/train/t1/{train,val}.jsonl."""
    d = tmp_path / "processed" / "train" / "t1"
    d.mkdir(parents=True)
    rows = [{"id": f"ex-{i}", "prompt": f"Stepped tower {i}, 90 m tall on a 40 x 40 m site.", "completion": PROGRAM,
             "meta": {"source": "procedural", "building_key": f"ex-{i}", "engine": "massing", "valid": True,
                      "score": 97, "pieces": 601}} for i in range(6)]
    for name, rs in (("train", rows[:4]), ("val", rows[4:])):
        (d / f"{name}.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rs))
    return tmp_path
