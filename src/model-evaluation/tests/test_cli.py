"""End to end on one real program through the compiler (needs Node 18+, like the compiler's own tests)."""

import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from model_evaluation.cli import main

HERE = Path(__file__).resolve().parent.parent
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="compiler needs node")


@needs_node
def test_evaluate_one_program_then_compare(tmp_path):
    progs = tmp_path / "programs"
    progs.mkdir()
    shutil.copy(HERE / "programs" / "model0" / "washington.js", progs)
    out = tmp_path / "report"
    rc = main(["evaluate", "--programs", str(progs), "--spec", str(HERE / "specs" / "landmarks.jsonl"),
               "--target", "300", "--out", str(out), "--run-id", "t"])
    assert rc == 0
    m = json.loads((out / "metrics.json").read_text())
    row = m["per_building"][0]
    assert row["key"] == "washington" and row["compiled"] and row["valid"]
    assert abs(row["height_error_pct"]) < 10 and row["footprint_iou"] > 0.5
    assert m["aggregate"]["validity_rate"] == 1.0
    rows = list(csv.DictReader((out / "per_building.csv").open()))
    assert rows[0]["key"] == "washington"
    report = (out / "report.md").read_text()
    assert "| washington |" in report and (out / "score.png").stat().st_size > 1000

    cmp_dir = tmp_path / "cmp"
    assert main(["compare", "--a", str(out), "--b", str(out), "--labels", "a,b", "--out", str(cmp_dir)]) == 0
    assert "| validity rate (valid and non-empty) | 1 | 1 | 0 |" in (cmp_dir / "compare.md").read_text()
    assert (cmp_dir / "compare_score.png").exists()


@needs_node
def test_broken_program_counts_as_invalid(tmp_path):
    progs = tmp_path / "programs"
    progs.mkdir()
    (progs / "broken.js").write_text("module.exports = { name: 'no build function' };\n")
    out = tmp_path / "report"
    rc = main(["evaluate", "--programs", str(progs), "--target", "100", "--out", str(out), "--no-charts"])
    assert rc == 1  # nothing compiled
    m = json.loads((out / "metrics.json").read_text())
    assert m["aggregate"]["validity_rate"] == 0.0 and m["per_building"][0]["error"]


def test_bad_arguments_fail_cleanly(tmp_path):
    r = subprocess.run([sys.executable, "-m", "model_evaluation.cli", "evaluate", "--out", str(tmp_path)], capture_output=True, text=True)
    assert r.returncode == 2 and "--programs" in r.stderr
    assert main(["compare", "--a", str(tmp_path / "x"), "--b", str(tmp_path / "y"), "--out", str(tmp_path / "c")]) == 2


def test_export_programs(tmp_path):
    files = __import__("model_evaluation.cli", fromlist=["export_programs"]).export_programs("giza,arc", str(tmp_path))
    assert [f.name for f in files] == ["giza.js", "arc.js"] and "api.BUILDINGS['giza']" in files[0].read_text()
