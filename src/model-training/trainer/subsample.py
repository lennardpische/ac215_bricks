"""Stratified subsample of a training version, for learning curves.

    uv run python -m trainer.subsample --data-dir D --base spec-v5 --fraction 0.25 --out spec-v5-f25

Within each meta.source, a seeded FRACTION of meta.building_key groups is kept, with all of a group's rows (a teacher
building keeps its 3 phrasings x 2 copies together, so a kept building is seen as in the full set). val/test/
heldout-real are copied unchanged. Writes subsample.json with per-source row and group counts.
"""

from __future__ import annotations

import argparse
import json
import random
import shutil
import sys
from collections import defaultdict
from pathlib import Path


def subsample(rows: list[dict], fraction: float, seed: int = 215) -> list[dict]:
    groups = defaultdict(lambda: defaultdict(list))
    for r in rows:
        m = r.get("meta") or {}
        groups[m.get("source", "?")][m.get("building_key") or r["id"]].append(r)
    keep = []
    for src in sorted(groups):
        keys = sorted(groups[src])
        random.Random(f"{seed}-{src}").shuffle(keys)
        n = max(1, round(len(keys) * fraction))
        for k in keys[:n]:
            keep += groups[src][k]
    order = {r["id"]: i for i, r in enumerate(rows)}
    return sorted(keep, key=lambda r: order[r["id"]])


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-dir", required=True)
    p.add_argument("--base", required=True)
    p.add_argument("--fraction", type=float, required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--seed", type=int, default=215)
    a = p.parse_args(argv)
    base = Path(a.data_dir) / "processed" / "train" / a.base
    out = Path(a.data_dir) / "processed" / "train" / a.out
    out.mkdir(parents=True, exist_ok=True)
    rows = [json.loads(l) for l in (base / "train.jsonl").read_text().splitlines() if l.strip()]
    sub = subsample(rows, a.fraction, a.seed)
    (out / "train.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in sub))
    for s in ("val", "test", "heldout-real"):
        if (base / f"{s}.jsonl").exists():
            shutil.copyfile(base / f"{s}.jsonl", out / f"{s}.jsonl")
    stats = defaultdict(lambda: {"rows": 0, "groups": set()})
    for r in sub:
        m = r.get("meta") or {}
        stats[m.get("source", "?")]["rows"] += 1
        stats[m.get("source", "?")]["groups"].add(m.get("building_key") or r["id"])
    info = {"base": a.base, "fraction": a.fraction, "seed": a.seed, "rows": len(sub), "of": len(rows),
            "by_source": {k: {"rows": v["rows"], "groups": len(v["groups"])} for k, v in stats.items()}}
    (out / "subsample.json").write_text(json.dumps(info, indent=2))
    print(json.dumps(info, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
