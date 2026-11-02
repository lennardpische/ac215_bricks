"""Benchmark one set of programs: compile each through the compiler CLI, then score validity and geometry."""

from __future__ import annotations

import csv
import json
import os
import re
import signal
import statistics
import subprocess
import sys
import time
from pathlib import Path

from . import geometry
from .spec import find_spec, load_specs, normalise

FIELDS = [
    "key", "name", "engine", "compiled", "valid", "score", "collisions", "floating", "disconnected", "weak",
    "pieces", "target", "piece_error_pct", "weak_per_1000", "colours", "scale", "meters_per_stud", "scale_source",
    "shape_iou", "shape_rotation_deg", "model_aspect", "spec_aspect", "aspect_error_pct", "abs_aspect_error_pct",
    "model_height_m", "spec_height_m", "height_error_pct", "abs_height_error_pct",
    "footprint_iou", "iou_rotation_deg", "model_ground_area_m2", "spec_footprint_area_m2", "area_error_pct",
    "has_spec", "compile_seconds", "error",
    # appended (shape-first evaluation, BrickSpec): readers of the older columns keep working
    "nonempty", "silhouette_error", "input_kind",
]

COMPILE_TIMEOUT_S = 120  # per compile; a hung compile is killed (with its process group) and counted as failed


def compiler_command() -> list[str]:
    """`$COMPILER_CMD` if set (e.g. "compiler"), else the installed path dependency via this interpreter."""
    env = os.environ.get("COMPILER_CMD")
    return env.split() if env else [sys.executable, "-m", "compiler.cli"]


def program_kind(path: str | Path) -> str:
    """'brickspec' for a BrickSpec input file (*.json: {name, height_m, footprint_m, spec}), else 'program'."""
    return "brickspec" if str(path).endswith(".json") else "program"


def program_key(path: str | Path) -> str:
    """Compiler key of a program file: the file name without .js / .spec.json / .json (as run.js registers it)."""
    name = Path(path).name
    for suf in (".spec.json", ".json", ".js"):
        if name.endswith(suf):
            return name[: -len(suf)]
    return Path(path).stem


def run_compiler(*, program: str | None, building: str | None, engine: str, target: int, version: str | None,
                 run_id: str, data_dir: Path, timeout: float | None = COMPILE_TIMEOUT_S) -> subprocess.CompletedProcess:
    """Run one `compiler pipeline`. Raises subprocess.TimeoutExpired after `timeout` s (None / <= 0: no limit),
    having killed the whole process group (the Python CLI's node child included), so nothing is left running."""
    cmd = compiler_command() + ["--data-dir", str(data_dir), "pipeline"]
    # PLAN.md: --engine defaults to massing. Only pass it when not massing, so this also runs against the
    # M2 compiler (which has no --engine flag) for model-0 baselines.
    if engine != "massing":
        cmd += ["--engine", engine]
    if program and program_kind(program) == "brickspec":
        cmd += ["--spec-input", program]
    else:
        cmd += ["--program", program] if program else ["--buildings", building]
    cmd += ["--target", str(target), "--run-id", run_id]
    if version is not None:
        cmd += ["--version", str(version)]
    return run_killable(cmd, timeout)


def run_killable(cmd: list[str], timeout: float | None) -> subprocess.CompletedProcess:
    """subprocess.run with a timeout that kills the child's whole process group (its own session), not just the
    direct child: `python -m compiler.cli` runs node underneath, which subprocess.run(timeout=) would orphan."""
    timeout = timeout if timeout and timeout > 0 else None
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                          start_new_session=(os.name == "posix")) as proc:
        try:
            out, err = proc.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_group(proc)
            proc.communicate()
            raise
        except BaseException:
            _kill_group(proc)
            raise
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def _kill_group(proc: subprocess.Popen) -> None:
    try:
        if os.name == "posix":
            os.killpg(proc.pid, signal.SIGKILL)
        else:
            proc.kill()
    except (ProcessLookupError, PermissionError):
        proc.kill()


def compiler_error(text: str) -> str | None:
    """The compiler's last error, with its indented detail lines (BrickSpec lists every schema error), <= 300 chars."""
    lines = [l for l in (text or "").strip().splitlines() if l.strip()]
    if not lines:
        return None
    start = max((i for i, l in enumerate(lines) if l.startswith("compiler:")), default=len(lines) - 1)
    return " | ".join(l.strip() for l in lines[start:])[:300]


def pct_error(model: float | None, ref: float | None) -> float | None:
    if model is None or not ref:
        return None
    return (model - ref) / ref * 100.0


