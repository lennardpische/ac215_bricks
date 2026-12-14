"""POST /api/v1/predict: the three ways to get a brick model, all ending in `compiler pipeline`.

    catalogue  a key the compiler already knows        run id v1-<engine>-<key>-t<target>-v<version>   (cached)
    program    program source text posted by a user    run id v1-<engine>-p<sha12>-t<target>-v<version> (cached by content)
    generate   the LLM generator writes a program      run id v1-<engine>-g-<slug>-<rand8>              (never cached)
               engine=brickspec: the student agent writes BrickSpec JSON (best-of-N, repair, optional teacher), compiled
               with `--spec-input`; the response adds `brickspec` and a short `agent` block

Program source is code. It is size-checked here, written to $DATA_DIR/programs/api/<sha>/<key>.js and run only
through the compiler subprocess with the untrusted-run limits in runner.py (timeout, scrubbed env, heap and CPU
caps). Generated programs take the same path.
"""

import hashlib
import json
import logging
import re
import shutil
import subprocess
import uuid
from dataclasses import dataclass
from pathlib import Path

from . import catalog, observability as obs, outputs, runner, settings
from .schemas import PHOTO_EXT, AgentOptions, PredictRequest, decode_photo

log = logging.getLogger("brickedup.predict")


@dataclass
class PredictError(Exception):
    status: int
    detail: object
    outcome: str = "error"


def slug(text: str, fallback: str = "program") -> str:
    s = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:48].strip("-")
    return s or fallback


def check_program(source: str) -> bytes:
    data = source.encode("utf-8")
    limit = settings.program_max_bytes()
    if len(data) > limit:
        obs.PROGRAM_REJECTED.labels("too_large").inc()
        raise PredictError(413, f"program is {len(data)} bytes; the limit is {limit} (PROGRAM_MAX_BYTES)", "rejected")
    if "\x00" in source:
        obs.PROGRAM_REJECTED.labels("not_text").inc()
        raise PredictError(422, "program contains NUL bytes; send JavaScript source text", "rejected")
    return data


def generator_status() -> tuple[bool, str | None]:
    if not settings.generate_enabled():
        return False, "mode=generate is turned off on this deployment (set ENABLE_GENERATE=1; it calls a paid LLM)"
    if shutil.which(settings.generator_cmd()) is None:
        return False, f"the generator CLI `{settings.generator_cmd()}` is not installed in this image (workstream D, src/generator)"
    return True, None


def _engine_or_501(engine: str) -> None:
    if not runner.supports_engine(engine):
        raise PredictError(501, f"engine {engine!r} is not available in this build: {runner.unavailable_reason(engine)}", "unavailable")


def _run(req: PredictRequest, run_id: str, *, building: str | None = None, program: Path | None = None, spec_input: Path | None = None,
         bad_input_status: int = 422) -> runner.Result:
    try:
        result = runner.pipeline(run_id, req.engine, req.target, req.version, building=building, program=program, spec_input=spec_input,
                                 force=req.force)
    except runner.EngineUnavailable as e:
        raise PredictError(501, str(e), "unavailable") from e
    except runner.CompileError as e:
        status = 504 if e.timed_out else bad_input_status
        raise PredictError(status, {"error": str(e), "log": runner.redact(e.log)[-4000:]}, "invalid" if status == 422 else "error") from e
    if not result.cached:
        obs.COMPILE_SECONDS.labels(req.engine, req.mode).observe(result.seconds)
    return result


def catalogue(req: PredictRequest) -> runner.Result:
    _engine_or_501(req.engine)
    if req.building not in catalog.program_keys(req.engine):
        raise PredictError(404, f"unknown {req.engine} building {req.building!r}; see GET /api/v1/models", "rejected")
    run_id = f"v1-{req.engine}-{req.building}-t{req.target}-v{req.version}"
    outputs.building_dir(run_id, req.building)     # validates the id
    # A catalogue key failing to compile is our bug, not the caller's: 500.
    return _run(req, run_id, building=req.building, bad_input_status=500)


