"""Parametric building families for the procedural half of the dataset.

Each family is a function ``(rng, index) -> Sample`` that draws plausible real-world dimensions (metres),
renders a massing program file (the completion, see src/compiler/js/ENCODING.md "Program files") and a
building spec in words and numbers (the prompt). The prompt describes the building, never the code: it
names dimensions, setbacks, materials and colours the way a brief or a Wikipedia infobox would.

Everything is driven by the ``random.Random`` passed in, so a seed reproduces the dataset exactly.
"""

from __future__ import annotations

import math
import random
import re
from dataclasses import dataclass, field

# --------------------------------------------------------------------------------------------- helpers


@dataclass
class Sample:
    key: str
    family: str
    prompt: str
    program: str
    params: dict = field(default_factory=dict)


def n(x: float, nd: int = 1) -> str:
    """Format a number for JS source and prompts: rounded, no trailing .0."""
    v = round(float(x), nd)
    if v == int(v):
        return str(int(v))
    return f"{v:.{nd}f}".rstrip("0").rstrip(".")


def comma(line: str) -> str:
    """Append a comma to a JS line, before any trailing // comment."""
    if "   //" in line:
        code, c = line.split("   //", 1)
        return code + ",   //" + c
    return line + ","


def r1(x: float) -> float:
    return round(x, 1)


def join_and(items: list[str]) -> str:
    if len(items) <= 1:
        return "".join(items)
    return ", ".join(items[:-1]) + " and " + items[-1]


WORDS_N = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine"}

CITIES = [
    ("Chicago", "USA"), ("New York", "USA"), ("Boston", "USA"), ("San Francisco", "USA"), ("Houston", "USA"),
    ("Toronto", "Canada"), ("Vancouver", "Canada"), ("Mexico City", "Mexico"), ("São Paulo", "Brazil"),
    ("Bogotá", "Colombia"), ("Lima", "Peru"), ("Santiago", "Chile"), ("Buenos Aires", "Argentina"),
    ("London", "UK"), ("Manchester", "UK"), ("Paris", "France"), ("Frankfurt", "Germany"), ("Berlin", "Germany"),
    ("Madrid", "Spain"), ("Barcelona", "Spain"), ("Milan", "Italy"), ("Rome", "Italy"), ("Warsaw", "Poland"),
    ("Istanbul", "Turkey"), ("Moscow", "Russia"), ("Cairo", "Egypt"), ("Lagos", "Nigeria"), ("Nairobi", "Kenya"),
    ("Johannesburg", "South Africa"), ("Dubai", "UAE"), ("Abu Dhabi", "UAE"), ("Doha", "Qatar"),
    ("Riyadh", "Saudi Arabia"), ("Mumbai", "India"), ("Delhi", "India"), ("Bangkok", "Thailand"),
    ("Kuala Lumpur", "Malaysia"), ("Singapore", "Singapore"), ("Jakarta", "Indonesia"), ("Manila", "Philippines"),
    ("Hong Kong", "China"), ("Shanghai", "China"), ("Shenzhen", "China"), ("Beijing", "China"),
    ("Taipei", "Taiwan"), ("Seoul", "South Korea"), ("Tokyo", "Japan"), ("Osaka", "Japan"),
    ("Sydney", "Australia"), ("Melbourne", "Australia"), ("Auckland", "New Zealand"),
]

NAME_A = ["Harbour", "Meridian", "Summit", "Crescent", "Liberty", "Pacific", "Atlas", "Aurora", "Granite", "Riverside",
          "Union", "Beacon", "Unity", "Horizon", "Parkview", "Station", "Central", "Lakeshore", "Northgate", "Southbank",
          "Equinox", "Orchard", "Cedar", "Monarch", "Sterling", "Pioneer", "Cobalt", "Vista", "Keystone", "Lantern"]

# Material palettes (LDraw colour codes) with how a brief would describe them.
# body / band / base / crown
PALETTES = [
    dict(desc="dark grey glass with silver bands", body=72, band=71, base=0, crown=71),
    dict(desc="black anodised aluminium with dark grey bands", body=0, band=72, base=72, crown=72),
    dict(desc="white precast concrete with light grey bands", body=15, band=71, base=72, crown=71),
    dict(desc="pale limestone with dark tan string courses", body=19, band=28, base=28, crown=19),
    dict(desc="blue-green glass with silver bands", body=378, band=71, base=72, crown=71),
    dict(desc="medium blue glass with white bands", body=73, band=15, base=72, crown=15),
    dict(desc="champagne-bronze cladding with tan bands", body=28, band=19, base=72, crown=70),
    dict(desc="sand blue glass with white spandrels", body=379, band=15, base=71, crown=15),
    dict(desc="dark red brick with white stone trim", body=320, band=15, base=71, crown=15),
    dict(desc="reddish-brown terracotta with tan bands", body=70, band=19, base=28, crown=19),
    dict(desc="light grey granite with white bands", body=71, band=15, base=72, crown=15),
    dict(desc="dark blue glass with silver bands", body=272, band=71, base=0, crown=71),
]
STONE_PALETTES = [
    dict(desc="weathered limestone", body=19, band=28, base=28, crown=19),
    dict(desc="white marble", body=15, band=71, base=71, crown=15),
    dict(desc="sandstone with darker courses", body=28, band=70, base=70, crown=19),
    dict(desc="grey granite", body=71, band=72, base=72, crown=15),
    dict(desc="red sandstone", body=320, band=19, base=70, crown=19),
]
DOME_COLOURS = [(378, "copper-green"), (297, "gilded"), (71, "lead-grey"), (15, "white"), (272, "dark blue")]


def pick_city(rng):
    return rng.choice(CITIES)


def name_for(rng, kind: str) -> str:
    return f"{rng.choice(NAME_A)} {kind}"


# --------------------------------------------------------------------------------------------- facade


def facade_js(body, base=None, band=None, band_every=None, bands_at=None, crown=None, crown_from=None,
              stripe=None, stripe_m=None, zones=None, base_course=True) -> str:
    """Per-brick colour function. All horizontal patterns (vertical ones fragment the brick tiling)."""
    lines = ["    facade(b, ctx) {", f"      if (b.interior) return {body};",
             "      const h = b.layer * ctx.metersPerBrick;"]
    if base_course and base is not None:
        lines.append(f"      if (b.layer === 0) return {base};")
    if crown is not None and crown_from is not None:
        lines.append(f"      if (h >= {n(crown_from)}) return {crown};")
    if zones:
        for y, c in zones:
            lines.append(f"      if (h >= {n(y)}) return {c};")
    if bands_at:
        lines.append(f"      for (const y of [{', '.join(n(y) for y in bands_at)}]) "
                     f"if (h > y - ctx.metersPerBrick && h <= y) return {band};")
    if band_every:
        lines.append(f"      if (Math.floor(h / {n(band_every)}) !== Math.floor((h + ctx.metersPerBrick) / {n(band_every)})) "
                     f"return {band};")
    if stripe is not None and stripe_m:
        lines.append(f"      return Math.floor(h / {n(stripe_m)}) % 2 ? {stripe} : {body};")
    else:
        lines.append(f"      return {body};")
    lines.append("    },")
    return "\n".join(lines)


def scheme_js(p, glass=40, roof=None) -> str:
    return (f"    scheme: {{ wall: {p['body']}, trim: {p['band']}, roof: {roof if roof is not None else p['crown']}, "
            f"base: {p['base']}, glass: {glass} }},")


def program(name, city, site, scheme, facade, imports, body_lines, comment, extra="") -> str:
    W, D, H = site
    out = ["module.exports = (api) => {", f"  const {{ {', '.join(imports)} }} = api.primitives;", "  return {",
           f"    name: {js_str(name)}, city: {js_str(city)},",
           f"    site: {{ width: {n(W)}, depth: {n(D)}, height: {n(H)} }},", scheme, facade]
    if extra:
        out.append(extra)
    out.append("    build() {")
    for c in comment:
        out.append(f"      // {c}")
    out.extend("      " + ln for ln in body_lines)
    out += ["    }", "  };", "};", ""]
    return "\n".join(out)


