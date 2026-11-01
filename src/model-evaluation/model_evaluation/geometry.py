"""Geometry of a compiled model against a building spec: scale, height, footprints, IoU, aspect ratio.

Two model.json shapes are read (both engines' compiler output, PLAN.md):
- massing: `bricks: [{x, z, y, w, d, h}]`, x/z in studs (min corner), y/h in plates (brick h=3, plate h=1);
  `options.metersPerStud` gives the scale.
- studio: `parts: [{t, x0, z0, rw, rd, y, ...}]`, x0/z0 min corner in studs, rw/rd the rotated footprint, y the
  bottom in plates; the part height comes from the studio catalogue (`studio_parts.json`, exported from
  src/compiler/studio/engine/parts.js). Studio designs carry no metres-per-stud: the only scale is what the
  author wrote ("1 stud = 2.8 m") in the description or code, used as a *stated* scale when present.
One plate is 0.4 stud tall (3.2 mm / 8 mm), so metres per plate = 0.4 * metersPerStud.

Absolute metrics (height error in metres, ground-plate IoU at true size) need a scale. Scale-invariant metrics
(shape IoU after a best-fit uniform scale, aspect-ratio error) work for both engines and are the cross-engine
comparison.
"""

from __future__ import annotations

import json
import math
import re
from pathlib import Path
from typing import Iterable

import numpy as np
from matplotlib.path import Path as MplPath

STUD_MM = 8.0
PLATE_PER_STUD = 0.4  # 3.2 mm plate / 8 mm stud
# Studio setting parts (people, trees, street furniture) are not the building.
SETTING_KINDS = {"figure", "flower", "flower2", "leaves", "pine", "bush", "lamp", "lantern", "leafplate", "grass",
                 "lily", "foliage", "fence", "flag", "chain"}
SETTING_TAGS = {"veg", "trunk0", "tree", "people", "figure"}
_STUDIO = json.loads((Path(__file__).with_name("studio_parts.json")).read_text())["types"]


def is_studio(model: dict) -> bool:
    return model.get("engine") == "studio" or ("parts" in model and "bricks" not in model)


def stated_meters_per_stud(model: dict) -> float | None:
    """'1 stud = 2.8 m' / '1 stud = about 6.6 m' / '1 stud ~ 4 m' in the description, then the code."""
    pat = re.compile(r"1\s*stud\s*(?:=|≈|~|is)\s*(?:about|approx\.?|approximately|roughly|~)?\s*([0-9]+(?:\.[0-9]+)?)\s*m\b", re.I)
    for text in (model.get("description"), model.get("code")):
        if isinstance(text, str):
            m = pat.search(text)
            if m and float(m.group(1)) > 0:
                return float(m.group(1))
    return None


def scale_of(model: dict) -> tuple[float | None, str | None]:
    """(metres per stud, source) with source in {"model", "scale", "stated", None}."""
    opts = model.get("options") or {}
    for v in (opts.get("metersPerStud"), model.get("metersPerStud")):
        if isinstance(v, (int, float)) and v > 0:
            return float(v), "model"
    for s in (opts.get("scale"), model.get("scale")):
        if isinstance(s, str):
            m = re.match(r"\s*1\s*:\s*([0-9.]+)", s)
            if m and float(m.group(1)) > 0:
                return float(m.group(1)) * STUD_MM / 1000.0, "scale"
        if isinstance(s, (int, float)) and s > 0:  # a bare denominator
            return float(s) * STUD_MM / 1000.0, "scale"
    st = stated_meters_per_stud(model)
    return (st, "stated") if st else (None, None)


def meters_per_stud(model: dict) -> float | None:
    return scale_of(model)[0]


def _studio_height(t: str) -> float:
    T = _STUDIO.get(t)
    if T and T.get("h") is not None:
        return float(T["h"])
    s = str(t).lower()
    return 3.0 if s.startswith(("brick", "round brick")) else 1.0


def boxes(model: dict) -> list[dict]:
    """Every part as {x, z, w, d, y, h, setting} (studs, plates), whichever engine wrote it."""
    out = []
    if is_studio(model):
        for p in model.get("parts") or []:
            T = _STUDIO.get(p.get("t")) or {}
            w = int(p.get("rw") or p.get("w") or T.get("w") or 1)
            d = int(p.get("rd") or p.get("d") or T.get("d") or 1)
            x0 = p.get("x0", round(p.get("x", 0) - w / 2))
            z0 = p.get("z0", round(p.get("z", 0) - d / 2))
            setting = T.get("kind") in SETTING_KINDS or p.get("tag") in SETTING_TAGS or (p.get("o") or {}).get("tag") in SETTING_TAGS
            out.append({"x": int(x0), "z": int(z0), "w": w, "d": d, "y": float(p.get("y", 0)), "h": _studio_height(p.get("t")), "setting": setting})
    else:
        for b in model.get("bricks") or []:
            out.append({"x": int(b.get("x", 0)), "z": int(b.get("z", 0)), "w": int(b.get("w", 1)), "d": int(b.get("d", 1)),
                        "y": float(b.get("y", 0)), "h": float(max(1, b.get("h", 1))), "setting": False})
    return out


