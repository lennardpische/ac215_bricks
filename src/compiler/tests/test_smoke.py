"""End-to-end: one building at a small budget through compile -> validate -> export.
Runs against whatever is in js/ (first the M1 baseline, later Gianfranco's current code) with no changes here."""

import csv
import json
import subprocess
import sys


def run(tmp_path, *args):
    return subprocess.run([sys.executable, "-m", "compiler.cli", "--data-dir", str(tmp_path), *args], capture_output=True, text=True)


def test_pipeline_writes_four_files_and_metrics(tmp_path):
    r = run(tmp_path, "pipeline", "--buildings", "washington", "--target", "300", "--run-id", "t")
    assert r.returncode == 0, r.stderr
    out = tmp_path / "outputs" / "t" / "washington"
    model = json.loads((out / "model.json").read_text())
    assert 150 <= len(model["bricks"]) <= 600, "piece count should land near the 300 target"

    v = json.loads((out / "validation.json").read_text())
    assert v["valid"] is True and v["score"] >= 80, v

    ldr = (out / "washington.ldr").read_text()
    assert ldr.count("\n") > 100 and " 1 " in ldr, "LDraw file should have one type-1 line per brick"
    rows = list(csv.reader((out / "washington-parts.csv").read_text().splitlines()))
    assert len(rows) > 2, "parts list should have a header and parts"

    metrics = (tmp_path / "outputs" / "t" / "metrics.csv").read_text().splitlines()
    assert metrics[0].startswith("building,") and any(line.startswith("washington,") for line in metrics)


def test_steps_can_run_separately(tmp_path):
    assert run(tmp_path, "compile", "--buildings", "giza", "--target", "200").returncode == 0
    assert run(tmp_path, "validate", "--buildings", "giza").returncode == 0
    assert run(tmp_path, "export", "--buildings", "giza").returncode == 0
    assert (tmp_path / "outputs" / "latest" / "giza" / "giza.ldr").exists()


def test_program_file_compiles(tmp_path):
    """The Milestone 3 path: an LLM-written program file goes through the same pipeline (format in js/ENCODING.md)."""
    r = run(tmp_path, "pipeline", "--program", "js/examples/stepped-tower.js", "--target", "400", "--run-id", "p")
    assert r.returncode == 0, r.stderr
    v = json.loads((tmp_path / "outputs" / "p" / "stepped-tower" / "validation.json").read_text())
    assert v["valid"] is True, v
    assert "BrickedUp" in (tmp_path / "outputs" / "p" / "stepped-tower" / "stepped-tower.ldr").read_text()
