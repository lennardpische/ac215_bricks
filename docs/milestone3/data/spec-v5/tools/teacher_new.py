"""Hand-written teacher BrickSpecs (v1, and v2 where the real building needs it) for the new real buildings of the
20261101-buildings-rest snapshot (buildings-rest.jsonl). Written by the teacher (claude (agent), workstream D5) from
the OSM footprint (bbox, fill), the height and knowledge of each building.

Compact notation, expanded by T() / M():
  t  = tiers [(top_m, 's', scale) | (top_m, 'i', inset_m)], from the ground
  r  = roof (type, height_m, scale[, count, dir_deg])     (default flat)
  tw = towers [(u, v, r_m, TIP_height_m, roof)]  u, v in 0..1 of the footprint bbox (x east, z south)
  c  = colours (wall, trim, roof, base, glass)
  x  = twist_deg, tp = taper_top, ct = courtyard_inset_m, b = bands_every_m
  lean, ld = lean_deg, lean_dir_deg;  op = openings [O(face, count, width, height, kind)]
  ms = masses [M(sub, t, r, ...)], br = bridges [B(from, to, at, height, width, extend)]
  face 'L' / 'S' = passages spread along the footprint's long / short bbox side (resolved per footprint)
Heights are written as the teacher knows them and rescaled to the dataset height (or the override `h`) by final().
k = the visual features in words (named in every prompt phrasing); d = optional longer teacher description.
"""
import copy

GT = ("transblack", "lightgray", "darkgray", "darkgray", "transblack")      # dark glass tower
CG = ("transclear", "white", "lightgray", "lightgray", "transclear")         # clear glass
BG = ("mediumblue", "lightgray", "lightgray", "darkgray", "transclear")      # blue glass
ST = ("lightgray", "white", "darkgray", "darkgray", "transclear")            # steel
SN = ("tan", "white", "darkgray", "darktan", "transblack")                   # sandstone / limestone
WM = ("white", "lightgray", "darkgray", "lightgray", "transblack")           # white marble
BR = ("reddishbrown", "white", "darkgray", "darkgray", "transblack")         # red brick
CO = ("lightgray", "darkgray", "lightgray", "darkgray", "transblack")        # concrete
GS = ("lightgray", "white", "darkgray", "darkgray", "transblack")            # grey stone

S, D, K, H = {}, {}, {}, {}


def _tiers(t):
    return [{"top_m": top, ("scale" if k == "s" else "inset_m"): v} for top, k, v in t]


def _roof(r):
    if not r:
        return {"type": "flat", "height_m": 0, "scale": 1}
    d = {"type": r[0], "height_m": r[1], "scale": r[2]}
    if len(r) > 3:
        d["count"] = r[3]
    if len(r) > 4:
        d["dir_deg"] = r[4]
    return d


def O(face, count, w, h, kind="arch"):
    return {"face": face, "count": count, "width_m": w, "height_m": h, "kind": kind}


def B(f, t, at, h, w, ext=0):
    b = {"from": f, "to": t, "at_m": at, "height_m": h, "width_m": w}
    if ext:
        b["extend_m"] = ext
    return b


def M(sub, t, r=None, tp=0, x=0, ct=0, lean=0, ld=0, op=()):
    m = {sub[0]: list(sub[1]), "tiers": _tiers(t)}
    if r:
        m["roof"] = _roof(r)
    for k, v in (("taper_top", tp), ("twist_deg", x), ("courtyard_inset_m", ct), ("lean_deg", lean), ("lean_dir_deg", ld)):
        if v:
            m[k] = v
    if op:
        m["openings"] = list(op)
    return m


def T(t=None, r=None, tw=(), c=GS, x=0, tp=0, ct=0, b=0, lean=0, ld=0, op=(), ms=(), br=()):
    spec = {}
    if t:
        spec["tiers"] = _tiers(t)
    spec["roof"] = _roof(r)
    spec["twist_deg"] = x
    spec["taper_top"] = tp
    spec["courtyard_inset_m"] = ct
    spec["towers"] = [{"u": u, "v": v, "r_m": rr, "height_m": h, "roof": rf} for u, v, rr, h, rf in tw]
    spec["colours"] = dict(zip(("wall", "trim", "roof", "base", "glass"), c))
    spec["bands_every_m"] = b
    if lean:
        spec["lean_deg"], spec["lean_dir_deg"] = lean, ld
    if op:
        spec["openings"] = list(op)
    if ms:
        spec["masses"] = list(ms)
    if br:
        spec["bridges"] = list(br)
    return spec


def add(key, spec, k, d=None, h=None, why=None):
    S[key] = spec
    K[key] = k
    if d:
        D[key] = d
    if h is not None:
        H[key] = (h, why or "dataset height is the roof / a part; teacher height from published figures")


# ---------------------------------------------------------------- finalisation (footprint-dependent)
def _body_top(b):
    top = b["tiers"][-1]["top_m"] if b.get("tiers") else 0
    return top + (b.get("roof") or {}).get("height_m", 0)


def top_of(spec):
    tops = [_body_top(spec)]
    tops += [t["height_m"] for t in spec.get("towers", [])]
    tops += [_body_top(m) for m in spec.get("masses", [])]
    tops += [b["at_m"] + b["height_m"] for b in spec.get("bridges", [])]
    return max(tops)


def _scale_body(b, f):
    for t in b.get("tiers", []):
        t["top_m"] = round(t["top_m"] * f, 1)
    if b.get("roof") and b["roof"].get("height_m"):
        b["roof"]["height_m"] = round(b["roof"]["height_m"] * f, 1)
    for o in b.get("openings", []):
        o["height_m"] = round(o["height_m"] * f, 1)


def final(key, fp, height):
    """Copy of the spec with L/S faces resolved for this footprint and heights rescaled to `height` (> 3% off)."""
    spec = copy.deepcopy(S[key])
    xs, zs = [p[0] for p in fp], [p[1] for p in fp]
    wide = (max(xs) - min(xs)) >= (max(zs) - min(zs))
    face = {"L": "n" if wide else "e", "S": "e" if wide else "n"}
    for b in [spec] + spec.get("masses", []):
        for o in b.get("openings", []):
            o["face"] = face.get(o["face"], o["face"])
    top = top_of(spec)
    if abs(top / height - 1) > 0.03:
        f = height / top
        _scale_body(spec, f)
        for m in spec.get("masses", []):
            _scale_body(m, f)
        for t in spec.get("towers", []):
            t["height_m"] = round(t["height_m"] * f, 1)
        for b in spec.get("bridges", []):
            b["at_m"], b["height_m"] = round(b["at_m"] * f, 1), round(b["height_m"] * f, 1)
    return spec


def corners(i=0.1):
    return [(i, i), (1 - i, i), (1 - i, 1 - i), (i, 1 - i)]


# ================================================================ towers
add("colpatria", T([(8, "i", 0), (188, "s", 0.95), (196, "s", 0.82)], c=("transblack", "white", "darkgray", "darkgray", "transblack"), b=4),
    "a sheer dark glass tower framed by white piers, with a slightly stepped flat crown")
add("palacio-salvo", T([(40, "i", 0), (68, "s", 0.45), (84, "s", 0.32), (95, "s", 0.22)], r=("spire", 10, 0.5), c=SN, b=6),
    "a stone palace block with a central tower rising in stages to a spired lantern")
add("bt-tower", T([(110, "s", 0.85), (160, "s", 1.0), (177, "s", 0.7)], r=("spire", 11, 0.3),
                  c=("lightgray", "transblack", "darkgray", "darkgray", "transblack"), b=4),
    "a slender cylindrical telecom tower with banded dark aerial galleries near the top and a short mast")
add("walkie-talkie", T([(20, "s", 0.75), (60, "s", 0.82), (100, "s", 0.9), (140, "s", 1.0), (160, "s", 0.97)], c=CG),
    "a top-heavy glass tower that flares outward as it rises, wider at the top than at the base",
    d="20 Fenchurch Street, the Walkie-Talkie: a 160 m glass office tower whose floors grow larger toward the top, so "
      "the curved facades lean outward, crowned by a glazed sky garden.")
add("lloyds", T([(60, "i", 0), (88, "s", 0.6)], r=("dome", 7, 0.8),
                tw=[(0.1, 0.12, 6, 95, "flat"), (0.9, 0.12, 6, 90, "flat"), (0.9, 0.88, 6, 85, "flat"), (0.1, 0.88, 6, 80, "flat"),
                    (0.5, 0.06, 5, 76, "flat"), (0.5, 0.94, 5, 70, "flat")], c=ST, b=4),
    "a stainless-steel high-tech block with six cylindrical service towers on its outside and a barrel-vaulted atrium",
    h=95.0)
add("one-canada-square", T([(200, "i", 0)], r=("pyramid", 35, 0.95), c=("lightgray", "white", "lightgray", "darkgray", "transclear"), b=10),
    "a square stainless-steel tower capped by a pyramid roof")
add("heron-tower", T([(202, "i", 0)], r=("spire", 28, 0.08), c=CG, b=12),
    "a sheer glass office tower with a slim mast on its flat roof")
add("tour-montparnasse", T([(210, "i", 0)], c=("black", "darkgray", "black", "black", "transblack")),
    "a sheer dark-glass slab tower")
add("grande-arche", T([(110, "i", 0)], op=[O("L", 1, 70, 90, "rect")], c=WM, b=11),
    "a hollow white cube: a huge square arch with one open passage right through it",
    d="La Grande Arche de la Defense: a 110 m hollowed-out cube of white marble and glass, a modern triumphal arch "
      "with a single giant open passage through its centre.")