def colours(model: dict) -> int:
    if is_studio(model):
        return len({p.get("c") for p in model.get("parts") or []})
    return len({b.get("color") for b in model.get("bricks") or []})


def _plate_cells(bricks: Iterable[dict]) -> dict[int, set[tuple[int, int]]]:
    """Occupied stud cells per (integer) plate level."""
    layers: dict[int, set[tuple[int, int]]] = {}
    for b in bricks:
        x, z, y = int(b.get("x", 0)), int(b.get("z", 0)), int(math.floor(b.get("y", 0)))
        w, d = int(b.get("w", 1)), int(b.get("d", 1))
        top = int(math.ceil(b.get("y", 0) + max(0.25, float(b.get("h", 1)))))
        cells = {(x + i, z + j) for i in range(w) for j in range(d)}
        for p in range(y, max(top, y + 1)):
            layers.setdefault(p, set()).update(cells)
    return layers


def ground_slab_plates(model: dict, layers: dict[int, set] | None = None) -> int:
    """Plates of base slab under the building (0 if none).

    Compiler versions >= 0.1 lay a full-site ground plate at plate 0 (massing.js G=1). A bottom plate that covers
    >= 98% of the bounds rectangle while the plate above covers clearly less is treated as a slab.
    """
    layers = layers if layers is not None else _plate_cells(boxes(model))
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


def heightmap(bs: list[dict]) -> dict[tuple[int, int], float]:
    """Top (plates) of each stud column."""
    hm: dict[tuple[int, int], float] = {}
    for b in bs:
        top = b["y"] + b["h"]
        for i in range(b["w"]):
            for j in range(b["d"]):
                k = (b["x"] + i, b["z"] + j)
                if top > hm.get(k, -1e9):
                    hm[k] = top
    return hm


BUILDING_MIN_FRAC = 0.05   # a column is "building" if it rises >= 5% of the building height above the ground
BUILDING_MIN_PLATES = 4    # ... and at least 4 plates (sidewalks, kerbs and baseplates stay out)
HERO_FRAC = 0.5            # ... and belongs to a connected mass that reaches >= 50% of the building height


def hero_cells(hm: dict[tuple[int, int], float], ground: float, height: float) -> set[tuple[int, int]]:
    """Columns of the building itself: above the threshold, in a 4-connected mass whose peak reaches HERO_FRAC of
    the height. Studio scenes include neighbours (other Loop towers, a mall, the lesser pyramids); low ones drop out,
    and twin towers joined by a skybridge or podium stay together."""
    thr = ground + max(BUILDING_MIN_PLATES, BUILDING_MIN_FRAC * height)
    cand = {k for k, t in hm.items() if t >= thr}
    out, seen = set(), set()
    for start in cand:
        if start in seen:
            continue
        comp, stack = [], [start]
        seen.add(start)
        while stack:
            c = stack.pop()
            comp.append(c)
            for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                n = (c[0] + dx, c[1] + dz)
                if n in cand and n not in seen:
                    seen.add(n)
                    stack.append(n)
        if max(hm[c] for c in comp) - ground >= HERO_FRAC * height:
            out.update(comp)
    return out


