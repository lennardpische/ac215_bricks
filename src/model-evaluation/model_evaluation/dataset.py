"""Pipeline mode: evaluate a trained model's programs on a split of the training dataset.

    model-evaluation --data-dir D evaluate --dataset V --run-name R --split test [--reference] [--spec FILE]

Reads (under D):
  processed/train/<V>/<split>.jsonl   {id, prompt, completion, meta: {building_key, ...}}  (PLAN.md, training data)
  models/<R>/predictions/<split>.jsonl {id, completion}  -- the model's program for each test prompt
      (the program text may also be in `program`, `prediction` or `output`; rows are matched to the split by id)
  buildings spec: --spec, else the newest raw/*/buildings/buildings.jsonl (workstream E), else no geometry.
Writes:
  models/<R>/eval/<split>/   programs/*.js, metrics.json, per_building.csv, report.md, charts
  models/<R>/eval.json       {validity_rate, n, valid, mean_score, ...}  -- read by the ml-workflow deploy gate

Predictions may be massing programs (JS) or BrickSpec JSON (docs/milestone3/structured/SPEC.md). A BrickSpec
completion is wrapped with the row's footprint and height (meta.footprint_m / meta.height_m / meta.name, else the
buildings spec entry for meta.building_key) into programs/<key>.json, which the compiler expands (--spec-input).
The split's gold completions are compiled too (eval/<split>/reference/) as the reference massing for the
silhouette error (skipped with --reference, where prediction = gold).

No predictions file -> exit 3 (the gate must not pass on nothing). `--reference` evaluates the split's own
completions instead (the compiler-filtered gold programs: a data sanity check / upper bound), marked
"predictions": "reference" in eval.json.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from .evaluate import evaluate
from .spec import find_spec, load_specs

PROGRAM_FIELDS = ("completion", "program", "prediction", "output", "text")


def read_jsonl(p: Path) -> list[dict]:
    rows = []
    for line in p.read_text().splitlines():
        line = line.strip()
        if line:
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                print(f"model-evaluation: {p}: skipped malformed line", file=sys.stderr)
    return rows


def find_buildings_spec(data_dir: Path) -> Path | None:
    raw = data_dir / "raw"
    latest = raw / "LATEST"
    if latest.exists():
        snap = latest.read_text().strip() if latest.is_file() else None
        cand = (raw / snap if snap else latest) / "buildings" / "buildings.jsonl"
        if cand.exists():
            return cand
    found = sorted(raw.glob("*/buildings/buildings.jsonl"))
    return found[-1] if found else None


def strip_fences(text: str) -> str:
    m = re.search(r"```(?:js|javascript)?\s*\n(.*?)```", text, re.S)
    return m.group(1) if m else text


def brickspec_text(text: str | None) -> str | None:
    """The JSON text if `text` is a BrickSpec completion (a JSON object, optionally fenced), else None."""
    if not isinstance(text, str):
        return None
    m = re.search(r"```(?:json)?\s*\n(.*?)```", text, re.S)
    t = (m.group(1) if m else text).strip()
    return t if t.startswith("{") and "module.exports" not in t else None


def brickspec_input(text: str, meta: dict, spec: dict | None, key: str) -> dict:
    """{name, city, height_m, footprint_m, spec} for the compiler's --spec-input. `spec` stays text when it is not
    valid JSON, so the compiler reports the parse error like any other schema error."""
    try:
        body = json.loads(text)
    except json.JSONDecodeError:
        body = text
    spec = spec or {}
    return {"name": meta.get("name") or spec.get("name") or key, "city": meta.get("city") or spec.get("city") or "",
            "height_m": meta.get("height_m") or spec.get("height_m"),
            "footprint_m": meta.get("footprint_m") or spec.get("footprint_m"), "spec": body}


def write_program(folder: Path, key: str, text: str | None, meta: dict, spec: dict | None) -> str:
    """Write one prediction as programs/<key>.js (massing JS) or <key>.json (BrickSpec input); returns the kind."""
    bs = brickspec_text(text)
    if bs is not None:
        (folder / f"{key}.json").write_text(json.dumps(brickspec_input(bs, meta, spec, key)))
        return "brickspec"
    (folder / f"{key}.js").write_text(strip_fences(text or "// no prediction for this example\nmodule.exports = {};\n"))
    return "program"


def safe_key(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", str(s)).strip("_") or "program"


def evaluate_dataset(*, data_dir: str, dataset: str, run_name: str, split: str = "test", engine: str = "massing",
                     target: int = 1500, spec: str | None = None, reference: bool = False, limit: int | None = None,
                     wandb: bool = False, charts: bool = True, silhouette: bool = True,
                     compile_timeout: float | None = 120) -> int:
    D = Path(data_dir)
    split_file = D / "processed" / "train" / dataset / f"{split}.jsonl"
    if not split_file.exists():
        print(f"model-evaluation: split not found: {split_file}", file=sys.stderr)
        return 2
    examples = read_jsonl(split_file)
    if limit:
        examples = examples[:limit]
    model_dir = D / "models" / run_name
    if reference:
        preds = {str(e.get("id")): e.get("completion") for e in examples}
        pred_source = "reference"
    else:
        pf = model_dir / "predictions" / f"{split}.jsonl"
        if not pf.exists():
            print(f"model-evaluation: no predictions at {pf}. The trained model must write one program per {split} "
                  f"prompt there ({{id, completion}} per line); or pass --reference to evaluate the gold programs.",
                  file=sys.stderr)
            return 3
        preds = {}
        for r in read_jsonl(pf):
            text = next((r[f] for f in PROGRAM_FIELDS if isinstance(r.get(f), str)), None)
            preds[str(r.get("id"))] = text
        pred_source = str(pf)

    out = model_dir / "eval" / split
    progs, refs = out / "programs", out / "reference"
    use_refs = silhouette and not reference
    for d in (progs, refs) if use_refs else (progs,):
        d.mkdir(parents=True, exist_ok=True)
        for old in [*d.glob("*.js"), *d.glob("*.json")]:
            old.unlink()
    spec_path = spec or find_buildings_spec(D)
    specs = load_specs(spec_path) if spec_path else []
    spec_keys, missing, used, kinds, extra = {}, 0, set(), {"program": 0, "brickspec": 0}, []
    for e in examples:
        eid = str(e.get("id"))
        meta = e.get("meta") or {}
        key = safe_key(meta.get("building_key") or eid)
        while key in used:  # several prompts per building: keep each (file name = compiler key)
            key = f"{key}_{len(used)}"
        used.add(key)
        text = preds.get(eid)
        if not text:
            missing += 1
            text = None
        bspec = find_spec(specs, meta.get("building_key") or key, meta.get("name"))
        kinds[write_program(progs, key, text, meta, bspec)] += 1
        if use_refs and isinstance(e.get("completion"), str) and e["completion"].strip():
            write_program(refs, key, e["completion"], meta, bspec)
        spec_keys[key] = meta.get("building_key") or key
        if not bspec and meta.get("footprint_m") and meta.get("height_m"):  # the row carries its own ground truth
            extra.append({"key": spec_keys[key], "name": meta.get("name") or spec_keys[key], "height_m": meta["height_m"],
                          "footprint_m": meta["footprint_m"]})

    res = evaluate(programs=str(progs), buildings=None, engine=engine, spec_path=str(spec_path) if spec_path else None,
                   target=target, out=str(out), run_id=f"eval-{safe_key(run_name)}-{split}", data_dir=str(D),
                   label=f"{run_name} ({split})", wandb=wandb, charts=charts, spec_keys=spec_keys,
                   reference_programs=str(refs) if use_refs else None, extra_specs=extra,
                   compile_timeout=compile_timeout)
    a = res["aggregate"]
    n, valid = a["n_programs"], sum(1 for r in res["per_building"] if r["valid"])
    summary = {
        "run_name": run_name, "dataset": dataset, "split": split, "engine": engine, "target": target,
        "predictions": pred_source, "missing_predictions": missing, "prediction_kinds": kinds,
        "n": n, "valid": valid, "validity_rate": a["validity_rate"],
        **{k: v for k, v in a.items() if k not in ("n_programs", "validity_rate")},
        "report": str(out / "report.md"), "spec": str(spec_path) if spec_path else ("dataset meta" if extra else None),
    }
    (model_dir / "eval.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"wrote {model_dir / 'eval.json'}: validity_rate {a['validity_rate']} ({valid}/{n}), predictions {pred_source}")
    return 0