add("torre-agbar", T([(104, "s", 1)], r=("ogive", 40, 1), c=("red", "mediumblue", "mediumblue", "darkgray", "transclear")),
    "a bullet-shaped cylindrical tower with a rounded ogive top, clad in red and blue glass",
    d="Torre Glories (Torre Agbar): a 144 m cylindrical tower that curves into a rounded bullet-shaped (ogive) top, "
      "skinned in red and blue glass louvres that glow at night.")
add("torre-picasso", T([(157, "i", 0)], c=WM, b=4), "a plain white rectangular slab tower with fine horizontal lines")
add("commerzbank", T([(259, "i", 0)], r=("spire", 41, 0.06), c=ST, b=24),
    "a rounded triangular glass tower with sky gardens every few floors and a tall mast")
add("messeturm", T([(205, "s", 1), (222, "s", 0.8)], r=("pyramid", 35, 0.8), c=("darkred", "tan", "darkred", "darkred", "transblack")),
    "a red-granite pencil-shaped tower with a pyramid tip")
add("olympiaturm", T([(180, "s", 0.35), (192, "s", 1.0), (197, "s", 0.8)], r=("spire", 94, 0.25), c=CO),
    "a concrete TV tower: a slim shaft, an observation pod near the top and a tall antenna")
add("pirelli", T([(127, "i", 0)], c=("lightgray", "darkgray", "lightgray", "darkgray", "transblack"), b=4),
    "a thin lens-shaped slab tower with tapered ends")
add("bosco-verticale", T([(111, "i", 0)], c=("darkgray", "green", "darkgray", "darkgray", "transblack"), b=3.5),
    "a residential tower wrapped in green planted balconies, a vertical forest")
add("unicredit-tower", T([(25, "i", 0), (146, "s", 0.85)], r=("spire", 85, 0.15), c=CG),
    "a curved glass tower with a tall spiral spire")
add("prime-tower", T([(126, "i", 0)], c=("sandgreen", "lightgray", "lightgray", "darkgray", "transclear")),
    "a sheer green-glass tower")
add("roche-tower", T([(50, "i", 0), (90, "s", 0.92), (130, "s", 0.84), (160, "s", 0.76), (178, "s", 0.68)], c=WM, b=4),
    "a white tower with stepped setbacks like a staircase", h=178.0, why="OSM height is a low part; tower 178 m")
add("atomium", T([(3, "i", 0)], c=("lightgray", "white", "lightgray", "lightgray", "transclear"),
                 ms=[M(("circle", (0.5, 0.5, 9)), [(10, "s", 1), (44, "s", 0.25), (62, "s", 1), (84, "s", 0.25), (92, "s", 1)], r=("dome", 18, 1)),
                     M(("circle", (0.2, 0.5, 9)), [(38, "s", 0.2), (50, "s", 1)], r=("dome", 9, 1)),
                     M(("circle", (0.8, 0.5, 9)), [(38, "s", 0.2), (50, "s", 1)], r=("dome", 9, 1)),
                     M(("circle", (0.5, 0.2, 9)), [(38, "s", 0.2), (50, "s", 1)], r=("dome", 9, 1)),
                     M(("circle", (0.5, 0.8, 9)), [(38, "s", 0.2), (50, "s", 1)], r=("dome", 9, 1))]),
    "silver spheres on tubes: a central column of spheres with four more spheres around it")
add("lakhta", T([(400, "s", 1)], tp=0.75, x=90, r=("spire", 62, 0.25), c=BG),
    "a twisting glass spire that tapers to a needle point")
add("federation-tower", T([(20, "i", 0)], c=CG,
                          ms=[M(("part", (0, 0.52)), [(340, "s", 0.9)], r=("spire", 34, 0.1)), M(("part", (0.48, 1)), [(243, "s", 0.9)])]),
    "two glass towers of unequal height side by side on a shared podium, the taller with a spire",
    d="Federation Tower, Moscow: two triangular glass towers on one podium, the taller East tower with a spire and the "
      "shorter West tower beside it.")
add("msu-main", T([(36, "i", 0), (70, "s", 0.55), (130, "s", 0.28), (160, "s", 0.2), (183, "s", 0.15)], r=("spire", 52, 0.6),
                  tw=[(0.12, 0.5, 5, 90, "spire"), (0.88, 0.5, 5, 90, "spire"), (0.5, 0.12, 5, 90, "spire"), (0.5, 0.88, 5, 90, "spire")],
                  c=("tan", "white", "pearlgold", "darktan", "transblack")),
    "a Stalinist wedding-cake tower: stepped wings around a central tower with a gilded spire and four corner pinnacles")
add("palace-of-culture", T([(30, "i", 0), (80, "s", 0.35), (130, "s", 0.2), (160, "s", 0.14), (188, "s", 0.1)], r=("spire", 49, 0.6),
                           c=("tan", "white", "darkgray", "darktan", "transblack")),
    "a Stalinist wedding-cake tower stepping up from broad wings to a slim spire")
add("sapphire", T([(212, "i", 0), (235, "s", 0.8)], c=BG), "a slender blue-glass slab tower with a stepped top")
add("burj-al-arab", T([(15, "i", 0), (280, "s", 0.5)], tp=0.5, r=("spire", 41, 0.3), c=("white", "white", "lightgray", "lightgray", "transclear")),
    "a tall white sail-shaped hotel tapering to a mast, on its own island")
add("cayan", T([(306, "s", 1)], x=90, c=GT), "a twisting tower, each floor rotated so it turns 90 degrees from base to top")
add("kingdom-centre", T([(10, "i", 0), (185, "s", 0.9)], tp=0.2, c=("lightgray", "white", "lightgray", "darkgray", "transclear"),
                        ms=[M(("part", (0.05, 0.38)), [(300, "s", 0.8)], tp=0.6), M(("part", (0.62, 0.95)), [(300, "s", 0.8)], tp=0.6)],
                        br=[B(0, 1, 288, 8, 6)]),
    "a tall tower whose top is cut by a huge opening, the two horns joined by a skybridge",
    d="Kingdom Centre, Riyadh: a 302 m tower whose upper third opens into a huge parabolic void, the two tapering horns "
      "joined at the top by a skybridge.")
add("abraj-al-bait", T([(90, "i", 0), (400, "s", 0.2), (470, "s", 0.15)], r=("spire", 131, 0.5),
                       tw=[(0.25, 0.3, 15, 260, "flat"), (0.75, 0.3, 15, 260, "flat"), (0.2, 0.7, 15, 240, "flat"), (0.8, 0.7, 15, 240, "flat")],
                       c=("tan", "white", "pearlgold", "darktan", "transblack")),
    "a giant clock tower crowned by a gilded spire, rising from a vast podium ringed by shorter towers",
    h=601.0, why="OSM height is the podium towers; clock tower tip 601 m")
add("milad", T([(25, "s", 1), (280, "s", 0.18), (315, "s", 0.45), (320, "s", 0.3)], r=("spire", 115, 0.2), c=CO),
    "a concrete telecom tower: a broad base, a tall shaft, a bulging pod near the top and an antenna mast")
add("azadi", T([(45, "s", 1), (63, "s", 0.7)], op=[O("L", 1, 20, 35, "arch")], c=("white", "white", "lightgray", "lightgray", "transblack")),
    "a white marble gate tower with one tall arch passage through its base")
add("aldar-hq", T([(10, "s", 0.5), (25, "s", 0.8), (55, "s", 1), (85, "s", 0.8)], r=("dome", 25, 0.8), c=CG),
    "a giant round coin-shaped glass building, a disc standing on its edge")
add("capital-gate", T([(160, "s", 0.9)], lean=18, ld=270, c=CG),
    "a leaning glass tower that tilts 18 degrees, far more than Pisa",
    d="Capital Gate, Abu Dhabi: a 160 m glass tower that leans 18 degrees to the west, one of the furthest-leaning "
      "man-made towers.")
add("kuwait-towers", T([(2, "i", 0)], c=("lightgray", "mediumblue", "mediumblue", "lightgray", "transblack"), b=0,
                       ms=[M(("circle", (0.42, 0.5, 16)), [(70, "s", 0.2), (80, "s", 0.8), (95, "s", 1), (105, "s", 0.75), (118, "s", 0.2),
                                                         (124, "s", 0.55), (132, "s", 0.55), (137, "s", 0.2)], r=("spire", 50, 0.5)),
                           M(("circle", (0.6, 0.5, 11)), [(70, "s", 0.25), (80, "s", 0.85), (92, "s", 1), (100, "s", 0.7), (110, "s", 0.25)],
                             r=("spire", 37, 0.5)),
                           M(("circle", (0.52, 0.72, 3)), [(113, "s", 1)])]),
    "three needle towers, two of them carrying blue spheres, rising from a small plaza",
    d="Kuwait Towers: three slender towers, the tallest (187 m) with a large and a small sphere, the second with one "
      "sphere and the third a plain needle.")
add("swfc", T([(430, "s", 1)], tp=0.3, c=ST,
              ms=[M(("part", (0.15, 0.38)), [(492, "s", 1)]), M(("part", (0.62, 0.85)), [(492, "s", 1)])], br=[B(0, 1, 480, 12, 30)]),
    "a tapering square tower with a trapezoid opening through its top, like a bottle opener")