def model_geometry(model: dict) -> dict:
    """Scale, heights, ground-plate cells (absolute IoU) and building cells (scale-invariant metrics)."""
    mps, source = scale_of(model)
    studio = is_studio(model)
    bs = boxes(model)
    empty = {"meters_per_stud": mps, "scale_source": source, "top_plate": 0, "slab_plates": 0, "ground_plate": 0,
             "height_plates": 0, "height_m": None, "ground_cells": set(), "ground_area_m2": None, "building_cells": set(),
             "height_studs": 0.0, "long_side_studs": 0, "aspect": None}
    if not bs:
        return empty
    layers = _plate_cells([b for b in bs if not b["setting"]] or bs)
    if studio:
        # studio stands on a baseplate with streets and plazas: ground = the lowest column top of the site
        hm_all = heightmap(bs)
        ground_level = min(hm_all.values())
        slab = 0
    else:
        slab = ground_slab_plates(model, layers)
        ground_level = min(layers) + slab
    bld = [b for b in bs if not b["setting"]] or bs
    hm = heightmap(bld)
    top = max(hm.values())
    height_plates = top - ground_level
    building = hero_cells(hm, ground_level, height_plates)
    ground = set() if studio else layers.get(int(ground_level), set())
    if building:
        xs = [k[0] for k in building]; zs = [k[1] for k in building]
        long_side = max(max(xs) - min(xs) + 1, max(zs) - min(zs) + 1)
    else:
        long_side = 0
    height_studs = height_plates * PLATE_PER_STUD
    return {
        "meters_per_stud": mps, "scale_source": source,
        "top_plate": top, "slab_plates": slab, "ground_plate": ground_level, "height_plates": height_plates,
        "height_m": height_studs * mps if mps else None,
        "ground_cells": ground,
        "ground_area_m2": len(ground) * mps * mps if (mps and ground) else None,
        "building_cells": building,
        "height_studs": height_studs, "long_side_studs": long_side,
        "aspect": height_studs / long_side if long_side else None,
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


def _to_min_corner(polys: list[np.ndarray]) -> list[np.ndarray]:
    lo = np.vstack(polys).min(axis=0)
    return [p - lo for p in polys]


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
        local = rasterise(_to_min_corner([(p - c0) @ R.T for p in polys]), cell_m)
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


def bbox_dims(polys: list[np.ndarray]) -> tuple[float, float]:
    allp = np.vstack(polys)
    span = allp.max(axis=0) - allp.min(axis=0)
    return float(span[0]), float(span[1])


def spec_aspect(height_m: float | None, footprint) -> float | None:
    """Spec height / long side of the footprint's bounding box (unitless)."""
    polys = as_polygons(footprint)
    if not height_m or not polys:
        return None
    long_side = max(bbox_dims(polys))
    return height_m / long_side if long_side else None


def shape_iou(model_cells: set[tuple[int, int]], footprint) -> dict:
    """Scale-invariant footprint IoU. For each 90-degree rotation of the spec polygon, a uniform scale maps the
    spec's bounding box onto the model's (geometric mean of the two axis ratios, so a stretched plan still
    loses), the spec is rasterised on the model's stud grid, centroids are aligned, and the best IoU is kept."""
    polys = as_polygons(footprint)
    if not model_cells or not polys:
        return {"iou": None, "rotation_deg": None, "scale_m_per_stud": None}
    mc = np.array(sorted(model_cells), dtype=float)
    mw = mc[:, 0].max() - mc[:, 0].min() + 1
    md = mc[:, 1].max() - mc[:, 1].min() + 1
    mci, mcj = mc[:, 0].mean(), mc[:, 1].mean()
    allp = np.vstack(polys)
    c0 = (allp.min(axis=0) + allp.max(axis=0)) / 2
    best = {"iou": -1.0, "rotation_deg": None, "scale_m_per_stud": None}
    for rot in (0, 90, 180, 270):
        t = math.radians(rot)
        R = np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]])
        rp = _to_min_corner([(p - c0) @ R.T for p in polys])  # grid edges on the bbox edges
        sw, sd = bbox_dims(rp)
        cell = math.sqrt(max(sw, 1e-9) * max(sd, 1e-9) / (mw * md))  # metres per model stud, uniform
        local = rasterise(rp, cell)
        if not local:
            continue
        sc = np.array(sorted(local), dtype=float)
        di, dj = int(round(mci - sc[:, 0].mean())), int(round(mcj - sc[:, 1].mean()))
        cells = {(i + di, j + dj) for i, j in local}
        score = iou(model_cells, cells)
        if score > best["iou"]:
            best = {"iou": score, "rotation_deg": rot, "scale_m_per_stud": cell}
    if best["iou"] < 0:
        return {"iou": None, "rotation_deg": None, "scale_m_per_stud": None}
    return best


# ---------- silhouette ----------

SILHOUETTE_BANDS = 10


def silhouette_profile(model: dict, bands: int = SILHOUETTE_BANDS) -> list[float] | None:
    """Per-height-band footprint area of the building, scale-invariant.

    The building's height (ground to top, plates) is cut into `bands` equal bands; each band's value is the mean
    number of building cells per plate in it (cells of the hero mass only, see hero_cells), divided by the largest
    band value. A slab tower is [1, 1, ..., 1]; a pyramid falls towards 0; setbacks are steps. None when empty."""
    g = model_geometry(model)
    if not g["building_cells"] or not g["height_plates"]:
        return None
    bs = [b for b in boxes(model) if not b["setting"]] or boxes(model)
    layers = _plate_cells(bs)
    hero = g["building_cells"]
    ground, h = g["ground_plate"], g["height_plates"]
    plates = sorted(p for p in layers if ground <= p < ground + h)
    if not plates:
        return None
    sums, counts = [0.0] * bands, [0] * bands
    for p in plates:
        i = min(bands - 1, int((p - ground) / h * bands))
        sums[i] += len(layers[p] & hero)
        counts[i] += 1
    vals = [s / c if c else 0.0 for s, c in zip(sums, counts)]
    # bands with no plate (very short models) take the value below them
    for i in range(1, bands):
        if counts[i] == 0:
            vals[i] = vals[i - 1]
    top = max(vals)
    return [round(v / top, 4) for v in vals] if top > 0 else None


def silhouette_error(profile: list[float] | None, reference: list[float] | None) -> float | None:
    """Mean absolute difference of two normalised silhouette profiles (0 = same massing, 1 = nothing alike)."""
    if not profile or not reference or len(profile) != len(reference):
        return None
    return float(np.mean(np.abs(np.asarray(profile) - np.asarray(reference))))
