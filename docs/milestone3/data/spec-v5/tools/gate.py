"""Gate every unique (footprint, height, spec) of the v3 candidates through the BrickSpec expander + compiler.

python3 gate.py [--repo ROOT] [--jobs 4] [--limit N]
Writes ../work/gate.jsonl (one row per unique candidate key). Pass = compiled, valid (pieces > 0), shape IoU vs the
input footprint >= 0.85 and |aspect error| <= 20% (model_evaluation.geometry, same as distill-r1 / the evaluator).
"""
import argparse
import csv
import hashlib
import json
import os
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent
WORK = OUT / "work"


def ukey(r):
    m = r["meta"]
    return hashlib.sha1(json.dumps([m["footprint_m"], m["height_m"], r["completion"]]).encode()).hexdigest()[:16]


def passes(g):
    return bool(g.get("ok") and g.get("valid") and g.get("pieces", 0) > 0 and g.get("shape_iou") is not None
                and g["shape_iou"] >= 0.85 and g.get("aspect_err") is not None and abs(g["aspect_err"]) <= 20)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", default=str(HERE.parents[4]))
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--limit", type=int, default=0)
    ap.add_argument("--only", default="")
    ap.add_argument("--tag", default="")
    ap.add_argument("--timeout", type=int, default=60)
    a = ap.parse_args()
    repo = Path(a.repo)
    sys.path.insert(0, str(repo / "src/model-evaluation"))
    from model_evaluation import geometry
    js = repo / "src/compiler/js/run.js"
    done = {}
    gf = WORK / f"gate{a.tag}.jsonl"
    if gf.exists():
        for l in open(gf):
            g = json.loads(l)
            done[g["ukey"]] = g
    todo = {}
    for s in ("baseline", "train", "val", "test"):
        for l in open(WORK / f"candidates-{s}.jsonl"):
            r = json.loads(l)
            if a.only and a.only not in r["id"]:
                continue
            k = ukey(r)
            if k not in done and k not in todo:
                todo[k] = r
    items = list(todo.items())
    if a.limit:
        items = items[:a.limit]
    print(f"{len(done)} cached, {len(items)} to gate", flush=True)
    tmp = WORK / f"gate-tmp{a.tag}"
    tmp.mkdir(parents=True, exist_ok=True)

    def one(kv):
        k, r = kv
        m = r["meta"]
        t0 = time.time()
        inp = tmp / f"g{k}.json"
        inp.write_text(json.dumps({"name": r["id"], "height_m": m["height_m"], "footprint_m": m["footprint_m"],
                                   "spec": json.loads(r["completion"])}))
        rid = f"g{k}"
        try:
            p = subprocess.run(["node", str(js), "pipeline", "--spec-input", str(inp), "--target", "600", "--run-id", rid,
                                "--data-dir", str(tmp)], capture_output=True, text=True, timeout=a.timeout)
        except subprocess.TimeoutExpired:   # a hanging compile is killed and counted as failed (spec-v5)
            inp.unlink(missing_ok=True)
            return {"ukey": k, "id": r["id"], "ok": False, "valid": False, "pieces": 0, "shape_iou": None, "aspect_err": None,
                    "errors": [f"compile timeout after {a.timeout} s"], "pass": False, "secs": round(time.time() - t0, 1)}
        out = tmp / "outputs" / rid / f"g{k}"
        g = {"ukey": k, "id": r["id"], "ok": False, "valid": False, "pieces": 0, "shape_iou": None, "aspect_err": None,
             "warnings": [l.strip() for l in p.stdout.splitlines() if "warning" in l][:3]}
        vf = out / "validation.json"
        if p.returncode != 0 or not vf.exists():
            err = (p.stderr or p.stdout or "").strip().splitlines()
            g["errors"] = [next((x for x in err if "rror" in x), err[-1] if err else "compiler failed")[:300]]
        else:
            v = json.loads(vf.read_text())
            model = json.loads((out / "model.json").read_text())
            for row in csv.DictReader((tmp / "outputs" / rid / "metrics.csv").open()):
                g["pieces"] = int(row["pieces"])
            geo = geometry.model_geometry(model)
            sa = geometry.spec_aspect(m["height_m"], m["footprint_m"])
            si = geometry.shape_iou(geo["building_cells"], m["footprint_m"])
            g.update(ok=True, valid=bool(v["valid"]), score=int(v.get("score", 0)),
                     shape_iou=None if si["iou"] is None else round(si["iou"], 3),
                     aspect_err=round((geo["aspect"] - sa) / sa * 100, 1) if geo["aspect"] and sa else None,
                     height_m_model=round(geo["height_m"], 1) if geo.get("height_m") else None)
        shutil.rmtree(tmp / "outputs" / rid, ignore_errors=True)
        inp.unlink(missing_ok=True)
        g["pass"] = passes(g)
        g["secs"] = round(time.time() - t0, 1)
        return g

    n = 0
    with ThreadPoolExecutor(a.jobs) as ex, open(gf, "a") as f:
        for g in ex.map(one, items):
            f.write(json.dumps(g) + "\n")
            f.flush()
            n += 1
            if n % 100 == 0:
                print(n, flush=True)
    rows = [json.loads(l) for l in open(gf)]
    print("gated", len(rows), "pass", sum(g["pass"] for g in rows))


if __name__ == "__main__":
    main()
