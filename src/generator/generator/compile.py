"""Stage 4 (verify): run the compiler on a candidate program and read back what it wrote.

The compiler is a subprocess (`python -m compiler.cli pipeline --program FILE ...`), exactly the command the
api-service runs; the generator never imports the JavaScript. A program is code, so it runs in its own
process with a timeout. Outputs land under <data-dir>/outputs/<run-id>/<key>/ (model.json, validation.json,
<key>.ldr, <key>-parts.csv) and <data-dir>/outputs/<run-id>/metrics.csv.
"""

from __future__ import annotations

import json
import re
import subprocess
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path

PLATE_STUDS = 0.4    # one plate is 3.2 mm, one stud pitch 8 mm


@dataclass
class CompileResult:
    ok: bool                         # the compiler ran to the end (exit 0) and wrote validation.json
    returncode: int
    log: str                         # stdout + stderr, trimmed for the prompt by `feedback`
    out_dir: str = ""
    valid: bool = False
    score: float = 0.0
    pieces: int = 0
    errors: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    counts: dict = field(default_factory=dict)        # collisions, floating, disconnected, weak
    lively: dict | None = None                        # studio only
    size_m: dict | None = None                        # {width, depth, height} of the compiled model, metres
    scale: str | None = None
    seconds: float = 0.0

    def to_dict(self) -> dict:
        d = asdict(self)
        d["log"] = tail(self.log, 30)
        return d


def tail(text: str, n: int) -> str:
    lines = text.strip().splitlines()
    return "\n".join(lines[-n:])


def compiler_cmd(engine: str, program: Path, data_dir: Path, run_id: str, target: int, version: str = "0") -> list[str]:
    cmd = [sys.executable, "-m", "compiler.cli", "--data-dir", str(data_dir), "pipeline"]
    # The massing engine is the compiler's default; the flag is only sent for studio, so this works against the
    # M2 compiler (no --engine flag) and the M3 one (PLAN.md contract) alike.
    if engine != "massing":
        cmd += ["--engine", engine]
    return cmd + ["--program", str(program), "--target", str(target), "--version", version, "--run-id", run_id]


def run(engine: str, program: Path, data_dir: Path, run_id: str, target: int, timeout: float = 180.0,
        version: str = "0", runner=subprocess.run) -> CompileResult:
    import time
    key = program.stem
    cmd = compiler_cmd(engine, program, data_dir, run_id, target, version)
    t0 = time.monotonic()
    try:
        p = runner(cmd, capture_output=True, text=True, timeout=timeout)
        rc, log = p.returncode, (p.stdout or "") + (p.stderr or "")
    except subprocess.TimeoutExpired:
        return CompileResult(ok=False, returncode=-1, log=f"compiler timed out after {timeout:.0f} s (an infinite loop, "
                             "or a shape far too detailed for the piece budget?)", seconds=time.monotonic() - t0)
    out = Path(data_dir) / "outputs" / run_id / key
    res = read_outputs(engine, out)
    res.returncode, res.log, res.seconds = rc, log, time.monotonic() - t0
    res.ok = rc == 0 and (out / "validation.json").exists()
    return res


def read_outputs(engine: str, out: Path) -> CompileResult:
    res = CompileResult(ok=False, returncode=0, log="", out_dir=str(out))
    vf, mf = out / "validation.json", out / "model.json"
    if vf.exists():
        v = json.loads(vf.read_text())
        res.valid = bool(v.get("valid"))
        res.score = float(v.get("score") or 0)
        res.errors = list(v.get("errors") or [])
        res.warnings = list(v.get("warnings") or [])
        res.counts = {k: v.get(k, 0) for k in ("collisions", "floating", "disconnected", "weak")}
        res.lively = v.get("lively")
        if v.get("pieces") is not None:
            res.pieces = int(v["pieces"])
    if mf.exists():
        m = json.loads(mf.read_text())
        bricks = m.get("bricks") if isinstance(m.get("bricks"), list) else []
        if not res.pieces:
            res.pieces = len(bricks)
        opts = m.get("options") or {}
        res.scale = opts.get("scale")
        mps = opts.get("metersPerStud")
        if bricks and mps and all(k in bricks[0] for k in ("x", "z", "y", "w", "d", "h")):
            # massing: brick x/z/w/d in studs (w along x, d along z, already rotated), y/h in plates. Measured on
            # the bricks, not model.bounds, which is the padded grid.
            x0, x1 = min(b["x"] for b in bricks), max(b["x"] + b["w"] for b in bricks)
            z0, z1 = min(b["z"] for b in bricks), max(b["z"] + b["d"] for b in bricks)
            y1 = max(b["y"] + b["h"] for b in bricks)
            res.size_m = {"width": round((x1 - x0) * mps, 1), "depth": round((z1 - z0) * mps, 1),
                          "height": round(y1 * PLATE_STUDS * mps, 1)}
    return res


def clean_log(log: str, program: Path | None = None) -> str:
    """What the model needs from a crash: the message and the frames in its own file, not Node's internals.
    The program's absolute path becomes its file name."""
    keep = []
    for line in log.splitlines():
        if program is not None:
            line = line.replace(str(program), program.name)
        s = line.strip()
        if s.startswith("Node.js v") or s.startswith("wrote ") or re.match(r"^(compile|pipeline): \d+ building", s):
            continue
        if s.startswith("at ") and (program is None or program.name not in s):
            continue
        keep.append(line)
    return "\n".join(keep).strip()


def feedback(res: CompileResult, max_log_lines: int = 25, program: Path | None = None) -> str:
    """The compile result as the model reads it in the tool_result."""
    if not res.ok:
        return ("COMPILE FAILED (exit %d). The compiler's output:\n%s\n\n"
                "Fix the program and call submit_program again with the whole file."
                % (res.returncode, tail(clean_log(res.log, program), max_log_lines)))
    lines = [f"Compiled. valid={res.valid} score={res.score:.0f}/100 pieces={res.pieces} scale={res.scale}"]
    if res.size_m:
        lines.append(f"compiled size (m): {res.size_m['width']} wide x {res.size_m['depth']} deep x {res.size_m['height']} tall")
    lines.append("checker: " + ", ".join(f"{k}={v}" for k, v in res.counts.items()))
    if res.errors:
        lines.append("errors:\n- " + "\n- ".join(res.errors[:12]))
    if res.warnings:
        lines.append("warnings:\n- " + "\n- ".join(res.warnings[:8]))
    if res.lively:
        lines.append("liveliness: " + json.dumps(res.lively))
    return "\n".join(lines)
