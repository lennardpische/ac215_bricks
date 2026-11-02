"""Build dataset spec-v5 -> ../work/candidates-*.jsonl (gated by gate.py, written out by finalize.py).

spec-v5 = spec-v4 rows (same seed, same order, identical) + teacher BrickSpecs for the new real buildings of
buildings-rest.jsonl (teacher_new.py, train only) + feature-balanced BrickSpec v2 augmentations on real train
footprints (v2aug.py, separate seed 2155).

python3 build_v5.py --extra-buildings ../../spec-v4/work/extra-v3-keys.jsonl
"""
import argparse
import copy
import json
import math
import os
import random

import numpy as np

import speclib as L
import teacher_specs as TS
import teacher_new as TN
import v2aug as V2

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.normpath(os.path.join(HERE, "..", ".."))
OUT = os.path.normpath(os.path.join(HERE, ".."))

VAL_REAL = ["flatiron", "hagia-sophia", "transamerica", "washington"]
TEST_REAL = ["chrysler", "gherkin", "pisa", "taj-mahal", "willis", "brandenburg"]
ALIAS = {"brandenburg": "brandenburg-gate"}
N_AUG = 15
REAL_COPIES = 2           # upweight: each real teacher example appears twice in train
N_PROC = {"train": 420, "val": 40, "test": 40}

PALETTES = [
    ("glass", ("transblack", "lightgray", "darkgray", "darkgray", "transblack"), "dark glass curtain walls"),
    ("glass", ("transclear", "white", "lightgray", "lightgray", "transclear"), "clear glass and white mullions"),
    ("glass", ("mediumblue", "lightgray", "lightgray", "darkgray", "transclear"), "blue mirror glass"),
    ("stone", ("tan", "white", "darkgray", "darktan", "transblack"), "pale limestone with white trim"),
    ("stone", ("white", "lightgray", "darkgray", "lightgray", "transblack"), "white marble"),
    ("stone", ("darktan", "tan", "darkgray", "darkgray", "transblack"), "sandstone"),
    ("brick", ("reddishbrown", "white", "darkgray", "darkgray", "transblack"), "red brick with white stone trim"),
    ("brick", ("darkred", "tan", "darkgray", "darkgray", "transblack"), "dark red brick with tan bands"),
    ("concrete", ("lightgray", "darkgray", "lightgray", "darkgray", "transblack"), "exposed grey concrete"),
    ("metal", ("lightgray", "white", "lightgray", "darkgray", "transclear"), "stainless steel and glass"),
    ("metal", ("black", "darkgray", "black", "black", "transblack"), "black steel and bronze glass"),
    ("green", ("sandgreen", "white", "lightgray", "darkgray", "transclear"), "green-tinted glass"),
]
ROOF_COLOURS = {"dome": ["sandgreen", "pearlgold", "lightgray", "darkgreen", "white"],
                "hip": ["darkgray", "reddishbrown", "darkred", "sandgreen"],
                "pyramid": ["darkgray", "pearlgold", "sandgreen", "darkgreen"],
                "cone": ["darkgray", "darkgreen", "reddishbrown", "white"],
                "spire": ["lightgray", "pearlgold", "darkgray"]}
CITIES = ["Chicago", "London", "Paris", "Madrid", "Lisbon", "Berlin", "Vienna", "Prague", "Istanbul", "Cairo", "Dubai",
          "Mumbai", "Singapore", "Hong Kong", "Shanghai", "Tokyo", "Seoul", "Sydney", "Melbourne", "Toronto",
          "Montreal", "Boston", "New York", "San Francisco", "Seattle", "Mexico City", "Bogota", "Lima", "Santiago",
          "Buenos Aires", "Sao Paulo", "Johannesburg", "Nairobi", "Lagos", "Casablanca", "Rome", "Milan", "Athens",
          "Warsaw", "Stockholm", "Oslo", "Copenhagen", "Amsterdam", "Brussels", "Zurich", "Dublin", "Edinburgh",
          "Kuala Lumpur", "Jakarta", "Bangkok"]
NAME_A = ["Harbour", "Meridian", "Crown", "Union", "Granite", "Riverside", "Summit", "Beacon", "Liberty", "Park",
          "Central", "Pioneer", "Atlas", "Aurora", "Heritage", "Lakeside", "Market", "Station", "Royal", "Civic",
          "Northgate", "Southbank", "Westfield", "Eastside", "Cathedral", "Garden", "Victoria", "Hudson", "Orchard",
          "Phoenix"]


