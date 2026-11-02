"""Compile (600 pieces) and optionally render teacher specs for review: one line per key + PNGs.

python3 tryspec.py KEY [KEY...] [--render] [--jobs 3] [--out DIR]
KEY may be a new teacher key (teacher_new.py) or an old one (teacher_specs.py). Renders run one at a time.
"""
import argparse
import copy
import csv
import json
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[4]
sys.path.insert(0, str(REPO / "src/model-evaluation"))
import speclib as L  # noqa: E402

DATA = HERE.parents[1]


def buildings():
    B = {}
    for f in ["buildings-rest.jsonl", "buildings.jsonl", "buildings-rest40.jsonl"]:
        for l in open(DATA / f):
            d = json.loads(l)
            B[d["key"]] = d
    return B


def prep(key, B):
    import teacher_new as TN
    import build_v5 as BV
    d = B[key]
    fp, q = L.simplify_best(d["footprint_m"])
    H = TN.H.get(key, (d["height_m"], None))[0]
    spec = L.tips_to_shafts(BV.nudge_towers(TN.final(key, fp, H), fp))
    return fp, H, spec


def compile_one(key, fp, H, spec, out_dir):
    from model_evaluation import geometry
    tmp = Path(out_dir) / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    inp = tmp / f"{key}.json"
    inp.write_text(json.dumps({"name": key, "height_m": H, "footprint_m": fp, "spec": spec}))
    rid = f"t-{key}"
    p = subprocess.run(["node", str(REPO / "src/compiler/js/run.js"), "pipeline", "--spec-input", str(inp), "--target", "600",
                        "--run-id", rid, "--data-dir", str(tmp)], capture_output=True, text=True, timeout=300)
    out = tmp / "outputs" / rid / key
    g = {"key": key, "ok": False, "warnings": [l.strip() for l in p.stdout.splitlines() if "warning" in l][:3]}
    if p.returncode != 0 or not (out / "validation.json").exists():
        g["errors"] = (p.stderr or p.stdout).strip().splitlines()[-4:]
        return g
    v = json.loads((out / "validation.json").read_text())
    model = json.loads((out / "model.json").read_text())
    for row in csv.DictReader((tmp / "outputs" / rid / "metrics.csv").open()):
        g["pieces"] = int(row["pieces"])
    geo = geometry.model_geometry(model)
    sa = geometry.spec_aspect(H, fp)
    si = geometry.shape_iou(geo["building_cells"], fp)
    g.update(ok=True, valid=bool(v["valid"]), iou=None if si["iou"] is None else round(si["iou"], 3),
             aspect=round((geo["aspect"] - sa) / sa * 100, 1) if geo["aspect"] and sa else None)
    shutil.copy(out / "model.json", Path(out_dir) / f"{key}.model.json")
    shutil.rmtree(tmp / "outputs" / rid, ignore_errors=True)
    return g


def render(model_json, png):
    subprocess.run(["uv", "run", "--directory", str(REPO / "src/model-training"), "python", "-m", "trainer.render", "model",
                    str(model_json), str(png)], capture_output=True, text=True, timeout=600)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("keys", nargs="*")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--jobs", type=int, default=3)
    ap.add_argument("--out", default=os.environ.get("D5OUT", "/tmp/d5"))
    a = ap.parse_args()
    import teacher_new as TN
    B = buildings()
    keys = list(TN.S) if a.all else a.keys
    os.makedirs(a.out, exist_ok=True)

    def one(k):
        try:
            fp, H, spec = prep(k, B)
            return compile_one(k, fp, H, spec, a.out)
        except Exception as e:  # noqa: BLE001
            return {"key": k, "ok": False, "errors": [repr(e)[:300]]}

    res = []
    with ThreadPoolExecutor(a.jobs) as ex:
        for g in ex.map(one, keys):
            res.append(g)
            print(json.dumps(g), flush=True)
    with open(Path(a.out) / "try.jsonl", "a") as f:
        for g in res:
            f.write(json.dumps(g) + "\n")
    if a.render:
        for g in res:
            if g.get("ok"):
                render(Path(a.out) / f"{g['key']}.model.json", Path(a.out) / f"{g['key']}.png")


if __name__ == "__main__":
    main()
