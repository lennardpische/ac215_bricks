"""Faithfulness of generated programs: geometry of each compiled program vs the reference program, and vs the OSM spec
for real landmarks that have one. It uses workstream I's geometry functions (model_evaluation.geometry).

    uv run python -m trainer.faithful --results A.jsonl[:model] ... --out table.json \
        [--spec docs/milestone3/data/buildings.jsonl,docs/milestone3/data/buildings-rest40.jsonl]

For every row it reports two families of numbers:
- vs reference (all rows): `ref_shape_iou` and `ref_aspect_err_pct`. The first compares the candidate's building
  footprint cells with the reference's, after scale normalisation and the best of four 90-degree rotations. The
  second compares their height / long-side ratios.
- vs spec (real landmarks only, where meta.building_key or an alias is a key in the buildings files): `spec_shape_iou`
  against the OSM polygon, and `spec_aspect_err_pct` against height_m over the footprint's long side.
"""

from __future__ import annotations

import argparse
import json
import statistics as st
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

from .render import compile_keep

ALIASES = {"brandenburg-gate": "brandenburg"}


def _geometry():
    root = Path(__file__).resolve().parents[2] / "model-evaluation"
    sys.path.insert(0, str(root))
    from model_evaluation import geometry  # noqa: E402

    return geometry


def _cells_poly(cells):
    return [[[x, z], [x + 1, z], [x + 1, z + 1], [x, z + 1]] for x, z in cells]


def measure(program: str, key: str, work: Path, geometry, ref_geom: dict | None, spec: dict | None) -> dict:
    v, mj, err = compile_keep(program, key, work)
    out = {"valid": bool(v.get("valid")), "pieces": v.get("pieces") or 0}
    if not mj:
        return out
    g = geometry.model_geometry(json.loads(mj.read_text()))
    out["geom"] = g
    if not g["building_cells"]:
        return out
    if ref_geom and ref_geom.get("building_cells"):
        si = geometry.shape_iou(g["building_cells"], _cells_poly(ref_geom["building_cells"]))
        out["ref_shape_iou"] = None if si["iou"] is None else round(si["iou"], 3)
        if g["aspect"] and ref_geom.get("aspect"):
            out["ref_aspect_err_pct"] = round((g["aspect"] - ref_geom["aspect"]) / ref_geom["aspect"] * 100, 1)
    if spec and spec.get("footprint_m") and spec.get("height_m"):
        si = geometry.shape_iou(g["building_cells"], spec["footprint_m"])
        out["spec_shape_iou"] = None if si["iou"] is None else round(si["iou"], 3)
        sa = geometry.spec_aspect(spec["height_m"], spec["footprint_m"])
        if g["aspect"] and sa:
            out["spec_aspect_err_pct"] = round((g["aspect"] - sa) / sa * 100, 1)
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--results", action="append", required=True, help="LABEL=PATH[:base|finetuned] (before_after results.jsonl)")
    p.add_argument("--spec", default="")
    p.add_argument("--out", required=True)
    a = p.parse_args(argv)
    geometry = _geometry()
    specs = {}
    for f in filter(None, a.spec.split(",")):
        for line in Path(f).read_text().splitlines():
            if line.strip():
                b = json.loads(line)
                specs[b["key"]] = b
    runs = []
    for item in a.results:
        label, _, rest = item.partition("=")
        path, _, model = rest.partition(":")
        runs.append((label, Path(path), model or "finetuned"))

    rows0 = [json.loads(l) for l in runs[0][1].read_text().splitlines() if l.strip()]
    per_row = defaultdict(dict)
    with tempfile.TemporaryDirectory() as td:
        work = Path(td)
        ref_geoms = {}
        for i, r in enumerate(rows0):
            ref = measure(r["reference"], f"ref-{i}", work, geometry, None, None)
            ref_geoms[r["id"]] = ref.get("geom")
        for label, path, model in runs:
            rows = {json.loads(l)["id"]: json.loads(l) for l in path.read_text().splitlines() if l.strip()}
            for i, r0 in enumerate(rows0):
                r = rows[r0["id"]]
                bk = (r0.get("meta") or {}).get("building_key") or r0["id"].split("#")[0]
                spec = specs.get(ALIASES.get(bk, bk))
                prog = r["reference"] if model == "reference" else r[model]["program"]
                m = measure(prog, f"{label[:6]}-{i}", work, geometry, ref_geoms[r0["id"]], spec)
                m.pop("geom", None)
                m["split_reason"] = r0["split_reason"]
                m["has_spec"] = spec is not None
                per_row[r0["id"]][label] = m
            print(f"[faithful] {label} done", file=sys.stderr, flush=True)

    def agg(xs):
        xs = [x for x in xs if x is not None]
        return {"n": len(xs), "mean": round(st.mean(xs), 3) if xs else None, "median": round(st.median(xs), 3) if xs else None}

    table = {}
    for label, _, _ in runs:
        for grp in ["heldout_real_building", "heldout_family", "heldout_building", "ALL"]:
            ms = [d[label] for d in per_row.values() if grp == "ALL" or d[label]["split_reason"] == grp]
            ok = [m for m in ms if m["valid"] and m["pieces"] > 0]
            table.setdefault(label, {})[grp] = {
                "n": len(ms), "valid_nonempty": len(ok),
                "ref_shape_iou": agg([m.get("ref_shape_iou") for m in ok]),
                "ref_abs_aspect_err_pct": agg([abs(m["ref_aspect_err_pct"]) if m.get("ref_aspect_err_pct") is not None else None for m in ok]),
                "spec_shape_iou": agg([m.get("spec_shape_iou") for m in ok]),
                "spec_abs_aspect_err_pct": agg([abs(m["spec_aspect_err_pct"]) if m.get("spec_aspect_err_pct") is not None else None for m in ok]),
            }
    Path(a.out).write_text(json.dumps({"table": table, "per_row": per_row}, indent=2))
    print("| split_reason | model | valid & non-empty | shape IoU vs ref (mean) | abs aspect err vs ref (median) | shape IoU vs OSM (mean, n) | abs aspect err vs OSM (median) |")
    print("|---|---|---|---|---|---|---|")
    for grp in ["heldout_real_building", "heldout_family", "heldout_building", "ALL"]:
        for label, _, _ in runs:
            t = table[label][grp]
            f = lambda d, k="mean": "-" if d[k] is None else (f"{d[k]:.2f}" if k == "mean" else f"{d[k]:.0f}%")
            print(f"| {grp} | {label} | {t['valid_nonempty']}/{t['n']} | {f(t['ref_shape_iou'])} | {f(t['ref_abs_aspect_err_pct'], 'median')} | "
                  f"{f(t['spec_shape_iou'])} (n={t['spec_shape_iou']['n']}) | {f(t['spec_abs_aspect_err_pct'], 'median')} |")
    return 0


if __name__ == "__main__":
    sys.exit(main())