def js_str(s: str) -> str:
    return '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'


def spec_line(pairs: list[tuple[str, str]]) -> str:
    return "Spec: " + "; ".join(f"{k} {v}" for k, v in pairs) + "."


def fix_articles(text: str) -> str:
    """'a 84 m tower' -> 'an 84 m tower' (numbers read as eighty..., eight..., eleven, eighteen)."""
    def rep(m):
        art, num = m.group(1), m.group(2)
        whole = num.split(".")[0]
        an = whole.startswith("8") or whole in ("11", "18")
        return (("An " if art == "A" else "an ") if an else m.group(1) + " ") + num
    return re.sub(r"\b([Aa]) (\d+(?:\.\d+)?)(?= ?m\b| x | terraces| storey|-storey)", rep, text)


def finish_prompt(rng, sentence: str, pairs: list[tuple[str, str]]) -> str:
    """Half the prompts are prose only, half add a terse numeric spec line (both styles appear in practice)."""
    sentence = fix_articles(sentence)
    mode = rng.random()
    if mode < 0.45:
        return sentence
    if mode < 0.8:
        return sentence + " " + spec_line(pairs)
    return spec_line(pairs) + " " + sentence


# --------------------------------------------------------------------------------------------- families


def setback_tower(rng: random.Random, i: int) -> Sample:
    city, country = pick_city(rng)
    use = rng.choice(["office", "residential", "hotel", "mixed-use", "office", "headquarters"])
    W0 = r1(rng.uniform(24, 60))
    D0 = W0 if rng.random() < 0.5 else r1(W0 * rng.uniform(0.6, 1.5))
    H = r1(rng.uniform(80, 460))
    ns = rng.choice([1, 2, 2, 3, 3, 4])
    fr = sorted(rng.uniform(0.25, 0.92) for _ in range(ns))
    fr = [max(f, (fr[k - 1] + 0.08) if k else f) for k, f in enumerate(fr)]
    fr = [f for f in fr if f < 0.95]
    ns = len(fr)
    shrink = rng.uniform(0.7, 0.9)
    one_sided = rng.random() < 0.25
    podium = rng.random() < 0.45
    pm = r1(rng.uniform(5, 18)) if podium else 0.0
    ph = r1(rng.uniform(8, 24)) if podium else 0.0
    W, D = r1(W0 + 2 * pm), r1(D0 + 2 * pm)
    cx, cz = W / 2, D / 2
    stages = []
    if podium:
        stages.append(dict(y0=0, y1=ph, w=W, d=D))
    heights = [ph if podium else 0.0] + [r1(f * H) for f in fr] + [H]
    w, d = W0, D0
    for k in range(ns + 1):
        st = dict(y0=heights[k], y1=heights[k + 1], w=r1(w), d=r1(d))
        if one_sided and k > 0:
            st["cx"] = r1(pm + w / 2)  # setbacks only from the east face, west face stays flush
        stages.append(st)
        w, d = max(8.0, w * shrink), max(8.0, d * shrink)
    p = rng.choice(PALETTES)
    set_hs = [r1(f * H) for f in fr]
    crown = rng.random() < 0.5
    fac = facade_js(p["body"], base=p["base"], band=p["band"], bands_at=set_hs + ([ph] if podium else []),
                    crown=p["crown"] if crown else None, crown_from=r1(H - rng.uniform(4, 10)) if crown else None)
    rows = []
    for s in stages:
        extra = f", cx: {n(s['cx'])}" if "cx" in s else ""
        rows.append(f"  {{ y0: {n(s['y0'])}, y1: {n(s['y1'])}, w: {n(s['w'])}, d: {n(s['d'])}{extra} }},")
    rows[-1] = rows[-1].rstrip(",")
    body = ["return stages(["] + rows + [f"], {n(cx)}, {n(cz)});"]
    name = name_for(rng, rng.choice(["Tower", "Plaza", "Centre", "Building"]))
    shape = "square" if W0 == D0 else "rectangular"
    sets = "/".join(n(h) for h in set_hs)
    comment = [f"{n(H)} m {use} tower, {n(W0)} x {n(D0)} m shaft"
               + (f" on a {n(W)} x {n(D)} m, {n(ph)} m podium" if podium else ""),
               f"setbacks at {sets} m, each stage ~{round((1 - shrink) * 100)}% narrower"
               + (", stepping back from the east face only" if one_sided else "")]
    prog = program(name, city, (W, D, H), scheme_js(p), fac, ["stages"], body, comment)
    sent = (f"{name}, a {n(H)} m {use} tower in {city}, {country}, with a {shape} {n(W0)} x {n(D0)} m footprint"
            + (f" rising from a {n(ph)} m podium of {n(W)} x {n(D)} m" if podium else "")
            + f" and {WORDS_N[ns]} setback{'s' if ns > 1 else ''} at {join_and([n(h) for h in set_hs])} m"
            + (", all on the east side so the west face is flush" if one_sided else "")
            + f"; {p['desc']}" + (", banded at each setback" if True else "")
            + (", with a contrasting crown" if crown else "") + ".")
    pairs = [("height", f"{n(H)} m"), ("footprint", f"{n(W0)} x {n(D0)} m"), ("setbacks", f"{sets} m")]
    if podium:
        pairs.append(("podium", f"{n(W)} x {n(D)} x {n(ph)} m"))
    return Sample(f"proc-setback-{i:04d}", "setback_tower", finish_prompt(rng, sent, pairs), prog,
                  dict(H=H, W0=W0, D0=D0, setbacks=set_hs, podium=podium))


def _plan_js(shape: str, cx: float, cz: float, s: float) -> tuple[str, list[str], str]:
    """Footprint expression centred at (cx,cz) of overall size s; returns (js, imports, words)."""
    if shape == "square":
        return f"rect({n(cx - s / 2)}, {n(cz - s / 2)}, {n(s)}, {n(s)})", ["rect"], "square"
    if shape == "octagon":
        R = s / 2 / math.cos(math.pi / 8)
        return f"polygonOf({n(cx)}, {n(cz)}, {n(R)}, 8, 22.5)", ["polygonOf"], "octagonal"
    if shape == "round":
        return f"polygonOf({n(cx)}, {n(cz)}, {n(s / 2)}, 20, 0)", ["polygonOf"], "circular"
    return f"chamferedSquare({n(cx)}, {n(cz)}, {n(s)}, 0.18)", ["chamferedSquare"], "chamfered-square"