add("oriental-pearl", T([(4, "i", 0)], c=("red", "lightgray", "red", "lightgray", "transclear"),
                        ms=[M(("circle", (0.5, 0.5, 25)), [(55, "s", 0.25), (90, "s", 1), (100, "s", 0.6), (250, "s", 0.12), (272, "s", 0.55),
                                                         (290, "s", 0.55), (300, "s", 0.12), (340, "s", 0.1), (350, "s", 0.25)],
                              r=("spire", 118, 0.25))]),
    "a TV tower of pink-red spheres strung on concrete columns, topped by a tall antenna")
add("ping-an", T([(60, "i", 0), (400, "s", 0.9), (540, "s", 0.75)], tp=0.2, r=("spire", 59, 0.2), c=ST, b=30),
    "a stainless-steel tapering tower with a pointed crown")
add("canton-tower", T([(100, "s", 1), (200, "s", 0.75), (300, "s", 0.55), (400, "s", 0.45), (450, "s", 0.5)], r=("spire", 150, 0.3), x=45, c=ST),
    "a slender waisted, twisting hyperboloid lattice tower with a tall antenna")
add("hsbc-hk", T([(110, "i", 0), (155, "s", 0.85), (179, "s", 0.66)], c=ST, b=30),
    "a high-tech steel tower with exposed suspension trusses, stepping down in three heights")
add("lotte-world", T([(450, "s", 1)], tp=0.7, r=("spire", 105, 0.3), c=CG), "a tapering glass cone with a slender pointed top")
add("n-seoul-tower", T([(15, "i", 0), (140, "s", 0.15), (165, "s", 0.35), (175, "s", 0.25)], r=("spire", 62, 0.25), c=WM),
    "a white TV tower: a slim shaft on a low base, an observation pod and a tall antenna")
add("tokyo-tower", T([(15, "s", 1), (60, "s", 0.5), (150, "s", 0.22), (250, "s", 0.1)], r=("spire", 83, 0.5), c=("orange", "white", "orange", "orange", "transblack"), b=30),
    "an orange-and-white banded lattice tower tapering from a broad base to a tall antenna spire",
    h=333.0, why="OSM height is the main deck; tower 333 m")
add("skytree", T([(100, "s", 1), (340, "s", 0.6), (352, "s", 0.75), (445, "s", 0.5), (455, "s", 0.6)], r=("spire", 179, 0.35), c=WM),
    "a very tall white tapering lattice tower with two ring-shaped observation decks and a long antenna spire")
add("mode-gakuen", T([(20, "s", 0.85), (60, "s", 1), (120, "s", 0.95)], r=("ogive", 84, 0.95),
                     c=("transblack", "white", "transblack", "darkgray", "transblack"), b=8),
    "a cocoon-shaped egg-like tower wrapped in a white lattice, narrowing to a rounded point")
add("tocho", T([(150, "i", 0)], c=("lightgray", "darkgray", "lightgray", "darkgray", "transblack"), b=4,
               ms=[M(("part", (0, 0.42)), [(200, "s", 0.9), (243, "s", 0.75)]), M(("part", (0.58, 1)), [(200, "s", 0.9), (243, "s", 0.75)])]),
    "a twin-towered city hall: one grey block that splits into two towers at the 33rd floor",
    d="Tokyo Metropolitan Government Building: a 243 m granite-grey block that splits at the 33rd floor into twin "
      "towers, like a Gothic cathedral's west front.")
add("umeda-sky", T(c=("lightgray", "white", "lightgray", "darkgray", "transclear"),
                   ms=[M(("part", (0, 0.4)), [(173, "s", 0.9)]), M(("part", (0.6, 1)), [(173, "s", 0.9)])],
                   br=[B(0, 1, 155, 18, 50), B(0, 1, 80, 4, 6)]),
    "twin towers joined at the top by a floating sky garden bridge",
    d="Umeda Sky Building, Osaka: two 40-storey glass towers joined at the top by the Floating Garden Observatory, a "
      "broad bridge deck, with a thin skybridge lower down.")
add("abeno-harukas", T([(60, "i", 0), (150, "s", 0.38), (230, "s", 0.32), (300, "s", 0.26)], c=CG),
    "a glass tower stepping back in three stacked blocks above a broad podium")
add("landmark-81", T([(30, "i", 0), (330, "s", 0.75), (380, "s", 0.6), (420, "s", 0.45)], r=("spire", 41, 0.3), c=CG),
    "a bundled glass tower of stepped tubes rising to a crown and spire")
add("bitexco", T([(25, "i", 0), (195, "s", 0.6), (240, "s", 0.45)], tp=0.3, r=("spire", 29, 0.3), c=CG),
    "a slender glass tower shaped like a lotus bud tapering to a spire")
add("mahanakhon", T([(314, "i", 0)], c=CG, b=8), "a tall sheer glass tower with fine horizontal bands")
add("merdeka-118", T([(80, "i", 0), (400, "s", 0.85), (500, "s", 0.65)], tp=0.3, r=("spire", 179, 0.15), c=CG),
    "a faceted glass tower tapering to a very tall needle spire")
add("antilia", T([(170, "s", 1)], b=10, c=("darktan", "green", "darkgray", "darkgray", "transblack")),
    "a stacked residential tower of irregular floors with green hanging gardens")
add("q1", T([(245, "i", 0), (275, "s", 0.85)], r=("spire", 48, 0.12), c=CG), "a slim glass tower with a long spire")
add("sky-tower", T([(180, "s", 0.3), (200, "s", 0.9), (220, "s", 0.7)], r=("spire", 108, 0.25), c=CO),
    "a concrete needle tower with an observation pod and a tall mast spire")
add("eureka", T([(15, "i", 0), (270, "s", 0.42), (298, "s", 0.38)], c=("transblack", "pearlgold", "pearlgold", "darkgray", "transblack"), b=20),
    "a slim dark glass tower with gold bands and a gold-glazed crown")
add("sydney-tower", T([(240, "s", 0.25), (250, "s", 0.9), (270, "s", 1), (275, "s", 0.6)], r=("spire", 34, 0.2),
                      c=("pearlgold", "lightgray", "lightgray", "darkgray", "transblack")),
    "a needle tower with a gold drum-shaped pod near the top and a spire")
add("carlton-centre", T([(222.5, "i", 0)], c=CO, b=4), "a plain concrete slab tower")
add("ponte-city", T([(173, "s", 1)], ct=10, c=CO, b=6), "a hollow cylindrical residential tower around an open core courtyard")
add("cairo-tower", T([(150, "s", 0.6), (175, "s", 1)], r=("spire", 12, 0.3), c=SN),
    "a slender lattice-concrete tower shaped like a lotus, widening into a pod at the top with a spire")
add("iconic-tower", T([(20, "i", 0), (330, "s", 0.8)], tp=0.4, r=("spire", 44, 0.2), c=CG),
    "a tapering glass tower with a pointed spire crown")
add("kenyatta", T([(25, "i", 0), (95, "s", 0.18)], r=("cone", 10, 1.0), tw=[(0.3, 0.6, 18, 35, "cone")],
                  c=("reddishbrown", "tan", "reddishbrown", "darktan", "transblack")),
    "a cylindrical tower topped by a saucer-like conical roof beside a cone-roofed amphitheatre")
add("mohammed-vi-tower", T([(20, "i", 0), (170, "s", 0.5)], r=("ogive", 80, 1), c=CG),
    "a rocket-shaped tower with a pointed bullet top on a broad podium")

# ================================================================ churches, cathedrals, mosques, temples
add("westminster-abbey", T([(31, "i", 0)], r=("hip", 10, 1), tw=[(0.06, 0.35, 6, 69, "flat"), (0.06, 0.65, 6, 69, "flat")], c=SN),
    "a Gothic abbey with a long pitched-roof nave and twin square west towers")
add("salisbury", T([(25, "i", 0)], r=("hip", 10, 1), tw=[(0.55, 0.5, 7, 123, "spire")], c=GS),
    "a Gothic cathedral with a long nave and a very tall central spire")
add("york-minster", T([(30, "i", 0)], r=("hip", 12, 1), tw=[(0.06, 0.35, 6, 60, "flat"), (0.06, 0.65, 6, 60, "flat"), (0.55, 0.5, 10, 72, "flat")], c=SN),
    "a Gothic minster with twin west towers and a massive square central tower", h=72.0, why="central tower 72 m")
add("chartres", T([(37, "i", 0)], r=("hip", 14, 1), tw=[(0.08, 0.4, 7, 113, "spire"), (0.08, 0.6, 7, 105, "spire")],
                  c=("tan", "white", "sandgreen", "darktan", "transblack")),
    "a Gothic cathedral with two mismatched west spires and a green copper roof")
add("mont-st-michel", T([(30, "i", 0), (45, "s", 0.6)], r=("spire", 34, 0.15), c=("darkgray", "lightgray", "darkgray", "darkgray", "transblack")),
    "a granite abbey stacked on a rock, crowned by a slender spire")
add("milan-cathedral", T([(45, "i", 0)], r=("hip", 12, 1),
                         tw=[(0.6, 0.5, 6, 108, "spire"), (0.1, 0.12, 3, 65, "spire"), (0.1, 0.88, 3, 65, "spire"), (0.35, 0.12, 3, 65, "spire"),
                             (0.35, 0.88, 3, 65, "spire"), (0.85, 0.15, 3, 65, "spire"), (0.85, 0.85, 3, 65, "spire")], c=WM),
    "a white marble Gothic cathedral bristling with pinnacle spires and a central spire")
