"""data-builder: the training-data step of the BrickedUp pipeline (workstream F).

    data-builder --data-dir DATA build --version v1 [--snapshot-id S] [--n 1500] [--seed 215] [--target 600]
                 [--min-score 80] [--workers 4] [--copy-to DIR]
    data-builder --data-dir DATA procedural --n 50 --seed 215      # just write programs + prompts, no compile
    data-builder convert-builtin                                   # refresh curated/ from compiler massing.js

Writes DATA/processed/train/<version>/{train,val,test}.jsonl (contract in docs/milestone3/PLAN.md).
--snapshot-id names the raw/<snapshot> the run belongs to (recorded in stats.json; v1 does not read raw data).
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="data-builder", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--data-dir", type=Path, default=Path(os.environ.get("DATA_DIR", "./data")))
    sub = ap.add_subparsers(dest="command", required=True)
    b = sub.add_parser("build", help="procedural + curated -> compile-filter -> split -> jsonl")
    b.add_argument("--version", default="v1")
    b.add_argument("--snapshot-id", default=os.environ.get("SNAPSHOT_ID"))
    b.add_argument("--n", type=int, default=1500, help="procedural programs to generate")
    b.add_argument("--seed", type=int, default=215)
    b.add_argument("--target", type=int, default=600, help="piece budget passed to the compiler")
    b.add_argument("--min-score", type=int, default=80)
    b.add_argument("--max-dropped", type=float, default=0.05, help="max fraction of envelope cells the tiler may drop")
    b.add_argument("--workers", type=int, default=4, help="parallel compiler processes (capped at 4)")
    b.add_argument("--copy-to", type=Path, default=None, help="also write the committed copy here")
    p = sub.add_parser("procedural", help="write procedural programs + prompts only")
    p.add_argument("--n", type=int, default=50)
    p.add_argument("--seed", type=int, default=215)
    sub.add_parser("convert-builtin", help="regenerate curated/<key>.js for the 13 massing.js buildings")
    a = ap.parse_args(argv)

    if a.command == "build":
        from .build_dataset import build
        build(a.data_dir, a.version, a.snapshot_id, a.n, a.seed, a.target, a.min_score, a.workers, a.copy_to, max_dropped=a.max_dropped)
    elif a.command == "procedural":
        from .build_procedural import generate, write_samples
        paths = write_samples(generate(a.n, a.seed), a.data_dir / "processed" / "train" / "procedural-preview")
        print(f"wrote {len(paths)} programs")
    else:
        from .convert_builtin import main as conv
        return conv([])
    return 0


if __name__ == "__main__":
    sys.exit(main())