def twin_towers(rng: random.Random, i: int) -> Sample:
    city, country = pick_city(rng)
    shape = rng.choice(["square", "octagon", "round", "chamfered"])
    s = r1(rng.uniform(20, 46))
    H1 = r1(rng.uniform(120, 450))
    H2 = H1 if rng.random() < 0.6 else r1(H1 * rng.uniform(0.8, 0.95))
    g = r1(rng.uniform(15, 60))
    yb = r1(H2 * rng.uniform(0.3, 0.6))
    bh, bd = r1(rng.uniform(6, 12)), r1(rng.uniform(6, 10))
    podium = rng.random() < 0.35
    ph = r1(rng.uniform(6, 18)) if podium else 0
    W, D, H = r1(2 * s + g), s, max(H1, H2)
    c1, c2, cz = s / 2, s + g + s / 2, s / 2
    f1, imp, words = _plan_js(shape, c1, cz, s)
    f2, _, _ = _plan_js(shape, c2, cz, s)
    p = rng.choice(PALETTES)
    pin = rng.random() < 0.4
    pinh = r1(min(40, H1 * rng.uniform(0.06, 0.12))) if pin else 0
    body = [f"const towerA = prism({{ footprint: {f1}, y0: 0, height: {n(H1)} }});",
            f"const towerB = prism({{ footprint: {f2}, y0: 0, height: {n(H2)} }});",
            f"const bridge = sweep({{ path: [[{n(s - 2)}, {n(yb)}, {n(cz)}], [{n(s + g + 2)}, {n(yb)}, {n(cz)}]], w: 0, d: {n(bd)}, h: {n(bh)} }});"]
    parts = ["towerA", "towerB", "bridge"]
    imports = ["prism", "sweep", "union"] + [x for x in imp if x not in ("prism",)]
    if podium:
        body.append(f"const podium = prism({{ footprint: rect(0, 0, {n(W)}, {n(D)}), y0: 0, height: {n(ph)} }});")
        parts.append("podium")
        if "rect" not in imports:
            imports.append("rect")
    if pin:
        body.append(f"const pinA = frustum({{ cx: {n(c1)}, cz: {n(cz)}, y0: {n(H1)}, height: {n(pinh)}, w0: {n(s * 0.3)}, w1: 1 }});")
        body.append(f"const pinB = frustum({{ cx: {n(c2)}, cz: {n(cz)}, y0: {n(H2)}, height: {n(pinh)}, w0: {n(s * 0.3)}, w1: 1 }});")
        parts += ["pinA", "pinB"]
        imports.append("frustum")
        H = r1(H + pinh)
    body.append(f"return union({', '.join(parts)});")
    fac = facade_js(p["body"], base=p["base"], band=p["band"], bands_at=[r1(yb + bh)], band_every=rng.choice([None, 30, 40, 50]),
                    crown=p["crown"] if pin else None, crown_from=min(H1, H2) if pin else None)
    name = name_for(rng, rng.choice(["Twin Towers", "Towers", "Gemini Towers"]))
    hdesc = f"{n(H1)} m" if H1 == H2 else f"{n(H1)} m and {n(H2)} m"
    comment = [f"two {words} towers {n(s)} m across, {hdesc} tall, {n(g)} m apart",
               f"skybridge at {n(yb)} m, {n(bd)} m wide and {n(bh)} m deep" + (f"; {n(ph)} m podium" if podium else "")]
    prog = program(name, city, (W, D, H), scheme_js(p), fac, imports, body, comment)
    sent = (f"{name} in {city}: two {words} towers, {n(s)} m across and {hdesc} tall, standing {n(g)} m apart, "
            f"joined by a {n(bh)} m-deep skybridge at {n(yb)} m"
            + (f", on a shared {n(ph)} m podium" if podium else "")
            + (f", each topped by a {n(pinh)} m pinnacle" if pin else "") + f"; {p['desc']}.")
    pairs = [("towers", f"2 x {words} {n(s)} m"), ("heights", hdesc), ("gap", f"{n(g)} m"), ("skybridge", f"at {n(yb)} m")]
    return Sample(f"proc-twin-{i:04d}", "twin_towers", finish_prompt(rng, sent, pairs), prog,
                  dict(H1=H1, H2=H2, s=s, gap=g, bridge=yb))


def obelisk(rng: random.Random, i: int) -> Sample:
    city, country = pick_city(rng)
    w = r1(rng.uniform(4, 20))
    H = r1(w * rng.uniform(8, 11))
    top = r1(w * rng.uniform(0.55, 0.7))
    shaftH = r1(H * rng.uniform(0.88, 0.92))
    steps = rng.choice([0, 0, 1, 2, 3])
    sb = r1(w * rng.uniform(0.6, 1.0))  # step width beyond the shaft on each side
    sh = r1(rng.uniform(0.8, 2.5))
    pw = r1(w + 2 * sb * steps) if steps else w
    W = D = r1(pw + 2)
    c = W / 2
    y0 = r1(steps * sh)
    p = rng.choice(STONE_PALETTES)
    body = []
    parts = []
    for k in range(steps):
        sw = r1(w + 2 * sb * (steps - k))
        body.append(f"prism({{ footprint: rect({n(c - sw / 2)}, {n(c - sw / 2)}, {n(sw)}, {n(sw)}), y0: {n(k * sh)}, height: {n(sh)} }}),")
    body.append(f"frustum({{ cx: {n(c)}, cz: {n(c)}, y0: {n(y0)}, height: {n(shaftH)}, w0: {n(w)}, w1: {n(top)} }}),")
    body.append(f"frustum({{ cx: {n(c)}, cz: {n(c)}, y0: {n(y0 + shaftH)}, height: {n(H - shaftH)}, w0: {n(top)}, w1: 0.4 }})")
    body = ["return union("] + ["  " + b for b in body] + [");"]
    tipc = rng.choice([None, 297, 15])
    fac = facade_js(p["body"], base=p["base"] if steps else None, crown=tipc, crown_from=r1(y0 + shaftH) if tipc else None,
                    base_course=bool(steps))
    Ht = r1(H + y0)
    name = name_for(rng, rng.choice(["Obelisk", "Monument", "Memorial Needle"]))
    imports = ["frustum", "union"] + (["prism", "rect"] if steps else [])
    comment = [f"{n(H)} m obelisk: {n(w)} m square shaft tapering to {n(top)} m at {n(shaftH)} m, then a pyramidion"]
    if steps:
        comment.append(f"on {steps} stepped plinth course{'s' if steps > 1 else ''}, {n(sh)} m each")
    prog = program(name, city, (W, D, Ht), scheme_js(p, glass="null"), fac, imports, body, comment)
    sent = (f"The {name} in {city}, a {n(H)} m obelisk in {p['desc']}: square shaft {n(w)} m wide at the base tapering to "
            f"{n(top)} m, capped by a pointed pyramidion"
            + (f" ({'gilded' if tipc == 297 else 'white'})" if tipc else "")
            + (f", standing on {WORDS_N[steps]} {n(sh)} m plinth step{'s' if steps > 1 else ''}" if steps else "") + ".")
    pairs = [("height", f"{n(H)} m"), ("base", f"{n(w)} m square"), ("top of shaft", f"{n(top)} m")]
    return Sample(f"proc-obelisk-{i:04d}", "obelisk", finish_prompt(rng, sent, pairs), prog, dict(H=H, w=w, steps=steps))


def pyramid(rng: random.Random, i: int) -> Sample:
    city, country = pick_city(rng)
    kind = rng.choice(["stone", "stone", "glass", "modern"])
    if kind == "glass":
        b = r1(rng.uniform(15, 50))
    else:
        b = r1(rng.uniform(30, 240))
    d = b if rng.random() < 0.7 else r1(b * rng.uniform(0.8, 1.2))
    H = r1(b * rng.uniform(0.45, 0.7))
    plinth = rng.random() < 0.35
    ph = r1(rng.uniform(1, 4)) if plinth else 0
    pm = r1(b * 0.06) if plinth else 0
    W, D = r1(max(b, d) + 2 * pm + 2), r1(max(b, d) + 2 * pm + 2)
    if d != b:
        W, D = r1(b + 2 * pm + 2), r1(d + 2 * pm + 2)
    cx, cz = W / 2, D / 2
    if kind == "glass":
        p = dict(desc="clear glass and steel", body=47, band=71, base=71, crown=71)
    elif kind == "modern":
        p = rng.choice(PALETTES)
    else:
        p = rng.choice(STONE_PALETTES)
    cap = rng.random() < 0.35
    dd = "" if d == b else f", d0: {n(d)}, d1: 0.5"
    body = []
    parts = [f"frustum({{ cx: {n(cx)}, cz: {n(cz)}, y0: {n(ph)}, height: {n(H)}, w0: {n(b)}, w1: 0.5{dd} }})"]
    if plinth:
        parts.insert(0, f"prism({{ footprint: rect({n(cx - b / 2 - pm)}, {n(cz - d / 2 - pm)}, {n(b + 2 * pm)}, {n(d + 2 * pm)}), y0: 0, height: {n(ph)} }})")
        body = ["return union(", "  " + parts[0] + ",", "  " + parts[1], ");"]
        imports = ["frustum", "prism", "rect", "union"]
    else:
        body = [f"return {parts[0]};"]
        imports = ["frustum"]
    capc = 297 if kind == "stone" else p["crown"]
    fac = facade_js(p["body"], base=p["base"], band=p["band"], band_every=rng.choice([None, None, 10, 20]) if kind != "glass" else None,
                    crown=capc if cap else None, crown_from=r1(ph + H * 0.88) if cap else None)
    Ht = r1(H + ph)
    name = name_for(rng, rng.choice(["Pyramid", "Pyramid Pavilion"])) if kind != "stone" else f"Pyramid of {rng.choice(NAME_A)}"
    comment = [f"{n(H)} m pyramid on a {n(b)} x {n(d)} m base" + (f", on a {n(ph)} m plinth" if plinth else "")]
    prog = program(name, city, (W, D, Ht), scheme_js(p, glass="null" if kind != "glass" else 47), fac, imports, body, comment)
    what = {"stone": "ancient-style stone pyramid", "glass": "glass pyramid pavilion", "modern": "pyramid-shaped building"}[kind]
    sent = (f"{name}, a {what} in {city}: {n(b)} x {n(d)} m base rising to a point at {n(H)} m"
            + (f", set on a {n(ph)} m plinth" if plinth else "") + f"; {p['desc']}"
            + (f", with a {'gilded' if capc == 297 else 'contrasting'} capstone" if cap else "") + ".")
    pairs = [("base", f"{n(b)} x {n(d)} m"), ("height", f"{n(H)} m")]
    return Sample(f"proc-pyramid-{i:04d}", "pyramid", finish_prompt(rng, sent, pairs), prog, dict(H=H, b=b, d=d, kind=kind))


