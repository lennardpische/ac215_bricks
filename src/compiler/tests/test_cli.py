"""Argument handling: bad input exits non-zero with a message a teammate can act on."""

import subprocess
import sys


def run(tmp_path, *args):
    return subprocess.run([sys.executable, "-m", "compiler.cli", "--data-dir", str(tmp_path), *args], capture_output=True, text=True)


def test_no_command_is_an_error(tmp_path):
    assert run(tmp_path).returncode != 0


def test_unknown_building_lists_known_ones(tmp_path):
    r = run(tmp_path, "compile", "--buildings", "nope")
    assert r.returncode != 0
    assert "unknown building" in r.stderr and "cctv" in r.stderr


def test_validate_without_model_json_says_so(tmp_path):
    r = run(tmp_path, "validate", "--buildings", "cctv")
    assert r.returncode != 0
    assert "model.json" in r.stderr and "compile" in r.stderr


def test_missing_program_file(tmp_path):
    r = run(tmp_path, "compile", "--program", str(tmp_path / "nothing.js"))
    assert r.returncode != 0 and "not found" in r.stderr
