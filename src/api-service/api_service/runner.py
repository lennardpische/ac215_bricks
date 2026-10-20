"""Runs the compiler for one building: the same `compiler pipeline` command `make pipeline` runs.

The compiler is deterministic, so the run id is built from the inputs (app-<building>-t<target>-v<version>)
and doubles as a cache key: asking for the same building at the same budget again returns the files already on
disk. A lock file per run id keeps two requests (or two uvicorn workers) from writing the same folder at once.
"""

import fcntl
import subprocess
import sys
from dataclasses import dataclass

from . import outputs, settings


class CompileError(RuntimeError):
    def __init__(self, message: str, log: str):
        super().__init__(message)
        self.log = log


@dataclass
class Result:
    run_id: str
    building: str
    cached: bool
    log: str


def run_id_for(building: str, target: int, version: str) -> str:
    return f"app-{building}-t{target}-v{version}"


def command(building: str, target: int, version: str, run_id: str) -> list[str]:
    # `python -m compiler.cli` rather than the `compiler` script, so it works without the venv on PATH.
    return [sys.executable, "-m", "compiler.cli", "--data-dir", str(settings.data_dir()),
            "pipeline", "--buildings", building, "--target", str(target), "--version", version, "--run-id", run_id]


def generate(building: str, target: int, version: str = "0", force: bool = False) -> Result:
    run_id = run_id_for(building, target, version)
    run_dir = outputs.building_dir(run_id, building).parent
    log_file = run_dir / "compiler.log"
    locks = settings.outputs_dir() / ".locks"
    locks.mkdir(parents=True, exist_ok=True)

    with open(locks / f"{run_id}.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)    # released when the file closes
        if not force and outputs.is_complete(run_id, building):
            return Result(run_id, building, cached=True, log=log_file.read_text() if log_file.is_file() else "")

        cmd = command(building, target, version, run_id)
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=settings.compiler_timeout())
        except subprocess.TimeoutExpired as e:
            raise CompileError(f"compiler timed out after {e.timeout:.0f} s", str(e.stdout or "")) from e
        log = "$ compiler " + " ".join(cmd[3:]) + "\n" + p.stdout + p.stderr    # cmd[:3] is `python -m compiler.cli`
        run_dir.mkdir(parents=True, exist_ok=True)
        log_file.write_text(log)
        if p.returncode != 0:
            raise CompileError(f"compiler exited with {p.returncode}", log)
        return Result(run_id, building, cached=False, log=log)