def courtyard_block(rng: random.Random, i: int) -> Sample:
    city, country = pick_city(rng)
    kind = rng.choice(["L", "U", "courtyard", "courtyard"])
    W = r1(rng.uniform(40, 150))
    D = r1(rng.uniform(30, min(120, W * 1.1)))
    t = r1(rng.uniform(10, min(22, D / 3)))
    storeys = rng.randint(3, 10)
    sm = r1(rng.uniform(3.3, 4.2))
    Hb = r1(storeys * sm)
    corners = rng.random() < 0.4 and kind == "courtyard"
    extra = r1(sm * rng.choice([1, 2])) if corners else 0
    H = r1(Hb + extra)
    use = rng.choice(["apartment block", "office block", "university building", "government building", "hotel", "museum"])
    p = rng.choice(PALETTES + STONE_PALETTES)
    imports = ["prism"]
    if kind == "L":
        fp = f"[[0, 0], [{n(W)}, 0], [{n(W)}, {n(t)}], [{n(t)}, {n(t)}], [{n(t)}, {n(D)}], [0, {n(D)}]]"
        body = [f"return prism({{ footprint: {fp}, y0: 0, height: {n(Hb)} }});"]
        shape = f"L-shaped plan, wings {n(W)} m and {n(D)} m long and {n(t)} m deep"
    elif kind == "U":
        fp = (f"[[0, 0], [{n(W)}, 0], [{n(W)}, {n(D)}], [{n(W - t)}, {n(D)}], [{n(W - t)}, {n(t)}], "
              f"[{n(t)}, {n(t)}], [{n(t)}, {n(D)}], [0, {n(D)}]]")
        body = [f"return prism({{ footprint: {fp}, y0: 0, height: {n(Hb)} }});"]
        shape = f"U-shaped plan {n(W)} x {n(D)} m with {n(t)} m-deep ranges, open to the north"
    else:
        imports += ["rect", "subtract"]
        body = [f"const outer = prism({{ footprint: rect(0, 0, {n(W)}, {n(D)}), y0: 0, height: {n(Hb)} }});",
                f"const court = prism({{ footprint: rect({n(t)}, {n(t)}, {n(W - 2 * t)}, {n(D - 2 * t)}), y0: 0, height: {n(Hb)} }});"]
        shape = f"perimeter block {n(W)} x {n(D)} m around a central {n(W - 2 * t)} x {n(D - 2 * t)} m courtyard, ranges {n(t)} m deep"
        if corners:
            imports.append("union")
            body.append(f"const pavilions = [[0, 0], [{n(W - t)}, 0], [0, {n(D - t)}], [{n(W - t)}, {n(D - t)}]]"
                        f".map(([x, z]) => prism({{ footprint: rect(x, z, {n(t)}, {n(t)}), y0: {n(Hb)}, height: {n(extra)} }}));")
            body.append("return union(subtract(outer, court), ...pavilions);")
        else:
            body.append("return subtract(outer, court);")
    fac = facade_js(p["body"], base=p["base"], band=p["band"], band_every=sm if rng.random() < 0.4 else None,
                    crown=p["crown"], crown_from=r1(Hb - min(1.5, sm * 0.4)))
    name = name_for(rng, rng.choice(["House", "Court", "Hall", "Building", "Block"]))
    comment = [f"{storeys} storeys of ~{n(sm)} m ({n(Hb)} m to the cornice); {shape}"]
    if corners:
        comment.append(f"corner pavilions rise {n(extra)} m higher")
    prog = program(name, city, (W, D, H), scheme_js(p), fac, imports, body, comment)
    sent = (f"{name}, a {storeys}-storey {use} in {city} ({n(Hb)} m tall): {shape}"
            + (f", with corner pavilions {n(extra)} m taller" if corners else "") + f"; {p['desc']}, with a cornice band at the roofline.")
    pairs = [("plan", kind), ("overall", f"{n(W)} x {n(D)} m"), ("range depth", f"{n(t)} m"), ("height", f"{n(Hb)} m")]
    return Sample(f"proc-court-{i:04d}", "courtyard_block", finish_prompt(rng, sent, pairs), prog, dict(kind=kind, W=W, D=D, H=Hb))


def ziggurat(rng: random.Random, i: int) -> Sample:
    city, country = pick_city(rng)
    nt = rng.randint(3, 9)
    W0 = r1(rng.uniform(30, 120))
    D0 = W0 if rng.random() < 0.6 else r1(W0 * rng.uniform(0.7, 1.0))
    th = r1(rng.uniform(2.5, 12))
    inset = rng.uniform(0.035, 0.08) * W0
    temple = rng.random() < 0.5
    stair = rng.random() < 0.5
    W, D = r1(W0 + 2), r1(D0 + 2 + (0 if not stair else 0))
    cx, cz = W / 2, D / 2
    rows = []
    for k in range(nt):
        w, d = r1(W0 - 2 * inset * k), r1(D0 - 2 * inset * k)
        if w < 4 or d < 4:
            nt = k
            break
        rows.append(f"  {{ y0: {n(k * th)}, y1: {n((k + 1) * th)}, w: {n(w)}, d: {n(d)} }},")
    top_w, top_d = W0 - 2 * inset * (nt - 1), D0 - 2 * inset * (nt - 1)
    Htiers = r1(nt * th)
    tw = r1(max(3, top_w * 0.45))
    tH = r1(rng.uniform(4, 9)) if temple else 0
    if temple:
        rows.append(f"  {{ y0: {n(Htiers)}, y1: {n(Htiers + tH)}, w: {n(tw)}, d: {n(tw)} }},")
    rows[-1] = rows[-1].rstrip(",")
    imports = ["stages"]
    if stair:
        sw = r1(max(3, W0 * 0.12))
        imports += ["union", "prism", "rect"]
        body = ["const tiers = stages(["] + rows + [f"], {n(cx)}, {n(cz)});",
                f"// central stair up the south face to the top terrace",
                f"const stair = prism({{ footprint: rect({n(cx - sw / 2)}, {n(cz - D0 / 2)}, {n(sw)}, {n(D0 / 2)}), y0: 0, height: {n(Htiers)} }});",
                "return union(tiers, stair);"]
    else:
        body = ["return stages(["] + rows + [f"], {n(cx)}, {n(cz)});"]
    p = rng.choice(STONE_PALETTES)
    tc = rng.choice([p["crown"], 320, 15, 297])
    fac = facade_js(p["body"], base=p["base"], band=p["band"], band_every=th if rng.random() < 0.5 else None,
                    crown=tc if temple else None, crown_from=Htiers if temple else None)
    H = r1(Htiers + tH)
    name = rng.choice(["Ziggurat", "Step Pyramid", "Terrace Temple"]) + f" of {rng.choice(NAME_A)}"
    comment = [f"{nt} terraces {n(th)} m high, each inset ~{n(inset)} m per side from a {n(W0)} x {n(D0)} m base"]
    if temple:
        comment.append(f"{n(tw)} m square shrine on the top terrace, {n(tH)} m high")
    prog = program(name, city, (W, D, H), scheme_js(p, glass="null"), fac, imports, body, comment)
    sent = (f"A stepped {'ziggurat' if rng.random() < 0.5 else 'pyramid'} near {city}: {WORDS_N.get(nt, str(nt))} terraces of "
            f"{n(th)} m each on a {n(W0)} x {n(D0)} m base, every terrace stepping in about {n(inset)} m per side"
            + (", with a broad central stair up the south face" if stair else "")
            + (f" and a {n(tH)} m shrine on top" if temple else "") + f"; {p['desc']}.")
    pairs = [("tiers", f"{nt} x {n(th)} m"), ("base", f"{n(W0)} x {n(D0)} m"), ("height", f"{n(H)} m")]
    return Sample(f"proc-zigg-{i:04d}", "ziggurat", finish_prompt(rng, sent, pairs), prog, dict(tiers=nt, W0=W0, H=H))


