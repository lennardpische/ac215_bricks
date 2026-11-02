"""Isometric PNG renders of compiled models (model.json bricks), no browser needed.

Each brick is split into 1-stud x 1-plate cells; only faces next to an empty cell are drawn (top, +x, +z), painter-
sorted, in LDraw colours taken from src/api-service/api_service/static/colors.js. Used for the fine-tuning gallery:

    uv run python -m trainer.render gallery --results docs/milestone3/training/real-run-v1/before_after_results.jsonl \
        --ids taj-mahal#p0,gherkin#p2,... --out docs/milestone3/training/real-run-v1/gallery
"""

from __future__ import annotations

import argparse
import json
import math
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
from pathlib import Path

from .infer import DEFAULT_COMPILER_DIR, compile_program, _safe_key

COLORS_JS = Path(__file__).resolve().parents[2] / "api-service" / "api_service" / "static" / "colors.js"
PLATE = 0.4          # plate height in stud widths (3.2 mm / 8 mm)
C30, S30 = math.cos(math.radians(30)), math.sin(math.radians(30))


def ldraw_colors(path: Path = COLORS_JS) -> dict[int, str]:
    if not path.exists():
        return {}
    return {int(k): v for k, v in re.findall(r"^\s*(\d+):\s*\"(#[0-9A-Fa-f]{6})\"", path.read_text(), re.M)}


def _shade(hexc: str, f: float) -> tuple:
    r, g, b = (int(hexc[i:i + 2], 16) / 255 for i in (1, 3, 5))
    if min(r, g, b) > 0.9:          # white / trans-clear: keep it visible on a white page
        r, g, b = r * 0.9, g * 0.9, b * 0.92
    return (r * f, g * f, b * f)


