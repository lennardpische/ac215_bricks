"""BrickSpec v2 augmentation sampler (spec-v5): one coherent v2 design on a real footprint, with the description
naming every visual feature in words.  sample_v2(rng, fp, feature, height=None) -> (spec, words, btype, H, archetype)."""
import math

import speclib as L

DIRS = {0: "north", 45: "northeast", 90: "east", 135: "southeast", 180: "south", 225: "southwest", 270: "west", 315: "northwest"}
FACE_WORDS = {"n": "running north-south", "s": "running north-south", "e": "running east-west", "w": "running east-west",
              "ne": "running diagonally northeast-southwest", "sw": "running diagonally northeast-southwest",
              "nw": "running diagonally northwest-southeast", "se": "running diagonally northwest-southeast"}
NUM = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
       11: "eleven", 12: "twelve"}


def fmt(x):
    x = round(x, 1)
    return str(int(x)) if float(x).is_integer() else str(x)


def _roof(rng, H, allow=("flat", "spire", "pyramid", "dome")):
    t = rng.choice(allow)
    if t == "flat":
        return None, 0, ""
    if t == "spire":
        h = rng.uniform(0.08, 0.18) * H
        return {"type": "spire", "height_m": h, "scale": round(rng.uniform(0.15, 0.35), 2)}, h, f"each crowned by a {fmt(h)} m spire"
    if t == "pyramid":
        h = rng.uniform(0.04, 0.09) * H
        return {"type": "pyramid", "height_m": h, "scale": round(rng.uniform(0.7, 1.0), 2)}, h, f"each capped with a {fmt(h)} m pyramid roof"
    h = rng.uniform(0.03, 0.07) * H
    return {"type": "dome", "height_m": h, "scale": round(rng.uniform(0.6, 0.9), 2)}, h, f"each finished with a {fmt(h)} m dome"


def _shaft(rng, top, n=None):
    n = n or rng.randint(1, 3)
    tiers, s = [], 1.0
    for i in range(n):
        if i:
            s *= rng.uniform(0.7, 0.9)
        tiers.append({"top_m": top * (i + 1) / n if n > 1 else top, "scale": round(s if i else rng.uniform(0.85, 1.0), 2)})
    return tiers


