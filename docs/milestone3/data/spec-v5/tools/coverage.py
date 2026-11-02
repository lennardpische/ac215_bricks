"""Feature coverage (rows per BrickSpec feature) of a dataset split.  python3 coverage.py TRAIN.jsonl [TRAIN2.jsonl ...]"""
import collections
import json
import sys

FEATURES = ["masses_2", "masses_3", "masses_4+", "bridges", "lean", "openings", "openings_arch", "openings_rect",
            "openings_ns", "openings_ew", "openings_diag", "roof_ogive", "roof_shell", "roof_dome", "roof_spire", "towers",
            "twist", "courtyard", "taper", "any_v2"]


def features(spec):
    f = set()
    bodies = [spec] + spec.get("masses", [])
    n = len(spec.get("masses", []))
    if n == 2:
        f.add("masses_2")
    elif n == 3:
        f.add("masses_3")
    elif n >= 4:
        f.add("masses_4+")
    if spec.get("bridges"):
        f.add("bridges")
    for b in bodies:
        if b.get("lean_deg"):
            f.add("lean")
        for o in b.get("openings", []):
            f.add("openings")
            f.add("openings_" + o.get("kind", "arch"))
            f.add({"n": "openings_ns", "s": "openings_ns", "e": "openings_ew", "w": "openings_ew"}.get(o["face"], "openings_diag"))
        rt = (b.get("roof") or {}).get("type")
        if rt in ("ogive", "shell", "dome", "spire"):
            f.add("roof_" + rt)
        if b.get("twist_deg"):
            f.add("twist")
        if b.get("courtyard_inset_m"):
            f.add("courtyard")
        if b.get("taper_top"):
            f.add("taper")
    if spec.get("towers"):
        f.add("towers")
        for t in spec["towers"]:
            if t["roof"] in ("dome", "spire"):
                f.add("roof_" + t["roof"])
    if f & {"masses_2", "masses_3", "masses_4+", "bridges", "lean", "openings", "roof_ogive", "roof_shell"}:
        f.add("any_v2")
    return f


def count(path, source=None):
    c = collections.Counter()
    n = 0
    for l in open(path):
        r = json.loads(l)
        if source and r["meta"]["source"] != source:
            continue
        n += 1
        c.update(features(json.loads(r["completion"])))
    return n, c


if __name__ == "__main__":
    for p in sys.argv[1:]:
        n, c = count(p)
        print(p, n)
        for k in FEATURES:
            print(f"  {k:15s} {c[k]}")
