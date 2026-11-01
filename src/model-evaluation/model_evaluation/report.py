"""Markdown reports for `evaluate` and `compare`."""

from __future__ import annotations

from pathlib import Path

AGG_LABELS = [
    ("n_programs", "programs"),
    ("compile_rate", "compile rate"),
    ("validity_rate", "validity rate"),
    ("mean_score", "mean validator score"),
    ("mean_abs_piece_error_pct", "mean abs(pieces - target) (%)"),
    ("mean_colours", "mean colours"),
    ("total_collisions", "collisions (total)"),
    ("total_floating", "floating (total)"),
    ("total_weak", "weak joints (total)"),
    ("n_with_spec", "programs with a spec"),
    ("median_abs_height_error_pct", "median abs height error (%)"),
    ("mean_abs_height_error_pct", "mean abs height error (%)"),
    ("mean_footprint_iou", "mean footprint IoU"),
    ("median_footprint_iou", "median footprint IoU"),
]

COLS = [("key", "building"), ("valid", "valid"), ("score", "score"), ("pieces", "pieces"), ("piece_error_pct", "pieces err %"),
        ("colours", "colours"), ("collisions", "coll."), ("floating", "float."), ("weak", "weak"), ("scale", "scale"),
        ("model_height_m", "model h (m)"), ("spec_height_m", "spec h (m)"), ("height_error_pct", "h err %"),
        ("footprint_iou", "IoU"), ("area_error_pct", "area err %")]

ASSUMPTIONS = """\
## How the numbers are computed

- **Compile**: each program goes through `compiler pipeline` (subprocess, the compiler container's CLI). A program
  that fails to compile counts as invalid; its geometry is n/a.
- **valid / score / collisions / floating / weak**: copied from the compiler's `validation.json`.
- **pieces err %**: (pieces - target) / target.
- **Model height**: (top plate - ground slab plates) x 0.4 x metersPerStud. metersPerStud comes from model.json
  (`options.metersPerStud`), else from the scale "1:N" assuming an 8 mm stud (N x 0.008 m). No scale -> n/a.
  A full-site ground slab (compiler versions >= 0.1, or a bottom plate covering >= 98% of the bounds) is excluded.
- **Footprint IoU**: the model's lowest building plate (above any slab), as stud cells, against the spec footprint
  polygon rasterised on the same stud grid (a cell is in if its centre is inside). The spec is centred on the
  model's centroid and the best of 4 rotations (0/90/180/270 degrees) is kept. The ground plate is used, not
  the roof projection, so cantilevers (CCTV) and tapering (pyramids) are judged at the ground.
- **area err %**: model ground-plate area vs the spec footprint area.
"""


def fmt(v) -> str:
    if v is None or v == "":
        return "n/a"
    if isinstance(v, bool):
        return "yes" if v else "NO"
    if isinstance(v, float):
        return f"{v:.3f}".rstrip("0").rstrip(".") if abs(v) < 10 else f"{v:.1f}"
    return str(v)


def table(header: list[str], rows: list[list]) -> str:
    out = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    out += ["| " + " | ".join(fmt(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def write_report(result: dict, path: Path, charts: list[Path], notes: str | None = None) -> None:
    m, a, rows = result["meta"], result["aggregate"], result["per_building"]
    src = m.get("programs") or f"built-in buildings {m.get('buildings')}"
    lines = [
        f"# Evaluation: {m['label']}",
        "",
        f"Engine `{m['engine']}`, target {m['target']} pieces, programs `{src}`, spec `{m.get('spec') or 'none'}`, "
        f"compiler run `{m['run_id']}`, generated {m['created']} by `model-evaluation evaluate`.",
        "",
        "## Aggregate",
        "",
        table(["metric", "value"], [[lbl, a.get(k)] for k, lbl in AGG_LABELS]),
        "",
        "## Per building",
        "",
        table([h for _, h in COLS], [[r.get(k) for k, _ in COLS] for r in rows]),
        "",
    ]
    errs = [(r["key"], r["error"]) for r in rows if r.get("error")]
    if errs:
        lines += ["Errors:", ""] + [f"- `{k}`: {e}" for k, e in errs] + [""]
    for c in charts:
        lines += [f"![{c.stem}]({c.name})", ""]
    if notes:
        lines += [notes.rstrip(), ""]
    lines.append(ASSUMPTIONS)
    path.write_text("\n".join(lines))
