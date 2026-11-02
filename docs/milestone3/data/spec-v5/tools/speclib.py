"""BrickSpec v1 helpers for dataset v3: footprint simplification, raster IoU, schema checker, prompt/completion text."""
import json
import math

import numpy as np

COLOURS = {"white", "lightgray", "darkgray", "black", "tan", "darktan", "reddishbrown", "darkred", "red", "sandgreen",
           "darkgreen", "green", "darkblue", "blue", "mediumblue", "transblack", "transclear", "pearlgold", "yellow", "orange"}
ROOFS = {"flat", "pyramid", "hip", "dome", "spire", "cone"}
TOWER_ROOFS = {"spire", "dome", "cone", "flat"}


def tower_rh(roof, r):
    """Roof height the expander puts on top of a tower shaft (spec.js defaults)."""
    return {"flat": 0, "dome": r, "cone": 2 * r, "spire": 4 * r}[roof]


def tips_to_shafts(spec):
    """Teacher towers are written with their TIP height; the expander adds the roof above height_m."""
    for t in spec.get("towers", []):
        t["height_m"] = max(1.0, t["height_m"] - tower_rh(t["roof"], t["r_m"]))
    return spec
TOP_KEYS = {"tiers", "roof", "twist_deg", "taper_top", "courtyard_inset_m", "towers", "colours", "bands_every_m"}
V2_KEYS = {"lean_deg", "lean_dir_deg", "openings", "masses", "bridges"}
COLOUR_KEYS = {"wall", "trim", "roof", "base", "glass"}


# ---------------------------------------------------------------- geometry
def _pip(px, pz, poly):
    poly = np.asarray(poly, float)
    x, z = poly[:, 0], poly[:, 1]
    x2, z2 = np.roll(x, -1), np.roll(z, -1)
    ins = np.zeros(px.shape, bool)
    for a, b, c, d in zip(x, z, x2, z2):
        if b == d:
            continue
        ins ^= ((b > pz) != (d > pz)) & (px < (c - a) * (pz - b) / (d - b) + a)
    return ins


def raster(poly, bbox, n=160):
    x0, z0, x1, z1 = bbox
    s = max(x1 - x0, z1 - z0) / n
    xs = x0 + (np.arange(int((x1 - x0) / s) + 1) + 0.5) * s
    zs = z0 + (np.arange(int((z1 - z0) / s) + 1) + 0.5) * s
    X, Z = np.meshgrid(xs, zs)
    return _pip(X, Z, poly)


def iou(a, b):
    pa, pb = np.asarray(a, float), np.asarray(b, float)
    allp = np.vstack([pa, pb])
    bbox = (*allp.min(0), *allp.max(0))
    ra, rb = raster(pa, bbox), raster(pb, bbox)
    return float((ra & rb).sum() / max(1, (ra | rb).sum()))


def inside(poly, x, z):
    return bool(_pip(np.array([[x]]), np.array([[z]]), poly)[0, 0])


def _dp(pts, eps):
    if len(pts) < 3:
        return pts
    a, b = np.array(pts[0]), np.array(pts[-1])
    ab = b - a
    L = np.hypot(*ab)
    best, idx = -1, 0
    for i in range(1, len(pts) - 1):
        p = np.array(pts[i])
        d = abs(ab[0] * (a[1] - p[1]) - ab[1] * (a[0] - p[0])) / L if L > 0 else np.hypot(*(p - a))
        if d > best:
            best, idx = d, i
    if best > eps:
        return _dp(pts[:idx + 1], eps)[:-1] + _dp(pts[idx:], eps)
    return [pts[0], pts[-1]]


def simplify(fp, max_pts=16):
    """Douglas-Peucker on the closed ring (split at the farthest pair), growing eps until <= max_pts vertices.
    Output in local metres shifted to min 0, rounded (integers for >= 40 m buildings, else 0.5 m)."""
    p = [list(map(float, q)) for q in fp]
    if p[0] == p[-1]:
        p = p[:-1]
    arr = np.array(p)
    span = float(max(arr.max(0) - arr.min(0)))
    i0 = int(np.argmin(arr[:, 0] + arr[:, 1]))
    p = p[i0:] + p[:i0]
    j = int(np.argmax(((np.array(p) - np.array(p[0])) ** 2).sum(1)))
    eps = span * 0.002
    out = p
    while True:
        ring = _dp(p[:j + 1], eps)[:-1] + _dp(p[j:] + [p[0]], eps)[:-1]
        if len(ring) <= max_pts:
            out = ring
            break
        eps *= 1.25
    a = np.array(out)
    a -= arr.min(0)
    q = 1.0 if span >= 40 else 0.5
    a = np.round(a / q) * q
    res = []
    for x, z in a.tolist():
        x = int(x) if float(x).is_integer() else x
        z = int(z) if float(z).is_integer() else z
        if not res or res[-1] != [x, z]:
            res.append([x, z])
    if len(res) > 1 and res[0] == res[-1]:
        res.pop()
    full = (np.array(p) - arr.min(0)).tolist()
    return res, iou(res, full)