def _r(v, n=2):
    return None if v is None else round(float(v), n)


def building_metrics(key: str, model: dict | None, validation: dict | None, spec: dict | None, target: int, engine: str) -> dict:
    row = {f: None for f in FIELDS}
    row.update(key=key, engine=engine, target=target, has_spec=spec is not None, compiled=model is not None)
    if spec:
        row["spec_height_m"] = spec.get("height_m")
        area = spec.get("footprint_area_m2")
        polys = geometry.as_polygons(spec.get("footprint_m"))
        if polys and not area:
            area = sum(geometry.polygon_area(p) for p in polys)
        row["spec_footprint_area_m2"] = _r(area, 1)
    if model is None:
        row["valid"] = False
        row["nonempty"] = False
        return row
    v = validation or {}
    studio = geometry.is_studio(model) or engine == "studio"
    pieces = v.get("pieces") or (model.get("stats") or {}).get("pieces") or len(model.get("bricks") or model.get("parts") or [])
    weak = v.get("weak")
    nonempty = bool(pieces) and pieces > 0
    row.update(
        name=re.sub(r"\s+1:\d+\s*$", "", model.get("name") or model.get("title") or key),
        # the validator passes an EMPTY model (0 pieces, score 100); an empty model is not a valid building
        valid=bool(v.get("valid", False)) and nonempty, nonempty=nonempty, score=v.get("score"),
        collisions=v.get("collisions"), floating=v.get("floating"), disconnected=v.get("disconnected"), weak=weak,
        pieces=pieces,
        # the piece budget is a massing-compiler input; studio designs are not built to a target
        target=None if studio else target,
        piece_error_pct=None if studio else _r(pct_error(pieces, target)),
        weak_per_1000=_r(weak / pieces * 1000) if (weak is not None and pieces) else None,
        colours=geometry.colours(model),
        scale=(model.get("options") or {}).get("scale"),
    )
    g = geometry.model_geometry(model)
    row["meters_per_stud"] = _r(g["meters_per_stud"], 4)
    row["scale_source"] = g["scale_source"]
    if studio and g["meters_per_stud"]:
        row["scale"] = f"1 stud = {g['meters_per_stud']:g} m (stated)"
    row["model_height_m"] = _r(g["height_m"], 1)
    row["model_ground_area_m2"] = _r(g["ground_area_m2"], 1)
    row["model_aspect"] = _r(g["aspect"], 3)
    if not spec:
        return row
    fp = spec.get("footprint_m")
    sa = geometry.spec_aspect(spec.get("height_m"), fp)
    row["spec_aspect"] = _r(sa, 3)
    ae = pct_error(g["aspect"], sa)
    row["aspect_error_pct"] = _r(ae)
    row["abs_aspect_error_pct"] = _r(abs(ae)) if ae is not None else None
    if fp:
        si = geometry.shape_iou(g["building_cells"], fp)
        row["shape_iou"] = _r(si["iou"], 3)
        row["shape_rotation_deg"] = si["rotation_deg"]
    if g["meters_per_stud"]:  # absolute metrics only with a known (or stated) scale
        he = pct_error(g["height_m"], spec.get("height_m"))
        row["height_error_pct"] = _r(he)
        row["abs_height_error_pct"] = _r(abs(he)) if he is not None else None
        if g["ground_cells"]:
            row["area_error_pct"] = _r(pct_error(g["ground_area_m2"], row["spec_footprint_area_m2"]))
            if fp:
                fi = geometry.footprint_iou(g["ground_cells"], fp, g["meters_per_stud"])
                row["footprint_iou"] = _r(fi["iou"], 3)
                row["iou_rotation_deg"] = fi["rotation_deg"]
    return row


def _vals(rows, k):
    return [r[k] for r in rows if r.get(k) is not None]


