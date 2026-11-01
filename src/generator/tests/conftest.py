import json
import subprocess
from pathlib import Path

import pytest

FIX = Path(__file__).parent / "fixtures"
OBELISK = FIX / "obelisk"


@pytest.fixture
def obelisk():
    """(spec path, [broken, short, fixed] program sources)."""
    return OBELISK / "spec.json", [(OBELISK / f).read_text() for f in ("v1_broken.js", "v2_short.js", "v3_fixed.js")]


def fake_studio_runner(pieces=420, valid=True, fail_first=0, calls=None):
    """Stands in for `compiler pipeline --engine studio`: writes the PLAN.md output files without running anything."""
    state = {"n": 0}

    def run(cmd, capture_output=True, text=True, timeout=None):
        state["n"] += 1
        if calls is not None:
            calls.append(cmd)
        arg = lambda k: cmd[cmd.index(k) + 1]
        program = Path(arg("--program"))
        if state["n"] <= fail_first:
            return subprocess.CompletedProcess(cmd, 1, "", f"{program}:3\nSyntaxError: Unexpected token '}}'\n    at wrapSafe (node:internal)\n")
        out = Path(arg("--data-dir")) / "outputs" / arg("--run-id") / program.stem
        out.mkdir(parents=True, exist_ok=True)
        (out / "validation.json").write_text(json.dumps({
            "valid": valid, "score": 92 if valid else 40, "collisions": 0, "floating": 0 if valid else 3,
            "disconnected": 0, "weak": 1, "errors": [] if valid else ["3 floating parts"], "warnings": [],
            "lively": {"depth": 0.4, "colours": 5}, "pieces": pieces}))
        (out / "model.json").write_text(json.dumps({"name": program.stem, "parts": []}))
        return subprocess.CompletedProcess(cmd, 0, "ok\n", "")

    return run
