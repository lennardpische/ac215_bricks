"""Engine 2 (--engine studio): Brick Studio programs through the same pipeline and the same output contract."""

import csv
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
STUDIO = HERE.parent / "studio"
REQUIRED = {"valid", "score", "collisions", "floating", "disconnected", "weak", "errors", "warnings", "lively", "pieces"}


def run(tmp_path, *args):
    return subprocess.run([sys.executable, "-m", "compiler.cli", "--data-dir", str(tmp_path), *args], capture_output=True, text=True)


def test_seeded_program_pipeline_writes_four_files_and_metrics(tmp_path):
    r = run(tmp_path, "pipeline", "--engine", "studio", "--buildings", "memorial-hall", "--run-id", "s")
    assert r.returncode == 0, r.stderr
    out = tmp_path / "outputs" / "s" / "memorial-hall"
    for f in ("model.json", "validation.json", "memorial-hall.ldr", "memorial-hall-parts.csv"):
        assert (out / f).exists(), f

    model = json.loads((out / "model.json").read_text())
    assert model["engine"] == "studio" and model["key"] == "memorial-hall"
    v = json.loads((out / "validation.json").read_text())
    assert REQUIRED <= v.keys(), REQUIRED - v.keys()
    assert v["valid"] is True and v["errors"] == [] and 0 <= v["score"] <= 100
    assert v["pieces"] == model["stats"]["pieces"] > 5000
    assert {"occ", "hero", "col6", "dep4", "props", "plants", "studs", "figs"} <= v["lively"].keys()

    ldr = (out / "memorial-hall.ldr").read_text()
    assert ldr.startswith("0 Memorial Hall") and ldr.count("\n1 ") > 5000
    rows = list(csv.reader((out / "memorial-hall-parts.csv").read_text().splitlines()))
    assert rows[0] == ["BrickLink ID", "Part", "Colour", "Quantity"] and len(rows) > 10

    m = list(csv.DictReader((tmp_path / "outputs" / "s" / "metrics.csv").read_text().splitlines()))
    assert list(m[0].keys())[-1] == "engine"
    assert m[0]["building"] == "memorial-hall" and m[0]["engine"] == "studio" and m[0]["valid"] == "true"


def test_program_file_and_massing_share_metrics_with_engine_column(tmp_path):
    r = run(tmp_path, "pipeline", "--engine", "studio", "--program", str(HERE / "fixtures" / "small-house.js"), "--run-id", "m")
    assert r.returncode == 0, r.stderr
    assert "target/version ignored" in r.stdout
    v = json.loads((tmp_path / "outputs" / "m" / "small-house" / "validation.json").read_text())
    assert v["valid"] is True and REQUIRED <= v.keys()
    assert run(tmp_path, "pipeline", "--buildings", "giza", "--target", "200", "--run-id", "m").returncode == 0
    rows = {row["building"]: row for row in csv.DictReader((tmp_path / "outputs" / "m" / "metrics.csv").read_text().splitlines())}
    assert rows["small-house"]["engine"] == "studio" and rows["giza"]["engine"] == "massing"
    assert rows["giza"]["scale"].startswith("1:") and rows["small-house"]["scale"] == ""


def test_steps_can_run_separately(tmp_path):
    prog = str(HERE / "fixtures" / "small-house.js")
    assert run(tmp_path, "compile", "--engine", "studio", "--program", prog).returncode == 0
    assert run(tmp_path, "validate", "--engine", "studio", "--buildings", "small-house").returncode == 0
    assert run(tmp_path, "export", "--engine", "studio", "--buildings", "small-house").returncode == 0
    assert (tmp_path / "outputs" / "latest" / "small-house" / "small-house.ldr").exists()


def test_broken_program_fails_with_the_compile_error(tmp_path):
    r = run(tmp_path, "pipeline", "--engine", "studio", "--program", str(HERE / "fixtures" / "broken-house.js"), "--run-id", "b")
    assert r.returncode != 0
    assert "design error" in r.stderr and "B.boxx is not a function" in r.stderr
    out = tmp_path / "outputs" / "b" / "broken-house"
    assert not (out / "model.json").exists()
    v = json.loads((out / "validation.json").read_text())
    assert REQUIRED <= v.keys() and v["valid"] is False and v["score"] == 0
    assert "B.boxx is not a function" in v["errors"][0]


def test_validate_without_model_json_says_so(tmp_path):
    r = run(tmp_path, "validate", "--engine", "studio", "--buildings", "memorial-hall")
    assert r.returncode != 0 and "model.json" in r.stderr and "compile" in r.stderr


def test_unknown_studio_program_lists_known_ones(tmp_path):
    r = run(tmp_path, "compile", "--engine", "studio", "--buildings", "nope")
    assert r.returncode != 0
    assert "unknown studio program" in r.stderr and "memorial-hall" in r.stderr


def test_program_without_design_is_rejected(tmp_path):
    bad = tmp_path / "nodesign.js"
    bad.write_text("module.exports = { key: 'x', title: 'X' };\n")
    r = run(tmp_path, "compile", "--engine", "studio", "--program", str(bad))
    assert r.returncode != 0 and "design(B, Math)" in r.stderr


def test_language_reference_and_api_list():
    text = (STUDIO / "LANGUAGE.md").read_text()
    assert "## Brick Studio design language" in text and "B.box(" in text
    api = json.loads((STUDIO / "api.json").read_text())
    names = {f["name"] for f in api["functions"]}
    assert {"B.base", "B.box", "B.gable", "B.window", "B.part"} <= names
    assert all(f["signature"].split("(")[0].endswith(f["name"]) for f in api["functions"])
