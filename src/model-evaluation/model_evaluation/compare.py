"""Side-by-side comparison of two (or more) evaluation reports, e.g. model 0 vs fine-tuned vs Claude."""

from __future__ import annotations

import json
from pathlib import Path

from .charts import grouped_bars
from .report import AGG_LABELS, fmt, table

HIGHER_BETTER = {"compile_rate", "validity_rate", "nonempty_rate", "mean_score", "mean_colours", "mean_footprint_iou", "median_footprint_iou",
                 "mean_shape_iou", "median_shape_iou"}
LOWER_BETTER = {"mean_silhouette_error", "median_silhouette_error", "mean_abs_piece_error_pct", "total_collisions", "total_floating", "mean_weak_per_1000",
                "median_abs_height_error_pct", "mean_abs_height_error_pct", "median_abs_aspect_error_pct", "mean_abs_aspect_error_pct"}
# Not comparable across engines: each engine's validator scores differently; totals depend on model size.
ENGINE_SPECIFIC = {"mean_score"}
SIZE_DEPENDENT = {"total_weak", "mean_pieces"}
SCALE_DEPENDENT = {"median_abs_height_error_pct", "mean_abs_height_error_pct"}  # studio has a scale for few models


def load_report(d: str | Path) -> dict:
    p = Path(d)
    p = p / "metrics.json" if p.is_dir() else p
    return json.loads(p.read_text())


def _target(meta: dict) -> str:
    return "no piece target" if meta.get("engine") == "studio" else f"target {meta.get('target')}"


def compare(reports: list[str], out: str, labels: list[str] | None = None) -> dict:
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    rs = [load_report(r) for r in reports]
    labels = labels or [r["meta"].get("label") or f"report {i + 1}" for i, r in enumerate(rs)]
    if len(set(labels)) < len(labels):
        labels = [f"{l} ({i + 1})" for i, l in enumerate(labels)]

    engines = [r["meta"].get("engine") for r in rs]
    mixed = len(set(engines)) > 1
    agg_rows = []
    for k, lbl in AGG_LABELS:
        vals = [r["aggregate"].get(k) for r in rs]
        row = [lbl] + vals
        if len(rs) == 2:
            a, b = vals
            delta = None if a is None or b is None else round(b - a, 3)
            better = "-"
            if delta not in (None, 0) and k in HIGHER_BETTER:
                better = labels[1] if delta > 0 else labels[0]
            elif delta not in (None, 0) and k in LOWER_BETTER:
                better = labels[1] if delta < 0 else labels[0]
            if mixed and k in ENGINE_SPECIFIC:
                better = "not comparable (engine-specific)"
            elif mixed and k in SCALE_DEPENDENT:
                better = "not comparable (scale known for few studio models)"
            elif mixed and k in SIZE_DEPENDENT:
                better = "-"
            row += [delta, better]
        agg_rows.append(row)
    agg_header = ["metric"] + labels + (["delta (b - a)", "better"] if len(rs) == 2 else [])

    keys = []
    for r in rs:
        for row in r["per_building"]:
            if row["key"] not in keys:
                keys.append(row["key"])
    by = [{row["key"]: row for row in r["per_building"]} for r in rs]
    get = lambda i, k, f: (by[i].get(k) or {}).get(f)  # noqa: E731
    per_fields = [("shape_iou", "shape IoU"), ("aspect_error_pct", "aspect err %"), ("silhouette_error", "silhouette err"),
                  ("valid", "valid"), ("score", "score"), ("pieces", "pieces"), ("weak_per_1000", "weak/1k"),
                  ("height_error_pct", "h err %")]
    per_header = ["building"] + [f"{h} {l}" for _, h in per_fields for l in labels]
    per_rows = [[k] + [get(i, k, f) for f, _ in per_fields for i in range(len(rs))] for k in keys]

    charts = []
    agg_keys = [("mean_shape_iou", "mean shape IoU"), ("validity_rate", "valid (non-empty)"), ("compile_rate", "compiled")]
    charts.append(grouped_bars(out_dir / "compare_rates.png", [n for _, n in agg_keys],
                               {l: [r["aggregate"].get(k) for k, _ in agg_keys] for l, r in zip(labels, rs)},
                               "Shape IoU, validity and compile rate", "fraction (0-1)", (0, 1.1), fmt="{:.2f}"))
    per_charts = [
        ("shape_iou", "compare_shape_iou.png", "Shape IoU per building (scale-invariant)", "IoU (0-1)", (0, 1.05), "{:.2f}"),
        ("abs_aspect_error_pct", "compare_aspect_error.png", "Aspect-ratio error per building", "abs error (%)", None, "{:.0f}"),
        ("silhouette_error", "compare_silhouette.png", "Silhouette profile error per building (vs reference)", "error (0-1)", (0, 1.05), "{:.2f}"),
        ("weak_per_1000", "compare_weak.png", "Weak joints per 1000 pieces", "weak / 1000 pieces", None, "{:.1f}"),
        ("abs_height_error_pct", "compare_height_error.png", "Height error per building (needs a scale)", "abs error (%)", None, "{:.1f}"),
        ("score", "compare_score.png", "Validator score per building (engine-specific" + (": not comparable across engines)" if mixed else ")"),
         "score (0-100)", (0, 105), "{:.0f}"),
    ]
    for field, name, title, ylabel, ylim, f in per_charts:
        if any(get(i, k, field) is not None for i in range(len(rs)) for k in keys):
            charts.append(grouped_bars(out_dir / name, keys, {l: [get(i, k, field) for k in keys] for i, l in enumerate(labels)},
                                       title, ylabel, ylim, fmt=f))

    srcs = "\n".join(f"- **{l}**: `{p}` (engine {r['meta'].get('engine')}, {_target(r['meta'])})" for l, p, r in zip(labels, reports, rs))
    note = ("\n**Engines differ** (" + ", ".join(f"{l}: {e}" for l, e in zip(labels, engines)) + "). The validator score is "
            "engine-specific and **not comparable** across engines; piece-target error applies to massing only; totals "
            "depend on model size (use weak joints per 1000 pieces). Compare on shape IoU, aspect-ratio error, "
            "silhouette error and validity, which are scale-invariant and computed the same way for both engines.\n") if mixed else ""
    md = [f"# Comparison: {' vs '.join(labels)}", "", srcs, note, "## Aggregate", "", table(agg_header, agg_rows), "",
          "## Per building", "", table(per_header, per_rows), ""]
    md += [f"![{c.stem}]({c.name})\n" for c in charts]
    (out_dir / "compare.md").write_text("\n".join(md))
    result = {"labels": labels, "reports": reports, "aggregate": {l: r["aggregate"] for l, r in zip(labels, rs)}}
    (out_dir / "compare.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"wrote {out_dir}/compare.md, compare.json, {len(charts)} chart(s)")
    return result


__all__ = ["compare", "load_report", "fmt"]
