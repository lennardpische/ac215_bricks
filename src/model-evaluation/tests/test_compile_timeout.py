"""A compile that hangs is killed (with its whole process group) and counted as failed; evaluation continues."""

import json
import os
import sys
import time

import pytest

from model_evaluation.cli import main

# Stands in for `python -m compiler.cli`: spawns a grandchild (like the CLI's node process), records its pid, hangs.
HANG = """
import subprocess, sys, time
from pathlib import Path
child = subprocess.Popen([sys.executable, "-c", "import time; time.sleep(60)"])
Path({pidfile!r}).write_text(str(child.pid))
time.sleep(60)
"""


def _alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
    except ProcessLookupError:
        return False
    try:  # a zombie still answers kill(0); check it is not just waiting to be reaped
        r = os.waitpid(pid, os.WNOHANG)
        return r == (0, 0)
    except ChildProcessError:
        return True


@pytest.mark.skipif(os.name != "posix", reason="process-group kill is POSIX")
def test_hung_compile_is_killed_and_counted_failed(tmp_path, monkeypatch):
    pidfile = tmp_path / "grandchild.pid"
    script = tmp_path / "hang.py"
    script.write_text(HANG.format(pidfile=str(pidfile)))
    monkeypatch.setenv("COMPILER_CMD", f"{sys.executable} {script}")
    progs = tmp_path / "programs"
    progs.mkdir()
    (progs / "a.js").write_text("module.exports = () => ({});\n")
    (progs / "b.json").write_text(json.dumps({"name": "B", "height_m": 10, "footprint_m": [[0, 0], [1, 0], [1, 1]],
                                              "spec": {"tiers": [{"top_m": 10}]}}))
    out = tmp_path / "report"
    t0 = time.time()
    rc = main(["evaluate", "--programs", str(progs), "--target", "100", "--out", str(out), "--no-charts",
               "--compile-timeout", "1"])
    elapsed = time.time() - t0
    assert rc == 1  # nothing compiled
    assert elapsed < 20, elapsed  # two items at 1 s each, not 2 x 60 s
    m = json.loads((out / "metrics.json").read_text())
    rows = m["per_building"]
    assert [r["key"] for r in rows] == ["a", "b"]  # the second item still ran after the first timed out
    for r in rows:
        assert r["compiled"] is False and r["valid"] is False
        assert r["error"] == "compile timeout after 1 s"
    assert m["aggregate"]["validity_rate"] == 0.0 and m["aggregate"]["compile_rate"] == 0.0
    # the grandchild (node, in real runs) was killed with the group, not orphaned
    pid = int(pidfile.read_text())
    deadline = time.time() + 5
    while _alive(pid) and time.time() < deadline:
        time.sleep(0.1)
    assert not _alive(pid)


def test_compile_timeout_flag_default():
    from model_evaluation.cli import build_parser
    a = build_parser().parse_args(["evaluate", "--programs", "x", "--out", "y"])
    assert a.compile_timeout == 120
