"""Geometry of a compiled model against a building spec: scale, height, ground footprint, IoU.

Units. A model.json brick has x, z (studs) and y, h (plates: a brick is h=3, a plate h=1). One stud is
`metersPerStud` real metres at the model's scale; one plate is 0.4 stud tall (3.2 mm / 8 mm), so
metres per plate = 0.4 * metersPerStud.

Scale lookup, in order: options.metersPerStud (massing engine writes it), top-level metersPerStud,
options.scale / scale "1:N" (8 mm stud at 1:N -> N * 0.008 m per stud). If none is present the geometry
metrics are skipped (None), never guessed.
"""

from __future__ import annotations

import math
import re
from typing import Iterable

import numpy as np
from matplotlib.path import Path as MplPath

STUD_MM = 8.0
PLATE_PER_STUD = 0.4  # 3.2 mm plate / 8 mm stud


def meters_per_stud(model: dict) -> float | None:
    opts = model.get("options") or {}
    for v in (opts.get("metersPerStud"), model.get("metersPerStud")):
        if isinstance(v, (int, float)) and v > 0:
            return float(v)
    for s in (opts.get("scale"), model.get("scale")):
        if isinstance(s, str):
            m = re.match(r"\s*1\s*:\s*([0-9.]+)", s)
            if m and float(m.group(1)) > 0:
                return float(m.group(1)) * STUD_MM / 1000.0
        if isinstance(s, (int, float)) and s > 0:  # a bare denominator
            return float(s) * STUD_MM / 1000.0
    return None


def _plate_cells(bricks: Iterable[dict]) -> dict[int, set[tuple[int, int]]]:
    """Occupied stud cells per plate level."""
    layers: dict[int, set[tuple[int, int]]] = {}
    for b in bricks:
        x, z, y = int(b.get("x", 0)), int(b.get("z", 0)), int(b.get("y", 0))
        w, d, h = int(b.get("w", 1)), int(b.get("d", 1)), max(1, int(b.get("h", 1)))
        cells = {(x + i, z + j) for i in range(w) for j in range(d)}
        for p in range(y, y + h):
            layers.setdefault(p, set()).update(cells)
    return layers


def ground_slab_plates(model: dict, layers: dict[int, set] | None = None) -> int:
    """Plates of base slab under the building (0 if none).

    Compiler versions >= 0.1 lay a full-site ground plate at plate 0 (massing.js G=1). For other models
    (studio engine, unknown versions) a bottom plate that covers >= 98% of the bounds rectangle while the
    plate above covers clearly less is treated as a slab.
    """
    layers = layers if layers is not None else _plate_cells(model.get("bricks", []))
    if not layers:
        return 0
    lo = min(layers)
    bounds = model.get("bounds") or {}
    W, D = bounds.get("width"), bounds.get("depth")
    if not W or not D:
        xs = [c[0] for c in layers[lo]]; zs = [c[1] for c in layers[lo]]
        W, D = max(xs) - min(xs) + 1, max(zs) - min(zs) + 1
    slab = 0
    p = lo
    while p in layers and p + 1 in layers and len(layers[p]) >= 0.98 * W * D and len(layers[p + 1]) < 0.9 * len(layers[p]):
        slab += 1
        p += 1
    return slab


def model_geometry(model: dict) -> dict:
    """Height (m), ground footprint cells and metres per stud for a model.json dict."""
    bricks = model.get("bricks") or []
    mps = meters_per_stud(model)
    layers = _plate_cells(bricks)
    if not layers:
        return {"meters_per_stud": mps, "top_plate": 0, "slab_plates": 0, "height_m": None, "ground_cells": set(), "ground_area_m2": None}
    slab = ground_slab_plates(model, layers)
    base = min(layers) + slab
    top = max(b.get("y", 0) + max(1, b.get("h", 1)) for b in bricks)  # plates above y=0
    plates_tall = top - base
    ground = layers.get(base, set())
    return {
        "meters_per_stud": mps,
        "top_plate": top,
        "slab_plates": slab,
        "height_m": plates_tall * PLATE_PER_STUD * mps if mps else None,
        "ground_cells": ground,
        "ground_area_m2": len(ground) * mps * mps if mps else None,
    }


# ---------- polygons ----------

def _is_point(p) -> bool:
    return isinstance(p, (list, tuple)) and len(p) >= 2 and all(isinstance(v, (int, float)) for v in p[:2])