def write_program(source: str, key: str, data: bytes | None = None) -> Path:
    data = data if data is not None else source.encode("utf-8")
    digest = hashlib.sha256(data + key.encode()).hexdigest()
    path = settings.data_dir() / "programs" / "api" / digest[:16] / f"{key}.js"
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.is_file():
        path.write_bytes(data)
    return path


def program(req: PredictRequest) -> runner.Result:
    data = check_program(req.program)
    _engine_or_501(req.engine)
    key = slug(req.name or "program")
    path = write_program(req.program, key, data)
    digest = hashlib.sha256(data + key.encode()).hexdigest()[:12]
    run_id = f"v1-{req.engine}-p{digest}-t{req.target}-v{req.version}"
    return _run(req, run_id, program=path)


AGENT_KEYS = ("candidates_tried", "rounds", "student_samples", "best_score", "shape_iou", "silhouette_error", "winner", "escalated",
              "escalation_accepted", "stop_reason", "defects")


def agent_block(summary: dict) -> dict:
    return {k: summary.get(k) for k in AGENT_KEYS}


@dataclass
class Generated:
    """What the generator left behind, before the compile: the run id, its output folder and its process output."""
    run_id: str
    out: Path
    log: str


def run_generator(req: PredictRequest) -> Generated:
    """First half of mode=generate: the LLM generator (or the brickspec student agent) writes a program or spec."""
    ok, reason = generator_status()
    if not ok:
        raise PredictError(501, reason, "unavailable")
    _engine_or_501(req.engine)
    key = slug(req.name, "building")
    run_id = f"v1-{req.engine}-g-{key[:40]}-{uuid.uuid4().hex[:8]}"
    out = settings.data_dir() / "generated" / run_id
    out.mkdir(parents=True, exist_ok=True)
    cmd = [settings.generator_cmd(), "generate", "--name", req.name, "--engine", req.engine, "--out", str(out)]
    if req.spec is not None:
        spec = out / "spec.json"
        spec.write_text(json.dumps(req.spec))
        cmd += ["--spec", str(spec)]
    elif settings.generator_lookup():
        cmd += ["--lookup", settings.generator_lookup()]
    photo = None
    if req.photo is not None:
        kind, data = decode_photo(req.photo)
        photo = out / f"photo.{PHOTO_EXT[kind]}"
        photo.write_bytes(data)
        cmd += ["--photo", str(photo)]
    if settings.generator_model():
        cmd += ["--model", settings.generator_model()]
    fake = settings.generator_fake_script()
    if req.engine == "brickspec":
        # The Qwen server samples on CPU (src/model-deploy): one round of 4 samples is a minute or two, so by default
        # one repair round instead of two keeps a generation to a few minutes, well inside GENERATOR_TIMEOUT.
        a = req.agent or (AgentOptions(repair_rounds=1) if runner.brickspec_student() == "qwen-server" else AgentOptions())
        cmd += ["--client", "student", "--n", str(a.n), "--repair-rounds", str(a.repair_rounds), "--fallback", a.fallback,
                "--target", str(req.target), "--data-dir", str(settings.data_dir().resolve())]
        if fake:
            cmd += ["--student-fake", fake]
    elif fake:
        # GENERATOR_FAKE_SCRIPT: the generator's scripted model instead of the Claude API, for tests and CI (no key, no cost)
        cmd += ["--client", "fake", "--fake-script", fake]
    log.info("generator start", extra={"event": "generator_start", "run_id": run_id, "engine": req.engine, "photo": photo is not None})
    try:
        # The generator is our own code and needs its Claude credentials (a Vertex project and Google credentials,
        # or ANTHROPIC_API_KEY), so it gets the full environment. The program it writes does not: it is compiled
        # below through the untrusted path.
        p = runner.run_command(cmd, settings.generator_timeout(), untrusted=False)
    except subprocess.TimeoutExpired as e:
        raise PredictError(504, f"generator timed out after {e.timeout:.0f} s") from e
    finally:
        if photo is not None:
            photo.unlink(missing_ok=True)     # the visitor's photo is only for this run: never kept
    if p.returncode != 0:
        raise PredictError(502, {"error": f"generator exited with {p.returncode}", "log": (p.stdout + p.stderr)[-4000:]})
    return Generated(run_id, out, p.stdout + p.stderr)


