"""Side-by-side comparison of two (or more) evaluation reports, e.g. model 0 vs fine-tuned vs Claude."""

from __future__ import annotations

import json
from pathlib import Path

from .charts import grouped_bars
from .report import AGG_LABELS, fmt, table

HIGHER_BETTER = {"compile_rate", "validity_rate", "mean_score", "mean_colours", "mean_footprint_iou", "median_footprint_iou"}
LOWER_BETTER = {"mean_abs_piece_error_pct", "total_collisions", "total_floating", "total_weak",
                "median_abs_height_error_pct", "mean_abs_height_error_pct"}


def load_report(d: str | Path) -> dict:
    p = Path(d)
    p = p / "metrics.json" if p.is_dir() else p
    return json.loads(p.read_text())


def compare(reports: list[str], out: str, labels: list[str] | None = None) -> dict:
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    rs = [load_report(r) for r in reports]
    labels = labels or [r["meta"].get("label") or f"report {i + 1}" for i, r in enumerate(rs)]
    if len(set(labels)) < len(labels):
        labels = [f"{l} ({i + 1})" for i, l in enumerate(labels)]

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
    per_header = ["building"] + [f"{f} {l}" for f in ("score", "h err %", "IoU") for l in labels]
    per_rows = [[k] + [get(i, k, f) for f in ("score", "height_error_pct", "footprint_iou") for i in range(len(rs))] for k in keys]

    charts = []
    agg_keys = [("validity_rate", "validity"), ("compile_rate", "compiled"), ("mean_footprint_iou", "mean IoU")]
    charts.append(grouped_bars(out_dir / "compare_rates.png", [n for _, n in agg_keys],
                               {l: [r["aggregate"].get(k) for k, _ in agg_keys] for l, r in zip(labels, rs)},
                               "Validity, compile rate and footprint IoU", "fraction (0-1)", (0, 1.1), fmt="{:.2f}"))
    charts.append(grouped_bars(out_dir / "compare_score.png", keys, {l: [get(i, k, "score") for k in keys] for i, l in enumerate(labels)},
                               "Validator score per building", "score (0-100)", (0, 105)))
    charts.append(grouped_bars(out_dir / "compare_height_error.png", keys,
                               {l: [get(i, k, "abs_height_error_pct") for k in keys] for i, l in enumerate(labels)},
                               "Height error vs spec per building", "|height error| (%)", fmt="{:.1f}"))
    charts.append(grouped_bars(out_dir / "compare_iou.png", keys, {l: [get(i, k, "footprint_iou") for k in keys] for i, l in enumerate(labels)},
                               "Footprint IoU per building", "IoU (0-1)", (0, 1.05), fmt="{:.2f}"))

    srcs = "\n".join(f"- **{l}**: `{p}` (engine {r['meta'].get('engine')}, target {r['meta'].get('target')})" for l, p, r in zip(labels, reports, rs))
    md = [f"# Comparison: {' vs '.join(labels)}", "", srcs, "", "## Aggregate", "", table(agg_header, agg_rows), "",
          "## Per building", "", table(per_header, per_rows), ""]
    md += [f"![{c.stem}]({c.name})\n" for c in charts]
    (out_dir / "compare.md").write_text("\n".join(md))
    result = {"labels": labels, "reports": reports, "aggregate": {l: r["aggregate"] for l, r in zip(labels, rs)}}
    (out_dir / "compare.json").write_text(json.dumps(result, indent=2) + "\n")
    print(f"wrote {out_dir}/compare.md, compare.json, {len(charts)} chart(s)")
    return result


__all__ = ["compare", "load_report", "fmt"]