def domed_rotunda(rng: random.Random, i: int) -> Sample:
    city, country = pick_city(rng)
    r = r1(rng.uniform(8, 36))
    dh = r1(r * rng.uniform(0.4, 1.0))
    podium = rng.random() < 0.5
    ph = r1(rng.uniform(2, 6)) if podium else 0
    pr = r1(r * rng.uniform(1.1, 1.3))
    dr = r1(r * rng.uniform(0.75, 0.95))
    lantern = rng.random() < 0.5
    portico = rng.random() < 0.5
    side = r1(2 * pr + 4 if podium else 2 * r + 4)
    pd = r1(r * 0.6) if portico else 0
    W, D = side, r1(side + pd)
    cx, cz = W / 2, D - side / 2
    y1 = r1(ph + dh)
    p = rng.choice(STONE_PALETTES)
    dc, dname = rng.choice(DOME_COLOURS)
    imports = ["cylinder", "dome", "union"]
    lines = []
    if podium:
        imports += ["prism", "rect"]
        lines.append(f"prism({{ footprint: rect({n(cx - pr)}, {n(cz - pr)}, {n(2 * pr)}, {n(2 * pr)}), y0: 0, height: {n(ph)} }}),   // podium")
    lines.append(f"cylinder({{ cx: {n(cx)}, cz: {n(cz)}, r: {n(r)}, y0: {n(ph)}, height: {n(dh)} }}),   // drum")
    lines.append(f"dome({{ cx: {n(cx)}, cz: {n(cz)}, r: {n(dr)}, y0: {n(y1)} }})")
    H = r1(y1 + dr)
    if lantern:
        lr, lh = r1(max(1.2, dr * 0.14)), r1(max(2, dr * 0.25))
        lines[-1] = comma(lines[-1])
        lines.append(f"cylinder({{ cx: {n(cx)}, cz: {n(cz)}, r: {n(lr)}, y0: {n(y1 + dr * 0.97)}, height: {n(lh)} }})   // lantern")
        H = r1(y1 + dr * 0.97 + lh)
    body = []
    if portico:
        imports += ["prism", "rect", "frustum"]
        pw = r1(r * 1.1)
        colh = r1(dh * 0.85)
        ncol = rng.choice([4, 6, 8])
        body.append(f"// portico on the south side: {ncol} columns, entablature and a low pediment")
        body.append(f"const cols = [...Array({ncol}).keys()].map(k => cylinder({{ cx: {n(cx - pw / 2 + 0.8)} + k * {n((pw - 1.6) / (ncol - 1), 2)}, "
                    f"cz: 0.9, r: 0.7, y0: 0, height: {n(ph + colh)} }}));")
        lines[-1] = comma(lines[-1])
        # entablature runs back into the drum so it is carried by both the columns and the drum
        lines.append(f"prism({{ footprint: rect({n(cx - pw / 2)}, 0, {n(pw)}, {n(cz)}), y0: {n(ph + colh)}, height: {n(dh - colh)} }}),")
        lines.append(f"frustum({{ cx: {n(cx)}, cz: {n(cz / 2)}, y0: {n(y1)}, height: {n(r * 0.18)}, w0: {n(pw)}, w1: 0.6, "
                     f"d0: {n(cz)}, d1: {n(cz)} }}),")
        lines.append("...cols")
    imports = sorted(set(imports), key=imports.index)
    body.append("return union(")
    body += ["  " + ln for ln in lines]
    body.append(");")
    # drum cornice band just below the dome springing line
    fac = facade_js(p["body"], base=p["base"], zones=[(y1, dc)], band=p["band"], bands_at=[r1(y1 - 0.01)])
    name = name_for(rng, rng.choice(["Rotunda", "Library", "Memorial Hall", "Observatory", "Capitol"]))
    comment = [f"drum {n(2 * r)} m across and {n(dh)} m high" + (f" on a {n(ph)} m podium" if podium else "")
               + f"; hemispherical dome of radius {n(dr)} m" + (" with a lantern" if lantern else "")]
    prog = program(name, city, (W, D, H), scheme_js(p, glass="null", roof=dc), fac, imports, body, comment)
    sent = (f"The {name} in {city}: a round drum of {p['desc']}, {n(2 * r)} m in diameter and {n(dh)} m tall"
            + (f" on a {n(2 * pr)} m square podium {n(ph)} m high" if podium else "")
            + f", crowned by a {dname} hemispherical dome ({n(2 * dr)} m across)"
            + (" and a small lantern" if lantern else "")
            + (", entered through a columned portico with a low pediment on the south side" if portico else "")
            + f"; {n(H)} m overall.")
    pairs = [("drum", f"{n(2 * r)} m dia x {n(dh)} m"), ("dome", f"{n(2 * dr)} m dia, {dname}"), ("height", f"{n(H)} m")]
    return Sample(f"proc-dome-{i:04d}", "domed_rotunda", finish_prompt(rng, sent, pairs), prog, dict(r=r, H=H, portico=portico))