add("florence-cathedral", T([(40, "i", 0)], r=("hip", 8, 1), tw=[(0.04, 0.2, 7, 85, "flat")],
                            c=("white", "darkgreen", "reddishbrown", "white", "transblack"),
                            ms=[M(("circle", (0.72, 0.5, 26)), [(55, "s", 1)], r=("ogive", 55, 0.95))]),
    "a striped marble cathedral with a huge pointed terracotta dome and a tall square bell tower",
    d="Florence Cathedral: a white and green marble basilica whose east end carries Brunelleschi's huge pointed "
      "(egg-shaped) terracotta dome on an octagonal drum, with Giotto's square bell tower beside the front.")
add("st-marks", T([(28, "i", 0)], tw=[(0.5, 0.5, 10, 43, "dome"), (0.5, 0.15, 8, 40, "dome"), (0.5, 0.85, 8, 40, "dome"),
                                       (0.15, 0.5, 8, 40, "dome"), (0.85, 0.5, 8, 40, "dome")], c=("tan", "white", "darkgray", "darktan", "transblack")),
    "a Byzantine basilica with five domes over a Greek cross")
add("pisa-cathedral", T([(32, "i", 0)], r=("hip", 8, 1), tw=[(0.6, 0.5, 9, 47, "dome")], c=WM, b=4),
    "a white marble Romanesque cathedral with a striped arcaded front and an oval dome over the crossing")
add("seville-cathedral", T([(40, "i", 0)], r=("hip", 8, 1), tw=[(0.85, 0.15, 7, 104, "spire")], c=SN),
    "a vast Gothic cathedral beside the tall Giralda bell tower with a spire", h=104.0, why="Giralda 104 m")
add("mezquita", T([(12, "i", 0)], r=("hip", 4, 1), tw=[(0.5, 0.05, 6, 54, "flat")], c=SN),
    "a vast low hypostyle mosque with a striped arcade hall and a tall square bell tower", h=54.0, why="bell tower 54 m")
add("ulm-minster", T([(41, "i", 0)], r=("hip", 15, 1), tw=[(0.06, 0.5, 10, 161.5, "spire"), (0.75, 0.25, 4, 86, "spire"), (0.75, 0.75, 4, 86, "spire")], c=SN),
    "a Gothic minster with the world's tallest church spire on its single west tower and two smaller spires")
add("frauenkirche", T([(25, "i", 0), (40, "s", 0.85)], r=("ogive", 38, 0.95),
                      tw=[(0.12, 0.12, 3, 55, "cone"), (0.88, 0.12, 3, 55, "cone"), (0.88, 0.88, 3, 55, "cone"), (0.12, 0.88, 3, 55, "cone")],
                      c=("tan", "white", "tan", "darktan", "transblack")),
    "a baroque church crowned by a tall bell-shaped stone dome, with four corner turrets")
add("berlin-cathedral", T([(35, "i", 0), (50, "s", 0.45)], r=("dome", 33, 0.95),
                          tw=[(0.1, 0.1, 5, 70, "dome"), (0.9, 0.1, 5, 70, "dome"), (0.9, 0.9, 5, 70, "dome"), (0.1, 0.9, 5, 70, "dome")],
                          c=("lightgray", "white", "sandgreen", "darkgray", "transblack")),
    "a neo-baroque cathedral with a large green dome and four corner towers with small domes")
add("st-stephens", T([(28, "i", 0)], r=("hip", 30, 1), tw=[(0.5, 0.85, 8, 136, "spire"), (0.08, 0.3, 4, 65, "cone"), (0.08, 0.7, 4, 65, "cone")],
                     c=("tan", "white", "darkgreen", "darktan", "transblack")),
    "a Gothic cathedral with a steep patterned tiled roof and a single very tall south spire")
add("st-vitus", T([(33, "i", 0)], r=("hip", 12, 1), tw=[(0.08, 0.35, 5, 82, "spire"), (0.08, 0.65, 5, 82, "spire"), (0.6, 0.85, 8, 99, "dome")],
                  c=("darkgray", "lightgray", "sandgreen", "darkgray", "transblack")),
    "a Gothic cathedral with twin west spires and a tall green-domed south tower")
add("matthias", T([(20, "i", 0)], r=("hip", 12, 1), tw=[(0.1, 0.85, 6, 76.6, "spire")], c=("white", "lightgray", "orange", "lightgray", "transblack")),
    "a white Gothic church with a colourful tiled roof and a tall bell tower spire")
add("hallgrimskirkja", T([(12, "i", 0), (25, "s", 0.55), (40, "s", 0.38), (60, "s", 0.22)], r=("spire", 13, 0.6), c=("white", "lightgray", "lightgray", "lightgray", "transblack")),
    "a white concrete church whose tower steps up like basalt columns to a pointed spire")
add("christ-saviour", T([(30, "i", 0), (50, "s", 0.4)], r=("dome", 35, 0.95),
                        tw=[(0.25, 0.25, 6, 55, "dome"), (0.75, 0.25, 6, 55, "dome"), (0.75, 0.75, 6, 55, "dome"), (0.25, 0.75, 6, 55, "dome")],
                        c=("white", "white", "pearlgold", "lightgray", "transblack")),
    "a white cathedral crowned by a large golden onion dome with four smaller golden domes", h=103.0, why="cathedral 103 m")
add("sheikh-zayed", T([(18, "i", 0)], ct=50, c=WM,
                      tw=[(0.04, 0.04, 4, 107, "dome"), (0.96, 0.04, 4, 107, "dome"), (0.96, 0.96, 4, 107, "dome"), (0.04, 0.96, 4, 107, "dome"),
                          (0.5, 0.85, 32, 85, "dome"), (0.3, 0.9, 10, 50, "dome"), (0.7, 0.9, 10, 50, "dome"), (0.5, 0.1, 8, 40, "dome")]),
    "a white marble mosque round a courtyard, with many domes, a large main dome and four tall corner minarets",
    h=107.0, why="minarets 107 m")
add("dome-of-rock", T([(11, "i", 0), (20, "s", 0.5)], r=("dome", 14, 0.95), c=("mediumblue", "white", "pearlgold", "lightgray", "transblack")),
    "an octagonal shrine faced with blue tiles under a golden dome on a drum")
add("st-patricks-ny", T([(33, "i", 0)], r=("hip", 14, 1), tw=[(0.08, 0.35, 5, 100, "spire"), (0.08, 0.65, 5, 100, "spire")], c=WM),
    "a white marble Gothic Revival cathedral with twin west spires")
add("national-cathedral", T([(30, "i", 0)], r=("hip", 12, 1), tw=[(0.55, 0.5, 9, 92, "flat"), (0.06, 0.4, 6, 72, "flat"), (0.06, 0.6, 6, 72, "flat")], c=GS),
    "a Gothic cathedral with a tall square central tower and twin west towers")
add("trinity-boston", T([(20, "i", 0), (50, "s", 0.3)], r=("pyramid", 14, 1), c=("darktan", "reddishbrown", "reddishbrown", "darktan", "transblack")),
    "a Romanesque church of brown stone with a massive square central tower under a pyramid roof")
add("old-north", T([(15, "i", 0)], r=("hip", 5, 1), tw=[(0.5, 0.08, 3, 57, "spire")], c=BR),
    "a red-brick Georgian church with a tall white steeple spire")
add("cathedral-st-john", T([(38, "i", 0)], r=("hip", 13, 1), tw=[(0.05, 0.35, 7, 51, "flat"), (0.05, 0.65, 7, 51, "flat")], c=GS),
    "a vast unfinished Gothic cathedral with a long steep-roofed nave and two stubby west towers")
add("cadet-chapel", T([(8, "i", 0)], tw=[(0.5, v, 8, 46, "spire") for v in (0.08, 0.22, 0.36, 0.5, 0.64, 0.78, 0.92)],
                      c=("lightgray", "white", "lightgray", "lightgray", "transclear")),
    "a row of sharp aluminium and glass spires along a long chapel")
add("notre-dame-montreal", T([(25, "i", 0)], r=("hip", 12, 1), tw=[(0.06, 0.3, 6, 69, "flat"), (0.06, 0.7, 6, 69, "flat")], c=GS),
    "a Gothic Revival basilica with twin square west towers", h=69.0, why="towers 69 m")
add("mexico-cathedral", T([(30, "i", 0)], r=("hip", 6, 1), tw=[(0.25, 0.06, 7, 67, "dome"), (0.75, 0.06, 7, 67, "dome"), (0.5, 0.6, 10, 55, "dome")], c=SN),
    "a baroque cathedral with twin bell towers capped by bell-shaped domes and a central dome")
add("salt-cathedral", T([(40, "i", 0)], tw=[(0.5, 0.5, 25, 70, "dome"), (0.5, 0.05, 6, 102, "spire")], c=BR),
    "a vast red-brick basilica on a Greek cross with a central dome and a tall tower spire")
add("st-pauls-melbourne", T([(25, "i", 0)], r=("hip", 10, 1), tw=[(0.5, 0.5, 6, 96, "spire"), (0.25, 0.08, 4, 70, "spire"), (0.75, 0.08, 4, 70, "spire")],
                            c=("darktan", "tan", "darkgray", "darktan", "transblack")),
    "a Gothic Revival cathedral with three spires, the tallest over the crossing")
add("djenne", T([(12, "i", 0)], tw=[(0.2, 0.06, 3, 16, "cone"), (0.5, 0.06, 3, 16, "cone"), (0.8, 0.06, 3, 16, "cone")],
                c=("darktan", "darktan", "darktan", "darktan", "transblack")),
    "a mud-brick mosque with three tower-like minarets along its front", h=16.0, why="towers about 16 m")