def as_polygons(footprint) -> list[np.ndarray]:
    """Accept a polygon [[x,z],...], a multipolygon [[[x,z],...],...] or GeoJSON-ish {coordinates: ...}."""
    if footprint is None:
        return []
    if isinstance(footprint, dict):
        footprint = footprint.get("coordinates") or footprint.get("polygon") or footprint.get("rings")
        if footprint is None:
            return []
    if not isinstance(footprint, (list, tuple)) or not footprint:
        return []
    if _is_point(footprint[0]):
        arr = np.asarray([p[:2] for p in footprint], dtype=float)
        return [arr] if len(arr) >= 3 else []
    out: list[np.ndarray] = []
    for part in footprint:
        out.extend(as_polygons(part))
    return out


def polygon_area(poly: np.ndarray) -> float:
    x, y = poly[:, 0], poly[:, 1]
    return 0.5 * abs(np.dot(x, np.roll(y, -1)) - np.dot(y, np.roll(x, -1)))


def rasterise(polys: list[np.ndarray], cell_m: float, origin=(0.0, 0.0), shape=None) -> set[tuple[int, int]]:
    """Cells (i, j) whose centre ((i+.5)*cell + ox, (j+.5)*cell + oz) lies inside any polygon."""
    if not polys:
        return set()
    allp = np.vstack(polys)
    ox, oz = origin
    if shape is None:
        i0 = int(math.floor((allp[:, 0].min() - ox) / cell_m)) - 1
        i1 = int(math.ceil((allp[:, 0].max() - ox) / cell_m)) + 1
        j0 = int(math.floor((allp[:, 1].min() - oz) / cell_m)) - 1
        j1 = int(math.ceil((allp[:, 1].max() - oz) / cell_m)) + 1
    else:
        (i0, i1), (j0, j1) = shape
    ii, jj = np.meshgrid(np.arange(i0, i1 + 1), np.arange(j0, j1 + 1), indexing="ij")
    pts = np.column_stack([(ii.ravel() + 0.5) * cell_m + ox, (jj.ravel() + 0.5) * cell_m + oz])
    inside = np.zeros(len(pts), dtype=bool)
    for poly in polys:
        inside |= MplPath(poly).contains_points(pts)
    return {(int(a), int(b)) for a, b in zip(ii.ravel()[inside], jj.ravel()[inside])}


def iou(a: set, b: set) -> float:
    if not a and not b:
        return 1.0
    u = len(a | b)
    return len(a & b) / u if u else 0.0


def footprint_iou(model_cells: set[tuple[int, int]], footprint, cell_m: float) -> dict:
    """IoU of the model's ground cells against the spec footprint rasterised on the same stud grid.

    Alignment: the spec polygon is rotated by 0/90/180/270 degrees about its centroid and translated so its
    centroid lands on the centroid of the model's cells (position on the site is arbitrary in both). The best
    rotation wins. Returns {iou, rotation_deg, spec_cells, model_cells}.
    """
    polys = as_polygons(footprint)
    if not model_cells or not polys or not cell_m:
        return {"iou": None, "rotation_deg": None, "spec_cells": 0, "model_cells": len(model_cells)}
    mc = np.array(sorted(model_cells), dtype=float)
    mci, mcj = mc[:, 0].mean(), mc[:, 1].mean()  # model centroid in cell units
    allp = np.vstack(polys)
    c0 = (allp.min(axis=0) + allp.max(axis=0)) / 2
    best = {"iou": -1.0}
    for rot in (0, 90, 180, 270):
        t = math.radians(rot)
        R = np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]])
        local = rasterise([(p - c0) @ R.T for p in polys], cell_m)
        if not local:
            continue
        sc = np.array(sorted(local), dtype=float)
        # integer shift so the raster centroids coincide (an integer shift keeps the raster exact)
        di, dj = int(round(mci - sc[:, 0].mean())), int(round(mcj - sc[:, 1].mean()))
        cells = {(i + di, j + dj) for i, j in local}
        score = iou(model_cells, cells)
        if score > best["iou"]:
            best = {"iou": score, "rotation_deg": rot, "spec_cells": len(cells), "model_cells": len(model_cells)}
    if best["iou"] < 0:
        return {"iou": None, "rotation_deg": None, "spec_cells": 0, "model_cells": len(model_cells)}
    return best