def sample_v2(rng, fp, feature, height=None):
    x0, z0, x1, z1 = L.bbox(fp)
    w, d = x1 - x0, z1 - z0
    small, span = min(w, d), max(w, d)
    spec = {"colours": {}}
    words = []
    if feature in ("twin", "triple", "quad"):
        btype = rng.choice(["office towers", "residential towers", "hotel towers", "tower complex"])
        H = height if height and height > 60 else rng.uniform(80, 360)
        podium = feature == "quad" or rng.random() < 0.6
        ph = 0
        if podium:
            ph = max(6, rng.uniform(0.05, 0.15) * H)
            spec["tiers"] = [{"top_m": ph, "inset_m": 0}]
        roof, rh, rwords = _roof(rng, H)
        if feature == "twin":
            a = rng.uniform(0.34, 0.46)
            subs = [{"part": [0, round(a, 2)]}, {"part": [round(1 - a, 2), 1]}]
            unequal = rng.random() < 0.3
            tops = [H - rh, (H - rh) * rng.uniform(0.6, 0.85) if unequal else H - rh]
            words.append(("two towers of unequal height" if unequal else "twin towers") + " side by side"
                         + (f" on a {fmt(ph)} m podium" if podium else " rising straight from the ground"))
        elif feature == "triple":
            a = rng.uniform(0.2, 0.27)
            subs = [{"part": [0, round(a, 2)]}, {"part": [round(0.5 - a / 2, 2), round(0.5 + a / 2, 2)]}, {"part": [round(1 - a, 2), 1]}]
            tops = [H - rh] * 3
            words.append("three slab towers in a row" + (f" on a {fmt(ph)} m podium" if podium else ""))
        else:
            s = rng.uniform(0.3, 0.4)
            subs = [{"rect": [0, 0, round(s, 2), round(s, 2)]}, {"rect": [round(1 - s, 2), 0, 1, round(s, 2)]},
                    {"rect": [round(1 - s, 2), round(1 - s, 2), 1, 1]}, {"rect": [0, round(1 - s, 2), round(s, 2), 1]}]
            tops = [H - rh] * 4
            words.append(f"four towers at the corners of a {fmt(ph)} m podium")
        n_t = rng.randint(1, 2)
        spec["masses"] = []
        for sub, top in zip(subs, tops):
            m = dict(sub)
            m["tiers"] = _shaft(rng, top, n_t) if top > ph + 10 else [{"top_m": max(top, ph + 5), "scale": 1}]
            if roof:
                m["roof"] = dict(roof)
            spec["masses"].append(m)
        if n_t == 2:
            words.append("each stepping in once halfway up")
        if rwords:
            words.append(rwords)
        lo = min(tops)
        if feature == "triple" and rng.random() < 0.6:
            dh = rng.uniform(5, 9)
            ext = round(rng.uniform(0, 0.15) * span, 1)
            spec["bridges"] = [{"from": 0, "to": 2, "at_m": round(lo - dh, 1), "height_m": dh, "width_m": round(min(40, small * 0.4), 1)}]
            if ext >= 2:
                spec["bridges"][0]["extend_m"] = ext
            for m in spec["masses"]:
                m.pop("roof", None)
            words[-1:] = [] if rwords else words[-1:]
            words.append("joined at the top by a long roof deck" + (f" cantilevered {fmt(ext)} m past both ends" if ext >= 2 else ""))
        elif feature == "twin" and rng.random() < 0.6:
            at = round(rng.uniform(0.4, 0.75) * lo, 1)
            spec["bridges"] = [{"from": 0, "to": 1, "at_m": at, "height_m": round(rng.uniform(4, 9), 1), "width_m": round(min(12, max(4, small * 0.15)), 1)}]
            words.append(f"joined by a skybridge at {fmt(at)} m")
        elif feature == "quad" and rng.random() < 0.5:
            at = round(rng.uniform(0.5, 0.8) * lo, 1)
            bw = round(min(12, max(4, small * 0.1)), 1)
            spec["bridges"] = [{"from": 0, "to": 1, "at_m": at, "height_m": 6, "width_m": bw}, {"from": 3, "to": 2, "at_m": at, "height_m": 6, "width_m": bw}]
            words.append(f"linked in pairs by two skybridges at {fmt(at)} m")
        arch = feature
    elif feature == "lean":
        btype = rng.choice(["tower", "bell tower", "office tower", "campanile"])
        H = height if height and 3 * small <= height < 250 else max(rng.uniform(30, 220), 3 * small)   # slender: the lean shows
        lean = round(rng.choice([rng.uniform(3, 8), rng.uniform(8, 20)]), 1)
        ld = rng.choice(list(DIRS))
        spec["tiers"] = _shaft(rng, H, rng.randint(1, 2))
        spec["tiers"][0]["scale"] = 1.0
        spec["lean_deg"], spec["lean_dir_deg"] = lean, ld
        words.append(f"a leaning tower that tilts {fmt(lean)} degrees toward the {DIRS[ld]}")
        if len(spec["tiers"]) > 1:
            words.append(f"with a narrower top stage from {fmt(spec['tiers'][0]['top_m'])} m")
        if rng.random() < 0.4:
            spec["bands_every_m"] = rng.choice([4, 6, 8])
            words.append(f"ringed by bands every {spec['bands_every_m']} m")
        arch = "lean"
    elif feature in ("gate_arch", "gate_rect", "gate_diag"):
        btype = rng.choice(["gate", "triumphal arch", "monument", "arcade", "city gate"]) if feature != "gate_rect" else \
            rng.choice(["colonnade", "portico", "stoa", "gatehouse", "arcade"])
        Hb = height if height and height < 60 else rng.uniform(12, 45)
        spec["tiers"] = [{"top_m": Hb, "inset_m": 0}]
        attic = rng.random() < 0.5
        H = Hb
        if attic:
            H = Hb + rng.uniform(3, 10)
            spec["tiers"].append({"top_m": H, "scale": round(rng.uniform(0.8, 0.95), 2)})
        kind = "rect" if feature == "gate_rect" else "arch"
        if feature == "gate_diag":
            faces = [rng.choice(["ne", "sw"]), rng.choice(["nw", "se"])]
            cnt = 1
            wdt = round(small * rng.uniform(0.35, 0.5), 1)
            hgt = round(max(wdt * 0.6, Hb * rng.uniform(0.5, 0.75)), 1)
            spec["openings"] = [{"face": f, "count": 1, "width_m": wdt, "height_m": hgt, "kind": "arch"} for f in faces]
            words.append(f"two diagonal arches {fmt(wdt)} m wide and {fmt(hgt)} m high cut through the base, leaving four legs")
        else:
            faces = [rng.choice(["n", "s", "e", "w"])]
            if rng.random() < 0.3:
                faces.append({"n": "e", "s": "w", "e": "n", "w": "s"}[faces[0]])
            spec["openings"] = []
            for f in faces:
                along = w if f in ("n", "s") else d
                cnt = rng.choice([1, 1, 2, 3, 3, 5]) if kind == "arch" else rng.choice([3, 4, 5, 6, 8, 10, 12])
                wdt = along / (2 * cnt + 1) * rng.uniform(0.8, 1.1)
                if wdt < 1.5:
                    cnt = max(1, int((along / 1.5 - 1) / 2))
                    wdt = along / (2 * cnt + 1)
                hgt = max(wdt * 0.6 if kind == "arch" else 2.5, Hb * rng.uniform(0.45, 0.75))
                hgt = min(hgt, Hb * 0.85)
                spec["openings"].append({"face": f, "count": cnt, "width_m": round(wdt, 1), "height_m": round(hgt, 1), "kind": kind})
                if kind == "arch":
                    words.append(("one tall arched passage" if cnt == 1 else f"an arched gateway with {NUM.get(cnt, cnt)} passages")
                                 + f" {FACE_WORDS[f]}, {fmt(hgt)} m high")
                else:
                    words.append(f"a colonnade of {NUM.get(cnt, cnt)} rectangular openings between piers, {FACE_WORDS[f]}, {fmt(hgt)} m high")
        if attic:
            words.append(f"under an attic storey to {fmt(H)} m")
        arch = feature
    elif feature == "ogive":
        btype = rng.choice(["tower", "office tower", "pavilion", "observation tower"])
        H = height if height and height >= 1.5 * small else max(rng.uniform(40, 300), 1.5 * small)    # never a squat heap
        egg = rng.random() < 0.3
        sc = round(rng.uniform(0.85, 1.0), 2)
        if egg:
            oh = H * rng.uniform(0.6, 0.85)
            spec["tiers"] = [{"top_m": H - oh, "scale": 1.0}]
            words.append("an egg-shaped building swelling from a short base into a rounded pointed ogive dome")
        else:
            oh = min(H * 0.5, max(small * sc * rng.uniform(0.8, 1.5), H * 0.15))
            spec["tiers"] = _shaft(rng, H - oh, rng.randint(1, 2))
            spec["tiers"][0]["scale"] = 1.0
            words.append(f"a bullet-shaped tower: a shaft to {fmt(H - oh)} m closing into a rounded ogive top {fmt(oh)} m tall")
        spec["roof"] = {"type": "ogive", "height_m": oh, "scale": sc}
        if rng.random() < 0.4:
            spec["bands_every_m"] = rng.choice([4, 8, 12])
            words.append(f"with spiralling bands every {spec['bands_every_m']} m" if not egg else f"banded every {spec['bands_every_m']} m")
        arch = "ogive"
    elif feature == "shell":
        btype = rng.choice(["concert hall", "opera house", "pavilion", "church", "exhibition hall"])
        base = rng.uniform(3, 12)
        cnt = rng.randint(1, 4)
        dr = rng.choice([0, 90, 180, 270])
        sh = small * rng.uniform(0.3, 0.6)
        spec["tiers"] = [{"top_m": base, "inset_m": 0}]
        spec["roof"] = {"type": "shell", "height_m": sh, "scale": 1, "count": cnt, "dir_deg": dr}
        H = base + sh
        words.append(f"a {fmt(base)} m podium under " + ("one sail-like shell roof" if cnt == 1 else f"{NUM[cnt]} overlapping sail-like shell roofs")
                     + f" {fmt(sh)} m high, the mouths opening to the {DIRS[dr]}")
        arch = "shell"
    else:
        raise ValueError(feature)
    return spec, words, btype, H, arch
