"""Command-line entrypoint for the compiler container.

    compiler compile  --buildings all|cctv,giza [--target 1500] [--version 0] [--run-id latest]
    compiler compile  --program /data/programs/x.js ...
    compiler validate --buildings ...
    compiler export   --buildings ...
    compiler pipeline --buildings ...          # compile + validate + export + metrics.csv
    compiler pipeline --engine studio --buildings memorial-hall   # engine 2: Brick Studio (studio/programs/<key>.js)
    compiler pipeline --spec-input esb.json [--target 600] --run-id R   # BrickSpec v1 + real footprint (js/spec.js)
    compiler pipeline --engine studio --spec-input esb.json --run-id R  # the same BrickSpec built by Brick Studio (js/spec_studio.js)

Files land under $DATA_DIR/outputs/<run-id>/<building>/ (model.json, validation.json, <b>.ldr, <b>-parts.csv)
and $DATA_DIR/outputs/<run-id>/metrics.csv.

The Python does no compiling. The course requires a uv-managed Python project per container; the compiler is
JavaScript (js/core.js, js/massing.js). This file parses arguments, resolves $DATA_DIR, runs `node js/run.js`
and passes its exit code through, so `make run` stops on the first failing stage.

--engine massing (default) is the Milestone 1/2 compiler, unchanged. --engine studio runs the vendored Brick Studio
engine (studio/engine/) on a studio program (studio/LANGUAGE.md); --target and --version are accepted but ignored
for studio, because a studio design sets its own scale and base size.
"""

import argparse
import os
import shutil
import subprocess
import sys
from pathlib import Path

JS_ENTRY = Path(__file__).resolve().parent.parent / "js" / "run.js"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="compiler", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", default=os.environ.get("DATA_DIR", "./data"), help="root of the shared data folder (default: $DATA_DIR or ./data)")
    sub = parser.add_subparsers(dest="command", required=True)

    def common(p: argparse.ArgumentParser, allow_program: bool) -> None:
        g = p.add_mutually_exclusive_group()
        g.add_argument("--buildings", "--building", dest="buildings", default="all", help="comma-separated building keys, or 'all' (the 12 baseline buildings)")
        if allow_program:
            g.add_argument("--program", help="path to a massing program file (see js/ENCODING.md); registered under its file name")
            g.add_argument("--spec-input", help="BrickSpec input JSON {name, height_m, footprint_m, spec} (docs/milestone3/structured/SPEC.md), "
                                                "expanded by js/spec.js into a massing program; key = file name without .spec.json/.json")
        p.add_argument("--run-id", default=os.environ.get("RUN_ID", "latest"), help="subfolder of outputs/ (default: $RUN_ID or 'latest')")
        p.add_argument("--engine", choices=["massing", "studio"], default="massing",
                       help="massing (default; M1/M2 massing compiler) or studio (Brick Studio design language; --target/--version ignored)")

    p = sub.add_parser("compile", help="massing program -> model.json")
    common(p, allow_program=True)
    p.add_argument("--target", type=int, default=1500, help="piece budget (default 1500, the benchmark)")
    p.add_argument("--version", default="0", help="compiler version flag passed to massing.js (default 0 = Milestone 1 baseline)")

    p = sub.add_parser("validate", help="model.json -> validation.json")
    common(p, allow_program=False)

    p = sub.add_parser("export", help="model.json -> .ldr + parts .csv, and metrics.csv for the run")
    common(p, allow_program=False)

    p = sub.add_parser("pipeline", help="compile + validate + export")
    common(p, allow_program=True)
    p.add_argument("--target", type=int, default=1500)
    p.add_argument("--version", default="0")
    return parser


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    node = shutil.which("node")
    if node is None:
        print("compiler: `node` not found on PATH; the compiler is JavaScript and needs Node 18+", file=sys.stderr)
        return 1

    cmd = [node, str(JS_ENTRY), args.command, "--run-id", args.run_id, "--data-dir", args.data_dir]
    if getattr(args, "spec_input", None):
        # --engine massing: js/spec.js expands it into a massing program; --engine studio: js/spec_studio.js converts it
        # into a Brick Studio design program (docs/milestone3/studio-conv/README.md)
        cmd += ["--spec-input", args.spec_input]
    elif getattr(args, "program", None):
        cmd += ["--program", args.program]
    else:
        cmd += ["--buildings", args.buildings]
    if hasattr(args, "target"):
        cmd += ["--target", str(args.target), "--version", str(args.version)]
    if args.engine != "massing":
        cmd += ["--engine", args.engine]
    return subprocess.run(cmd).returncode


if __name__ == "__main__":
    sys.exit(main())