def leaning_prism(rng: random.Random, i: int) -> Sample:
    city, country = pick_city(rng)
    twin = rng.random() < 0.3
    s = r1(rng.uniform(15, 40))
    d = s if rng.random() < 0.6 else r1(s * rng.uniform(0.7, 1.4))
    H = r1(rng.uniform(40, 220))
    deg = r1(rng.uniform(3, 15))
    axis = rng.choice(["x", "x", "both"]) if not twin else "x"
    t = math.tan(math.radians(deg))
    off = t * H
    p = rng.choice(PALETTES)
    imports = ["prism", "rect"]
    fac = facade_js(p["body"], base=p["base"], band=p["band"], band_every=rng.choice([None, 12, 16, 24]),
                    crown=p["crown"], crown_from=r1(H - 3))
    if twin:
        gap = r1(rng.uniform(20, 70))
        # two towers leaning towards each other across a plaza (the Gate of Europe type)
        W = r1(2 * s + gap)
        D = r1(d)
        body = [f"const lean = Math.tan({n(deg)} * Math.PI / 180);",
                f"return union(",
                f"  prism({{ footprint: rect(0, 0, {n(s)}, {n(d)}), y0: 0, height: {n(H)}, shear: {{ dx: lean, dz: 0 }} }}),",
                f"  prism({{ footprint: rect({n(W - s)}, 0, {n(s)}, {n(d)}), y0: 0, height: {n(H)}, shear: {{ dx: -lean, dz: 0 }} }})",
                ");"]
        imports.append("union")
        name = name_for(rng, "Gate Towers")
        comment = [f"two {n(s)} x {n(d)} m towers, {n(H)} m tall, {n(gap)} m apart at the base, each leaning {n(deg)} deg toward the other"]
        sent = (f"{name} in {city}: a pair of {n(H)} m office towers, {n(s)} x {n(d)} m in plan, {n(gap)} m apart at street level "
                f"and each leaning {n(deg)} degrees toward the other over the avenue; {p['desc']}.")
        pairs = [("towers", f"2 x {n(s)} x {n(d)} m"), ("height", f"{n(H)} m"), ("lean", f"{n(deg)} deg inward"), ("gap", f"{n(gap)} m")]
    else:
        podium = rng.random() < 0.4
        ph = r1(rng.uniform(8, 20)) if podium else 0
        pm = r1(rng.uniform(4, 10)) if podium else 0
        offh = t * (H - ph)
        W = r1(s + offh + 2 * pm + 1)
        D = r1(d + (offh if axis == "both" else 0) + 2 * pm + 1)
        dz = "lean" if axis == "both" else "0"
        body = [f"const lean = Math.tan({n(deg)} * Math.PI / 180);"]
        tower = f"prism({{ footprint: rect({n(pm)}, {n(pm)}, {n(s)}, {n(d)}), y0: {n(ph)}, height: {n(H - ph)}, shear: {{ dx: lean, dz: {dz} }} }})"
        if podium:
            imports.append("union")
            body += ["return union(",
                     f"  prism({{ footprint: rect(0, 0, {n(s + 2 * pm)}, {n(d + 2 * pm)}), y0: 0, height: {n(ph)} }}),",
                     f"  {tower}", ");"]
        else:
            body.append(f"return {tower};")
        name = name_for(rng, rng.choice(["Leaning Tower", "Tower", "Slant Building"]))
        dirw = "to the east" if axis == "x" else "to the north-east (in both plan axes)"
        comment = [f"{n(s)} x {n(d)} m tower, {n(H)} m tall, leaning {n(deg)} deg {dirw}"
                   + (f" from a {n(ph)} m podium" if podium else "")]
        sent = (f"{name}, a {n(H)} m tower in {city} with a {n(s)} x {n(d)} m floor plate that leans {n(deg)} degrees {dirw}"
                + (f", rising from a {n(s + 2 * pm)} x {n(d + 2 * pm)} m podium {n(ph)} m high" if podium else "")
                + f"; {p['desc']}, darker roof crown.")
        pairs = [("height", f"{n(H)} m"), ("plan", f"{n(s)} x {n(d)} m"), ("lean", f"{n(deg)} deg")]
    prog = program(name, city, (W, D, H), scheme_js(p), fac, imports, body, comment)
    return Sample(f"proc-lean-{i:04d}", "leaning_prism", finish_prompt(rng, sent, pairs), prog, dict(H=H, deg=deg, twin=twin))


VAULT_JS = """      // rectangular opening with a semicircular head; alongX: the passage runs along x
      const vault = (cx, cz, w, h, alongX) => (x, z, y) => {
        const u = alongX ? Math.abs(z - cz) : Math.abs(x - cx);
        if (u >= w / 2) return false;
        const r = w / 2, yc = h - r;
        return y < yc || u * u + (y - yc) * (y - yc) < r * r;
      };"""


def arch_gate(rng: random.Random, i: int) -> Sample:
    city, country = pick_city(rng)
    kind = rng.choice(["single", "triple", "triple", "hollow"])
    p = rng.choice(STONE_PALETTES + PALETTES[:3])
    imports = ["prism", "rect", "subtract", "union"]
    if kind == "hollow":
        Wc = r1(rng.uniform(40, 110))
        Dc = r1(Wc * rng.uniform(0.25, 0.9))
        Hc = r1(Wc * rng.uniform(0.9, 1.1))
        fr = rng.uniform(0.18, 0.3)
        f = r1(Wc * fr)
        W, D, H = r1(Wc + 2), r1(Dc + 2), Hc
        body = [f"const cube = prism({{ footprint: rect(1, 1, {n(Wc)}, {n(Dc)}), y0: 0, height: {n(Hc)} }});",
                f"// open frame: a {n(Wc - 2 * f)} x {n(Hc - 2 * f)} m opening straight through the depth",
                f"const hole = prism({{ footprint: rect({n(1 + f)}, 0, {n(Wc - 2 * f)}, {n(Dc + 2)}), y0: {n(f)}, height: {n(Hc - 2 * f)} }});",
                "return subtract(cube, hole);"]
        imports = ["prism", "rect", "subtract"]
        name = f"{rng.choice(NAME_A)} Arch"
        comment = [f"hollow cube {n(Wc)} m wide, {n(Dc)} m deep, {n(Hc)} m tall; frame members {n(f)} m thick"]
        sent = (f"{name} in {city}: a monumental open cube {n(Wc)} m wide, {n(Hc)} m tall and {n(Dc)} m deep, its centre cut "
                f"away to leave a frame {n(f)} m thick on all four sides; {p['desc']}.")
        pairs = [("outer", f"{n(Wc)} x {n(Dc)} x {n(Hc)} m"), ("frame", f"{n(f)} m")]
        fac = facade_js(p["body"], base=None, band=p["band"], band_every=rng.choice([None, 8, 12]), base_course=False)
        prog = program(name, city, (W, D, H), scheme_js(p, glass="null"), fac, imports, body, comment)
        return Sample(f"proc-arch-{i:04d}", "arch_gate", finish_prompt(rng, sent, pairs), prog, dict(kind=kind, W=Wc, H=Hc))
    Wb = r1(rng.uniform(20, 70))
    Db = r1(Wb * rng.uniform(0.3, 0.55))
    Hb = r1(Wb * rng.uniform(0.7, 1.15))
    attic = r1(Hb * rng.uniform(0.15, 0.25))
    Hbody = r1(Hb - attic)
    vw = r1(Wb * rng.uniform(0.25, 0.38))
    vh = r1(min(Hbody * rng.uniform(0.6, 0.78), Hbody - 3))
    W, D, H = r1(Wb + 2), r1(Db + 2), Hb
    cx, cz = W / 2, D / 2
    body = [ln[6:] if ln.startswith("      ") else ln for ln in VAULT_JS.split("\n")]
    body += [f"const block = union(",
             f"  prism({{ footprint: rect(1, 1, {n(Wb)}, {n(Db)}), y0: 0, height: {n(Hbody)} }}),",
             f"  prism({{ footprint: rect(2, 2, {n(Wb - 2)}, {n(Db - 2)}), y0: {n(Hbody)}, height: {n(attic)} }})   // attic",
             ");"]
    cuts = [f"vault({n(cx)}, {n(cz)}, {n(vw)}, {n(vh)}, false)"]
    trans = rng.random() < 0.4 and kind == "single"
    if kind == "triple":
        sw = r1(vw * rng.uniform(0.45, 0.6))
        sh = r1(vh * rng.uniform(0.55, 0.7))
        off = r1(vw / 2 + (Wb / 2 - vw / 2) / 2)
        cuts += [f"vault({n(cx - off)}, {n(cz)}, {n(sw)}, {n(sh)}, false)", f"vault({n(cx + off)}, {n(cz)}, {n(sw)}, {n(sh)}, false)"]
    if trans:
        tw, tvh = r1(min(Db * 0.5, vw * 0.6)), r1(vh * 0.62)
        cuts.append(f"vault({n(cx)}, {n(cz)}, {n(tw)}, {n(tvh)}, true)")
    expr = "block"
    for c in cuts:
        expr = f"subtract({expr}, {c})"
    body.append(f"return {expr};")
    fac = facade_js(p["body"], base=p["base"], band=p["band"], bands_at=[Hbody], crown=p["crown"] if rng.random() < 0.4 else None,
                    crown_from=r1(Hbody + attic * 0.5))
    name = f"{rng.choice(NAME_A)} {rng.choice(['Gate', 'Triumphal Arch', 'Memorial Arch'])}"
    comment = [f"{n(Wb)} x {n(Db)} m block, {n(Hbody)} m to the cornice plus a {n(attic)} m attic",
               f"central arch {n(vw)} m wide x {n(vh)} m high" + (", two smaller side arches" if kind == "triple" else "")
               + (", a transverse arch through the sides" if trans else "")]
    prog = program(name, city, (W, D, H), scheme_js(p, glass="null"), fac, imports, body, comment)
    sent = (f"{name} in {city}: a {'triumphal arch' if kind == 'single' else 'triple-arched gateway'} in {p['desc']}, {n(Wb)} m wide, "
            f"{n(Db)} m deep and {n(Hb)} m tall (including a {n(attic)} m attic), with a central round-headed arch {n(vw)} m wide and "
            f"{n(vh)} m high" + (", flanked by two lower side arches" if kind == "triple" else "")
            + (", and a smaller cross-arch through the short sides" if trans else "") + ".")
    pairs = [("block", f"{n(Wb)} x {n(Db)} x {n(Hb)} m"), ("main arch", f"{n(vw)} x {n(vh)} m")]
    return Sample(f"proc-arch-{i:04d}", "arch_gate", finish_prompt(rng, sent, pairs), prog, dict(kind=kind, W=Wb, H=Hb))