def W(n):
    return {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight"}.get(n, str(n))


def fmt(x):
    x = round(x, 1)
    return str(int(x)) if float(x).is_integer() else str(x)


def load_buildings(extra=None):
    B = {}
    for f in ["buildings.jsonl", "buildings-rest40.jsonl"]:
        for l in open(os.path.join(DATA, f)):
            d = json.loads(l)
            B[d["key"]] = d
    X = {}
    if extra and os.path.exists(extra):
        for l in open(extra):
            d = json.loads(l)
            if d.get("key") not in B:
                X[d["key"]] = d
    return B, X


def heldout_keys():
    ks = set()
    for s in ["val", "test"]:
        for l in open(os.path.join(DATA, "train-v1", f"{s}.jsonl")):
            k = json.loads(l)["meta"].get("building_key")
            if k:
                ks.add(k)
    return ks


def nudge_towers(spec, fp):
    """Move tower centres that fall outside the outline toward the centroid until inside."""
    x0, z0, x1, z1 = L.bbox(fp)
    a = np.asarray(fp, float)
    cu, cv = (a[:, 0].mean() - x0) / (x1 - x0), (a[:, 1].mean() - z0) / (z1 - z0)
    for t in spec.get("towers", []):
        for k in range(21):
            u = t["u"] + (cu - t["u"]) * k / 20
            v = t["v"] + (cv - t["v"]) * k / 20
            u, v = round(u, 2), round(v, 2)
            if L.inside(fp, x0 + u * (x1 - x0), z0 + v * (z1 - z0)):
                t["u"], t["v"] = u, v
                break
    return spec


# ---------------------------------------------------------------- augmentation sampler (description -> spec)
def corners_inside(fp, inset=0.08):
    x0, z0, x1, z1 = L.bbox(fp)
    out = []
    for u, v in [(inset, inset), (1 - inset, inset), (1 - inset, 1 - inset), (inset, 1 - inset)]:
        nudged = nudge_towers({"towers": [{"u": u, "v": v}]}, fp)["towers"][0]
        out.append((nudged["u"], nudged["v"]))
    return out


def sample_design(rng, fp, height=None, kind_bias=None):
    """Sample one coherent design on this footprint; returns (spec, description words, type, height)."""
    x0, z0, x1, z1 = L.bbox(fp)
    w, d = x1 - x0, z1 - z0
    span, small = max(w, d), min(w, d)
    archs = ["setback", "slab", "obelisk", "twist", "profiled", "courtyard", "dome", "church", "pyramid",
             "campanile", "ziggurat", "corner", "podium"]
    weights = [14, 8, 6, 6, 6, 9, 9, 8, 4, 4, 5, 6, 9]
    if kind_bias:
        weights = [x * (3 if a in kind_bias else 1) for a, x in zip(archs, weights)]
    a = rng.choices(archs, weights)[0]
    pal_kind, pal, pal_words = rng.choice(PALETTES)
    colours = list(pal)
    spec = {"tiers": [], "roof": {"type": "flat", "height_m": 0, "scale": 1}, "twist_deg": 0, "taper_top": 0,
            "courtyard_inset_m": 0, "towers": [], "colours": {}, "bands_every_m": 0}
    words = []

    def tower_h(lo, hi):
        return rng.uniform(lo, hi) * small

    if a in ("setback", "slab", "obelisk", "twist", "profiled", "podium"):
        btype = rng.choice(["tower", "office tower", "residential tower", "hotel tower"])
        H = height or min(600, max(30, tower_h(1.5, 6)))
        if not height and small > 80:
            H = min(H, rng.uniform(80, 320))
        roll = rng.random()
        if roll < 0.3:
            rh = rng.uniform(0.07, 0.17) * H
            roof = {"type": "spire", "height_m": rh, "scale": round(rng.uniform(0.1, 0.3), 2)}
            rwords = f"crowned by a {fmt(rh)} m spire"
        elif roll < 0.45:
            rh = rng.uniform(0.04, 0.09) * H
            roof = {"type": "pyramid", "height_m": rh, "scale": round(rng.uniform(0.6, 1.0), 2)}
            rwords = f"capped with a {fmt(rh)} m pyramidal roof"
        elif roll < 0.52:
            rh = rng.uniform(0.03, 0.07) * H
            roof = {"type": "dome", "height_m": rh, "scale": round(rng.uniform(0.5, 0.9), 2)}
            rwords = f"finished with a {fmt(rh)} m dome"
        else:
            rh, roof, rwords = 0, {"type": "flat", "height_m": 0, "scale": 1}, "flat roof"
        Hs = H - rh
        if a == "setback":
            n = rng.randint(2, 5)
            podium = rng.random() < 0.6
            tops, s, scales = [], 1.0, []
            levels = sorted(rng.sample(range(15, 95, 5), n - 1))
            if podium:
                ph = max(6, 0.065 * H, min(0.2 * Hs, rng.uniform(0.06, 0.18) * Hs))
                spec["tiers"].append({"top_m": ph, "inset_m": 0})
                words.append(f"a {fmt(ph)} m podium filling the site")
            for i, lv in enumerate(levels + [100]):
                top = Hs * lv / 100
                if spec["tiers"] and top <= spec["tiers"][-1]["top_m"] + 2:
                    continue
                if i > 0 or podium:
                    s *= rng.uniform(0.7, 0.9)
                spec["tiers"].append({"top_m": top, "scale": s if (i > 0 or podium) else 1.0})
            spec["tiers"][0] = {"top_m": spec["tiers"][0]["top_m"], "inset_m": 0}
            k = len(spec["tiers"]) - 1
            if k:
                lv = ", ".join(fmt(t["top_m"]) for t in spec["tiers"][:-1])
                words.append(f"{W(k)} setback{'s' if k > 1 else ''} at {lv} m stepping the shaft in to "
                             f"{int(round(spec['tiers'][-1].get('scale', 1) * 100))}% of the base")
        elif a == "slab":
            spec["tiers"].append({"top_m": Hs, "inset_m": 0})
            words.append("rising sheer from the street with no setbacks")
        elif a == "obelisk":
            tp = round(rng.uniform(0.3, 0.8), 2)
            spec["tiers"].append({"top_m": Hs, "scale": 1.0})
            spec["taper_top"] = tp
            words.append(f"tapering continuously to {int(round((1 - tp) * 100))}% of its base width at the top")
        elif a == "twist":
            tw = rng.choice([30, 45, 60, 90, 120])
            pod = max(6, 0.08 * Hs)
            spec["tiers"] = [{"top_m": pod, "inset_m": 0}, {"top_m": Hs, "scale": 0.8}]
            spec["twist_deg"] = tw
            words.append(f"a {fmt(pod)} m podium filling the plot, then a shaft at 80% of the plan")
            if rng.random() < 0.5:
                spec["taper_top"] = round(rng.uniform(0.1, 0.4), 2)
                words.append(f"twisting {tw} degrees from base to top while tapering to "
                             f"{int(round((1 - spec['taper_top']) * 100))}%")
            else:
                words.append(f"each floor rotated so the tower twists {tw} degrees from base to top")
        elif a == "profiled":
            mode = rng.choice(["bulging", "waisted", "flared"])
            if mode == "bulging":
                prof = [(0.25, 0.95), (0.6, 1.0), (0.8, 0.85), (1.0, 0.6)]
                words.append("a bulging cigar-shaped profile, widest at mid-height and closing in toward the top")
            elif mode == "waisted":
                prof = [(0.2, 1.0), (0.5, 0.75), (0.8, 0.82), (1.0, 0.9)]
                words.append("a waisted profile, narrowing to about three quarters of its width at mid-height and flaring at the crown")
            else:
                prof = [(0.3, 0.95), (0.7, 0.85), (1.0, 0.7)]
                words.append("a gently tapering profile in three stages")
            for f, s in prof:
                spec["tiers"].append({"top_m": Hs * f, "scale": s})
        else:  # podium + slender tower
            ph = max(rng.uniform(8, 30), 0.065 * H)
            s = rng.uniform(0.35, 0.6)
            spec["tiers"] = [{"top_m": ph, "inset_m": 0}, {"top_m": Hs, "scale": s}]
            words.append(f"a {fmt(ph)} m podium covering the whole plot with a slender shaft at "
                         f"{int(round(s * 100))}% of its size rising above")
        spec["roof"] = roof
        words.append(rwords)
        if rng.random() < 0.35:
            b = rng.choice([4, 8, 12, 20, 30])
            spec["bands_every_m"] = b
            words.append(f"horizontal bands every {b} m")
    elif a in ("courtyard", "ziggurat", "pyramid"):
        if a == "courtyard":
            btype = rng.choice(["civic", "campus", "museum", "office block", "palace"])
            H = height or rng.uniform(12, 45)
            ring = max(5, min(small * rng.uniform(0.15, 0.3), 30))
            spec["tiers"].append({"top_m": H, "inset_m": 0})
            spec["courtyard_inset_m"] = ring
            words.append(f"perimeter ranges {fmt(ring)} m deep round a central courtyard")
            if rng.random() < 0.5:
                rh = rng.uniform(4, 9)
                spec["tiers"][0]["top_m"] = H - rh
                spec["roof"] = {"type": "hip", "height_m": rh, "scale": 1.0}
                words.append("under pitched hipped roofs")
            if rng.random() < 0.4:
                u, v = rng.choice(corners_inside(fp, 0.5)[:1] + [(0.5, 0.06)])
                th = H * rng.uniform(1.6, 2.6)
                tw = nudge_towers({"towers": [{"u": u, "v": v}]}, fp)["towers"][0]
                spec["towers"].append({"u": tw["u"], "v": tw["v"], "r_m": max(2.5, small * 0.06), "height_m": th,
                                       "roof": rng.choice(["spire", "cone", "dome"])})
                words.append(f"a {fmt(th)} m clock tower on the main front")
                H = th
        elif a == "ziggurat":
            btype = rng.choice(["monument", "temple", "terraced building"])
            n = rng.randint(3, 6)
            H = height or min(small * rng.uniform(0.3, 0.8), 120)
            s = 1.0
            for i in range(n):
                spec["tiers"].append({"top_m": H * (i + 1) / n, "scale": round(s, 2)})
                s *= rng.uniform(0.7, 0.85)
            words.append(f"{W(n)} stacked terraces of equal height, each smaller than the one below")
        else:
            btype = rng.choice(["monument", "pyramid"])
            H = height or min(small * rng.uniform(0.4, 0.9), 200)
            base = rng.uniform(0.03, 0.1) * H
            spec["tiers"].append({"top_m": base, "scale": 1.0})
            spec["roof"] = {"type": "pyramid", "height_m": H - base, "scale": 1.0}
            words.append(f"a square-sloped pyramid rising from a {fmt(base)} m base course to its apex")
    elif a in ("dome", "church", "campanile", "corner"):
        if a == "dome":
            btype = rng.choice(["civic", "rotunda", "capitol", "library", "mosque"])
            body = height * rng.uniform(0.35, 0.5) if height else rng.uniform(12, 30)
            spec["tiers"].append({"top_m": body, "inset_m": 0})
            drum = body + rng.uniform(4, 12)
            ds = round(rng.uniform(0.35, 0.65), 2)
            spec["tiers"].append({"top_m": drum, "scale": ds})
            dh = (height - drum) if height and height > drum + 5 else small * ds * rng.uniform(0.35, 0.55)
            spec["roof"] = {"type": "dome", "height_m": dh, "scale": round(rng.uniform(0.85, 1.0), 2)}
            H = drum + dh
            words.append(f"a {fmt(body)} m main block with a drum carrying a large central dome to {fmt(H)} m")
            if rng.random() < 0.4:
                mh = H * rng.uniform(1.1, 1.5)
                for u, v in corners_inside(fp):
                    spec["towers"].append({"u": u, "v": v, "r_m": max(1.5, small * 0.03), "height_m": mh, "roof": "cone"})
                words.append(f"four slender corner minarets {fmt(mh)} m tall")
                H = mh
        elif a == "church":
            btype = rng.choice(["church", "cathedral", "chapel"])
            wall = rng.uniform(12, 40)
            rh = wall * rng.uniform(0.3, 0.5)
            spec["tiers"].append({"top_m": wall, "inset_m": 0})
            spec["roof"] = {"type": "hip", "height_m": rh, "scale": 1.0}
            words.append(f"nave walls {fmt(wall)} m high under a steep {fmt(rh)} m roof")
            th = (wall + rh) * rng.uniform(1.6, 3.2)
            if height:
                th = height
            if rng.random() < 0.5:
                horiz = w >= d
                pts = [(0.1, 0.35), (0.1, 0.65)] if horiz else [(0.35, 0.1), (0.65, 0.1)]
                for u, v in pts:
                    t = nudge_towers({"towers": [{"u": u, "v": v}]}, fp)["towers"][0]
                    spec["towers"].append({"u": t["u"], "v": t["v"], "r_m": max(2, small * 0.1), "height_m": th, "roof": "spire"})
                words.append(f"twin west towers with spires to {fmt(th)} m")
            else:
                spec["towers"].append({"u": 0.5, "v": 0.5, "r_m": max(2, small * 0.08), "height_m": th, "roof": "spire"})
                spec["towers"] = nudge_towers(spec, fp)["towers"]
                words.append(f"a single spire over the crossing to {fmt(th)} m")
            H = th
        elif a == "campanile":
            btype = rng.choice(["tower", "bell tower", "clock tower"])
            H = height or small * rng.uniform(3, 8)
            shaft = H * rng.uniform(0.6, 0.75)
            bel = shaft + H * rng.uniform(0.08, 0.14)
            spec["tiers"] = [{"top_m": shaft, "scale": 1.0}, {"top_m": bel, "scale": round(rng.uniform(0.85, 1.0), 2)}]
            rt = rng.choice(["pyramid", "spire", "cone"])
            spec["roof"] = {"type": rt, "height_m": H - bel, "scale": 1.0}
            words.append(f"a plain shaft to {fmt(shaft)} m, a belfry stage above, and a {rt} roof to {fmt(H)} m")
        else:
            btype = rng.choice(["castle", "palace", "civic", "mansion"])
            body = height * 0.6 if height else rng.uniform(10, 35)
            spec["tiers"].append({"top_m": body, "inset_m": 0})
            th = (height or body * rng.uniform(1.3, 1.8))
            rf = rng.choice(["cone", "dome", "flat"])
            for u, v in corners_inside(fp):
                spec["towers"].append({"u": u, "v": v, "r_m": max(2, small * 0.07), "height_m": th, "roof": rf})
            H = th
            words.append(f"a {fmt(body)} m main block with four round corner turrets rising to {fmt(th)} m"
                         + ("" if rf == "flat" else f" under {rf} caps"))
        if rng.random() < 0.3 and spec["roof"]["type"] == "flat":
            spec["bands_every_m"] = rng.choice([4, 6, 10])
    else:
        raise AssertionError(a)
    # colours
    rt = spec["roof"]["type"]
    if rt in ROOF_COLOURS and rng.random() < 0.7:
        colours[2] = rng.choice(ROOF_COLOURS[rt])
        words.append(f"{colours[2].replace('sandgreen', 'verdigris green').replace('pearlgold', 'gilded gold').replace('reddishbrown', 'terracotta').replace('darkgray', 'slate grey').replace('lightgray', 'silver').replace('darkgreen', 'dark green').replace('darkred', 'dark red')} {rt} roof".replace('spire roof', 'spire'))
    spec["colours"] = dict(zip(("wall", "trim", "roof", "base", "glass"), colours))
    words.append(pal_words)
    return spec, words, btype, H, a


def aug_description(rng, words, btype, H):
    art = "An" if btype[0] in "aeiou" or fmt(H)[0] == "8" or fmt(H).startswith(("11", "18")) else "A"
    art2 = "An" if btype[0] in "aeiou" else "A"
    head = rng.choice([f"{art} {fmt(H)} m {btype}", f"{btype.capitalize()}, {fmt(H)} m tall", f"{art2} {btype} of {fmt(H)} m"])
    words = [w.replace("with a flat roof", "flat roof") for w in words]
    text = head + ": " + "; ".join(words) + "."
    return text


# ---------------------------------------------------------------- synthetic footprints (procedural)
def synth_fp(rng):
    shape = rng.choice(["rect", "square", "L", "U", "T", "cross", "octagon", "circle", "triangle", "trapezoid",
                        "hexagon", "ellipse", "rotrect", "chamfer"])
    a = rng.uniform(15, 150)
    b = a * rng.uniform(0.35, 1.0)
    if shape == "square":
        b = a
    pts = None
    if shape in ("rect", "square"):
        pts = [[0, 0], [a, 0], [a, b], [0, b]]
    elif shape == "L":
        t = rng.uniform(0.35, 0.6)
        pts = [[0, 0], [a, 0], [a, b * t], [a * t, b * t], [a * t, b], [0, b]]
    elif shape == "U":
        t = rng.uniform(0.25, 0.35)
        pts = [[0, 0], [a, 0], [a, b], [a * (1 - t), b], [a * (1 - t), b * 0.4], [a * t, b * 0.4], [a * t, b], [0, b]]
    elif shape == "T":
        t = rng.uniform(0.3, 0.45)
        pts = [[0, 0], [a, 0], [a, b * t], [a * (0.5 + t / 2), b * t], [a * (0.5 + t / 2), b], [a * (0.5 - t / 2), b],
               [a * (0.5 - t / 2), b * t], [0, b * t]]
    elif shape == "cross":
        t = rng.uniform(0.3, 0.4)
        b = a
        p, q = a * t, a * (1 - t)
        pts = [[p, 0], [q, 0], [q, p], [a, p], [a, q], [q, q], [q, a], [p, a], [p, q], [0, q], [0, p], [p, p]]
    elif shape in ("octagon", "hexagon", "circle", "ellipse"):
        n = {"octagon": 8, "hexagon": 6, "circle": 16, "ellipse": 16}[shape]
        bb = b if shape == "ellipse" else a
        pts = [[a / 2 + a / 2 * math.cos(2 * math.pi * i / n + math.pi / n), bb / 2 + bb / 2 * math.sin(2 * math.pi * i / n + math.pi / n)]
               for i in range(n)]
    elif shape == "triangle":
        pts = [[0, 0], [a, b * rng.uniform(0, 0.3)], [a * rng.uniform(0.2, 0.6), b]]
    elif shape == "trapezoid":
        t = rng.uniform(0.1, 0.3)
        pts = [[0, 0], [a, 0], [a * (1 - t), b], [a * t, b]]
    elif shape == "chamfer":
        c = min(a, b) * rng.uniform(0.1, 0.25)
        pts = [[c, 0], [a - c, 0], [a, c], [a, b - c], [a - c, b], [c, b], [0, b - c], [0, c]]
    elif shape == "rotrect":
        ang = math.radians(rng.uniform(10, 50))
        base = [[-a / 2, -b / 2], [a / 2, -b / 2], [a / 2, b / 2], [-a / 2, b / 2]]
        pts = [[x * math.cos(ang) - z * math.sin(ang), x * math.sin(ang) + z * math.cos(ang)] for x, z in base]
    arr = np.array(pts, float)
    arr -= arr.min(0)
    q = 1.0 if arr.max() >= 40 else 0.5
    arr = np.round(arr / q) * q
    out = []
    for x, z in arr.tolist():
        p = [L.num(x, 1), L.num(z, 1)]
        if not out or out[-1] != p:
            out.append(p)
    return out, shape


# ---------------------------------------------------------------- records
def rec(id_, prompt, spec, source, key, fp, H, split, kind, **extra):
    meta = {"source": source, "building_key": key, "footprint_m": fp, "height_m": L.num(H, 1),
            "split_reason": split, "kind": kind}
    meta.update(extra)
    return {"id": id_, "prompt": prompt, "completion": L.completion(spec), "meta": meta}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--extra-buildings")
    args = ap.parse_args()
    rng = random.Random(215)
    B, X = load_buildings(args.extra_buildings)
    held = heldout_keys()
    rows = {"train": [], "val": [], "test": []}
    problems = []
    real_meta = []

    def real_split(k):
        if k in VAL_REAL:
            return "val", "heldout_v1_val"
        if k in TEST_REAL:
            return "test", "heldout_v1_test"
        assert k not in held and ALIAS.get(k, k) not in held, k
        return "train", "train"

    # ---- real teacher specs
    for k, spec in TS.S.items():
        d = B.get(k) or X.get(k)
        if d is None or not d.get("footprint_m"):
            continue
        fp, q = L.simplify_best(d["footprint_m"])
        H, why = TS.H.get(k, (d["height_m"], None))
        spec = L.tips_to_shafts(nudge_towers(copy.deepcopy(spec), fp))
        e = L.check(spec, H, fp)
        if e:
            problems.append((k, e))
            continue
        split, reason = real_split(k)
        city = d.get("city") or ""
        btype = d.get("type") or "building"
        wiki = L.words60(d.get("summary") or TS.D[k])
        descs = [wiki, TS.D[k], f"Well-known {btype} in {city}." if city else f"Well-known {btype}."]
        instr = ["Write the BrickSpec JSON.", "Write the BrickSpec JSON.", "Return only the BrickSpec JSON for this building."]
        copies = REAL_COPIES if split == "train" else 1
        for c in range(copies):
            for i in range(3):
                p = L.prompt(d["name"], city, btype, H, fp, descs[i], instr[i])
                rows[split].append(rec(f"real-{k}#p{i}" + (f"r{c}" if c else ""), p, spec, "teacher", ALIAS.get(k, k), fp, H,
                                       reason, "teacher", teacher="claude (agent) S2", name=d["name"], city=city, phrasing=i, copy=c,
                                       footprint_iou_vs_osm=round(q, 3), height_note=why))
        real_meta.append({"key": k, "split": split, "fp_points": len(fp), "simplify_iou": round(q, 3),
                          "height_m": H, "height_note": why, "spec": L.canonical(spec)})

    # ---- extra real buildings from the OSM fetch (train only, no teacher spec: augmented designs only)
    extra_keys = []
    for k, d in X.items():
        if not d.get("footprint_m") or not d.get("height_m") or k in held or ALIAS.get(k, k) in held or k in TS.S:
            continue
        extra_keys.append(k)

    # ---- augmented real footprints (train-split real buildings)
    train_keys = [m["key"] for m in real_meta if m["split"] == "train"]
    for k in train_keys + extra_keys:
        d = B.get(k) or X[k]
        fp, q = L.simplify_best(d["footprint_m"])
        n_aug = N_AUG
        for j in range(n_aug):
            keep_h = rng.random() < 0.4
            Hreal = TS.H.get(k, (d["height_m"],))[0]
            for _ in range(20):
                spec, words, btype, H, arch = sample_design(rng, fp, Hreal if keep_h else None)
                L.tips_to_shafts(spec)
                e = L.check(spec, H, fp)
                if not e:
                    break
            else:
                problems.append((f"aug-{k}-{j}", e))
                continue
            name = f"{rng.choice(NAME_A)} {rng.choice(['Tower', 'House', 'Hall', 'Building', 'Centre', 'Plaza', 'Court'])}"
            desc = aug_description(rng, words, btype, H)
            p = L.prompt(name, rng.choice(CITIES), btype, H, fp, L.words60(desc, 70))
            rows["train"].append(rec(f"aug-{k}-{j:02d}", p, spec, "augmented_real_footprint", f"aug-{k}-{j:02d}", fp, H,
                                     "train", "augmented", footprint_from=k, archetype=arch))

    # ---- procedural (synthetic footprints)
    for split, n in N_PROC.items():
        for i in range(n):
            fp, shape = synth_fp(rng)
            for _ in range(20):
                spec, words, btype, H, arch = sample_design(rng, fp)
                L.tips_to_shafts(spec)
                if not L.check(spec, H, fp):
                    break
            name = f"{rng.choice(NAME_A)} {rng.choice(['Tower', 'House', 'Hall', 'Building', 'Centre', 'Plaza', 'Court'])}"
            desc = aug_description(rng, words, btype, H)
            p = L.prompt(name, rng.choice(CITIES), btype, H, fp, L.words60(desc, 70))
            key = f"pv3-{split}-{i:04d}"
            rows[split].append(rec(key, p, spec, "procedural", key, fp, H, split, "procedural", plan_shape=shape,
                                   archetype=arch))

    # ================================================================ spec-v5 additions
    rng2 = random.Random(2155)
    R = {}
    for l in open(os.path.join(DATA, "buildings-rest.jsonl")):
        d = json.loads(l)
        R[d["key"]] = d
    v4_keys = set(TS.S) | set(B)          # (the 8 extra OSM keys of v3/v4 were augmentation-only; they may get a teacher spec)
    new_meta = []
    for k in TN.S:
        assert k not in held and ALIAS.get(k, k) not in held and k not in VAL_REAL + TEST_REAL, k
        assert k not in TN.HELD_SAME_BUILDING and k not in v4_keys, k
        d = R[k]
        fp, q = L.simplify_best(d["footprint_m"])
        H, why = TN.H.get(k, (d["height_m"], None))
        spec = L.tips_to_shafts(nudge_towers(TN.final(k, fp, H), fp))
        e = [x for x in L.check(spec, H, fp) if "first tier does not cover" not in x]
        if e:
            problems.append((k, e))
            continue
        city = d.get("city") or ""
        btype = d.get("type") or "building"
        kw = TN.K[k]
        kws = kw[0].upper() + kw[1:]
        wiki = L.words60(d.get("summary") or "", 40)
        descs = [(wiki + " " if wiki else "") + f"Massing: {kw}.",
                 TN.D.get(k) or f"{d['name']} in {city}: {kw}, about {L.num(H, 0)} m tall.",
                 f"{kws}."]
        instr = ["Write the BrickSpec JSON.", "Write the BrickSpec JSON.", "Return only the BrickSpec JSON for this building."]
        for c in range(REAL_COPIES):
            for i in range(3):
                pr = L.prompt(d["name"], city, btype, H, fp, descs[i], instr[i])
                rows["train"].append(rec(f"real-{k}#p{i}" + (f"r{c}" if c else ""), pr, spec, "teacher", k, fp, H, "train", "teacher",
                                         teacher="claude (agent) D5", name=d["name"], city=city, phrasing=i, copy=c,
                                         footprint_iou_vs_osm=round(q, 3), height_note=why, teacher_set="v5-new"))
        new_meta.append({"key": k, "split": "train", "fp_points": len(fp), "simplify_iou": round(q, 3), "height_m": H,
                         "height_note": why, "keywords": kw, "spec": L.canonical(spec), "teacher_set": "v5-new"})
        real_meta.append(new_meta[-1])

    # ---- feature-balanced BrickSpec v2 augmentation on real train footprints
    pool = []
    for k in train_keys + extra_keys + [m["key"] for m in new_meta]:
        d = B.get(k) or X.get(k) or R[k]
        fp, q = L.simplify_best(d["footprint_m"])
        Hreal = TS.H.get(k, TN.H.get(k, (d["height_m"],)))[0]
        pool.append((k, fp, Hreal))
    QUOTA = {"twin": 120, "triple": 120, "quad": 150, "lean": 120, "gate_arch": 140, "gate_rect": 130, "gate_diag": 140,
             "ogive": 120, "shell": 130, "twist": 60}
    n_v2 = 0
    for feat, n in QUOTA.items():
        for j in range(n):
            k, fp, Hreal = pool[rng2.randrange(len(pool))]
            if feat == "quad":      # four corner towers need a plot at least 40 m across or they merge into one block
                while min(L.bbox(fp)[2] - L.bbox(fp)[0], L.bbox(fp)[3] - L.bbox(fp)[1]) < 40:
                    k, fp, Hreal = pool[rng2.randrange(len(pool))]
            keep_h = rng2.random() < 0.4
            if feat == "twist":
                for _ in range(50):
                    spec, words, btype, H, arch = sample_design(rng2, fp, Hreal if keep_h else None, kind_bias={"twist"})
                    if arch == "twist":
                        break
                L.tips_to_shafts(spec)
                if arch != "twist" or L.check(spec, H, fp):
                    continue
            else:
                spec, words, btype, H, arch = V2.sample_v2(rng2, fp, feat, Hreal if keep_h else None)
                pal_kind, pal, pal_words = rng2.choice(PALETTES)
                cols = list(pal)
                rt = (spec.get("roof") or {}).get("type")
                if rt in ("ogive", "shell"):
                    cols[2] = cols[0]
                spec["colours"] = dict(zip(("wall", "trim", "roof", "base", "glass"), cols))
                words.append(pal_words)
                H = TN.top_of(spec)
            name = f"{rng2.choice(NAME_A)} {rng2.choice(['Tower', 'House', 'Hall', 'Building', 'Centre', 'Plaza', 'Court', 'Pavilion'])}"
            desc = aug_description(rng2, words, btype, H)
            pr = L.prompt(name, rng2.choice(CITIES), btype, H, fp, L.words60(desc, 80))
            kid = f"aug2-{feat}-{j:03d}-{k}"
            rows["train"].append(rec(kid, pr, spec, "augmented_v2", kid, fp, H, "train", "augmented_v2", footprint_from=k,
                                     archetype=arch, v2_feature=feat))
            n_v2 += 1
    print("new teacher", len(new_meta), "v2 aug", n_v2)

    # baselines: one full-footprint prism per real footprint (the resolution ceiling of the shape gate)
    base = []
    for k in [m["key"] for m in real_meta] + extra_keys:
        d = B.get(k) or X.get(k) or R[k]
        fp, q = L.simplify_best(d["footprint_m"])
        H = TS.H.get(k, TN.H.get(k, (d["height_m"],)))[0]
        base.append(rec(f"base-{k}", "", {"tiers": [{"top_m": H, "inset_m": 0}], "colours": {}}, "baseline", k, fp, H,
                        "baseline", "baseline"))
    rows_base = base
    os.makedirs(os.path.join(OUT, "work"), exist_ok=True)
    with open(os.path.join(OUT, "work", "candidates-baseline.jsonl"), "w") as f:
        for x in rows_base:
            f.write(json.dumps(x) + "\n")
    for s, r in rows.items():
        with open(os.path.join(OUT, "work", f"candidates-{s}.jsonl"), "w") as f:
            for x in r:
                f.write(json.dumps(x) + "\n")
    with open(os.path.join(OUT, "teacher-specs.jsonl"), "w") as f:
        for m in real_meta:
            f.write(json.dumps(m) + "\n")
    print({s: len(r) for s, r in rows.items()}, "problems", len(problems), "extra real", len(extra_keys))
    for p in problems[:30]:
        print(p)


if __name__ == "__main__":
    main()