def bbox(fp):
    a = np.asarray(fp, float)
    return (*a.min(0), *a.max(0))


# ---------------------------------------------------------------- schema
def check(spec, height=None, fp=None):
    """Return a list of problems (empty = valid). Mirrors SPEC.md; stricter on heights and placement."""
    e = []
    if not isinstance(spec, dict):
        return ["not an object"]
    if V2_KEYS & set(spec) or spec.get("roof", {}).get("type") in ("shell", "ogive"):
        # BrickSpec v2 teacher specs: validated by spec.js in the gate (strict schema), only field names here
        return [f"unknown field {k}" for k in spec if k not in TOP_KEYS | V2_KEYS]
    for k in spec:
        if k not in TOP_KEYS:
            e.append(f"unknown field {k}")
    t = spec.get("tiers")
    if not isinstance(t, list) or not t:
        return e + ["tiers missing/empty"]
    prev = 0
    for i, tier in enumerate(t):
        if set(tier) - {"top_m", "inset_m", "scale"}:
            e.append(f"tier {i} unknown keys")
        if ("inset_m" in tier) == ("scale" in tier):
            e.append(f"tier {i} needs exactly one of inset_m/scale")
        top = tier.get("top_m")
        if not isinstance(top, (int, float)) or top <= prev:
            e.append(f"tier {i} top_m not increasing")
        else:
            prev = top
        if "scale" in tier and not (0 < tier["scale"] <= 1):
            e.append(f"tier {i} scale out of (0,1]")
        if "inset_m" in tier and tier["inset_m"] < 0:
            e.append(f"tier {i} inset < 0")
    r = spec.get("roof", {"type": "flat", "height_m": 0, "scale": 1})
    if set(r) - {"type", "height_m", "scale"} or r.get("type") not in ROOFS:
        e.append("bad roof")
    if not (0 <= r.get("height_m", 0)) or not (0 < r.get("scale", 1) <= 1):
        e.append("bad roof numbers")
    if not (0 <= spec.get("taper_top", 0) <= 0.9):
        e.append("taper_top out of range")
    if spec.get("courtyard_inset_m", 0) < 0:
        e.append("courtyard < 0")
    if spec.get("bands_every_m", 0) < 0:
        e.append("bands < 0")
    if not isinstance(spec.get("twist_deg", 0), (int, float)):
        e.append("twist not a number")
    towers = spec.get("towers", [])
    for i, tw in enumerate(towers):
        if set(tw) != {"u", "v", "r_m", "height_m", "roof"}:
            e.append(f"tower {i} keys")
            continue
        if not (0 <= tw["u"] <= 1 and 0 <= tw["v"] <= 1) or tw["r_m"] <= 0 or tw["height_m"] <= 0:
            e.append(f"tower {i} numbers")
        if tw["roof"] not in TOWER_ROOFS:
            e.append(f"tower {i} roof")
        if fp is not None:
            x0, z0, x1, z1 = bbox(fp)
            if not inside(fp, x0 + tw["u"] * (x1 - x0), z0 + tw["v"] * (z1 - z0)):
                e.append(f"tower {i} centre outside footprint")
    c = spec.get("colours", {})
    if set(c) - COLOUR_KEYS:
        e.append("colour keys")
    for v in c.values():
        if v not in COLOURS:
            e.append(f"colour {v}")
    first = t[0]
    if first.get("scale", 1) < 0.93 or first.get("inset_m", 0) > 3:
        e.append("first tier does not cover the footprint")
    if height:
        top = t[-1]["top_m"] + r.get("height_m", 0)
        top = max([top] + [tw["height_m"] + tower_rh(tw["roof"], tw["r_m"]) for tw in towers if tw.get("roof") in TOWER_ROOFS])
        if abs(top - height) / height > 0.08:
            e.append(f"height {top:.1f} vs {height:.1f}")
    return e


# ---------------------------------------------------------------- text
def num(x, nd=2):
    x = round(float(x), nd)
    return int(x) if x.is_integer() else x