def compile_generated(req: PredictRequest, gen: Generated) -> tuple[runner.Result, dict, str | None]:
    """Second half of mode=generate: compile what the generator wrote, through the untrusted path."""
    if req.engine == "brickspec":
        return _generated_spec(req, gen.run_id, gen.out, gen.log)
    programs = sorted(f for f in gen.out.glob("*.js"))
    if not programs:
        raise PredictError(502, {"error": "generator wrote no <key>.js program", "log": gen.log[-4000:]})
    prog = programs[0]
    source = prog.read_text()
    check_program(source)
    summaries = sorted(gen.out.glob("*.summary.json"))
    summary = json.loads(summaries[0].read_text()) if summaries else {}
    # A program the generator wrote that does not compile is an upstream failure: 502.
    return _run(req, gen.run_id, program=prog, bad_input_status=502), summary, source


def generate(req: PredictRequest) -> tuple[runner.Result, dict, str | None]:
    return compile_generated(req, run_generator(req))


def _generated_spec(req: PredictRequest, run_id: str, out: Path, gen_log: str) -> tuple[runner.Result, dict, None]:
    """The student agent wrote OUT/<key>.spec.json ({name, height_m, footprint_m, spec}); compile it like a program."""
    specs = sorted(out.glob("*.spec.json"))
    if not specs:
        raise PredictError(502, {"error": "the student agent wrote no <key>.spec.json", "log": gen_log[-4000:]})
    check_program(specs[0].read_text())        # same size / text limits as a posted program
    summaries = sorted(out.glob("*.summary.json"))
    summary = json.loads(summaries[0].read_text()) if summaries else {}
    return _run(req, run_id, spec_input=specs[0], bad_input_status=502), summary, None


def predict(req: PredictRequest) -> dict:
    generator_summary, source = None, None
    if req.mode == "catalogue":
        result = catalogue(req)
    elif req.mode == "program":
        result = program(req)
    else:
        result, generator_summary, source = generate(req)
    return respond(req, result, generator_summary, source)


def respond(req: PredictRequest, result: runner.Result, generator_summary: dict | None = None, source: str | None = None) -> dict:
    """The /predict response body for a finished build (also a job's `result`); records the prediction metrics."""
    s = outputs.summary(result.run_id, result.building)
    outputs.share(result.run_id, result.building)   # any replica can serve the files, and they outlive this pod
    val = s["validation"]
    obs.PREDICTIONS.labels(req.engine, req.mode, "cached" if result.cached else "ok" if val.get("valid") else "invalid").inc()
    if not result.cached:
        if val.get("score") is not None:
            obs.SCORE.labels(req.engine).observe(float(val["score"]))
        obs.PIECES.labels(req.engine).observe(s["pieces"])
    log.info("prediction", extra={"event": "prediction", "engine": req.engine, "mode": req.mode, "run_id": result.run_id, "key": result.building,
                                  "cached": result.cached, "pieces": s["pieces"], "score": val.get("score"), "valid": val.get("valid"),
                                  "target": req.target, "compile_seconds": round(result.seconds, 3)})
    return {
        "run_id": result.run_id, "key": result.building, "name": s["name"], "engine": req.engine, "mode": req.mode, "cached": result.cached,
        "pieces": s["pieces"], "score": val.get("score"), "valid": val.get("valid"), "scale": s["scale"], "colours": s["colours"],
        "dropped_cells": s["dropped_cells"], "target": s["target"], "lively": s.get("lively"), "validation": val, "files": s["files"],
        "compile_seconds": round(result.seconds, 3), "request_id": obs.request_id_var.get(), "generator": generator_summary,
        "program_source": source, "log": runner.redact(result.log)[-4000:] if result.log else None,
        "brickspec": (generator_summary or {}).get("brickspec") if req.engine == "brickspec" else None,
        "agent": agent_block(generator_summary or {}) if req.engine == "brickspec" else None,
    }