def aggregate(rows: list[dict]) -> dict:
    n = len(rows)
    compiled = [r for r in rows if r["compiled"]]
    mean = lambda xs: round(statistics.fmean(xs), 3) if xs else None  # noqa: E731
    med = lambda xs: round(statistics.median(xs), 3) if xs else None  # noqa: E731
    return {
        "n_programs": n,
        "n_compiled": len(compiled),
        "n_with_spec": sum(1 for r in rows if r["has_spec"]),
        "compile_rate": round(len(compiled) / n, 4) if n else None,
        "validity_rate": round(sum(1 for r in rows if r["valid"]) / n, 4) if n else None,  # valid AND non-empty
        "nonempty_rate": round(sum(1 for r in rows if r.get("nonempty")) / n, 4) if n else None,
        "mean_score": mean(_vals(compiled, "score")),
        "mean_pieces": mean(_vals(compiled, "pieces")),
        "mean_abs_piece_error_pct": mean([abs(x) for x in _vals(compiled, "piece_error_pct")]),
        "mean_weak_per_1000": mean(_vals(compiled, "weak_per_1000")),
        "mean_colours": mean(_vals(compiled, "colours")),
        "total_collisions": sum(_vals(compiled, "collisions")),
        "total_floating": sum(_vals(compiled, "floating")),
        "total_weak": sum(_vals(compiled, "weak")),
        "median_abs_height_error_pct": med(_vals(rows, "abs_height_error_pct")),
        "mean_abs_height_error_pct": mean(_vals(rows, "abs_height_error_pct")),
        "mean_shape_iou": mean(_vals(rows, "shape_iou")),
        "median_shape_iou": med(_vals(rows, "shape_iou")),
        "median_abs_aspect_error_pct": med(_vals(rows, "abs_aspect_error_pct")),
        "mean_silhouette_error": mean(_vals(rows, "silhouette_error")),
        "median_silhouette_error": med(_vals(rows, "silhouette_error")),
        "n_with_reference": sum(1 for r in rows if r.get("silhouette_error") is not None),
        "mean_abs_aspect_error_pct": mean(_vals(rows, "abs_aspect_error_pct")),
        "n_with_scale": sum(1 for r in rows if r.get("meters_per_stud")),
        "mean_footprint_iou": mean(_vals(rows, "footprint_iou")),
        "median_footprint_iou": med(_vals(rows, "footprint_iou")),
    }


