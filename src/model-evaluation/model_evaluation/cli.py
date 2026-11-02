"""Command-line entrypoint for the model-evaluation container.

    model-evaluation evaluate --programs DIR --engine massing|studio --spec buildings.jsonl --target 1500 --out REPORT_DIR
        # DIR holds massing programs (*.js) and/or BrickSpec inputs (*.json); --reference-programs REF adds silhouette error
    model-evaluation evaluate --buildings cctv,giza ...        # the compiler's built-in program keys instead of files
    model-evaluation --data-dir D evaluate --dataset V --run-name R --split test   # pipeline: writes models/R/eval.json
    model-evaluation compare  --a REPORT_A --b REPORT_B [--c REPORT_C] [--labels a,b,c] --out DIR
    model-evaluation export-programs --buildings all --out DIR  # wrap built-in massing.js entries as program files

Each compile is limited by --compile-timeout SECONDS (default 120; 0 = none); a hung compile is killed with its
process group and counted as failed. evaluate writes REPORT_DIR/metrics.json, per_building.csv, report.md and PNG charts. --wandb logs the aggregate
and the table to W&B (project $WANDB_PROJECT or brickedup; WANDB_MODE defaults to offline, no key needed).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

BASELINE = ["cctv", "citic", "willis", "esb", "burj", "petronas", "shanghai", "taipei", "washington", "giza", "arc", "patneff"]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="model-evaluation", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-dir", default=None, help="shared data folder (dataset mode: default $DATA_DIR or ./data; "
                   "programs mode: compiler outputs, default REPORT_DIR/compiler-data)")
    sub = p.add_subparsers(dest="command", required=True)

    e = sub.add_parser("evaluate", help="compile programs and score them against a spec")
    g = e.add_mutually_exclusive_group(required=True)
    g.add_argument("--programs", help="folder of program files (*.js) and/or BrickSpec inputs (*.json), one building each; file name = key")
    g.add_argument("--buildings", help="comma-separated built-in keys known to the compiler, or 'all' (the 12 benchmark)")
    g.add_argument("--dataset", help="pipeline mode: training-data version V; evaluates models/<run-name>/predictions/<split>.jsonl")
    e.add_argument("--run-name", help="pipeline mode: model run name R (writes models/R/eval.json)")
    e.add_argument("--split", default="test", help="pipeline mode: split (default test)")
    e.add_argument("--reference", action="store_true", help="pipeline mode: evaluate the split's gold completions instead of predictions")
    e.add_argument("--limit", type=int, help="pipeline mode: first N examples only")
    e.add_argument("--engine", choices=["massing", "studio"], default="massing")
    e.add_argument("--spec", help="buildings.jsonl (PLAN.md format) with height_m and footprint_m per key")
    e.add_argument("--target", type=int, default=1500, help="piece budget (default 1500, the benchmark)")
    e.add_argument("--version", default=None, help="compiler --version (massing only; default: the compiler's default, 0)")
    e.add_argument("--out", help="report folder (required with --programs/--buildings)")
    e.add_argument("--label", help="name of this run in reports and comparisons (default: the --out folder name)")
    e.add_argument("--run-id", help="compiler run id (default eval-<timestamp>)")
    e.add_argument("--data-dir", default=argparse.SUPPRESS, help="same as the top-level --data-dir")
    e.add_argument("--wandb", action="store_true", help="also log to W&B (offline unless WANDB_MODE says otherwise)")
    e.add_argument("--no-charts", action="store_true")
    e.add_argument("--reference-programs", help="folder of reference programs (*.js / BrickSpec *.json) with the same keys; "
                   "their massing is the reference for the silhouette error")
    e.add_argument("--no-silhouette", action="store_true", help="pipeline mode: do not compile the gold completions "
                   "as silhouette references (faster)")
    e.add_argument("--notes", help="markdown file appended to report.md (caveats for this run)")
    e.add_argument("--compile-timeout", type=float, default=120, metavar="SECONDS",
                   help="per-compile limit (default 120 s; 0 = none): a compile that hangs is killed and that item "
                        "counts as failed (\"compile timeout after N s\"); evaluation continues")

    c = sub.add_parser("compare", help="side-by-side table and bar charts of 2-3 reports")
    c.add_argument("--a", required=True, help="report folder (or metrics.json) A, e.g. model 0")
    c.add_argument("--b", required=True, help="report folder B, e.g. fine-tuned")
    c.add_argument("--c", help="optional report folder C, e.g. Claude")
    c.add_argument("--labels", help="comma-separated labels (default: each report's label)")
    c.add_argument("--out", required=True)

    x = sub.add_parser("export-programs", help="write one program file per built-in massing.js building")
    x.add_argument("--buildings", default="all")
    x.add_argument("--out", required=True)
    return p


def export_programs(buildings: str, out: str) -> list[Path]:
    """Each file re-exports the compiler's own entry: `(api) => api.BUILDINGS[key]` (run.js passes massing.js
    as api). This turns model 0's hand-written programs into the same file form the LLM programs take."""
    keys = BASELINE + ["lowell"] if buildings == "all" else [k.strip() for k in buildings.split(",") if k.strip()]
    d = Path(out)
    d.mkdir(parents=True, exist_ok=True)
    files = []
    for k in keys:
        f = d / f"{k}.js"
        f.write_text(
            f"// Model-0 program for `{k}`: the hand-written entry in src/compiler/js/massing.js, as a program file.\n"
            f"// Written by `model-evaluation export-programs`.\n"
            f"module.exports = (api) => {{\n"
            f"  const entry = api.BUILDINGS[{k!r}];\n"
            f"  if (!entry) throw new Error('massing.js has no building {k}');\n"
            f"  return entry;\n"
            f"}};\n"
        )
        files.append(f)
    print(f"wrote {len(files)} program(s) to {d}")
    return files


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "evaluate":
        from .evaluate import evaluate
        if args.dataset:
            from .dataset import evaluate_dataset
            if not args.run_name:
                print("model-evaluation: --dataset needs --run-name", file=sys.stderr)
                return 2
            if args.wandb:
                os.environ.setdefault("WANDB_MODE", "offline")
            return evaluate_dataset(data_dir=args.data_dir or os.environ.get("DATA_DIR", "./data"), dataset=args.dataset,
                                    run_name=args.run_name, split=args.split, engine=args.engine, target=args.target,
                                    spec=args.spec, reference=args.reference, limit=args.limit, wandb=args.wandb,
                                    charts=not args.no_charts, silhouette=not args.no_silhouette,
                                    compile_timeout=args.compile_timeout)
        if not args.out:
            print("model-evaluation: evaluate needs --out REPORT_DIR", file=sys.stderr)
            return 2
        buildings = ",".join(BASELINE) if args.buildings == "all" else args.buildings
        if args.spec and not Path(args.spec).exists():
            print(f"model-evaluation: spec not found: {args.spec}", file=sys.stderr)
            return 2
        if args.wandb:
            os.environ.setdefault("WANDB_MODE", "offline")
        res = evaluate(programs=args.programs, buildings=buildings, engine=args.engine, spec_path=args.spec,
                       target=args.target, out=args.out, version=args.version, run_id=args.run_id,
                       data_dir=args.data_dir, label=args.label, wandb=args.wandb, charts=not args.no_charts, notes=args.notes,
                       reference_programs=args.reference_programs, compile_timeout=args.compile_timeout)
        return 0 if res["aggregate"]["n_compiled"] > 0 else 1
    if args.command == "compare":
        from .compare import compare
        reports = [r for r in (args.a, args.b, args.c) if r]
        for r in reports:
            mp = Path(r) / "metrics.json" if Path(r).is_dir() else Path(r)
            if not mp.exists():
                print(f"model-evaluation: no metrics.json at {r}", file=sys.stderr)
                return 2
        compare(reports, args.out, args.labels.split(",") if args.labels else None)
        return 0
    if args.command == "export-programs":
        export_programs(args.buildings, args.out)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
