"""Render a gallery PNG of dataset rows (compile at 600 pieces, render one at a time, 4-column grid).

python3 gallery.py --rows ../train.jsonl --ids ID,ID,... --out ../aug-gallery.png [--titles JSON]
python3 gallery.py --rows ../train.jsonl --sample-source augmented_v2 --n 12 --seed 5 --out ../aug-gallery.png
"""
import argparse
import json
import random
import subprocess
import sys
import textwrap
from pathlib import Path

import tryspec as TRY

HERE = Path(__file__).resolve().parent


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", required=True)
    ap.add_argument("--ids", default="")
    ap.add_argument("--sample-source", default="")
    ap.add_argument("--per-feature", action="store_true", help="with --sample-source augmented_v2: one row per v2_feature first")
    ap.add_argument("--n", type=int, default=12)
    ap.add_argument("--seed", type=int, default=5)
    ap.add_argument("--out", required=True)
    ap.add_argument("--work", default="/tmp/d5-gallery")
    ap.add_argument("--titles", default="{}")
    a = ap.parse_args()
    rows = [json.loads(l) for l in open(a.rows)]
    if a.ids:
        want = a.ids.split(",")
        by = {r["id"]: r for r in rows}
        pick = [by[i] for i in want]
    else:
        pool = [r for r in rows if r["meta"]["source"] == a.sample_source and "#p0" not in r["id"] or
                (r["meta"]["source"] == a.sample_source and r["id"].endswith("#p0"))]
        rng = random.Random(a.seed)
        rng.shuffle(pool)
        pick, seen = [], set()
        if a.per_feature:
            for r in pool:
                f = r["meta"].get("v2_feature")
                if f not in seen:
                    seen.add(f)
                    pick.append(r)
        for r in pool:
            if len(pick) >= a.n:
                break
            if r not in pick:
                pick.append(r)
        pick = pick[:a.n]
    work = Path(a.work)
    work.mkdir(parents=True, exist_ok=True)
    titles = json.loads(a.titles)
    pngs, labels = [], []
    for r in pick:
        m = r["meta"]
        key = r["id"].replace("#", "_").replace("/", "_")
        g = TRY.compile_one(key, m["footprint_m"], m["height_m"], json.loads(r["completion"]), work)
        if not g.get("ok"):
            print("compile failed", r["id"], g.get("errors"))
            continue
        png = work / f"{key}.png"
        TRY.render(work / f"{key}.model.json", png)
        pngs.append(str(png))
        desc = r["prompt"].split("Description: ")[-1].split("\n")[0]
        labels.append(titles.get(r["id"]) or (m.get("name") or r["id"]) + "\n" + textwrap.shorten(desc, 110))
    import math
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.image as mpimg
    import matplotlib.pyplot as plt
    cols = 4
    rws = math.ceil(len(pngs) / cols)
    fig, axs = plt.subplots(rws, cols, figsize=(4.6 * cols, 5.0 * rws), squeeze=False)
    for ax in axs.flat:
        ax.axis("off")
    for ax, p, t in zip(axs.flat, pngs, labels):
        ax.imshow(mpimg.imread(p))
        ax.set_title("\n".join(textwrap.wrap(t, 48))[:400], fontsize=8)
    plt.tight_layout()
    plt.savefig(a.out, dpi=80)
    print("wrote", a.out, len(pngs))


if __name__ == "__main__":
    main()