def render_model(model_json: Path, out_png: Path | None = None, ax=None, colors: dict | None = None) -> int:
    """Draw model.json's bricks isometrically onto ax (or a new figure saved to out_png). Returns the brick count."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.collections import PolyCollection

    colors = colors if colors is not None else ldraw_colors()
    bricks = json.loads(Path(model_json).read_text())["bricks"]
    cells = {}
    for b in bricks:
        c = colors.get(int(b.get("color", 71)), "#A0A5A9")
        for x in range(b["x"], b["x"] + b["w"]):
            for z in range(b["z"], b["z"] + b["d"]):
                for y in range(b["y"], b["y"] + b["h"]):
                    cells[(x, y, z)] = c

    def P(x, y, z):  # world (studs, plates, studs) -> screen; viewer at +x +z +y, nearer cells lower on screen
        return ((x - z) * C30, y * PLATE - (x + z) * S30)

    polys, fcs, keys = [], [], []
    for (x, y, z), c in cells.items():
        k = x + z + y * PLATE
        if (x, y + 1, z) not in cells:
            polys.append([P(x, y + 1, z), P(x + 1, y + 1, z), P(x + 1, y + 1, z + 1), P(x, y + 1, z + 1)])
            fcs.append(_shade(c, 1.0)); keys.append(k + 0.002)
        if (x + 1, y, z) not in cells:
            polys.append([P(x + 1, y, z), P(x + 1, y + 1, z), P(x + 1, y + 1, z + 1), P(x + 1, y, z + 1)])
            fcs.append(_shade(c, 0.78)); keys.append(k + 0.001)
        if (x, y, z + 1) not in cells:
            polys.append([P(x, y, z + 1), P(x + 1, y, z + 1), P(x + 1, y + 1, z + 1), P(x, y + 1, z + 1)])
            fcs.append(_shade(c, 0.62)); keys.append(k + 0.001)
    order = sorted(range(len(polys)), key=keys.__getitem__)
    polys = [polys[i] for i in order]
    fcs = [fcs[i] for i in order]

    own = ax is None
    if own:
        fig, ax = plt.subplots(figsize=(4, 5), dpi=130)
    ax.add_collection(PolyCollection([[(px, py) for px, py in poly] for poly in polys], facecolors=fcs,
                                     edgecolors="face", linewidths=0.25))
    if polys:
        xs = [p[0] for poly in polys for p in poly]; ys = [p[1] for poly in polys for p in poly]
        ax.set_xlim(min(xs) - 1, max(xs) + 1); ax.set_ylim(min(ys) - 1, max(ys) + 1)
    ax.set_aspect("equal"); ax.axis("off")
    if own:
        fig.savefig(out_png, bbox_inches="tight", facecolor="white"); plt.close(fig)
    return len(bricks)


def compile_keep(program: str, key: str, workdir: Path, target: int = 600) -> tuple[dict, Path | None, str]:
    """Compile with the real compiler, keeping outputs; returns (validation, model.json path or None, error text)."""
    v = compile_program(program, key, workdir=workdir, target=target)
    mj = workdir / "data" / "outputs" / "eval" / _safe_key(key) / "model.json"
    err = ""
    if not v.get("compiled"):
        prog = workdir / "programs" / f"{_safe_key(key)}.js"
        chk = subprocess.run(["node", "--check", str(prog)], capture_output=True, text=True)
        if chk.returncode:
            err = next((l for l in chk.stderr.splitlines() if "Error" in l), chk.stderr.strip()[-200:])
            if not program.rstrip().endswith("};"):
                err += f" (program never closes: generation hit the 700-token cap; {len(program)} chars)"
        else:
            run = subprocess.run(["node", str(DEFAULT_COMPILER_DIR / "js" / "run.js"), "compile", "--program", str(prog),
                                  "--run-id", "err", "--data-dir", str(workdir / "err"), "--target", str(target)],
                                 capture_output=True, text=True)
            err = next((l for l in (run.stderr + run.stdout).splitlines() if "Error" in l or "error" in l),
                       (run.stderr or run.stdout).strip()[-200:])
    return v, (mj if mj.exists() else None), err


def gallery(results_path: Path, ids: list[str], out: Path, target: int = 600, label: str = "fine-tuned SmolLM2-135M",
            title: str = "SmolLM2-135M + LoRA (300 steps on train-v1): fine-tuned output vs reference, held-out test prompts",
            grid_name: str = "gallery.png") -> list[dict]:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    rows = {json.loads(l)["id"]: json.loads(l) for l in results_path.read_text().splitlines() if l.strip()}
    colors = ldraw_colors()
    out.mkdir(parents=True, exist_ok=True)
    summary = []
    work = Path(tempfile.mkdtemp(prefix="gallery-"))
    try:
        panels = []
        for i, rid in enumerate(ids):
            r = rows[rid]
            ft = compile_keep(r["finetuned"]["program"], f"ft-{i}-{rid}", work, target)
            ref = compile_keep(r["reference"], f"ref-{i}-{rid}", work, target)
            panels.append((r, ft, ref))
        for idx, (r, (fv, fmj, ferr), (rv, rmj, rerr)) in enumerate(panels):
            fig, axs = plt.subplots(1, 2, figsize=(8, 5.2), dpi=130)
            _panel(axs[0], r, fv, fmj, ferr, colors, label)
            _panel(axs[1], r, rv, rmj, rerr, colors, "reference (gold program)")
            fig.suptitle(f"{r['id']}  ({r['split_reason']})", fontsize=11, x=0.02, ha="left")
            fig.text(0.02, 0.905, textwrap.shorten(r["prompt"], 150), fontsize=7, color="#52514e", ha="left")
            fig.tight_layout(rect=(0, 0, 1, 0.9))
            fn = out / f"{idx + 1:02d}-{_safe_key(r['id'])}.png"
            fig.savefig(fn, facecolor="white"); plt.close(fig)
            summary.append({"id": r["id"], "split_reason": r["split_reason"], "png": fn.name,
                            "ft": {"valid": fv.get("valid"), "score": fv.get("score"), "pieces": fv.get("pieces"), "error": ferr},
                            "ref": {"valid": rv.get("valid"), "score": rv.get("score"), "pieces": rv.get("pieces")}})
        # combined grid: two examples per row (each example = ft | ref)
        n = len(panels); rows_n = math.ceil(n / 2)
        fig, axs = plt.subplots(rows_n, 4, figsize=(16, 4.4 * rows_n), dpi=110)
        axs = [axs] if rows_n == 1 else axs
        for k in range(rows_n * 2):
            a_ft, a_ref = axs[k // 2][(k % 2) * 2], axs[k // 2][(k % 2) * 2 + 1]
            if k >= n:
                a_ft.axis("off"); a_ref.axis("off"); continue
            r, (fv, fmj, ferr), (rv, rmj, rerr) = panels[k]
            _panel(a_ft, r, fv, fmj, ferr, colors, f"{r['id']} ({r['split_reason']})\nfine-tuned", small=True)
            _panel(a_ref, r, rv, rmj, rerr, colors, "\nreference", small=True)
        fig.suptitle(title, fontsize=13, x=0.01, ha="left")
        fig.tight_layout(rect=(0, 0, 1, 0.97))
        fig.savefig(out.parent / grid_name, facecolor="white"); plt.close(fig)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return summary


def compare(runs: list[tuple[str, Path, str]], ids: list[str], out_png: Path, title: str, target: int = 600) -> list[dict]:
    """Grid: one row per example, one column per run (label, results.jsonl, 'base'|'finetuned') plus the reference."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    colors = ldraw_colors()
    data = [{json.loads(l)["id"]: json.loads(l) for l in p.read_text().splitlines() if l.strip()} for _, p, _ in runs]
    ncol = len(runs) + 1
    fig, axs = plt.subplots(len(ids), ncol, figsize=(4.2 * ncol, 4.3 * len(ids)), dpi=100)
    summary = []
    work = Path(tempfile.mkdtemp(prefix="compare-"))
    try:
        for i, rid in enumerate(ids):
            row = axs[i] if len(ids) > 1 else axs
            rec = {"id": rid}
            for j, (label, _, model) in enumerate(runs):
                r = data[j][rid]
                v, mj, err = compile_keep(r[model]["program"], f"c{i}-{j}-{rid}", work, target)
                head = f"{rid} ({r['split_reason']})\n{label}" if j == 0 else f"\n{label}"
                _panel(row[j], r, v, mj, err, colors, head, small=True)
                rec[label] = {"valid": v.get("valid"), "score": v.get("score"), "pieces": v.get("pieces"), "error": err}
            r = data[0][rid]
            v, mj, err = compile_keep(r["reference"], f"c{i}-ref-{rid}", work, target)
            _panel(row[-1], r, v, mj, err, colors, "\nreference (gold)", small=True)
            summary.append(rec)
        fig.suptitle(title, fontsize=14, x=0.01, ha="left")
        fig.tight_layout(rect=(0, 0, 1, 0.985))
        out_png.parent.mkdir(parents=True, exist_ok=True)
        fig.savefig(out_png, facecolor="white"); plt.close(fig)
    finally:
        shutil.rmtree(work, ignore_errors=True)
    return summary


