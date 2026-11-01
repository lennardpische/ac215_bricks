"""Build processed/train/<version>/{train,val,test}.jsonl: procedural + curated, compiler-filtered, split by building.

    data-builder --data-dir DATA build --version v1 [--snapshot-id S] [--n 1500] [--seed 215] [--target 600]
                 [--min-score 80] [--workers 4] [--copy-to docs/milestone3/data/train-v1]

Layout written under DATA/processed/train/<version>/:
    train.jsonl val.jsonl test.jsonl   one example per line: {id, prompt, completion, meta}
    manifest.jsonl                     every candidate with its compile result and kept / dropped reason
    stats.json                         counts per source/family/split, filter rates, length stats
    work/                              generated programs, compile cache (re-runs only compile what changed)
"""

from __future__ import annotations

import json
import shutil
import statistics
import time
from pathlib import Path

from . import split as S
from .build_procedural import generate, write_samples
from .compile_filter import compile_many, keep, reject_reason
from .curated import load_curated

ENGINE = "massing"


def approx_tokens(text: str) -> int:
    return max(1, round(len(text) / 4))


def _length_stats(xs: list[int]) -> dict:
    if not xs:
        return {}
    xs = sorted(xs)
    return {"min": xs[0], "p50": xs[len(xs) // 2], "mean": round(statistics.mean(xs), 1),
            "p95": xs[min(len(xs) - 1, int(len(xs) * 0.95))], "max": xs[-1]}


def build(data_dir: Path, version: str = "v1", snapshot_id: str | None = None, n: int = 1500, seed: int = 215,
          target: int = 600, min_score: int = 80, workers: int = 4, copy_to: Path | None = None,
          curated_dir: Path | None = None, max_dropped: float = 0.05, log=print) -> dict:
    t0 = time.time()
    root = data_dir / "processed" / "train" / version
    work = root / "work"
    work.mkdir(parents=True, exist_ok=True)

    # 1. candidates
    samples = generate(n, seed)
    proc_paths = write_samples(samples, work / "procedural")
    cands = [dict(key=s.key, family=s.family, source="procedural", prompts=[s.prompt], path=p)
             for s, p in zip(samples, proc_paths)]
    cur = load_curated(curated_dir)
    cur_dir = work / "curated" / "programs"
    cur_dir.mkdir(parents=True, exist_ok=True)
    for c in cur:
        dst = cur_dir / f"{c['key']}.js"
        shutil.copyfile(c["path"], dst)
        cands.append(dict(key=c["key"], family=c["family"], source="curated", prompts=c["prompts"], path=dst,
                          teacher=c["teacher"], name=c.get("name")))
    log(f"candidates: {len(samples)} procedural, {len(cur)} curated")

    # 2. compile-filter (cached by program hash)
    def progress(k, total, r):
        if k % 50 == 0 or k == total:
            log(f"  compiled {k}/{total} (last {r.key}: valid={r.valid} score={r.score})")

    res = compile_many([c["path"] for c in cands], work / "compile", target=target, workers=workers,
                       progress=progress, cache=work / "compile-cache.jsonl")

    # 3. examples + split
    splits: dict[str, list[dict]] = {"train": [], "val": [], "test": []}
    manifest = []
    for c in cands:
        r = res[c["key"]]
        kept = keep(r, min_score, max_dropped)
        reason = reject_reason(r, min_score, max_dropped)
        sp, why = S.assign(c["key"], c["source"], c["family"])
        manifest.append({"key": c["key"], "source": c["source"], "family": c["family"], "ok": r.ok, "valid": r.valid,
                         "score": r.score, "pieces": r.pieces, "dropped_frac": round(r.dropped_frac, 4), "errors": r.errors[:3],
                         "status": reason,
                         "split": sp if kept else None})
        if not kept:
            continue
        completion = c["path"].read_text()
        for j, prompt in enumerate(c["prompts"]):
            meta = {"source": c["source"], "building_key": c["key"], "engine": ENGINE, "valid": r.valid,
                    "score": r.score, "pieces": r.pieces, "dropped_frac": round(r.dropped_frac, 4),
                    "family": c["family"], "split_reason": why}
            if c["source"] == "curated":
                meta["teacher"] = c["teacher"]
            ex_id = c["key"] if len(c["prompts"]) == 1 else f"{c['key']}#p{j}"
            splits[sp].append({"id": ex_id, "prompt": prompt, "completion": completion, "meta": meta})
    S.check_no_leakage(splits)

    # 4. write
    for name, rows in splits.items():
        with (root / f"{name}.jsonl").open("w") as f:
            for row in rows:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")
    with (root / "manifest.jsonl").open("w") as f:
        for m in manifest:
            f.write(json.dumps(m, ensure_ascii=False) + "\n")
    stats = make_stats(manifest, splits, dict(version=version, snapshot_id=snapshot_id, n=n, seed=seed, target=target,
                                              min_score=min_score, max_dropped_frac=max_dropped, engine=ENGINE, heldout_families=S.HELDOUT_FAMILIES,
                                              test_curated=S.TEST_CURATED, val_curated=S.VAL_CURATED))
    stats["build_seconds"] = round(time.time() - t0, 1)
    (root / "stats.json").write_text(json.dumps(stats, indent=2))
    log(f"wrote {root}: " + ", ".join(f"{k} {len(v)}" for k, v in splits.items()))
    if copy_to:
        copy_committed(root, copy_to, stats, log)
    return stats


def make_stats(manifest: list[dict], splits: dict[str, list[dict]], config: dict) -> dict:
    fam: dict[str, dict] = {}
    for m in manifest:
        f = fam.setdefault(f"{m['source']}:{m['family']}", {"generated": 0, "compiled": 0, "valid": 0, "kept": 0, "scores": []})
        f["generated"] += 1
        f["compiled"] += m["ok"]
        f["valid"] += m["valid"]
        if m["status"] == "kept":
            f["kept"] += 1
            f["scores"].append(m["score"])
    for f in fam.values():
        sc = f.pop("scores")
        f["mean_score_kept"] = round(statistics.mean(sc), 1) if sc else None
    by_src = {}
    for src in ("procedural", "curated"):
        ms = [m for m in manifest if m["source"] == src]
        by_src[src] = {"generated": len(ms), "compile_errors": sum(not m["ok"] for m in ms),
                       "invalid": sum(m["ok"] and not m["valid"] for m in ms),
                       "low_score": sum(m["status"].startswith("score<") for m in ms),
                       "dropped_cells": sum(m["status"] == "dropped_cells" for m in ms),
                       "kept": sum(m["status"] == "kept" for m in ms)}
        by_src[src]["keep_rate"] = round(by_src[src]["kept"] / max(1, len(ms)), 3)
    allrows = [r for rows in splits.values() for r in rows]
    split_stats = {}
    for name, rows in splits.items():
        split_stats[name] = {"examples": len(rows), "buildings": len({r["meta"]["building_key"] for r in rows}),
                             "procedural": sum(r["meta"]["source"] == "procedural" for r in rows),
                             "curated": sum(r["meta"]["source"] == "curated" for r in rows),
                             "by_reason": {k: sum(r["meta"]["split_reason"] == k for r in rows)
                                           for k in sorted({r["meta"]["split_reason"] for r in rows})}}
    return {"config": config, "by_source": by_src, "by_family": dict(sorted(fam.items())), "splits": split_stats,
            "tokens_approx_chars_div_4": {
                "prompt": _length_stats([approx_tokens(r["prompt"]) for r in allrows]),
                "completion": _length_stats([approx_tokens(r["completion"]) for r in allrows]),
                "prompt_plus_completion": _length_stats([approx_tokens(r["prompt"] + r["completion"]) for r in allrows])},
            "pieces": _length_stats([r["meta"]["pieces"] for r in allrows]),
            "bytes": {name: sum(len(json.dumps(r, ensure_ascii=False)) + 1 for r in rows) for name, rows in splits.items()}}


def copy_committed(root: Path, dest: Path, stats: dict, log=print, limit_bytes: int = 20 * 1024 * 1024) -> None:
    """Committed copy for graders/teammates: the full splits if < 20 MB, else a 200-example sample + stats."""
    dest.mkdir(parents=True, exist_ok=True)
    total = sum(stats["bytes"].values())
    if total < limit_bytes:
        for name in ("train", "val", "test"):
            shutil.copyfile(root / f"{name}.jsonl", dest / f"{name}.jsonl")
        log(f"copied full splits ({total / 1e6:.1f} MB) to {dest}")
    else:
        with (dest / "sample.jsonl").open("w") as f:
            for name in ("train", "val", "test"):
                for line in (root / f"{name}.jsonl").read_text().splitlines()[:70 if name == "train" else 65]:
                    f.write(line + "\n")
        log(f"dataset is {total / 1e6:.1f} MB; wrote a 200-example sample to {dest}")
    shutil.copyfile(root / "stats.json", dest / "stats.json")
    shutil.copyfile(root / "manifest.jsonl", dest / "manifest.jsonl")
