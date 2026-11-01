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


def safe_key(s: str) -> str:
    return re.sub(r"[^A-Za-z0-9_-]+", "_", str(s)).strip("_") or "program"


def evaluate_dataset(*, data_dir: str, dataset: str, run_name: str, split: str = "test", engine: str = "massing",
                     target: int = 1500, spec: str | None = None, reference: bool = False, limit: int | None = None,
                     wandb: bool = False, charts: bool = True) -> int:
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
    progs = out / "programs"
    progs.mkdir(parents=True, exist_ok=True)
    for old in progs.glob("*.js"):
        old.unlink()
    spec_keys, missing, used = {}, 0, set()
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
            text = "// no prediction for this example\nmodule.exports = {};\n"
        (progs / f"{key}.js").write_text(strip_fences(text))
        spec_keys[key] = meta.get("building_key") or key

    spec_path = spec or find_buildings_spec(D)
    res = evaluate(programs=str(progs), buildings=None, engine=engine, spec_path=str(spec_path) if spec_path else None,
                   target=target, out=str(out), run_id=f"eval-{safe_key(run_name)}-{split}", data_dir=str(D),
                   label=f"{run_name} ({split})", wandb=wandb, charts=charts, spec_keys=spec_keys)
    a = res["aggregate"]
    n, valid = a["n_programs"], sum(1 for r in res["per_building"] if r["valid"])
    summary = {
        "run_name": run_name, "dataset": dataset, "split": split, "engine": engine, "target": target,
        "predictions": pred_source, "missing_predictions": missing,
        "n": n, "valid": valid, "validity_rate": a["validity_rate"],
        **{k: v for k, v in a.items() if k not in ("n_programs", "validity_rate")},
        "report": str(out / "report.md"), "spec": str(spec_path) if spec_path else None,
    }
    (model_dir / "eval.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(f"wrote {model_dir / 'eval.json'}: validity_rate {a['validity_rate']} ({valid}/{n}), predictions {pred_source}")
    return 0