def _canon_body(spec, out):
    if spec.get("tiers"):
        out["tiers"] = []
    for t in spec.get("tiers", []):
        d = {"top_m": num(t["top_m"], 1)}
        if "inset_m" in t:
            d["inset_m"] = num(t["inset_m"], 1)
        else:
            d["scale"] = num(t.get("scale", 1), 2)
        out["tiers"].append(d)
    r = spec.get("roof")
    if r and r["type"] != "flat":
        out["roof"] = {"type": r["type"]}
        if "height_m" in r:
            out["roof"]["height_m"] = num(r["height_m"], 1)
        out["roof"]["scale"] = num(r.get("scale", 1), 2)
        for k in ("count", "dir_deg"):
            if k in r:
                out["roof"][k] = num(r[k], 0)
    for k, nd in (("twist_deg", 0), ("taper_top", 2), ("courtyard_inset_m", 1), ("lean_deg", 1), ("lean_dir_deg", 0)):
        if spec.get(k):
            out[k] = num(spec[k], nd)
    if spec.get("openings"):
        out["openings"] = [{"face": o["face"], "count": int(o.get("count", 1)), "width_m": num(o["width_m"], 1),
                            "height_m": num(o["height_m"], 1), "kind": o.get("kind", "arch")} for o in spec["openings"]]
    return out


def canonical(spec):
    """Fixed key order, rounded numbers; default-valued optional fields are dropped (short completions)."""
    out = {}
    if spec.get("masses"):
        _canon_body(spec, out)
        out["masses"] = []
        for m in spec["masses"]:
            mm = {k: m[k] for k in ("part", "rect", "circle", "poly") if k in m}
            out["masses"].append(_canon_body(m, mm))
        if spec.get("bridges"):
            out["bridges"] = [{k: num(b[k], 1) for k in ("from", "to", "at_m", "height_m", "width_m", "extend_m") if k in b}
                              for b in spec["bridges"]]
    else:
        out["tiers"] = []
        _canon_body(spec, out)
    if spec.get("towers"):
        out["towers"] = [{"u": num(t["u"], 2), "v": num(t["v"], 2), "r_m": num(t["r_m"], 1),
                          "height_m": num(t["height_m"], 1), "roof": t["roof"]} for t in spec["towers"]]
    out["colours"] = {k: spec["colours"][k] for k in ("wall", "trim", "roof", "base", "glass") if k in spec["colours"]}
    if spec.get("bands_every_m"):
        out["bands_every_m"] = num(spec["bands_every_m"], 1)
    return out


def completion(spec):
    return json.dumps(canonical(spec), separators=(", ", ": "))


def fp_text(fp):
    return json.dumps(fp, separators=(",", ":"))


def prompt(name, city, btype, height, fp, desc, instr="Write the BrickSpec JSON."):
    head = f"Building: {name}, {city} (type: {btype})" if city else f"Building: {name} (type: {btype})"
    lines = [head, f"Height: {num(height, 1)} m",
             f"Footprint (local metres, x east, z south, simplified): {fp_text(fp)}"]
    if desc:
        lines.append(f"Description: {desc}")
    lines.append(instr)
    return "\n".join(lines)


def words60(text, limit=60):
    """First sentences of text up to `limit` words (cut at a sentence end when possible)."""
    w = text.split()
    if len(w) <= limit:
        return text.strip()
    cut = " ".join(w[:limit])
    k = cut.rfind(". ")
    if k > len(cut) * 0.4:
        return cut[:k + 1]
    return cut.rstrip(",;:") + "..."


def _area(p):
    a = np.asarray(p, float)
    return 0.5 * abs(np.dot(a[:, 0], np.roll(a[:, 1], -1)) - np.dot(a[:, 1], np.roll(a[:, 0], -1)))


def simplify_vw(fp, max_pts=16):
    """Visvalingam-Whyatt: drop the vertex whose triangle with its neighbours is smallest, until max_pts remain."""
    p = [list(map(float, q)) for q in fp]
    if p[0] == p[-1]:
        p = p[:-1]
    while len(p) > max_pts:
        n = len(p)
        best, bi = None, 0
        for i in range(n):
            t = _area([p[i - 1], p[i], p[(i + 1) % n]])
            if best is None or t < best:
                best, bi = t, i
        p.pop(bi)
    return p


def simplify_best(fp, max_pts=16):
    """Best of Douglas-Peucker and Visvalingam-Whyatt by raster IoU vs the full outline (same rounding)."""
    a, qa = simplify(fp, max_pts)
    vw = simplify_vw(fp, max_pts)
    b, qb = simplify(vw, max_pts)            # reuse rounding/shift; vw already <= max_pts
    arr = np.array(fp, float)
    full = (arr - arr.min(0)).tolist()
    sh = np.array(vw).min(0) - arr.min(0)    # vw output was shifted by its own min; undo for a fair IoU
    b = [[x + float(sh[0]) if False else x, z] for x, z in b]
    b2 = (np.array(b, float) + sh).tolist()
    qb = iou(b2, full)
    if qb > qa:
        q = 1.0 if float(max(arr.max(0) - arr.min(0))) >= 40 else 0.5
        out = [[num(round(x / q) * q, 1), num(round(z / q) * q, 1)] for x, z in b2]
        return out, qb
    return a, qa