def _panel(ax, r, v, mj, err, colors, label, small=False):
    fs = 8 if small else 9
    if mj is not None and v.get("compiled"):
        render_model(mj, ax=ax, colors=colors)
        status = (f"valid, score {v.get('score')}, {v.get('pieces')} pieces" if v.get("pieces") else
                  "valid by the gate but EMPTY (0 bricks)") if v.get("valid") else \
            f"compiled but invalid, score {v.get('score')}"
        ax.set_title(f"{label}\n{status}", fontsize=fs, loc="left")
    else:
        ax.axis("off")
        ax.set_title(f"{label}\nFAILED (no model)", fontsize=fs, loc="left", color="#b3261e")
        ax.text(0.0, 0.95, "\n".join(textwrap.wrap(err or "compile failed", 46)), fontsize=fs - 1, family="monospace",
                va="top", ha="left", transform=ax.transAxes, color="#3a3a3a")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    g = sub.add_parser("gallery")
    g.add_argument("--results", required=True, help="before_after_results.jsonl")
    g.add_argument("--ids", required=True)
    g.add_argument("--out", required=True, help="folder for per-example PNGs; gallery.png goes next to it")
    g.add_argument("--target", type=int, default=600)
    g.add_argument("--label", default="fine-tuned SmolLM2-135M")
    g.add_argument("--title", default="SmolLM2-135M + LoRA (300 steps on train-v1): fine-tuned output vs reference, held-out test prompts")
    c = sub.add_parser("compare")
    c.add_argument("--run", action="append", required=True, help="LABEL=PATH:base|finetuned")
    c.add_argument("--ids", required=True)
    c.add_argument("--out", required=True, help="PNG path")
    c.add_argument("--title", default="")
    s = sub.add_parser("model")
    s.add_argument("model_json"); s.add_argument("out_png")
    a = p.parse_args(argv)
    if a.cmd == "model":
        print(render_model(Path(a.model_json), Path(a.out_png)))
        return 0
    if a.cmd == "compare":
        runs = []
        for item in a.run:
            label, _, rest = item.rpartition("=")
            path, _, model = rest.rpartition(":")
            runs.append((label, Path(path), model))
        summ = compare(runs, a.ids.split(","), Path(a.out), a.title)
        Path(a.out).with_suffix(".json").write_text(json.dumps(summ, indent=2))
        for s_ in summ:
            print(json.dumps(s_))
        return 0
    summ = gallery(Path(a.results), a.ids.split(","), Path(a.out), a.target, a.label, a.title)
    (Path(a.out) / "summary.json").write_text(json.dumps(summ, indent=2))
    for s_ in summ:
        print(json.dumps(s_))
    return 0


if __name__ == "__main__":
    sys.exit(main())
