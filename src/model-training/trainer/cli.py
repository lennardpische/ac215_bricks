"""`trainer` console script: the entry point the Vertex pipeline (workstream H) and the container use.

    trainer --data-dir D train --dataset V --run-name R [--max-steps K] [any brickedup-train flag ...]
        reads D/processed/train/V/{train,val}.jsonl, writes D/models/R/
    trainer --data-dir D generate --adapter D/models/R/adapter --spec "..." [--compile]
    trainer --data-dir D evaluate --adapter D/models/R/adapter --split D/processed/train/V/test.jsonl --out-dir ...
    trainer --data-dir D smoke-data [--n 60]          # compiler-validated SMOKE sample (not the real dataset)

`--data-dir` defaults to $DATA_DIR, then ./data. Everything after `train` that is not --dataset is passed to
brickedup-train unchanged (see `trainer train --help-train`).
"""

from __future__ import annotations

import os
import sys


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    data_dir = None
    while argv and argv[0].startswith("--data-dir"):
        if "=" in argv[0]:
            data_dir = argv.pop(0).split("=", 1)[1]
        else:
            argv.pop(0)
            data_dir = argv.pop(0)
    if not argv or argv[0] in ("-h", "--help"):
        print(__doc__)
        return 0
    cmd, rest = argv[0], argv[1:]
    if data_dir is None:
        data_dir = os.environ.get("DATA_DIR", "./data")
    if cmd == "train":
        from .train import main as train_main

        if "--help-train" in rest:
            return train_main(["--help"])
        out, i = [], 0
        while i < len(rest):
            a = rest[i]
            if a == "--dataset":
                out += ["--data-version", rest[i + 1]]
                i += 2
                continue
            if a.startswith("--dataset="):
                out += ["--data-version", a.split("=", 1)[1]]
            else:
                out.append(a)
            i += 1
        return train_main(["--data-dir", data_dir] + out)
    if cmd in ("generate", "evaluate"):
        from .infer import main as infer_main

        return infer_main([cmd] + rest)
    if cmd == "smoke-data":
        from .smoke_data import main as smoke_main

        return smoke_main(["--data-dir", data_dir] + rest)
    print(f"trainer: unknown command {cmd!r}\n{__doc__}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main())