def evaluate(*, programs: str | None, buildings: str | None, engine: str, spec_path: str | None, target: int,
             out: str, version: str | None = None, run_id: str | None = None, data_dir: str | None = None,
             label: str | None = None, wandb: bool = False, charts: bool = True, notes: str | None = None,
             spec_keys: dict[str, str] | None = None, reference_programs: str | None = None,
             reference_profiles: dict[str, list[float]] | None = None, extra_specs: list[dict] | None = None,
             compile_timeout: float | None = COMPILE_TIMEOUT_S) -> dict:
    """Compile and score every program. A folder may hold massing programs (*.js) and BrickSpec inputs (*.json,
    {name, height_m, footprint_m, spec}; expanded by the compiler's js/spec.js). Silhouette error needs a reference
    massing per key: `reference_programs` (a folder with the same keys, compiled once) or `reference_profiles`.
    `extra_specs` adds ground-truth entries (e.g. footprint/height carried in dataset rows) after the spec file's.
    `compile_timeout` (s, default 120; None/0 = no limit): a compile that runs longer is killed and the item counts as
    not compiled / not valid, with error "compile timeout after N s"; evaluation goes on with the next item."""
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    data = Path(data_dir) if data_dir else out_dir / "compiler-data"
    run_id = run_id or f"eval-{int(time.time())}"
    specs = load_specs(spec_path) + [normalise(e) for e in (extra_specs or [])]  # file entries win on a key clash

    jobs: list[tuple[str, str | None, str | None]] = []  # (key, program, building)
    if programs:
        files = sorted(p for p in Path(programs).iterdir() if p.suffix in (".js", ".json"))
        if not files:
            raise SystemExit(f"model-evaluation: no .js programs or .json BrickSpec inputs in {programs}")
        jobs = [(program_key(f), str(f.resolve()), None) for f in files]
    elif buildings:
        jobs = [(k.strip(), None, k.strip()) for k in buildings.split(",") if k.strip()]
    else:
        raise SystemExit("model-evaluation: give --programs DIR or --buildings k1,k2")

    ref_profiles = dict(reference_profiles or {})
    if reference_programs:
        ref_profiles.update(compile_profiles(reference_programs, engine=engine, target=target, version=version,
                                             run_id=f"{run_id}-ref", data_dir=data, timeout=compile_timeout))
    rows = []
    for key, program, building in jobs:
        t0 = time.time()
        err = None
        model = validation = None
        bdir = data / "outputs" / run_id / key
        for stale in ("model.json", "validation.json"):  # a fixed run id (pipeline mode) must not reuse old outputs
            (bdir / stale).unlink(missing_ok=True)
        try:
            r = run_compiler(program=program, building=building, engine=engine, target=target, version=version,
                             run_id=run_id, data_dir=data, timeout=compile_timeout)
            if r.returncode != 0:
                err = compiler_error(r.stderr or r.stdout) or f"exit {r.returncode}"
        except subprocess.TimeoutExpired:
            err = f"compile timeout after {compile_timeout:g} s"
        timed_out = err is not None and err.startswith("compile timeout")
        if not timed_out and (bdir / "model.json").exists():
            model = json.loads((bdir / "model.json").read_text())
        if not timed_out and (bdir / "validation.json").exists():
            validation = json.loads((bdir / "validation.json").read_text())
        name = re.sub(r"\s+1:\d+\s*$", "", model.get("name", "")) if model else None
        spec = find_spec(specs, (spec_keys or {}).get(key, key), name)
        row = building_metrics(key, model, validation, spec, target, engine)
        row["input_kind"] = program_kind(program) if program else "builtin"
        if model is not None and key in ref_profiles:
            row["silhouette_error"] = _r(geometry.silhouette_error(geometry.silhouette_profile(model), ref_profiles[key]), 4)
        row["compile_seconds"] = round(time.time() - t0, 2)
        row["error"] = err or ("; ".join((validation or {}).get("errors", [])) or None)
        if spec and not row["name"]:
            row["name"] = spec.get("name")
        rows.append(row)
        status = "ok" if row["compiled"] else "FAILED"
        print(f"  {key}: {status} shape_iou={row['shape_iou']} aspect_err={row['aspect_error_pct']}% "
              f"silhouette_err={row['silhouette_error']} valid={row['valid']} score={row['score']} pieces={row['pieces']} "
              f"height_err={row['height_error_pct']}%", flush=True)

    agg = aggregate(rows)
    meta = {
        "label": label or out_dir.name, "engine": engine, "target": target, "version": version,
        "programs": programs, "buildings": buildings, "spec": spec_path, "run_id": run_id,
        "compiler_data_dir": str(data), "created": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
    }
    result = {"meta": meta, "aggregate": agg, "per_building": rows}
    (out_dir / "metrics.json").write_text(json.dumps(result, indent=2) + "\n")
    with open(out_dir / "per_building.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDS)
        w.writeheader()
        for r in rows:
            w.writerow({k: ("" if r[k] is None else r[k]) for k in FIELDS})
    chart_files = []
    if charts:
        from .charts import report_charts
        chart_files = report_charts(rows, out_dir, meta["label"])
    from .report import write_report
    write_report(result, out_dir / "report.md", chart_files, Path(notes).read_text() if notes else None)
    if wandb:
        log_wandb(result)
    print(f"wrote {out_dir}/metrics.json, per_building.csv, report.md" + (f", {len(chart_files)} chart(s)" if chart_files else ""))
    return result


def compile_profiles(folder: str | Path, *, engine: str, target: int, version: str | None, run_id: str,
                     data_dir: Path, timeout: float | None = COMPILE_TIMEOUT_S) -> dict[str, list[float]]:
    """Compile every program / BrickSpec input in `folder` and return {key: silhouette profile} (reference massings)."""
    out = {}
    for f in sorted(p for p in Path(folder).iterdir() if p.suffix in (".js", ".json")):
        key = program_key(f)
        try:
            run_compiler(program=str(f.resolve()), building=None, engine=engine, target=target, version=version,
                         run_id=run_id, data_dir=data_dir, timeout=timeout)
        except subprocess.TimeoutExpired:
            print(f"  reference {key}: compile timeout after {timeout:g} s (no silhouette reference)", flush=True)
            continue
        mp = data_dir / "outputs" / run_id / key / "model.json"
        if mp.exists():
            prof = geometry.silhouette_profile(json.loads(mp.read_text()))
            if prof:
                out[key] = prof
    return out


def log_wandb(result: dict) -> None:
    """Optional. WANDB_MODE defaults to offline here, so this never needs a key; `wandb sync` uploads later."""
    try:
        import wandb  # type: ignore
    except ImportError:
        print("model-evaluation: wandb not installed (uv sync --extra wandb); skipping W&B logging", file=sys.stderr)
        return
    os.environ.setdefault("WANDB_MODE", "offline")
    m = result["meta"]
    run = wandb.init(project=os.environ.get("WANDB_PROJECT", "brickedup"), job_type="evaluate",
                     name=f"eval-{m['label']}", config=m)
    run.log({f"eval/{k}": v for k, v in result["aggregate"].items() if isinstance(v, (int, float))})
    cols = list(result["per_building"][0].keys()) if result["per_building"] else []
    run.log({"eval/per_building": wandb.Table(columns=cols, data=[[r[c] for c in cols] for r in result["per_building"]])})
    run.finish()
