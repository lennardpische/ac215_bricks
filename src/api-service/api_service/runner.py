"""Runs the compiler: the same `compiler pipeline` command `make pipeline` runs, as a subprocess.

The compiler is deterministic, so the run id is built from the inputs (app-<building>-t<target>-v<version> for
the M2 route; v1-... for /api/v1/predict, see predict.py) and doubles as a cache key: asking for the same
inputs again returns the files already on disk. A lock file per run id keeps two requests (or two uvicorn
workers) from writing the same folder at once.

Untrusted programs (source text a user posted, or a program the LLM generator wrote) run with:
  - a timeout (PROGRAM_TIMEOUT, default 60 s), then the process group is killed;
  - a scrubbed environment: only PATH, HOME, LANG, DATA_DIR and NODE_OPTIONS. No ANTHROPIC_API_KEY, no
    GOOGLE_* credentials, so the program cannot read the service's secrets from process.env;
  - NODE_OPTIONS=--max-old-space-size (V8 heap cap) and, on Linux/macOS, RLIMIT_CPU and RLIMIT_FSIZE.
That is NOT a sandbox: the program is a CommonJS module run by Node with the container's permissions, so it can
still read files the container can read, open network connections and spawn processes. The container (Cloud
Run's gVisor sandbox, a service account with no roles beyond what the app needs, no secrets on disk) is the
real boundary. See docs/API.md, "Security of submitted programs", and the M4 plan (isolated-vm or a separate
no-permission Cloud Run job).
"""

import contextlib
import fcntl
import functools
import importlib.util
import io
import os
import signal
import subprocess
import sys
import tempfile
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path

from compiler import cli

from . import outputs, settings


class CompileError(RuntimeError):
    def __init__(self, message: str, log: str, timed_out: bool = False):
        super().__init__(message)
        self.log = log
        self.timed_out = timed_out


class EngineUnavailable(RuntimeError):
    """The installed compiler does not support the asked-for engine (e.g. --engine studio before workstream A)."""


@dataclass
class Result:
    run_id: str
    building: str
    cached: bool
    log: str
    seconds: float = 0.0
    extra: dict = field(default_factory=dict)


def run_id_for(building: str, target: int, version: str) -> str:
    return f"app-{building}-t{target}-v{version}"


def command(building: str, target: int, version: str, run_id: str) -> list[str]:
    # `python -m compiler.cli` rather than the `compiler` script, so it works without the venv on PATH.
    return [sys.executable, "-m", "compiler.cli", "--data-dir", str(settings.data_dir()),
            "pipeline", "--buildings", building, "--target", str(target), "--version", version, "--run-id", run_id]


def supports_engine(engine: str) -> bool:
    """The compiler can build it (compiler_supports) and, for brickspec, the student agent has a model to sample."""
    return compiler_supports(engine) and (engine != "brickspec" or brickspec_student() is not None)


def brickspec_student() -> str | None:
    """Where the brickspec student agent samples from, or None. Without one, the compiler accepting --spec-input is
    not enough: the generator would fail on the first sample, so health must not report brickspec as available.
    `qwen-server`: QWEN_URL (src/model-deploy; the generator reads the same variable). `fake`: GENERATOR_FAKE_SCRIPT
    (tests, CI). `local`: torch + peft in this environment, so the generator can load the adapter itself (a laptop)."""
    if settings.qwen_url():
        return "qwen-server"
    if settings.generator_fake_script():
        return "fake"
    if importlib.util.find_spec("torch") and importlib.util.find_spec("peft"):
        return "local"
    return None


def unavailable_reason(engine: str) -> str:
    if compiler_supports(engine):
        return ("no Qwen student to sample from: set QWEN_URL to the model-deploy server (src/model-deploy), or install "
                "torch and src/model-training next to the generator")
    flag = "--spec-input (BrickSpec)" if engine == "brickspec" else f"--engine {engine} (workstream A's studio engine is not in this build)"
    return f"the installed compiler has no {flag}"


