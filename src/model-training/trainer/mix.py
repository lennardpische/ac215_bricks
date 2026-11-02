"""Build a mixed training version from a base version plus extra (e.g. distilled) rows, with repetition weights,
and verify that no held-out building leaks into train.

    uv run python -m trainer.mix --data-dir D --base v1 --extra distill-r1/train.jsonl:3 --out v2

Writes D/processed/train/<out>/{train,val,test}.jsonl (val/test copied unchanged from the base version) and
mix.json (counts, sha256s, leakage check). Fails (exit 1) if any extra row's meta.building_key is a val/test
building_key of the base version, or if any extra prompt is identical to a val/test prompt.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import shutil
import sys
from collections import Counter
from pathlib import Path


def _rows(p: Path) -> list[dict]:
    return [json.loads(l) for l in p.read_text().splitlines() if l.strip()]


def leakage(extra: list[dict], held: list[dict]) -> dict:
    held_keys = {(r.get("meta") or {}).get("building_key") for r in held}
    held_prompts = {r["prompt"].strip() for r in held}
    bad_keys = sorted({(r.get("meta") or {}).get("building_key") for r in extra} & held_keys)
    bad_prompts = [r["id"] for r in extra if r["prompt"].strip() in held_prompts]
    return {"held_out_keys": len(held_keys), "leaked_keys": bad_keys, "leaked_prompts": bad_prompts}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-dir", required=True)
    p.add_argument("--base", default="v1")
    p.add_argument("--extra", action="append", required=True, help="PATH[:WEIGHT] (weight = integer repeats, default 1)")
    p.add_argument("--out", required=True)
    p.add_argument("--seed", type=int, default=215)
    a = p.parse_args(argv)

    base = Path(a.data_dir) / "processed" / "train" / a.base
    out = Path(a.data_dir) / "processed" / "train" / a.out
    out.mkdir(parents=True, exist_ok=True)
    train = _rows(base / "train.jsonl")
    held = _rows(base / "val.jsonl") + _rows(base / "test.jsonl")
    info = {"base": a.base, "base_train": len(train), "extras": [], "out": a.out}
    mixed = list(train)
    for spec in a.extra:
        path, _, w = spec.partition(":")
        w = int(w or 1)
        ex = _rows(Path(path))
        lk = leakage(ex, held)
        info["extras"].append({"path": path, "rows": len(ex), "weight": w, "added": len(ex) * w,
                               "kinds": Counter((r.get("meta") or {}).get("kind", "?") for r in ex),
                               "buildings": len({(r.get("meta") or {}).get("building_key") for r in ex}),
                               "sha256": hashlib.sha256(Path(path).read_bytes()).hexdigest(), "leakage": lk})
        if lk["leaked_keys"] or lk["leaked_prompts"]:
            print(json.dumps(info, indent=2, default=str), file=sys.stderr)
            print(f"LEAKAGE in {path}: {lk}", file=sys.stderr)
            return 1
        for k in range(w):
            mixed += [dict(r, id=r["id"] if k == 0 else f"{r['id']}~rep{k}") for r in ex]
    random.Random(a.seed).shuffle(mixed)
    (out / "train.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in mixed))
    for s in ("val", "test"):
        shutil.copyfile(base / f"{s}.jsonl", out / f"{s}.jsonl")
    info["train_rows"] = len(mixed)
    (out / "mix.json").write_text(json.dumps(info, indent=2, default=str))
    print(json.dumps(info, indent=2, default=str))
    return 0


if __name__ == "__main__":
    sys.exit(main())