add("shwedagon", T([(10, "s", 1), (20, "s", 0.75), (30, "s", 0.6)], r=("ogive", 75, 0.85), c=("pearlgold", "pearlgold", "pearlgold", "white", "transblack")),
    "a gilded bell-shaped stupa rising from stepped terraces to a pointed tip")
add("pantheon-paris", T([(30, "i", 0), (55, "s", 0.3)], r=("dome", 28, 0.95), c=SN),
    "a neoclassical church on a Greek cross, crowned by a tall dome on a colonnaded drum")
add("princeton-chapel", T([(25, "i", 0)], r=("hip", 12, 1), tw=[(0.6, 0.5, 6, 37, "flat")], c=SN),
    "a Gothic chapel of grey-brown stone with a steep roof and a short crossing tower")
add("rockefeller-chapel", T([(30, "i", 0)], r=("hip", 10, 1), tw=[(0.5, 0.1, 8, 61, "flat")], c=SN),
    "a Gothic chapel with a massive square tower")
add("mit-chapel", T([(10, "i", 0)], tw=[(0.8, 0.5, 1, 18, "spire")], c=BR),
    "a windowless round brick chapel with a small aluminium bell spire", h=18.0, why="bell spire 18 m")

# ================================================================ museums, houses, palaces
add("louvre", T([(0.5, "s", 1)], r=("pyramid", 21.1, 1), c=("transclear", "lightgray", "transclear", "lightgray", "transclear")),
    "a glass pyramid")
add("musee-orsay", T([(25, "i", 0)], r=("hip", 10, 1), c=SN, b=8),
    "a former railway station: a long stone block under a glazed pitched roof")
add("british-museum", T([(25, "i", 0)], ct=30, r=("hip", 4, 1), tw=[(0.5, 0.5, 22, 37, "dome")], c=SN),
    "a neoclassical museum ranged round a great courtyard with the round domed Reading Room at its centre")
add("tate-modern", T([(35, "i", 0)], tw=[(0.5, 0.5, 8, 99, "flat")], c=BR), "a brick power station with a tall square central chimney")
add("rijksmuseum", T([(25, "i", 0)], r=("hip", 10, 1), ct=25, tw=[(0.4, 0.5, 6, 54, "spire"), (0.6, 0.5, 6, 54, "spire")], c=BR),
    "a red-brick neo-Gothic museum with steep roofs round courtyards and twin central spires")
add("prado", T([(14, "i", 0)], r=("hip", 3.5, 1), c=("reddishbrown", "white", "darkgray", "lightgray", "transblack")),
    "a long low neoclassical museum of brick and stone")
add("altes-museum", T([(20, "i", 0)], tw=[(0.5, 0.5, 15, 31, "dome")], op=[O("L", 9, 4, 14, "rect")], c=WM),
    "a neoclassical museum with a long front colonnade of columns and a domed rotunda")
add("jewish-museum-berlin", T([(20, "i", 0)], c=ST), "a zigzag zinc-clad building like a broken lightning bolt", h=20.0, why="zinc block about 20 m")
add("elbphilharmonie", T([(37, "i", 0), (100, "s", 1)], r=("shell", 10, 1, 4, 90), c=("transclear", "white", "white", "reddishbrown", "transclear")),
    "a glassy wave-roofed concert hall perched on an old brick warehouse")
add("kunsthaus-graz", T([(6, "s", 1)], r=("dome", 8, 1), c=("darkblue", "mediumblue", "darkblue", "darkgray", "transblack")),
    "a bulbous blue blob of a museum, a low dome")
add("hermitage", T([(22, "i", 0)], ct=30, c=("sandgreen", "white", "lightgray", "white", "transblack")),
    "a long green-and-white baroque palace around a large courtyard")
add("acropolis-museum", T([(10, "i", 0), (20, "s", 0.75)], c=CO), "a concrete museum with a glass top floor set back above")
add("met", T([(25, "i", 0)], c=SN), "a vast low Beaux-Arts museum block")
add("moma", T([(30, "i", 0), (75, "s", 0.5)], c=CG), "a glass-and-steel modernist museum block with a taller tower behind")
add("whitney", T([(10, "i", 0), (20, "s", 0.85), (28, "s", 0.7)], c=ST), "an asymmetric steel-clad museum stepping back in terraces")
add("broad", T([(27.4, "i", 0)], c=WM, b=3), "a white box wrapped in a honeycomb veil")
add("disney-hall", T([(15, "i", 0)], r=("shell", 22, 1, 4, 0), c=ST), "a concert hall of curving stainless-steel sails (shell roofs)")
add("nasm", T([(25.3, "i", 0)], c=("tan", "transclear", "tan", "tan", "transclear"), b=6), "a long low marble museum block")
add("nmaahc", T([(15, "s", 0.6), (30, "s", 0.85), (45, "s", 0.92), (60, "s", 1)], c=("darktan", "darktan", "darktan", "darkgray", "transblack")),
    "a three-tiered bronze corona, each tier wider than the one below", h=60.0, why="corona top about 60 m")
add("soumaya", T([(10, "s", 0.75), (25, "s", 0.9), (40, "s", 1), (46, "s", 0.85)], x=30, c=ST),
    "a shimmering silver building with a twisted, waisted, flaring profile")
add("masp", T([(15, "i", 0)], op=[O("L", 1, 60, 8, "rect")], c=("transblack", "red", "darkgray", "red", "transblack")),
    "a glass box lifted above the ground on two red concrete frames, a free span open underneath",
    d="Sao Paulo Museum of Art (MASP): a glass-and-concrete box held 8 m above the ground by two red frames, leaving "
      "a 74 m free span open underneath.")
add("zeitz", T([(21, "i", 0)], c=("lightgray", "transclear", "lightgray", "lightgray", "transclear"), b=4),
    "a concrete grain silo with bulging glass windows")
add("mia-doha", T([(15, "i", 0), (25, "s", 0.6), (33, "s", 0.4), (40, "s", 0.25)], c=("white", "tan", "white", "tan", "transblack")),
    "a stepped cubist museum of cream stone, stacking up to a tall central block")
add("louvre-abu-dhabi", T([(8, "i", 0)], r=("dome", 28, 0.65), c=("white", "white", "lightgray", "white", "transblack")),
    "low white galleries under a vast flat silver dome", h=36.0, why="dome top about 36 m")
add("leeum", T([(20, "i", 0)], c=ST), "a curving silver aluminium building with no straight edges")
add("cnt-21st", T([(6, "i", 0)], tw=[(0.45, 0.45, 10, 14, "flat"), (0.6, 0.6, 6, 12, "flat")], c=CG),
    "a low circular glass museum with white boxes rising through the roof", h=14.0, why="tallest box about 14 m")
add("monticello", T([(9, "i", 0)], r=("hip", 2, 1), tw=[(0.5, 0.4, 5, 14, "dome")], c=BR),
    "a red-brick Palladian house with a white portico and a low octagonal dome")
add("white-house", T([(18, "i", 0)], r=("hip", 3, 1), c=WM), "a white neoclassical mansion under a low hipped roof")
add("stahl-house", T([(8.6, "i", 0)], c=CG), "an L-shaped glass-and-steel pavilion")
add("villa-tugendhat", T([(7, "i", 0)], c=WM), "a white modernist villa with a flat roof and glass walls")
add("rietveld", T([(7, "i", 0)], c=("white", "black", "lightgray", "darkgray", "transblack"), b=3),
    "a small De Stijl house of white and grey planes with black lines")
add("casa-batllo", T([(20, "i", 0)], r=("hip", 4.5, 1), c=("sandgreen", "white", "mediumblue", "tan", "transblack")),
    "a Gaudi house with a rippling mosaic facade and a scaly dragon-back roof")
add("casa-mila", T([(26, "i", 0)], c=("tan", "white", "tan", "tan", "transblack"), b=3.5),
    "an undulating stone apartment block with wavy balcony bands")
add("hundertwasser", T([(20, "i", 0)], r=("hip", 4.5, 1), c=("white", "red", "darkgreen", "darkgray", "transblack"), b=3),
    "a colourful irregular apartment house with red bands and planted green roofs")
add("dancing-house", T(c=("transclear", "white", "lightgray", "lightgray", "transclear"),
                       ms=[M(("part", (0, 0.5)), [(10, "s", 0.7), (20, "s", 0.9), (30, "s", 0.85)], lean=5, ld=0),
                           M(("part", (0.5, 1)), [(28, "s", 1)], r=("dome", 2, 0.8))]),
    "two towers dancing: a pinched glass tower leaning against a stone cylinder with a small dome")
add("unite-marseille", T([(56, "i", 0)], op=[O("L", 8, 12, 7, "rect")], c=CO, b=3),
    "a long concrete slab of apartments raised on chunky pilotis, open underneath")
add("neuschwanstein", T([(25, "i", 0)], r=("hip", 10, 1),
                        tw=[(0.3, 0.5, 8, 65, "cone"), (0.15, 0.3, 6, 52, "cone"), (0.7, 0.3, 6, 56, "cone"), (0.85, 0.6, 5, 48, "cone")],
                        c=("white", "lightgray", "darkblue", "lightgray", "transblack")),
    "a white fairy-tale castle with steep roofs and slender round towers under pointed cone caps")