@functools.cache
def compiler_supports(engine: str) -> bool:
    """massing always; studio only if the installed compiler CLI accepts `--engine studio` (the M3 contract);
    brickspec (generate only: the student agent's BrickSpec, built as massing) if it accepts `--spec-input`."""
    if engine == "massing":
        return True
    probe = ["pipeline", "--spec-input", "probe.json"] if engine == "brickspec" else ["pipeline", "--engine", engine]
    try:
        with contextlib.redirect_stderr(io.StringIO()):    # argparse prints its usage on failure
            cli.build_parser().parse_args(probe + ["--run-id", "probe"])
        return True
    except SystemExit:
        return False


def redact(text: str) -> str:
    """Logs go back to API callers: replace this machine's paths with $DATA_DIR and <compiler>."""
    return text.replace(str(settings.data_dir().resolve()), "$DATA_DIR").replace(str(cli.JS_ENTRY.parent.parent), "<compiler>")


def v1_command(run_id: str, engine: str, target: int, version: str, *, building: str | None = None, program: Path | None = None,
               spec_input: Path | None = None) -> list[str]:
    # Absolute paths: untrusted runs start in the temp dir, where a relative DATA_DIR would point elsewhere.
    cmd = [sys.executable, "-m", "compiler.cli", "--data-dir", str(settings.data_dir().resolve()), "pipeline"]
    # --engine only for studio: with massing the command stays exactly the M2 one, so it also runs on the M2 CLI.
    # brickspec compiles as massing (js/spec.js expands the BrickSpec into a massing program).
    if engine not in ("massing", "brickspec"):
        cmd += ["--engine", engine]
    if spec_input is not None:
        cmd += ["--spec-input", str(spec_input.resolve())]
    else:
        cmd += ["--program", str(program.resolve())] if program is not None else ["--buildings", building]
    return cmd + ["--target", str(target), "--version", version, "--run-id", run_id]


def _sandbox_env() -> dict[str, str]:
    env = {k: os.environ[k] for k in ("PATH", "LANG", "LC_ALL", "TZ") if k in os.environ}
    env.update({"HOME": tempfile.gettempdir(), "DATA_DIR": str(settings.data_dir().resolve()), "NODE_OPTIONS": f"--max-old-space-size={settings.node_max_old_space()}",
                "PYTHONDONTWRITEBYTECODE": "1"})
    # The compiler package is imported by `python -m compiler.cli`; keep the venv's site-packages reachable.
    if "VIRTUAL_ENV" in os.environ:
        env["VIRTUAL_ENV"] = os.environ["VIRTUAL_ENV"]
    return env


# Applies the resource limits, then execs the real command. Done in a tiny exec'd Python rather than with
# Popen(preexec_fn=...), which is not safe in a threaded server (uvicorn runs sync endpoints in a threadpool).
_LIMITER = (
    "import os, resource, sys\n"
    "cpu = int(sys.argv[1])\n"
    "for lim, val in ((resource.RLIMIT_CPU, (cpu, cpu + 5)), (resource.RLIMIT_FSIZE, (200 * 2**20, 200 * 2**20))):\n"
    "    try: resource.setrlimit(lim, val)\n"
    "    except (ValueError, OSError): pass\n"
    "os.execv(sys.argv[2], sys.argv[2:])\n"
)


# A generate job (jobs.py) runs in a worker thread and must be able to kill the subprocess that thread is waiting
# on. It registers a callback here for its thread; run_command hands it each Popen it starts.
_thread = threading.local()


@contextlib.contextmanager
def on_process_start(callback):
    """While active, run_command calls callback(popen) in this thread for every subprocess it starts."""
    _thread.on_start = callback
    try:
        yield
    finally:
        _thread.on_start = None


def kill_group(p: subprocess.Popen) -> None:
    """Kill p and everything it started (every run_command child leads its own process group)."""
    try:
        os.killpg(p.pid, signal.SIGKILL)
    except (ProcessLookupError, PermissionError):
        with contextlib.suppress(ProcessLookupError):
            p.kill()


