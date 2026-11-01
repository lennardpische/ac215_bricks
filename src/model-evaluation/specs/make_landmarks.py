"""Writes specs/landmarks.jsonl: approximate ground truth for the 12 benchmark landmarks.

Hand-entered from general knowledge (published heights; simple footprint shapes), NOT surveyed and NOT from OSM.
Workstream E's buildings.jsonl (OSM + Wikipedia) replaces this; the loader reads both. Footprints are local metres,
origin at the min corner, PLAN.md `footprint_m` format (Petronas is a multipolygon: two towers).
Run: uv run python specs/make_landmarks.py
"""
import json
import math
from pathlib import Path


def rect(w, d):
    return [[0, 0], [w, 0], [w, d], [0, d]]


def circle(d, n=32, cx=0.0, cz=0.0):
    r = d / 2
    return [[round(cx + r * math.cos(2 * math.pi * i / n), 2), round(cz + r * math.sin(2 * math.pi * i / n), 2)] for i in range(n)]


def y_plan(arm, width):
    """Burj Khalifa-style tri-lobed plan: three arms 120 degrees apart, `arm` m from centre to tip."""
    pts, r = [], (width / 2) / math.sin(math.radians(60))
    for k in range(3):
        a = math.radians(90 + 120 * k)
        u, n = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        for s in (-1, 1):
            pts.append([arm * u[0] + s * n[0] * width / 2, arm * u[1] + s * n[1] * width / 2])
        b = a + math.radians(60)
        pts.append([r * math.cos(b), r * math.sin(b)])
    return pts


def to_origin(polys):
    xs = [p[0] for poly in polys for p in poly]; zs = [p[1] for poly in polys for p in poly]
    return [[[round(p[0] - min(xs), 2), round(p[1] - min(zs), 2)] for p in poly] for poly in polys]


def area(poly):
    return 0.5 * abs(sum(poly[i][0] * poly[i - 1][1] - poly[i - 1][0] * poly[i][1] for i in range(len(poly))))


L = [
    # key, name, city, country, type, height_m, footprint polygons, note, confidence
    ("cctv", "CCTV Headquarters", "Beijing", "China", "office", 234, [rect(160, 160)],
     "plan outline of the loop approximated as a 160 m square; the real ground plate is two leaning tower bases on an L podium", "low"),
    ("citic", "CITIC Tower (China Zun)", "Beijing", "China", "office", 528, [rect(78, 78)], "base approx 78 m square", "medium"),
    ("willis", "Willis Tower", "Chicago", "USA", "office", 442, [rect(68.6, 68.6)], "roof height; 225 ft square base of 9 tubes", "high"),
    ("esb", "Empire State Building", "New York", "USA", "office", 381, [rect(129, 57)], "roof height (443 m to antenna tip); lot-filling base approx 129 x 57 m", "medium"),
    ("burj", "Burj Khalifa", "Dubai", "UAE", "mixed", 828, [y_plan(62, 32)], "Y plan approximated: 3 arms, 62 m centre to tip, 32 m wide", "low"),
    ("petronas", "Petronas Towers", "Kuala Lumpur", "Malaysia", "office", 452,
     [circle(46.2, cx=0), circle(46.2, cx=100)], "two 46 m towers (8-point star plans approximated as circles), centres approx 100 m apart", "low"),
    ("shanghai", "Shanghai Tower", "Shanghai", "China", "mixed", 632, [circle(83)], "rounded-triangle plan approximated as an 83 m circle", "low"),
    ("taipei", "Taipei 101", "Taipei", "Taiwan", "office", 508, [rect(62, 62)], "tower base approx 62 m square (podium excluded)", "low"),
    ("washington", "Washington Monument", "Washington, D.C.", "USA", "monument", 169.3, [rect(16.8, 16.8)], "16.8 m square base", "high"),
    ("giza", "Great Pyramid of Giza", "Giza", "Egypt", "monument", 138.5, [rect(230.3, 230.3)], "current height (146.6 m as built); 230.3 m square base", "high"),
    ("arc", "Arc de Triomphe", "Paris", "France", "monument", 50, [rect(45, 22)], "45 x 22 m plan", "high"),
    ("patneff", "Pat Neff Hall", "Waco", "USA", "university", 48, [rect(70, 40)], "rough guess: domed tower approx 48 m, block approx 70 x 40 m", "low"),
]

out = Path(__file__).with_name("landmarks.jsonl")
with out.open("w") as fh:
    for key, name, city, country, typ, h, polys, note, conf in L:
        polys = to_origin(polys)
        fh.write(json.dumps({
            "key": key, "name": name, "city": city, "country": country, "type": typ, "lat": None, "lon": None,
            "height_m": h, "levels": None, "footprint_m": polys[0] if len(polys) == 1 else polys,
            "footprint_area_m2": round(sum(area(p) for p in polys), 1), "orientation_deg": None,
            "wiki_title": name, "summary": None, "osm": None, "sources": ["hand-entered approximation (model-evaluation)"],
            "license": "CC0", "approximate": True, "confidence": conf, "note": note,
        }) + "\n")
print(f"wrote {out} ({len(L)} buildings)")