add("versailles", T([(20, "i", 0)], r=("hip", 5, 1), c=SN), "a vast long baroque palace with wings around courts", h=25.0, why="palace about 25 m")
add("buckingham", T([(24, "i", 0)], ct=20, c=SN), "a neoclassical palace around a central quadrangle courtyard")
add("pena-palace", T([(15, "i", 0)], tw=[(0.3, 0.3, 5, 33, "dome"), (0.7, 0.6, 4, 30, "cone")], c=("red", "orange", "lightgray", "darkgray", "transblack")),
    "a colourful hilltop palace of red and yellow walls with a domed clock tower and turrets", h=33.0, why="clock tower about 33 m")
add("himeji", T([(15, "s", 1), (25, "s", 0.85), (33, "s", 0.7), (40, "s", 0.55)], r=("hip", 6.4, 1), c=("white", "darkgray", "darkgray", "lightgray", "transblack"), b=4),
    "a white castle keep of stacked storeys with grey tiled hip roofs")
add("forbidden-city", T([(8, "s", 1), (25, "s", 0.82)], r=("hip", 10, 1), c=("red", "white", "yellow", "white", "transblack")),
    "a red wooden hall with a yellow-tiled hip roof on a white marble terrace", h=35.0, why="hall about 35 m")

# ================================================================ stadiums
add("allianz-arena", T([(10, "s", 0.9), (40, "s", 1), (52, "s", 0.9)], ct=60, c=("white", "red", "white", "lightgray", "transblack")),
    "an inflated white cushion-clad stadium ring around an open pitch courtyard")
add("stade-de-france", T([(45, "i", 0), (60, "s", 0.98)], ct=70, c=("lightgray", "white", "lightgray", "darkgray", "transblack")),
    "an oval stadium bowl around an open pitch under a floating roof ring")
add("fenway", T([(11.3, "i", 0)], ct=30, c=("darkgreen", "white", "darkgreen", "darkgreen", "transblack")),
    "a small irregular ballpark of green walls around the field")
add("wrigley", T([(14, "i", 0)], ct=30, c=("darkgreen", "white", "darkgreen", "reddishbrown", "transblack")),
    "a brick-and-ivy ballpark around the field")
add("michigan-stadium", T([(30, "i", 0)], ct=40, c=CO), "a huge bowl stadium around the field")
add("yoyogi", T([(10, "i", 0)], r=("hip", 30, 1), tw=[(0.42, 0.5, 3, 40, "spire"), (0.58, 0.5, 3, 40, "spire")], c=CO),
    "a gymnasium with a swooping suspension roof slung from two masts")
add("japan-national-stadium", T([(50, "i", 0)], ct=60, c=("tan", "darkgreen", "lightgray", "darkgray", "transblack"), b=12),
    "a low bowl stadium with layered timber eaves around the field")

# ================================================================ monuments
add("statue-of-liberty", T([(10, "i", 0), (47, "s", 0.25), (80, "s", 0.08), (93, "s", 0.04)],
                           c=("sandgreen", "lightgray", "sandgreen", "lightgray", "transblack")),
    "a green copper statue on a tall granite pedestal standing in a star-shaped fort", h=93.0, why="torch 93 m")
add("lincoln-memorial", T([(25, "i", 0), (30, "s", 0.85)], op=[O("L", 12, 2.5, 13, "rect")], c=WM),
    "a white marble Greek temple with a colonnade of columns under a flat attic")
add("jefferson-memorial", T([(4, "i", 0), (20, "s", 0.75)], r=("dome", 15, 0.95), c=WM),
    "a white marble rotunda on a broad plinth under a low dome")
add("gateway-arch", T([(192, "s", 1)], tp=0.8, op=[O("L", 1, 140, 170)], c=ST), "a gleaming stainless-steel arch")
add("bunker-hill", T([(62, "s", 1)], tp=0.35, r=("pyramid", 5, 1), c=GS), "a granite obelisk with a small pyramid tip")
add("obelisco-ba", T([(63, "s", 1)], tp=0.4, r=("pyramid", 4.5, 1), c=WM), "a white obelisk with a pyramid tip")
add("chichen-itza", T([(6, "s", 1), (12, "s", 0.82), (17, "s", 0.66), (21, "s", 0.52), (24, "s", 0.4), (30, "s", 0.26)], c=SN),
    "a stepped stone pyramid of terraces crowned by a small temple")
add("sun-pyramid", T([(15, "s", 1), (33, "s", 0.8), (48, "s", 0.6), (58, "s", 0.4)], r=("pyramid", 7, 0.8), c=("darktan", "tan", "darktan", "darktan", "transblack")),
    "a huge stepped stone pyramid with sloping terraces")
add("nelsons-column", T([(5, "s", 1), (10, "s", 0.35), (44, "s", 0.12)], r=("dome", 2, 1), c=SN),
    "a tall granite column on a square plinth, topped by a statue")
add("tower-of-london", T([(27, "i", 0)], tw=[(0.08, 0.08, 3, 35, "dome"), (0.92, 0.08, 3, 35, "dome"), (0.92, 0.92, 3, 35, "dome"), (0.08, 0.92, 4, 35, "dome")], c=WM),
    "a square white Norman keep with four corner turrets capped by small domes")
add("victor-emmanuel", T([(15, "i", 0), (30, "s", 0.85), (55, "s", 0.7)], tw=[(0.25, 0.5, 4, 70, "flat"), (0.75, 0.5, 4, 70, "flat")], c=WM),
    "a vast white marble monument of terraces crowned by a long colonnade with statues at both ends")
add("castel-sant-angelo", T([(15, "i", 0), (30, "s", 0.6), (42, "s", 0.25)], c=SN),
    "a massive round drum fortress on a square base with corner bastions")
add("belem-tower", T([(10, "i", 0), (30, "s", 0.5)], tw=[(0.12, 0.12, 1.5, 14, "dome"), (0.88, 0.12, 1.5, 14, "dome"), (0.88, 0.88, 1.5, 14, "dome"), (0.12, 0.88, 1.5, 14, "dome")], c=WM),
    "a white limestone fortified tower on a bastion, with small domed corner turrets")
add("padrao", T([(52, "s", 1)], tp=0.5, c=WM), "a tall white stone slab shaped like the prow of a ship")
add("petra-treasury", T([(25, "i", 0), (39.1, "s", 0.7)], tw=[(0.5, 0.5, 2, 39, "cone")], op=[O("L", 4, 2, 10, "rect")],
                        c=("reddishbrown", "tan", "reddishbrown", "reddishbrown", "transblack")),
    "a rose-red temple facade carved in rock: a colonnade below and a round tholos with a cone above")
add("borobudur", T([(4, "s", 1), (8, "s", 0.9), (12, "s", 0.8), (16, "s", 0.7), (20, "s", 0.6), (24, "s", 0.45), (27, "s", 0.35)], r=("ogive", 7, 0.4),
                   c=("darkgray", "lightgray", "darkgray", "darkgray", "transblack")),
    "a stepped stone pyramid temple of terraces topped by a bell-shaped stupa")
add("india-gate", T([(37, "i", 0), (45, "s", 0.6)], op=[O("L", 1, 9, 28)], c=SN),
    "a sandstone triumphal arch with one tall arched passage under an attic")
add("gateway-india", T([(20, "i", 0)], op=[O("L", 1, 8, 16)], tw=[(0.08, 0.08, 2.5, 26, "dome"), (0.92, 0.08, 2.5, 26, "dome"), (0.92, 0.92, 2.5, 26, "dome"), (0.08, 0.92, 2.5, 26, "dome")], c=SN),
    "a basalt triumphal arch with a central arched gateway and four domed corner turrets")
add("qutub-minar", T([(72.5, "s", 1)], tp=0.7, b=14, c=("reddishbrown", "tan", "reddishbrown", "reddishbrown", "transblack")),
    "a tall tapering fluted red-sandstone minaret ringed by balconies")
add("charminar", T([(20, "i", 0), (30, "s", 0.85)], op=[O("n", 1, 11, 18), O("e", 1, 11, 18)],
                   tw=[(0.06, 0.06, 2.5, 56, "dome"), (0.94, 0.06, 2.5, 56, "dome"), (0.94, 0.94, 2.5, 56, "dome"), (0.06, 0.94, 2.5, 56, "dome")],
                   c=("tan", "white", "white", "tan", "transblack")),
    "a square monument with four grand arches and four tall corner minarets topped by small domes", h=56.0, why="minarets 56 m")
add("monas", T([(17, "s", 1), (117, "s", 0.12)], tp=0.3, r=("cone", 15, 1), c=("white", "white", "pearlgold", "white", "transblack")),
    "a tall white obelisk on a broad cup-shaped platform, topped by a gilded flame")
add("anzac-memorial", T([(15, "i", 0), (22, "s", 0.85)], c=SN), "an Art Deco memorial of pink granite with stepped buttresses")
add("motherland-calls", T([(5, "s", 1), (55, "s", 0.5)], tp=0.6, r=("spire", 30, 0.3), c=CO), "a colossal concrete statue raising a sword")

# ================================================================ civic
add("lincoln-center", T([(37.7, "i", 0)], c=WM, b=6), "a white travertine opera house block")
add("nyc-public-library", T([(30, "i", 0)], r=("hip", 5, 1), c=WM), "a white marble Beaux-Arts library block")
add("boston-public-library", T([(21, "i", 0)], ct=18, r=("hip", 3, 1), c=("tan", "white", "reddishbrown", "tan", "transblack")),
    "a granite Renaissance palazzo library around a courtyard, under a red tile roof")