PROFILES = {
    "bulging": lambda rng: [[0, 1.0], [round(rng.uniform(0.2, 0.35), 2), round(rng.uniform(1.08, 1.18), 2)],
                            [0.75, round(rng.uniform(0.75, 0.9), 2)], [1, round(rng.uniform(0.15, 0.35), 2)]],
    "waisted": lambda rng: [[0, 1.0], [0.15, round(rng.uniform(0.85, 0.92), 2)], [round(rng.uniform(0.5, 0.65), 2),
                            round(rng.uniform(0.66, 0.78), 2)], [0.85, round(rng.uniform(0.75, 0.85), 2)], [1, round(rng.uniform(0.85, 0.95), 2)]],
    "tapering": lambda rng: [[0, 1.0], [0.5, round(rng.uniform(0.8, 0.9), 2)], [1, round(rng.uniform(0.5, 0.7), 2)]],
    "flared": lambda rng: [[0, round(rng.uniform(0.75, 0.85), 2)], [0.6, round(rng.uniform(0.85, 0.9), 2)], [1, 1.0]],
}


def profiled_tower(rng: random.Random, i: int) -> Sample:
    city, country = pick_city(rng)
    shape = rng.choice(["chamfered", "round", "octagon", "hexagon", "chamfered"])
    pk = rng.choice(list(PROFILES))
    pts = PROFILES[pk](rng)
    w0 = r1(rng.uniform(30, 75))
    H = r1(rng.uniform(150, 600))
    widths = [[t, r1(w0 * f)] for t, f in pts]
    wmax = max(w for _, w in widths)
    podium = rng.random() < 0.4
    ph = r1(rng.uniform(6, 14)) if podium else 0
    pw = r1(wmax * rng.uniform(1.15, 1.3)) if podium else 0
    S = r1(max(wmax, pw) + 4)
    c = S / 2
    if shape == "chamfered":
        k = round(rng.uniform(0.08, 0.22), 2)
        sh, imp, words = f"w => chamferedSquare({n(c)}, {n(c)}, w, {k})", ["chamferedSquare"], "chamfered-square"
    elif shape == "round":
        sh, imp, words = f"w => polygonOf({n(c)}, {n(c)}, w / 2, 24, 0)", ["polygonOf"], "circular"
    elif shape == "octagon":
        sh, imp, words = f"w => polygonOf({n(c)}, {n(c)}, w / 2, 8, 22.5)", ["polygonOf"], "octagonal"
    else:
        sh, imp, words = f"w => polygonOf({n(c)}, {n(c)}, w / 2, 6, 0)", ["polygonOf"], "hexagonal"
    pstr = ", ".join(f"[{n(t, 2)}, {n(w)}]" for t, w in widths)
    imports = ["profiledTower", "profile"] + imp
    tower = f"profiledTower({{ y0: 0, height: {n(H)}, width, shape: {sh} }})"
    body = [f"const width = profile([{pstr}]);   // plan width (m) against height fraction"]
    if podium:
        imports += ["prism", "union"]
        body += ["return union(", f"  {tower},",
                 f"  prism({{ footprint: {sh.split('=> ')[1].replace('w', n(pw), 1) if shape != 'chamfered' else f'chamferedSquare({n(c)}, {n(c)}, {n(pw)}, 0.1)'}, y0: 0, height: {n(ph)} }})   // podium",
                 ");"]
    else:
        body.append(f"return {tower};")
    p = rng.choice(PALETTES)
    be = rng.choice([None, 20, 30, 45, 60])
    fac = facade_js(p["body"], base=p["base"], band=p["band"], band_every=be, crown=p["crown"], crown_from=r1(H * 0.97))
    desc_profile = {"bulging": f"swelling to {n(wmax)} m about a third of the way up before curving in to a narrow top",
                    "waisted": f"narrowing to a waist of {n(min(w for _, w in widths))} m and flaring out again near the crown",
                    "tapering": f"tapering smoothly to {n(widths[-1][1])} m at the top",
                    "flared": f"widening gently from {n(widths[0][1])} m at the base to {n(widths[-1][1])} m at the roof"}[pk]
    rounded = shape == "round"
    extra = "    rounded: true," if rounded else ""
    name = name_for(rng, rng.choice(["Tower", "Spire", "Financial Centre"]))
    comment = [f"{n(H)} m {words} tower, {n(widths[0][1])} m across at the base, {pk} profile"]
    prog = program(name, city, (S, S, H), scheme_js(p), fac, imports, body, comment, extra=extra)
    sent = (f"{name} in {city}: a {n(H)} m {words}-plan tower {n(widths[0][1])} m across at the base, {desc_profile}"
            + (f"; it stands on a {n(ph)} m podium {n(pw)} m across" if podium else "")
            + f"; {p['desc']}" + (f", bands every {be} m" if be else "") + ".")
    pairs = [("height", f"{n(H)} m"), ("plan", words), ("widths", " / ".join(f"{n(w)} m @ {int(t * 100)}%" for t, w in widths))]
    return Sample(f"proc-profiled-{i:04d}", "profiled_tower", finish_prompt(rng, sent, pairs), prog, dict(H=H, profile=pk, shape=shape))


