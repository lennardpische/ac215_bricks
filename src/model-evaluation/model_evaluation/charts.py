"""Static PNG bar charts (matplotlib, Agg). Palette: categorical slots 1-3 of the reference data-viz palette."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SERIES = ["#2a78d6", "#eb6834", "#1baf7a"]  # blue, orange, aqua: validated all-pairs for up to 3 series
INK, INK2, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"


def _style(ax, title, ylabel):
    ax.set_title(title, loc="left", fontsize=11, color=INK, pad=10)
    ax.set_ylabel(ylabel, color=INK2, fontsize=9)
    ax.set_facecolor(SURFACE)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    ax.tick_params(colors=INK2, labelsize=8, length=0)
    ax.yaxis.grid(True, color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)


def grouped_bars(path: Path, categories: list[str], series: dict[str, list], title: str, ylabel: str,
                 ylim=None, fmt="{:.0f}") -> Path:
    n = max(1, len(series))
    width = 0.8 / n
    fig, ax = plt.subplots(figsize=(max(6, 0.55 * len(categories) * n + 2), 3.6), dpi=150)
    fig.patch.set_facecolor(SURFACE)
    for i, (label, vals) in enumerate(series.items()):
        xs = [c + (i - (n - 1) / 2) * width for c in range(len(categories))]
        ys = [0 if v is None else v for v in vals]
        bars = ax.bar(xs, ys, width * 0.92, color=SERIES[i % len(SERIES)], label=label, edgecolor=SURFACE, linewidth=1)
        if len(categories) * n <= 16:  # selective direct labels: only when they fit
            for b, v in zip(bars, vals):
                ax.text(b.get_x() + b.get_width() / 2, b.get_height(), "n/a" if v is None else fmt.format(v),
                        ha="center", va="bottom", fontsize=7, color=INK2)
    ax.set_xticks(range(len(categories)))
    ax.set_xticklabels(categories, rotation=30 if len(categories) > 6 else 0, ha="right" if len(categories) > 6 else "center")
    if ylim:
        ax.set_ylim(*ylim)
    _style(ax, title, ylabel)
    if n > 1:
        ax.legend(frameon=False, fontsize=8, labelcolor=INK2, loc="upper left", bbox_to_anchor=(1, 1))
    fig.tight_layout()
    fig.savefig(path, facecolor=SURFACE)
    plt.close(fig)
    return path


def report_charts(rows: list[dict], out_dir: Path, label: str) -> list[Path]:
    keys = [r["key"] for r in rows]
    files = [
        grouped_bars(out_dir / "score.png", keys, {label: [r["score"] for r in rows]}, "Validator score per building", "score (0-100)", (0, 105)),
        grouped_bars(out_dir / "height_error.png", keys, {label: [r["abs_height_error_pct"] for r in rows]},
                     "Height error vs spec per building", "|height error| (%)", fmt="{:.1f}"),
    ]
    if any(r["footprint_iou"] is not None for r in rows):
        files.append(grouped_bars(out_dir / "footprint_iou.png", keys, {label: [r["footprint_iou"] for r in rows]},
                                  "Footprint IoU vs spec per building", "IoU (0-1)", (0, 1.05), fmt="{:.2f}"))
    return files