add("massachusetts-state-house", T([(20, "i", 0), (28, "s", 0.25)], r=("dome", 12, 0.9), c=("reddishbrown", "white", "pearlgold", "darkgray", "transblack")),
    "a red-brick state house with white columns crowned by a golden dome")
add("boston-city-hall", T([(10, "s", 0.8), (22, "s", 0.9), (35, "s", 1)], c=CO),
    "a brutalist concrete city hall whose upper floors project outward over a smaller base")
add("faneuil-hall", T([(15, "i", 0)], r=("hip", 5, 1), tw=[(0.5, 0.5, 2, 35, "dome")], c=BR), "a brick Georgian market hall with a white domed cupola")
add("seattle-library", T([(15, "s", 0.85), (30, "s", 1), (45, "s", 0.85), (60, "s", 0.95)], c=CG, b=3),
    "a faceted glass-and-steel net over shifted platforms")
add("pentagon", T([(25, "i", 0)], ct=105, c=CO), "a vast five-sided ring building around a central pentagonal courtyard")
add("supreme-court", T([(24, "i", 0)], r=("hip", 4, 1), c=WM), "a white marble neoclassical temple under a low pitched roof")
add("texas-capitol", T([(25, "i", 0), (40, "s", 0.22)], r=("dome", 38, 0.95), c=("tan", "white", "tan", "darktan", "transblack")),
    "a pink-granite capitol with wings and a tall central dome on a drum")
add("parliament-ottawa", T([(20, "i", 0)], r=("hip", 10, 1), tw=[(0.5, 0.08, 7, 92, "spire")], c=("tan", "white", "sandgreen", "darktan", "transblack")),
    "a Gothic Revival parliament with a green copper roof and a tall central clock tower spire", h=92.0, why="Peace Tower 92 m")
add("toronto-city-hall", T([(8, "i", 0)], c=CO,
                           ms=[M(("part", (0, 0.27)), [(99.5, "s", 0.8)]), M(("part", (0.73, 1)), [(79, "s", 0.8)]),
                               M(("circle", (0.5, 0.5, 22)), [(12, "s", 1)], r=("dome", 8, 1))]),
    "two curved concrete towers of unequal height cradling a domed saucer-shaped council chamber")
add("bellas-artes", T([(25, "i", 0), (35, "s", 0.35)], r=("dome", 18, 0.95), c=("white", "lightgray", "orange", "lightgray", "transblack")),
    "a white marble palace crowned by an orange tiled central dome")
add("national-congress-brazil", T([(8, "i", 0)], c=WM,
                                  ms=[M(("rect", (0.36, 0.3, 0.45, 0.7)), [(100, "s", 1)]), M(("rect", (0.55, 0.3, 0.64, 0.7)), [(100, "s", 1)]),
                                      M(("circle", (0.25, 0.75, 20)), [(12, "s", 1)], r=("dome", 10, 1)),
                                      M(("circle", (0.75, 0.75, 30)), [(10, "s", 0.6), (14, "s", 1)])],
                                  br=[B(0, 1, 50, 6, 10)]),
    "twin slab towers joined by a bridge, beside a white dome and an upturned bowl on a long platform",
    h=100.0, why="towers 100 m")
add("teatro-colon", T([(30, "i", 0)], r=("hip", 7, 1), c=SN), "an eclectic stone opera house under a pitched roof")
add("casa-rosada", T([(23, "i", 0)], r=("hip", 4, 1), c=("red", "white", "darkgray", "red", "transblack")), "a pink neoclassical government palace")
add("palacio-moneda", T([(12, "i", 0)], ct=20, c=WM), "a white neoclassical palace around courtyards", h=15.0, why="palace about 15 m")
add("hungarian-parliament", T([(28, "i", 0)], r=("hip", 12, 1),
                              tw=[(0.5, 0.5, 18, 96, "dome"), (0.35, 0.4, 3, 70, "spire"), (0.65, 0.4, 3, 70, "spire"), (0.35, 0.6, 3, 70, "spire"), (0.65, 0.6, 3, 70, "spire")],
                              c=("white", "lightgray", "darkred", "lightgray", "transblack")),
    "a long Gothic Revival parliament with a central dome, four spires and a red roof")
add("amsterdam-centraal-palace", T([(32, "i", 0)], r=("hip", 4, 1), tw=[(0.5, 0.5, 5, 51, "dome")], c=SN),
    "a classical stone palace with a domed cupola on top", h=51.0, why="cupola 51 m")
add("palais-garnier", T([(30, "i", 0)], r=("hip", 8, 1), tw=[(0.5, 0.3, 18, 56, "dome")], c=("tan", "pearlgold", "sandgreen", "darktan", "transblack")),
    "an ornate Beaux-Arts opera house with a green copper dome", h=56.0, why="dome about 56 m")
add("hotel-de-ville", T([(22, "i", 0)], r=("hip", 10, 1), ct=20, tw=[(0.5, 0.05, 4, 50, "spire")], c=SN),
    "a French Renaissance city hall with steep slate roofs, courtyards and a central belfry spire", h=50.0, why="belfry about 50 m")
add("royal-albert-hall", T([(28, "i", 0)], r=("dome", 18, 0.95), c=("reddishbrown", "tan", "lightgray", "reddishbrown", "transblack")),
    "an oval red-brick concert hall under a shallow glass and iron dome")
add("oslo-opera", T([(5, "i", 0)], r=("shell", 20, 1, 1, 180), tw=[(0.5, 0.45, 12, 35, "flat")], c=WM),
    "a white marble roof that slopes up from the water like a shell, with a tall stage tower")
add("stockholm-city-hall", T([(25, "i", 0)], ct=25, r=("hip", 5, 1), tw=[(0.9, 0.85, 8, 106, "spire")], c=("reddishbrown", "white", "sandgreen", "darkgray", "transblack")),
    "a red-brick city hall around a courtyard, with a tall square corner tower and spire")
add("copenhagen-opera", T([(30, "i", 0), (41, "s", 0.8)], c=GT), "a dark glass opera house block with a flat roof")
add("la-scala", T([(25, "i", 0)], r=("hip", 6, 1), c=SN), "a plain neoclassical opera house under a pitched roof")
add("doges-palace", T([(26, "i", 0)], r=("hip", 4, 1), op=[O("L", 10, 4, 8)], c=("white", "red", "darkgray", "white", "transblack")),
    "a Venetian Gothic palace raised on an arcade of arches, with a patterned upper wall")
add("palazzo-vecchio", T([(30, "i", 0)], tw=[(0.5, 0.08, 4, 94, "flat")], c=SN), "a crenellated stone fortress-palace with a tall slender bell tower")
add("rashtrapati-bhavan", T([(20, "i", 0), (30, "s", 0.2)], r=("dome", 23, 0.95), c=("tan", "reddishbrown", "tan", "reddishbrown", "transblack")),
    "a vast sandstone palace with long wings and a large central dome")
add("national-centre-arts", T([(2, "i", 0)], r=("ogive", 44.7, 1), c=ST), "a giant titanium-and-glass egg-shaped dome")
add("esplanade", T(c=("lightgray", "white", "lightgray", "darkgray", "transclear"),
                   ms=[M(("part", (0, 0.48)), [(4, "s", 0.95)], r=("dome", 32, 1)), M(("part", (0.52, 1)), [(4, "s", 0.95)], r=("dome", 28, 1))]),
    "two spiky silver domes side by side like durian fruits", h=36.0, why="domes about 36 m")
add("heydar-aliyev", T([(10, "i", 0)], r=("shell", 30, 1, 3, 90), c=WM),
    "a white flowing building whose curving roof rises in shell-like waves", h=40.0, why="peak about 40 m (approx.)")
add("beehive", T([(10, "s", 1), (20, "s", 0.95), (30, "s", 0.9), (40, "s", 0.84), (50, "s", 0.77), (60, "s", 0.68), (66, "s", 0.58)], r=("dome", 6, 0.8),
                 c=("tan", "darkgray", "darkgray", "tan", "transblack"), b=4),
    "a round stepped tower shaped like a beehive, narrowing toward the top")
add("union-buildings", T([(32, "i", 0)], r=("hip", 8, 1), c=("tan", "white", "reddishbrown", "darktan", "transblack")),
    "a long curving sandstone government seat with wings under red tiled roofs")

# ================================================================ stations
add("penn-station-30th", T([(30, "i", 0)], r=("hip", 5, 1), c=SN), "a neoclassical stone station block")
add("union-station-dc", T([(20, "i", 0)], r=("hip", 10, 1), c=WM), "a long white Beaux-Arts station", h=30.0, why="station about 30 m")
add("union-station-la", T([(12, "i", 0)], r=("hip", 3, 1), tw=[(0.5, 0.1, 4, 39, "flat")], c=("white", "white", "reddishbrown", "white", "transblack")),
    "a long white Mission Revival station with a red tile roof and a square clock tower")
add("south-station", T([(21, "i", 0)], c=GS), "a granite Beaux-Arts station block")
add("oculus", T([(5, "i", 0)], r=("shell", 42, 1, 2, 90), c=WM), "a white ribbed steel bird-like hall with wings rising like shells")
add("union-station-toronto", T([(32.5, "i", 0)], c=SN), "a long Beaux-Arts station with a colonnaded front")
add("paddington", T(c=("darkgray", "white", "lightgray", "darkgray", "transclear"),
                    ms=[M(("rect", (0, 0, 0.34, 1)), [(8, "s", 1)], r=("hip", 10, 1)), M(("rect", (0.33, 0, 0.67, 1)), [(8, "s", 1)], r=("hip", 12, 1)),
                        M(("rect", (0.66, 0, 1, 1)), [(8, "s", 1)], r=("hip", 10, 1))]),
    "a station of three long parallel iron-and-glass train sheds", h=20.0, why="sheds about 20 m")
