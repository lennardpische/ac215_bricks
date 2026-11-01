"""Compile-and-validate filter: every example is compiled by the real BrickedUp compiler before inclusion.

Runs the same Node entry the `compiler` CLI wraps (src/compiler/compiler/cli.py just execs this):

    node src/compiler/js/run.js pipeline --program FILE --target 600 --run-id R --data-dir D

and reads D/outputs/R/<key>/validation.json (valid, score, ...) and metrics.csv (pieces). Calling node directly
skips one `uv run` start per program; the result is byte-identical to `compiler pipeline --program FILE`.
At most 4 compiler processes run at once (machine-safety rule in docs/milestone3/PLAN.md).
"""

from __future__ import annotations

import csv
import hashlib
import json
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, asdict
from pathlib import Path

MAX_WORKERS = 4


def default_compiler_js() -> Path:
    env = os.environ.get("BRICKEDUP_COMPILER_JS")
    if env:
        return Path(env)
    # src/model-training/data_builder/compile_filter.py -> src/compiler/js/run.js (repo layout);
    # /app/compiler/js/run.js inside the model-training image (see Dockerfile).
    here = Path(__file__).resolve()
    for cand in (here.parents[2] / "compiler" / "js" / "run.js", Path("/app/compiler/js/run.js")):
        if cand.exists():
            return cand
    return here.parents[2] / "compiler" / "js" / "run.js"


@dataclass
class CompileResult:
    key: str
    ok: bool                 # compiled without a JS error
    valid: bool
    score: int
    pieces: int
    errors: list
    seconds: float = 0.0
    dropped_cells: int = 0     # envelope cells the tiler could not support and dropped (model.json droppedCells)
    built_cells: int = 0       # plate cells covered by the placed parts

    @property
    def dropped_frac(self) -> float:
        tot = self.dropped_cells + self.built_cells
        return self.dropped_cells / tot if tot else 1.0

    def to_dict(self) -> dict:
        return asdict(self)


def compile_program(program: Path, work_dir: Path, target: int = 600, compiler_js: Path | None = None,
                    timeout: int = 180, keep_outputs: bool = False) -> CompileResult:
    """Compile one program file; returns validity, score and piece count. Never raises on a bad program."""
    import time

    compiler_js = compiler_js or default_compiler_js()
    key = program.stem
    run_id = f"f-{key}"
    t0 = time.time()
    try:
        proc = subprocess.run(["node", str(compiler_js), "pipeline", "--program", str(program.resolve()),
                               "--target", str(target), "--run-id", run_id, "--data-dir", str(work_dir)],
                              capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return CompileResult(key, False, False, 0, 0, [f"timeout after {timeout}s"], time.time() - t0)
    out = work_dir / "outputs" / run_id
    vfile = out / key / "validation.json"
    if proc.returncode != 0 or not vfile.exists():
        err = (proc.stderr or proc.stdout or "").strip().splitlines()
        msg = next((ln for ln in err if "Error" in ln or "error" in ln), err[-1] if err else "compiler failed")
        shutil.rmtree(out, ignore_errors=True)
        return CompileResult(key, False, False, 0, 0, [msg[:300]], time.time() - t0)
    v = json.loads(vfile.read_text())
    pieces = 0
    mfile = out / "metrics.csv"
    if mfile.exists():
        for row in csv.DictReader(mfile.open()):
            if row["building"] == key:
                pieces = int(row["pieces"])
    dropped = built = 0
    model_file = out / key / "model.json"
    if model_file.exists():
        model = json.loads(model_file.read_text())
        dropped = int(model.get("droppedCells") or 0)
        built = sum(int(b.get("w", 0)) * int(b.get("d", 0)) * int(b.get("h", 0)) for b in model.get("bricks", []))
    if not keep_outputs:
        shutil.rmtree(out, ignore_errors=True)
    return CompileResult(key, True, bool(v["valid"]), int(v["score"]), pieces, list(v.get("errors", [])), time.time() - t0,
                         dropped, built)


def program_hash(program: Path, target: int) -> str:
    """Cache key: the program text, the piece target and the compiler sources (so a compiler change re-runs)."""
    h = hashlib.sha256(program.read_bytes())
    h.update(f"|target={target}|key={program.stem}|".encode())
    js = default_compiler_js().parent
    for f in ("core.js", "massing.js", "run.js"):
        if (js / f).exists():
            h.update((js / f).read_bytes())
    return h.hexdigest()


def compile_many(programs: list[Path], work_dir: Path, target: int = 600, workers: int = MAX_WORKERS,
                 compiler_js: Path | None = None, progress=None, cache: Path | None = None) -> dict[str, CompileResult]:
    """Compile every program (at most MAX_WORKERS node processes at once). With `cache` (a jsonl file),
    programs whose text, target and compiler are unchanged reuse their earlier result."""
    workers = max(1, min(MAX_WORKERS, workers))
    work_dir.mkdir(parents=True, exist_ok=True)
    cached: dict[str, dict] = {}
    if cache and cache.exists():
        for line in cache.read_text().splitlines():
            if line.strip():
                d = json.loads(line)
                cached[d["hash"]] = d
    results: dict[str, CompileResult] = {}
    todo = []
    for p in programs:
        hsh = program_hash(p, target)
        if hsh in cached and "built_cells" in cached[hsh]:
            d = {k: v for k, v in cached[hsh].items() if k != "hash"}
            results[p.stem] = CompileResult(**d)
        else:
            todo.append((p, hsh))
    cf = cache.open("a") if cache else None
    try:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            futs = [(ex.submit(compile_program, p, work_dir, target, compiler_js), hsh) for p, hsh in todo]
            for k, (f, hsh) in enumerate(futs):
                r = f.result()
                results[r.key] = r
                if cf:
                    cf.write(json.dumps({"hash": hsh, **r.to_dict()}) + "\n")
                    cf.flush()
                if progress:
                    progress(k + 1, len(todo), r)
    finally:
        if cf:
            cf.close()
    return results


MAX_DROPPED_FRAC = 0.05


def keep(r: CompileResult, min_score: int = 80, max_dropped: float = MAX_DROPPED_FRAC) -> bool:
    """The inclusion rule: compiled, validator says valid, score >= min_score, and the brick model is faithful to
    the program: the tiler dropped at most `max_dropped` of the envelope cells. (The compiler silently drops cells
    it cannot support, e.g. a floating block, and still reports valid, so validity alone does not catch them.)"""
    return r.ok and r.valid and r.score >= min_score and r.dropped_frac <= max_dropped


def reject_reason(r: CompileResult, min_score: int = 80, max_dropped: float = MAX_DROPPED_FRAC) -> str:
    if not r.ok:
        return "compile_error"
    if not r.valid:
        return "invalid"
    if r.score < min_score:
        return f"score<{min_score}"
    if r.dropped_frac > max_dropped:
        return "dropped_cells"
    return "kept"
