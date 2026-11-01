"""Held-out real landmarks across systems: compile every output (JS program or BrickSpec), score its shape against the
real OSM outline (and its silhouette against the teacher reference), keep the best output per building and system,
and render a gallery (one row per building, one column per system).

    uv run python -m trainer.landmarks --heldout D/processed/train/spec-v3/heldout-real.jsonl \
        --system "r0 (JS, v1)=PRED.jsonl:ROWS.jsonl" --system "r2 single-shot=PRED.jsonl" ... --reference-label "teacher reference" \
        --spec docs/milestone3/data/buildings.jsonl,docs/milestone3/data/buildings-rest40.jsonl --out DIR

A system is LABEL=PREDICTIONS[:ROWS]: PREDICTIONS is {id, completion} jsonl; ROWS (optional) is the contract jsonl
whose prompts/meta produced it (default: the heldout file). Each prediction is mapped to its building through the row's
meta.building_key. The reference column uses the heldout rows' own completions (the teacher's BrickSpec).
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import statistics as st
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from .best_of_n import compile_candidate
from .render import _panel, ldraw_colors, render_model

ALIASES = {"brandenburg-gate": "brandenburg"}


def _geometry():
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "model-evaluation"))
    from model_evaluation import geometry  # noqa: E402

    return geometry


def score(model: dict, spec: dict, ref_profile, geometry) -> dict:
    g = geometry.model_geometry(model)
    out = {"shape_iou": None, "aspect_err_pct": None, "silhouette_err": None}
    if not g["building_cells"]:
        return out
    si = geometry.shape_iou(g["building_cells"], spec["footprint_m"])
    out["shape_iou"] = None if si["iou"] is None else round(si["iou"], 3)
    sa = geometry.spec_aspect(spec["height_m"], spec["footprint_m"])
    if g["aspect"] and sa:
        out["aspect_err_pct"] = round((g["aspect"] - sa) / sa * 100, 1)
    if ref_profile is not None:
        se = geometry.silhouette_error(geometry.silhouette_profile(model), ref_profile)
        out["silhouette_err"] = None if se is None else round(se, 3)
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--heldout", required=True)
    p.add_argument("--system", action="append", required=True)
    p.add_argument("--reference-label", default="teacher reference")
    p.add_argument("--spec", required=True)
    p.add_argument("--out", required=True)
    p.add_argument("--target", type=int, default=600)
    a = p.parse_args(argv)
    geometry = _geometry()
    specs = {}
    for f in a.spec.split(","):
        for line in Path(f).read_text().splitlines():
            if line.strip():
                b = json.loads(line)
                specs[b["key"]] = b
    held = [json.loads(l) for l in Path(a.heldout).read_text().splitlines() if l.strip()]
    keys = list(dict.fromkeys(r["meta"]["building_key"] for r in held))
    systems = []
    for s in a.system:
        label, _, rest = s.partition("=")
        pred, _, rows = rest.partition(":")
        systems.append((label, Path(pred), Path(rows) if rows else Path(a.heldout)))

    out = Path(a.out)
    (out / "per-building").mkdir(parents=True, exist_ok=True)
    work = Path(tempfile.mkdtemp(prefix="landmarks-"))
    colors = ldraw_colors()
    results = defaultdict(dict)   # key -> label -> {best..., all: [...]}
    models = {}                   # (key, label) -> (model, row, res)
    try:
        # reference first (its silhouette is the profile the others are compared with)
        ref_prof = {}
        for k in keys:
            spec = specs.get(ALIASES.get(k, k)) or specs.get(k)
            rows = [r for r in held if r["meta"]["building_key"] == k]
            cands = []
            for i, r in enumerate(rows):
                res = compile_candidate(r["completion"], r, f"ref-{k}-{i}", work, a.target)
                sc = score(res["model"], spec, None, geometry) if res.get("model") and res["valid"] else {}
                cands.append({"id": r["id"], "valid": res["valid"], "pieces": res["pieces"], **sc, "_res": res, "_row": r})
            best = max(cands, key=lambda c: (c["valid"], c.get("shape_iou") or -1))
            ref_prof[k] = geometry.silhouette_profile(best["_res"]["model"]) if best["_res"].get("model") else None
            results[k][a.reference_label] = best
        for label, pred, rows_path in systems:
            rows = {json.loads(l)["id"]: json.loads(l) for l in rows_path.read_text().splitlines() if l.strip()}
            preds = [json.loads(l) for l in pred.read_text().splitlines() if l.strip()]
            by_key = defaultdict(list)
            for pr in preds:
                r = rows.get(pr["id"])
                if r is None:
                    continue
                bk = (r.get("meta") or {}).get("building_key") or pr["id"].split("#")[0]
                bk = {"brandenburg": "brandenburg-gate"}.get(bk, bk)
                if bk in keys:
                    by_key[bk].append((pr, r))
            for k in keys:
                spec = specs.get(ALIASES.get(k, k)) or specs.get(k)
                cands = []
                for i, (pr, r) in enumerate(by_key.get(k, [])):
                    # BrickSpec needs the footprint/height of the held-out row (r0 rows are v1 prompts: JS programs)
                    res = compile_candidate(pr["completion"] or "", r, f"{label[:4]}-{k}-{i}", work, a.target)
                    sc = score(res["model"], spec, ref_prof.get(k), geometry) if res.get("model") and res["valid"] else {}
                    cands.append({"id": pr["id"], "valid": res["valid"], "pieces": res["pieces"], **sc,
                                  "error": "" if res["valid"] else "; ".join(res.get("errors") or [])[-200:], "_res": res, "_row": r})
                if not cands:
                    results[k][label] = {"id": None, "valid": False, "pieces": 0, "error": "no output for this building"}
                    continue
                best = max(cands, key=lambda c: (c["valid"], c.get("shape_iou") or -1))
                best["n_outputs"] = len(cands)
                best["n_valid"] = sum(c["valid"] for c in cands)
                best["mean_shape_iou_all"] = round(sum((c.get("shape_iou") or 0) if c["valid"] else 0 for c in cands) / len(cands), 3)
                results[k][label] = best
            print(f"[landmarks] {label} done", file=sys.stderr, flush=True)

        labels = [s[0] for s in systems] + [a.reference_label]
        # gallery: per building PNG + grid
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        fig, axs = plt.subplots(len(keys), len(labels), figsize=(3.8 * len(labels), 4.0 * len(keys)), dpi=95)
        for i, k in enumerate(keys):
            f2, a2 = plt.subplots(1, len(labels), figsize=(3.8 * len(labels), 4.4), dpi=110)
            for j, lab in enumerate(labels):
                b = results[k][lab]
                res = b.get("_res") or {"valid": False}
                mj = None
                if res.get("model") and res.get("valid"):
                    mj = work / f"m-{i}-{j}.json"
                    mj.write_text(json.dumps(res["model"]))
                stat = {"compiled": bool(mj), "valid": b.get("valid"), "score": res.get("score"), "pieces": b.get("pieces")}
                extra = f"IoU {b['shape_iou']:.2f}" if b.get("shape_iou") is not None else ""
                if b.get("aspect_err_pct") is not None:
                    extra += f", aspect {b['aspect_err_pct']:+.0f}%"
                head = (f"{k}\n{lab}" if j == 0 else f"\n{lab}") + (f"\n{extra}" if extra else "")
                for ax in (axs[i][j], a2[j]):
                    _panel(ax, {}, stat, mj, b.get("error") or "no valid output", colors, head, small=True)
            f2.tight_layout()
            f2.savefig(out / "per-building" / f"{i + 1:02d}-{k}.png", facecolor="white")
            plt.close(f2)
        fig.suptitle("Held-out real landmarks: best output per building and system (shape IoU / aspect error vs the real OSM outline)",
                     fontsize=14, x=0.01, ha="left")
        fig.tight_layout(rect=(0, 0, 1, 0.99))
        fig.savefig(out / "gallery.png", facecolor="white")
        plt.close(fig)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    clean = {k: {lab: {kk: vv for kk, vv in b.items() if not kk.startswith("_")} for lab, b in d.items()} for k, d in results.items()}
    (out / "landmarks.json").write_text(json.dumps(clean, indent=2))
    labels = [s[0] for s in systems] + [a.reference_label]
    lines = ["| building | " + " | ".join(labels) + " |", "|---|" + "---|" * len(labels)]
    for k in keys:
        cells = []
        for lab in labels:
            b = clean[k][lab]
            cells.append("fail" if not b.get("valid") else f"{b.get('shape_iou') or 0:.2f} / {b.get('aspect_err_pct') or 0:+.0f}%")
        lines.append(f"| {k} | " + " | ".join(cells) + " |")
    means = []
    for lab in labels:
        xs = [(clean[k][lab].get("shape_iou") or 0) if clean[k][lab].get("valid") else 0 for k in keys]
        means.append(f"**{st.mean(xs):.2f}**")
    lines.append("| mean best shape IoU (fail = 0) | " + " | ".join(means) + " |")
    (out / "landmarks_table.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