add("antwerp-central", T([(30, "i", 0)], r=("hip", 15, 1), tw=[(0.5, 0.1, 15, 75, "dome")], c=SN),
    "a neo-baroque station with a stone dome over its entrance hall and a long train shed")
add("amsterdam-centraal", T([(20, "i", 0)], r=("hip", 8, 1), tw=[(0.35, 0.5, 4, 34, "spire"), (0.65, 0.5, 4, 34, "spire")], c=BR),
    "a long red-brick neo-Renaissance station with twin towers")
add("berlin-hbf", T([(12, "i", 0)], c=CG,
                    ms=[M(("rect", (0.3, 0, 0.42, 1)), [(46, "s", 1)]), M(("rect", (0.58, 0, 0.7, 1)), [(46, "s", 1)])],
                    br=[B(0, 1, 34, 12, 40)]),
    "a glass station with two office towers joined by a bridge over the tracks", h=46.0, why="office bridges 46 m")
add("leipzig-hbf", T([(27, "i", 0)], r=("hip", 8, 1), c=SN), "a vast stone terminus block")
add("liege-guillemins", T([(5, "i", 0)], r=("dome", 27, 1), c=WM), "a sweeping white steel-and-glass vault", h=32.0, why="vault about 32 m")
add("kyoto-station", T([(45.5, "i", 0)], c=CG), "a long low glass-and-steel station building")
add("csmt", T([(20, "i", 0)], r=("hip", 5, 1), tw=[(0.5, 0.5, 8, 50, "dome"), (0.4, 0.3, 2, 35, "spire"), (0.6, 0.3, 2, 35, "spire")], c=SN),
    "a Victorian Gothic railway terminus with a great central dome and spires", h=50.0, why="dome about 50 m")

# ================================================================ campus
add("mass-hall", T([(9, "i", 0)], r=("hip", 3, 1), c=BR), "a plain red-brick Georgian dormitory with a slate roof")
add("university-hall-harvard", T([(11, "i", 0)], r=("hip", 3.5, 1), c=WM), "a white granite Federal-style hall with a hipped roof")
add("sever-hall", T([(14, "i", 0)], r=("hip", 4, 1), c=BR), "a red-brick Romanesque hall under a steep hipped roof")
add("eliot-house", T([(15, "i", 0)], r=("hip", 4, 1), ct=12, tw=[(0.5, 0.1, 3, 45, "spire")], c=BR),
    "a red-brick neo-Georgian house round a courtyard, with a bell tower and spire", h=45.0, why="bell tower about 45 m")
add("gund-hall", T([(8, "i", 0), (12, "s", 0.8), (15, "s", 0.6), (17.5, "s", 0.4)], c=CO), "a concrete design school whose roof steps up in terraces")
add("mit-great-dome", T([(25, "i", 0), (32, "s", 0.55)], r=("dome", 20, 0.95), c=GS), "a limestone neoclassical block crowned by a great dome")
add("kresge", T([(1, "s", 1)], r=("dome", 15, 1), c=CO), "a thin concrete dome shell, an eighth of a sphere")
add("simmons-hall", T([(38, "i", 0)], c=ST, b=3), "a long aluminium-clad block perforated by a grid of small windows", h=38.0, why="block about 38 m")
add("green-building", T([(84, "i", 0)], tw=[(0.5, 0.5, 5, 90, "dome")], c=CO), "a slender concrete tower topped by a white radar dome")
add("bodleian", T([(17.5, "i", 0)], ct=12, tw=[(0.5, 0.05, 4, 30, "flat")], c=SN), "a Gothic quadrangle of honey-coloured stone round a courtyard, with a tall gate tower", h=30.0, why="tower about 30 m")
add("tom-tower", T([(20, "s", 1), (28, "s", 0.8)], r=("ogive", 11, 0.85), c=SN), "a stone gate tower with an octagonal top and an ogee bell-shaped dome")
add("harkness-tower", T([(30, "s", 1), (45, "s", 0.8), (55, "s", 0.6)], r=("spire", 11, 0.5), c=SN),
    "a Gothic stone bell tower that narrows in stages to a pointed crown", h=66.0, why="tower 66 m")
add("sterling-library", T([(20, "i", 0)], r=("hip", 6, 1), tw=[(0.5, 0.3, 8, 45.7, "flat")], c=SN), "a Gothic library like a cathedral, with a tall stack tower")
add("low-library", T([(15, "i", 0), (20, "s", 0.4)], r=("dome", 12, 0.95), c=GS), "a neoclassical library on a Greek cross with a low central dome")
add("butler-library", T([(31.4, "i", 0)], c=SN), "a long neoclassical limestone library")
add("hoover-tower", T([(15, "i", 0), (70, "s", 0.35), (78, "s", 0.3)], r=("dome", 9, 0.9), c=("tan", "white", "reddishbrown", "tan", "transblack")),
    "a tall sandstone tower with a red tile dome on a low base")
add("fisher-fine-arts", T([(18, "i", 0)], r=("hip", 5, 1), tw=[(0.2, 0.2, 4, 28, "cone")], c=BR),
    "a red-brick Victorian Gothic library with a round tower under a cone roof")
add("mcgraw-tower", T([(45, "s", 1)], r=("pyramid", 7, 1), c=GS), "a slender stone clock tower under a pointed pyramid roof")
add("ut-tower", T([(25, "i", 0), (85, "s", 0.3)], r=("pyramid", 9, 0.8), c=("tan", "white", "reddishbrown", "tan", "transblack")),
    "a tall limestone tower rising from a long main building, with a red pyramid top")
add("notre-dame-main", T([(20, "i", 0), (28, "s", 0.2)], r=("dome", 29, 0.95), c=("tan", "white", "pearlgold", "tan", "transblack")),
    "a cream-brick building crowned by a golden dome")
add("healy-hall", T([(20, "i", 0)], r=("hip", 8, 1), tw=[(0.5, 0.5, 5, 61, "spire")], c=GS), "a grey stone Romanesque hall with a tall central clock tower spire")
add("geisel", T([(8, "s", 0.5), (15, "s", 0.8), (25, "s", 1), (33.5, "s", 0.8)], c=CO),
    "a concrete-and-glass library whose upper floors cantilever out over a narrow base")
add("yasuda", T([(14, "i", 0)], tw=[(0.5, 0.1, 6, 40, "flat")], c=BR), "a brick auditorium with a tall square clock tower", h=40.0, why="tower about 40 m")
add("old-college-edinburgh", T([(21, "i", 0)], ct=20, tw=[(0.5, 0.05, 6, 50, "dome")], c=SN),
    "a neoclassical college round a courtyard, with a dome over the entrance", h=50.0, why="dome about 50 m")
add("trinity-library", T([(17, "i", 0)], r=("hip", 4, 1), c=GS), "a long granite library block")
add("wills-memorial", T([(20, "i", 0)], r=("hip", 5, 1), tw=[(0.5, 0.1, 8, 65, "flat")], c=SN), "a Gothic Revival building with a tall square tower")
add("old-joe", T([(85, "s", 1)], r=("spire", 14.8, 0.9), c=BR), "a tall red-brick clock tower with a pointed spire")
add("unam-library", T([(8, "i", 0), (50, "s", 0.85)], c=("darktan", "tan", "darktan", "darkgray", "transblack")),
    "a windowless box covered in a vast stone mosaic on a low base")

# Dropped after the visual review (rendered at 600 pieces, could not be made recognisable in one more try)
DROPPED = {
    "azadi": "arch cut through an already leg-shaped outline: a messy cluster", "masp": "box on frames reads as a flat slab (odd outline)",
    "esplanade": "two domes on irregular halves read as a heap", "dancing-house": "two masses merge into one blob at this size",
    "gateway-arch": "tapered body with an arch leaves two disconnected stubs", "petra-treasury": "a small brown tower, facade not readable",
    "disney-hall": "shell roofs read as a grey heap", "heydar-aliyev": "shell roofs read as a heap", "oculus": "shells read as a blob", "tokyo-tower": "a needle on a tiny base (outline is the legs); aspect error 114%",
}
for _k in DROPPED:
    S.pop(_k, None)

# Not written (logged in DATASET.md): bad or ambiguous OSM data, or not drawable at 600 pieces
SKIPPED = {
    "two-ifc": "OSM height 30 m on a 366 m site outline (wrong match)", "kinkaku-ji": "outline is the temple grounds",
    "wat-arun": "outline is the temple grounds, height 7 m", "angkor-wat": "outline is the moat rectangle",
    "stonehenge": "4 m stone ring", "gem": "outline 445 x 559 m, fill 0.26", "parliament-canberra": "outline simplification IoU 0.76",
    "habitat-67": "outline simplification IoU 0.73", "milano-centrale": "outline fill 0.21", "retiro-mitre": "nothing distinctive",
    "university-college-toronto": "outline is a campus block", "national-assembly-dhaka": "cut-outs not expressible",
    "rom": "crystal not expressible", "blenheim": "outline fill 0.22", "african-renaissance": "statue on a hill",
    "milwaukee-art": "brise-soleil wings not expressible",
}
HELD_SAME_BUILDING = {"pantheon-rome": "pantheon", "bank-of-china-hk": "bank-of-china", "turning-torso": "turning-torso",
                      "jin-mao": "jin-mao"}