def run_command(cmd: list[str], timeout: float, untrusted: bool) -> subprocess.CompletedProcess:
    """Runs cmd and returns its output. Untrusted runs get the scrubbed env, rlimits and their own process group
    (start_new_session), so a timeout kills node as well as the python wrapper."""
    argv, kwargs = cmd, {}
    if untrusted:
        argv = [sys.executable, "-c", _LIMITER, str(int(timeout) + 5), *cmd]
        kwargs = {"env": _sandbox_env(), "cwd": tempfile.gettempdir()}
    p = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, start_new_session=True, **kwargs)
    callback = getattr(_thread, "on_start", None)
    if callback is not None:
        callback(p)
    try:
        out, err = p.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        kill_group(p)
        out, err = p.communicate()
        raise subprocess.TimeoutExpired(cmd, timeout, output=out, stderr=err) from None
    return subprocess.CompletedProcess(cmd, p.returncode, out, err)


def _locked_run(run_id: str, is_done, cmd: list[str], timeout: float, untrusted: bool, force: bool) -> tuple[bool, str, float]:
    """Takes the run's lock; returns (cached, log, seconds). Raises CompileError on failure or timeout."""
    run_dir = settings.outputs_dir() / run_id
    log_file = run_dir / "compiler.log"
    locks = settings.lock_dir()
    locks.mkdir(parents=True, exist_ok=True)
    with open(locks / f"{run_id}.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)    # released when the file closes
        if not force and is_done():
            return True, log_file.read_text() if log_file.is_file() else "", 0.0
        start = time.perf_counter()
        try:
            p = run_command(cmd, timeout, untrusted)
        except subprocess.TimeoutExpired as e:
            raise CompileError(f"compiler timed out after {e.timeout:.0f} s", str(e.output or "") + str(e.stderr or ""), timed_out=True) from e
        seconds = time.perf_counter() - start
        log = "$ compiler " + " ".join(cmd[3:]) + "\n" + p.stdout + p.stderr    # cmd[:3] is `python -m compiler.cli`
        run_dir.mkdir(parents=True, exist_ok=True)
        log_file.write_text(log)
        if p.returncode != 0:
            raise CompileError(f"compiler exited with {p.returncode}", log)
        return False, log, seconds


def generate(building: str, target: int, version: str = "0", force: bool = False) -> Result:
    """The M2 route (/api/generate): one catalogue building, massing engine."""
    run_id = run_id_for(building, target, version)
    outputs.building_dir(run_id, building)    # validates the ids
    cached, log, seconds = _locked_run(run_id, lambda: outputs.is_complete(run_id, building), command(building, target, version, run_id),
                                       settings.compiler_timeout(), untrusted=False, force=force)
    return Result(run_id, building, cached=cached, log=log, seconds=seconds)


def pipeline(run_id: str, engine: str, target: int, version: str, *, building: str | None = None, program: Path | None = None,
             spec_input: Path | None = None, force: bool = False) -> Result:
    """/api/v1/predict: a catalogue key (trusted) or a program file (untrusted) through either engine.

    The output key is whatever folder the compiler wrote under outputs/<run_id>/ (for a program file the
    compiler picks it: massing uses the file name, studio may use the module's `key`), so we look it up after.
    """
    if not compiler_supports(engine):
        raise EngineUnavailable(unavailable_reason(engine))
    untrusted = program is not None or spec_input is not None
    cmd = v1_command(run_id, engine, target, version, building=building, program=program, spec_input=spec_input)
    timeout = settings.program_timeout() if untrusted else settings.compiler_timeout()
    cached, log, seconds = _locked_run(run_id, lambda: outputs.complete_key(run_id) is not None, cmd, timeout, untrusted, force)
    key = outputs.complete_key(run_id)
    if key is None:
        raise CompileError("compiler finished but wrote no complete output folder", log)
    return Result(run_id, key, cached=cached, log=log, seconds=seconds)
