"""Three prompt phrasings per building (prose, terse spec line, short request), v1 style, from the spec + the
teacher's own feature notes (the build() and facade comments of its program)."""
import json, re
SP = {o['key']: o for o in json.load(open(__file__.rsplit('/', 1)[0] + '/specs2.json'))}

def fmt(v):
    return f"{v:g}" if abs(v - round(v)) > 1e-9 else str(int(round(v)))

def notes(src):
    b = re.search(r'build\(\) \{\n((?:\s*//.*\n)+)', src).group(1)
    feat = ' '.join(l.strip()[2:].strip() for l in b.splitlines())
    col = re.search(r'\n\s*//(.*)\n\s*facade\(', src).group(1).strip()
    return feat, col

def poly_text(fp):
    return ' '.join(f"({x}, {z})" for x, z in fp)

def prompts(key, src, name, city):
    o = SP[key]
    feat, col = notes(src)
    h = fmt(o['h']); L, S = o['L'], o['S']; W, D = fmt(round(o['W'])), fmt(round(o['D']))
    fp = o['fp'][0]; n = len(fp)
    turn = (f"turned about {o['rot']} degrees" if 5 <= o['rot'] <= 85 else "roughly axis-aligned")
    col = col.rstrip('.')
    p0 = (f"{name}, {city}: {feat} The OpenStreetMap footprint is about {L} x {S} m ({turn}, {fmt(o['area'])} m2). "
          f"Colours: {col}.")
    p1 = (f"Spec: height {h} m; OSM footprint {W} x {D} m bounding box, {n}-point outline in local metres "
          f"{poly_text(fp)}; {o['type']}. {name} ({city}). {col}.")
    p2 = (f"Build {name} in {city} as a massing program: {h} m tall, true to its OpenStreetMap outline "
          f"{poly_text(fp)} (metres), with its signature features.")
    return [p0, p1, p2]