def twisted_tower(rng: random.Random, i: int) -> Sample:
    city, country = pick_city(rng)
    shape = rng.choice(["square", "triangle", "pentagon", "hexagon", "rect"])
    twist = rng.choice([30, 45, 60, 90, 90, 120, 180])
    H = r1(rng.uniform(120, 600))
    R0 = r1(rng.uniform(14, 34))
    taper = round(rng.uniform(0.55, 1.0), 2)
    R1 = r1(R0 * taper)
    S = r1(2 * R0 + 4)
    c = S / 2
    if shape == "rect":
        a = r1(R0 * 1.3)
        b = r1(a * rng.uniform(0.45, 0.7))
        S = r1(2 * math.hypot(a / 2, b / 2) + 4)
        c = S / 2
        sh = (f"t => {{ const s = 1 - {n(1 - taper, 2)} * t, a = {n(a)} * s, b = {n(b)} * s; "
              f"return [[{n(c)} - a / 2, {n(c)} - b / 2], [{n(c)} + a / 2, {n(c)} - b / 2], [{n(c)} + a / 2, {n(c)} + b / 2], [{n(c)} - a / 2, {n(c)} + b / 2]]; }}")
        imp, words = [], f"{n(a)} x {n(b)} m rectangular"
    elif shape == "triangle":
        sh = f"t => {{ const R = {n(R0)} + ({n(R1 - R0)}) * t; return roundedTriangle({n(c)}, {n(c)}, R, R * 0.35); }}"
        imp, words = ["roundedTriangle"], "rounded-triangle"
    else:
        sides = {"square": 4, "pentagon": 5, "hexagon": 6}[shape]
        sh = f"t => polygonOf({n(c)}, {n(c)}, {n(R0)} + ({n(R1 - R0)}) * t, {sides}, 0)"
        imp, words = ["polygonOf"], {"square": "square", "pentagon": "pentagonal", "hexagon": "hexagonal"}[shape]
    p = rng.choice(PALETTES)
    be = rng.choice([None, 15, 25, 40])
    fac = facade_js(p["body"], base=p["base"], band=p["band"], band_every=be, crown=p["crown"], crown_from=r1(H * 0.97))
    imports = ["twistedTower"] + imp
    body = [f"return twistedTower({{ cx: {n(c)}, cz: {n(c)}, y0: 0, height: {n(H)}, twistDeg: {twist},",
            f"  shape: {sh} }});"]
    name = name_for(rng, rng.choice(["Twist", "Helix Tower", "Tower", "Spiral"]))
    size = f"{n(2 * R0)} m across" if shape != "rect" else ""
    comment = [f"{n(H)} m {words} plan" + (f" ({size})" if size else "") + f", rotating {twist} deg from base to roof"
               + (f" and shrinking to {int(taper * 100)}% at the top" if taper < 0.98 else "")]
    prog = program(name, city, (S, S, H), scheme_js(p), fac, imports, body, comment, extra="    rounded: true," if shape == "triangle" else "")
    sent = (f"{name}, a {n(H)} m residential tower in {city} whose {words} floor plate" + (f" ({size})" if size else "")
            + f" rotates {twist} degrees from the ground to the roof"
            + (f" while tapering to {int(taper * 100)}% of its base size" if taper < 0.98 else "")
            + f"; {p['desc']}" + (f", banded every {be} m" if be else "") + ".")
    pairs = [("height", f"{n(H)} m"), ("plan", words), ("twist", f"{twist} deg"), ("taper", f"{int(taper * 100)}%")]
    return Sample(f"proc-twist-{i:04d}", "twisted_tower", finish_prompt(rng, sent, pairs), prog, dict(H=H, twist=twist, shape=shape))


def campus_quad(rng: random.Random, i: int) -> Sample:
    city, country = pick_city(rng)
    Lx = r1(rng.uniform(40, 110))
    Lz = r1(rng.uniform(40, 90))
    dpt = r1(rng.uniform(11, 18))
    gap = r1(rng.uniform(4, 9))
    sides = rng.choice([3, 4, 4])
    storeys = rng.randint(2, 5)
    sm = r1(rng.uniform(3.4, 4.0))
    hb = r1(storeys * sm)
    roofh = r1(rng.uniform(3, 6))
    tower = rng.random() < 0.6
    W, D = r1(Lx + 2 * dpt), r1(Lz + 2 * dpt)
    blocks = []  # (x, z, w, d, along)
    blocks.append((dpt + gap, 0, Lx - 2 * gap, dpt, "x"))                        # south range
    blocks.append((0, dpt + gap, dpt, Lz - 2 * gap, "z"))                        # west range
    blocks.append((W - dpt, dpt + gap, dpt, Lz - 2 * gap, "z"))                  # east range
    if sides == 4:
        blocks.append((dpt + gap, D - dpt, Lx - 2 * gap, dpt, "x"))               # north range
    p = rng.choice([STONE_PALETTES[0], STONE_PALETTES[4], PALETTES[8], PALETTES[3], PALETTES[2]])
    roofc = rng.choice([72, 272, 71, 320])
    imports = ["prism", "rect", "frustum", "union"]
    body = ["// ranges around the quad: [x, z, width, depth], hipped roofs along the long axis",
            "const ranges = [" + ", ".join(f"[{n(x)}, {n(z)}, {n(w)}, {n(d)}]" for x, z, w, d, _ in blocks) + "];",
            "const parts = [];",
            "for (const [x, z, w, d] of ranges) {",
            f"  parts.push(prism({{ footprint: rect(x, z, w, d), y0: 0, height: {n(hb)} }}));",
            f"  const alongX = w >= d;",
            f"  parts.push(frustum({{ cx: x + w / 2, cz: z + d / 2, y0: {n(hb)}, height: {n(roofh)},",
            f"    w0: w, w1: alongX ? Math.max(1, w - d) : 1, d0: d, d1: alongX ? 1 : Math.max(1, d - w) }}));",
            "}"]
    H = r1(hb + roofh)
    th = 0
    if tower:
        ts = r1(rng.uniform(6, 10))
        th = r1(rng.uniform(25, 55))
        tx = r1(W / 2 - ts / 2)
        cup = rng.random() < 0.5
        body.append(f"// clock tower over the middle of the south range")
        body.append(f"parts.push(prism({{ footprint: rect({n(tx)}, {n((dpt - ts) / 2)}, {n(ts)}, {n(ts)}), y0: 0, height: {n(th)} }}));")
        if cup:
            imports.append("dome")
            body.append(f"parts.push(dome({{ cx: {n(W / 2)}, cz: {n(dpt / 2)}, r: {n(ts * 0.45)}, y0: {n(th)} }}));")
            H = max(H, r1(th + ts * 0.45))
        else:
            body.append(f"parts.push(frustum({{ cx: {n(W / 2)}, cz: {n(dpt / 2)}, y0: {n(th)}, height: {n(ts * 1.6)}, w0: {n(ts)}, w1: 0.6 }}));")
            H = max(H, r1(th + ts * 1.6))
    body.append("return union(...parts);")
    fac = facade_js(p["body"], base=p["base"], zones=[(hb, roofc)], band=p["band"], bands_at=[r1(hb - 0.01)])
    name = f"{rng.choice(NAME_A)} {rng.choice(['Quadrangle', 'College', 'Yard', 'Court'])}"
    comment = [f"{sides} ranges {n(dpt)} m deep, {storeys} storeys ({n(hb)} m) with {n(roofh)} m hipped roofs, around a {n(Lx)} x {n(Lz)} m lawn"]
    if tower:
        comment.append(f"{n(th)} m tower on the south range")
    roofname = {72: "dark grey slate", 272: "dark blue slate", 71: "grey lead", 320: "red tile"}[roofc]
    prog = program(name, city, (W, D, H), scheme_js(p, glass="null", roof=roofc), fac, imports, body, comment)
    sent = (f"{name}, a university quad in {city}: {WORDS_N[sides]} {storeys}-storey ranges {n(dpt)} m deep around a "
            f"{n(Lx)} x {n(Lz)} m lawn, with open corners about {n(gap)} m wide, {roofname} hipped roofs and walls of {p['desc']}"
            + (f"; a {n(th)} m {'cupola-topped' if tower and 'dome' in imports else 'spired'} tower rises over the south range" if tower else "") + ".")
    pairs = [("ranges", f"{sides} x {storeys} storeys"), ("quad", f"{n(Lx)} x {n(Lz)} m"), ("eaves", f"{n(hb)} m")]
    return Sample(f"proc-quad-{i:04d}", "campus_quad", finish_prompt(rng, sent, pairs), prog, dict(sides=sides, tower=tower))


FAMILIES = {
    "setback_tower": setback_tower,
    "twin_towers": twin_towers,
    "obelisk": obelisk,
    "pyramid": pyramid,
    "courtyard_block": courtyard_block,
    "ziggurat": ziggurat,
    "domed_rotunda": domed_rotunda,
    "leaning_prism": leaning_prism,
    "arch_gate": arch_gate,
    "profiled_tower": profiled_tower,
    "twisted_tower": twisted_tower,
    "campus_quad": campus_quad,
}
