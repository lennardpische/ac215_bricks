"""Markdown reports for `evaluate` and `compare`."""

from __future__ import annotations

from pathlib import Path

AGG_LABELS = [
    # shape first: does it look like the building? (scale-invariant, both engines)
    ("mean_shape_iou", "mean shape IoU (scale-invariant)"),
    ("median_shape_iou", "median shape IoU (scale-invariant)"),
    ("median_abs_aspect_error_pct", "median abs aspect-ratio error (%)"),
    ("mean_abs_aspect_error_pct", "mean abs aspect-ratio error (%)"),
    ("mean_silhouette_error", "mean silhouette profile error (0-1, vs reference)"),
    ("median_silhouette_error", "median silhouette profile error (0-1, vs reference)"),
    ("n_with_spec", "programs with a spec"),
    ("n_with_reference", "programs with a reference massing"),
    # then: does it build?
    ("n_programs", "programs"),
    ("compile_rate", "compile rate"),
    ("nonempty_rate", "non-empty rate (pieces > 0)"),
    ("validity_rate", "validity rate (valid and non-empty)"),
    ("mean_score", "mean validator score (engine-specific)"),
    ("mean_pieces", "mean pieces"),
    ("mean_abs_piece_error_pct", "mean abs(pieces - target) (%), massing only"),
    ("mean_weak_per_1000", "weak joints per 1000 pieces (mean)"),
    ("mean_colours", "mean colours"),
    ("total_collisions", "collisions (total)"),
    ("total_floating", "floating (total)"),
    ("total_weak", "weak joints (total)"),
    ("n_with_scale", "programs with a known scale"),
    ("median_abs_height_error_pct", "median abs height error (%), scale needed"),
    ("mean_abs_height_error_pct", "mean abs height error (%), scale needed"),
    ("mean_footprint_iou", "mean ground-plate IoU at true scale, massing only"),
    ("median_footprint_iou", "median ground-plate IoU at true scale, massing only"),
]

COLS = [("key", "building"), ("shape_iou", "shape IoU"), ("model_aspect", "aspect"), ("spec_aspect", "spec aspect"),
        ("aspect_error_pct", "aspect err %"), ("silhouette_error", "silhouette err"),
        ("valid", "valid"), ("nonempty", "non-empty"), ("score", "score"), ("pieces", "pieces"), ("piece_error_pct", "pieces err %"),
        ("weak_per_1000", "weak/1k"), ("colours", "colours"), ("collisions", "coll."), ("floating", "float."),
        ("scale", "scale"), ("model_height_m", "model h (m)"), ("spec_height_m", "spec h (m)"), ("height_error_pct", "h err %"),
        ("footprint_iou", "ground IoU")]

ASSUMPTIONS = """\
## How the numbers are computed

- **Compile**: each program goes through `compiler pipeline` (subprocess, the compiler container's CLI). A program
  that fails to compile counts as invalid; its geometry is n/a.
- **Order**: shape first (shape IoU, aspect, silhouette), then buildability. A valid empty box is not a building.
- **valid**: the compiler's `validation.json` `valid` **and** pieces > 0 (the validator passes an empty model with
  score 100; here an empty model is invalid). **non-empty**: pieces > 0.
- **silhouette err (0-1)**: the building's height is cut into 10 equal bands; each band's mean footprint area
  (building cells per plate) is divided by the largest band, for the model and for a reference massing of the same
  key (pipeline mode: the split's gold completion; programs mode: `--reference-programs`). The error is the mean
  absolute difference of the two profiles: 0 = same massing profile, 1 = nothing alike. Scale-invariant.
- **BrickSpec inputs** (`*.json`, docs/milestone3/structured/SPEC.md) are expanded by the compiler's `js/spec.js`
  with the record's real footprint and height, then compiled like a program.
- **score / collisions / floating / weak**: copied from the compiler's `validation.json`. The score is
  **engine-specific** (studio's adds liveliness credits and different penalties): compare it within an engine only.
- **pieces err %**: (pieces - target) / target, massing only (the target drives massing's scale search; studio
  designs are not built to a budget, so only their piece count is reported). **weak/1k**: weak joints per 1000 pieces.
- **Building cells**: stud columns whose top rises at least max(4 plates, 5% of the building height) above the
  ground, kept only in 4-connected masses that reach 50% of the height (drops neighbours and low setting;
  twin towers joined by a bridge or podium stay); studio setting parts (figures, trees, plants, lamps, fences,
  flags) are ignored. Ground = the slab top for
  massing, the lowest column top of the baseplate for studio.
- **shape IoU (scale-invariant, both engines)**: the building cells against the spec footprint, after a uniform
  scale that maps the spec's bounding box onto the model's (geometric mean of the two axis ratios), centroids
  aligned, best of 4 rotations. Measures plan *shape*, not size.
- **aspect err % (scale-invariant)**: model (height / long side of the building cells' bounding box) vs spec
  (height_m / long side of the footprint's bounding box). Catches squat or stretched models at any scale.
- **Absolute height** (only with a scale): (top - ground) plates x 0.4 x metres per stud. Massing: model.json
  `options.metersPerStud`. Studio: no scale is stored; if the author wrote "1 stud = X m" in the description or
  code it is used as a *stated* scale (marked in the scale column), otherwise n/a.
- **ground IoU (massing only)**: the lowest building plate at true scale against the spec polygon rasterised on
  the same stud grid, centroids aligned, best of 4 rotations.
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
        f"Engine `{m['engine']}`, " + ("no piece target (studio)" if m['engine'] == "studio" else f"target {m['target']} pieces") + f", programs `{src}`, spec `{m.get('spec') or 'none'}`, "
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
