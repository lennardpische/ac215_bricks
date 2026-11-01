"""Buildings dataset: for each row of seeds/buildings.csv, a Wikipedia summary + coordinates and an OpenStreetMap
footprint + height, written as one JSON line per building to raw/<snapshot>/buildings/buildings.jsonl.

Per building, sequentially (never in parallel):
  1. Wikipedia REST summary (en.wikipedia.org/api/rest_v1/page/summary/<title>): extract, coordinates, Wikidata id.
  2. One Overpass query (overpass-api.de) around the point: elements carrying the article's Wikidata id, plus every
     building / building:part / tower way and building relation nearby, with geometry.
  3. Pick the outline: Wikidata match > `wikipedia=en:<title>` > name match > contains the point > nearest.
  4. Height: OSM `height` on the outline or its tallest building:part, else the Wikipedia infobox (wikitext API,
     fetched only when OSM has no height), else `building:levels` * 3.5 m. `height_source` says which.
  5. Project the outline to local metres (equirectangular around its centroid; x = east, z = south, so x/y-up/z is
     right-handed as in three.js and the compiler), origin at the min corner; area; principal-axis orientation.

Raw responses are kept beside the JSONL (buildings/wikipedia/<key>.json, buildings/osm/<key>.json) so the derived
file can be rebuilt offline. A building that fails is logged and skipped; it never fails the run.

Licences: Wikipedia text CC BY-SA 4.0; OSM data (c) OpenStreetMap contributors, ODbL 1.0."""

import csv
import json
import logging
import math
import re
import unicodedata
from pathlib import Path
from urllib.parse import quote, urlencode

from .fetch import FetchError
from .snapshot import Snapshot, sha256_file

log = logging.getLogger(__name__)

DEFAULT_LIST = Path(__file__).resolve().parent.parent / "seeds" / "buildings.csv"
WIKI_SUMMARY = "https://en.wikipedia.org/api/rest_v1/page/summary/{title}"
WIKI_TEXT = "https://en.wikipedia.org/w/api.php?{query}"
OVERPASS = "https://overpass-api.de/api/interpreter?{query}"
LICENSE = "Text: Wikipedia, CC BY-SA 4.0. Geometry and heights: (c) OpenStreetMap contributors, ODbL 1.0."
TYPES = {"tower", "church", "campus", "museum", "house", "stadium", "monument", "civic", "station"}
LEVEL_M = 3.5
EARTH_R = 6371008.8
SUMMARY_WORDS = 80
SIMPLIFY_M = 0.3

# Search radius (m) for outlines around the Wikipedia point; big sites need more.
RADIUS = {"campus": 200, "stadium": 200, "station": 150, "civic": 120, "museum": 120}
DEFAULT_RADIUS = 80
WIKIDATA_RADIUS = 1000
NEAREST_MAX_M = 10  # a bare 'nearest' outline is accepted only this close to the point


# ---------------------------------------------------------------- seed list

def load_list(path: Path) -> list[dict]:
    rows = []
    with Path(path).open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            row = {k: (v or "").strip() for k, v in row.items()}
            if not row.get("name"):
                continue
            row["key"] = row.get("key") or slug(row["name"])
            row["benchmark"] = row.get("benchmark", "").lower() in {"1", "true", "yes", "y"}
            rows.append(row)
    keys = [r["key"] for r in rows]
    dupes = sorted({k for k in keys if keys.count(k) > 1})
    if dupes:
        raise ValueError(f"duplicate keys in {path}: {dupes}")
    bad = sorted({r["type"] for r in rows if r.get("type") not in TYPES})
    if bad:
        raise ValueError(f"unknown building types in {path}: {bad}")
    return rows


def slug(text: str) -> str:
    text = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")


def norm_name(text: str) -> str:
    text = unicodedata.normalize("NFKD", text or "").encode("ascii", "ignore").decode().lower()
    text = re.sub(r"\(.*?\)", " ", text)
    text = re.sub(r"\b(the|of|and|building|tower|hall|de|la|le|du|des)\b", " ", text)
    return " ".join(re.findall(r"[a-z0-9]+", text))


# ---------------------------------------------------------------- wikipedia

def summary_url(title: str) -> str:
    return WIKI_SUMMARY.format(title=quote(title.replace(" ", "_"), safe=""))


def wikitext_url(title: str) -> str:
    return WIKI_TEXT.format(query=urlencode({
        "action": "parse", "page": title, "prop": "wikitext", "section": 0, "format": "json", "formatversion": 2,
        "redirects": 1,
    }))


def trim_words(text: str, limit: int = SUMMARY_WORDS) -> str:
    words = (text or "").split()
    if len(words) <= limit:
        return " ".join(words)
    cut = " ".join(words[:limit])
    end = cut.rfind(". ")
    return cut[: end + 1] if end > len(cut) // 2 else cut + " ..."


_NUM = r"(\d[\d,]*(?:\.\d+)?)"
CONVERT_RE = re.compile(r"\{\{\s*(?:convert|cvt)\s*\|\s*" + _NUM + r"\s*\|\s*(m|ft|metres?|meters?|feet|foot)\b", re.I)
PLAIN_RE = re.compile(_NUM + r"\s*(?:&nbsp;)?\s*(m|ft|metres?|meters?|feet|foot)\b", re.I)
HEIGHT_KEYS = ["architectural", "roof", "height", "building_height", "height_m", "tip", "elevation_m"]
FLOOR_KEYS = ["floor_count", "floors", "number_of_floors", "storeys", "stories"]


def infobox_params(wikitext: str) -> dict:
    """`| key = value` lines of the lead section, lower-cased keys (good enough for the infobox fields we read)."""
    params = {}
    for m in re.finditer(r"^\s*\|\s*([A-Za-z_ ]+?)\s*=\s*(.*)$", wikitext or "", re.M):
        params.setdefault(m.group(1).strip().lower().replace(" ", "_"), m.group(2).strip())
    return params


def to_metres(value: str, unit: str) -> float:
    v = float(value.replace(",", ""))
    return v * 0.3048 if unit.lower().startswith(("ft", "fe", "fo")) else v


def parse_length(text: str) -> float | None:
    text = re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", text or "", flags=re.S)
    m = CONVERT_RE.search(text) or PLAIN_RE.search(text)
    if not m:
        return None
    h = to_metres(m.group(1), m.group(2))
    return h if 2 <= h <= 1000 else None


def infobox_height(wikitext: str) -> tuple[float | None, int | None, str | None]:
    params = infobox_params(wikitext)
    height = key = None
    for k in HEIGHT_KEYS:
        if k in params:
            if k == "height_m":
                try:
                    height = float(re.findall(_NUM, params[k])[0].replace(",", ""))
                except (IndexError, ValueError):
                    height = None
            else:
                height = parse_length(params[k])
            if height:
                key = k
                break
    floors = None
    for k in FLOOR_KEYS:
        nums = re.findall(r"\d+", re.sub(r"<ref.*?</ref>|<ref[^>]*/>", "", params.get(k, ""), flags=re.S))
        if nums and 0 < int(nums[0]) < 250:
            floors = int(nums[0])
            break
    return height, floors, key


# ---------------------------------------------------------------- overpass

def overpass_query(lat: float, lon: float, radius: int, wikidata: str | None) -> str:
    at = f"{radius},{lat:.6f},{lon:.6f}"
    lines = [
        f'way(around:{at})["building"];',
        f'relation(around:{at})["building"];',
        f'way(around:{at})["building:part"];',
        f'way(around:{at})["man_made"~"^(tower|obelisk|pyramid)$"];',
    ]
    if wikidata:
        lines.insert(0, f'nwr(around:{WIKIDATA_RADIUS},{lat:.6f},{lon:.6f})["wikidata"="{wikidata}"];')
    # Ways: tags + geometry (no node ids). Relations need `body` too, or Overpass leaves out their members.
    return "[out:json][timeout:90];(" + "".join(lines) + ")->.a;way.a;out tags geom;rel.a;out body geom;"


def overpass_url(query: str) -> str:
    return OVERPASS.format(query=urlencode({"data": query}))


def parse_height(text: str | None) -> float | None:
    """OSM `height`: "443.2", "381 m", "1250 ft", "12'6\"", "381;443" (take the largest)."""
    if not text:
        return None
    best = None
    for part in str(text).split(";"):
        part = part.strip().lower().replace(",", ".")
        feet = re.match(r"^(\d+(?:\.\d+)?)\s*'\s*(?:(\d+(?:\.\d+)?)\s*\")?$", part)
        if feet:
            h = float(feet.group(1)) * 0.3048 + float(feet.group(2) or 0) * 0.0254
        else:
            m = re.match(r"^(\d+(?:\.\d+)?)\s*(m|ft|feet)?$", part)
            if not m:
                continue
            h = float(m.group(1)) * (0.3048 if m.group(2) in ("ft", "feet") else 1.0)
        if 0 < h < 1200:
            best = max(best or 0.0, h)
    return best


def parse_levels(text: str | None) -> int | None:
    try:
        n = int(float(str(text).split(";")[0].strip()))
    except (TypeError, ValueError):
        return None
    return n if 0 < n < 250 else None


def _pt(g: dict) -> tuple[float, float]:
    return (g["lat"], g["lon"])


def assemble_rings(ways: list[list[tuple[float, float]]]) -> list[list[tuple[float, float]]]:
    """Join open way segments end to end into closed rings; segments that never close are dropped."""
    pending = [list(w) for w in ways if len(w) >= 2]
    rings = []
    while pending:
        ring = pending.pop(0)
        while ring[0] != ring[-1]:
            for i, w in enumerate(pending):
                if w[0] == ring[-1]:
                    ring += w[1:]
                elif w[-1] == ring[-1]:
                    ring += w[-2::-1]
                elif w[-1] == ring[0]:
                    ring = w[:-1] + ring
                elif w[0] == ring[0]:
                    ring = w[:0:-1] + ring
                else:
                    continue
                pending.pop(i)
                break
            else:
                break
        if ring[0] == ring[-1] and len(ring) >= 4:
            rings.append(ring)
    return rings


def element_rings(el: dict) -> tuple[list | None, list]:
    """(outer ring, inner rings) as (lat, lon) lists, or (None, []) when the element has no closed area."""
    if el["type"] == "way":
        geom = [_pt(g) for g in el.get("geometry") or [] if g]
        if len(geom) >= 4 and geom[0] == geom[-1]:
            return geom, []
        return None, []
    if el["type"] == "relation":
        members = el.get("members") or []
        outer = assemble_rings([[_pt(g) for g in m.get("geometry") or [] if g] for m in members
                                if m.get("type") == "way" and m.get("role") in ("outer", "")])
        inner = assemble_rings([[_pt(g) for g in m.get("geometry") or [] if g] for m in members
                                if m.get("type") == "way" and m.get("role") == "inner"])
        if not outer:
            return None, []
        best = max(outer, key=lambda r: abs(shoelace(project(r, *r[0])[0])))
        return best, [r for r in inner if point_in_ring(r[0], best)]
    return None, []


# ---------------------------------------------------------------- geometry

def project(ring, lat0: float, lon0: float) -> tuple[list[tuple[float, float]], float]:
    """(lat, lon) -> (east, north) metres around (lat0, lon0), equirectangular."""
    k = math.pi / 180 * EARTH_R
    c = math.cos(math.radians(lat0))
    return [((lon - lon0) * k * c, (lat - lat0) * k) for lat, lon in ring], c


def shoelace(pts) -> float:
    """Signed area of a ring (closing point optional)."""
    s = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        s += x1 * y2 - x2 * y1
    return s / 2


def point_in_ring(p, ring) -> bool:
    y, x = p
    inside = False
    n = len(ring)
    for i in range(n):
        y1, x1 = ring[i]
        y2, x2 = ring[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            inside = not inside
    return inside


def distance_to_ring(lat: float, lon: float, ring) -> float:
    pts, _ = project(ring, lat, lon)
    best = math.inf
    for (x1, y1), (x2, y2) in zip(pts, pts[1:] + pts[:1]):
        dx, dy = x2 - x1, y2 - y1
        L = dx * dx + dy * dy
        t = 0.0 if L == 0 else max(0.0, min(1.0, -(x1 * dx + y1 * dy) / L))
        best = min(best, math.hypot(x1 + t * dx, y1 + t * dy))
    return best


def simplify(pts, tol: float = SIMPLIFY_M):
    """Douglas-Peucker on an open polyline."""
    if len(pts) < 3:
        return list(pts)
    (x1, y1), (x2, y2) = pts[0], pts[-1]
    dx, dy = x2 - x1, y2 - y1
    L = math.hypot(dx, dy)
    far, idx = -1.0, 0
    for i, (x, y) in enumerate(pts[1:-1], start=1):
        d = abs(dy * (x - x1) - dx * (y - y1)) / L if L else math.hypot(x - x1, y - y1)
        if d > far:
            far, idx = d, i
    if far <= tol:
        return [pts[0], pts[-1]]
    return simplify(pts[: idx + 1], tol)[:-1] + simplify(pts[idx:], tol)


def simplify_ring(pts, tol: float = SIMPLIFY_M):
    """Simplify a ring (no closing point) by splitting it at its two most distant-from-start vertices."""
    if len(pts) <= 4:
        return list(pts)
    far = max(range(len(pts)), key=lambda i: math.dist(pts[0], pts[i]))
    a = simplify(pts[: far + 1], tol)
    b = simplify(pts[far:] + pts[:1], tol)
    out = a[:-1] + b[:-1]
    return out if len(out) >= 3 else list(pts)


def moments(pts) -> tuple[float, float, float, float, float, float]:
    """Area, centroid and central second moments (Sxx, Syy, Sxy, per unit area) of a simple polygon."""
    A = cx = cy = ixx = iyy = ixy = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        c = x1 * y2 - x2 * y1
        A += c
        cx += (x1 + x2) * c
        cy += (y1 + y2) * c
        ixx += (x1 * x1 + x1 * x2 + x2 * x2) * c
        iyy += (y1 * y1 + y1 * y2 + y2 * y2) * c
        ixy += (x1 * y2 + 2 * x1 * y1 + 2 * x2 * y2 + x2 * y1) * c
    A /= 2
    if abs(A) < 1e-9:
        return 0.0, 0.0, 0.0, 0.0, 0.0, 0.0
    cx /= 6 * A
    cy /= 6 * A
    sxx = ixx / (12 * A) - cx * cx
    syy = iyy / (12 * A) - cy * cy
    sxy = ixy / (24 * A) - cx * cy
    return abs(A), cx, cy, sxx, syy, sxy


def footprint(outer, inners=()) -> dict:
    """Local-metre footprint of an outline given as (lat, lon) ring: x east, z south, origin at the min corner."""
    ring = outer[:-1] if outer[0] == outer[-1] else list(outer)
    lat0 = sum(p[0] for p in ring) / len(ring)
    lon0 = sum(p[1] for p in ring) / len(ring)
    en, _ = project(ring, lat0, lon0)
    en = simplify_ring(en)
    if shoelace(en) < 0:  # store counter-clockwise in (east, north)
        en.reverse()
    area, _, _, sxx, syy, sxy = moments(en)
    holes_en = []
    for inner in inners:
        r = inner[:-1] if inner[0] == inner[-1] else list(inner)
        h, _ = project(r, lat0, lon0)
        h = simplify_ring(h)
        if len(h) >= 3:
            holes_en.append(h)
            area -= abs(shoelace(h))
    phi = 0.5 * math.atan2(2 * sxy, sxx - syy)  # long axis, radians from east toward north
    bearing = (90 - math.degrees(phi)) % 180  # compass bearing of the long axis: 0 = N-S, 90 = E-W
    disc = math.sqrt(max(((sxx - syy) / 2) ** 2 + sxy * sxy, 0.0))
    l1, l2 = (sxx + syy) / 2 + disc, (sxx + syy) / 2 - disc
    elongation = math.sqrt(l1 / l2) if l2 > 1e-9 else None

    xz = [(x, -y) for x, y in en]
    x0 = min(p[0] for p in xz)
    z0 = min(p[1] for p in xz)

    def local(pts):
        return [[round(x - x0, 2), round(z - z0, 2)] for x, z in pts]

    fp = local(xz)
    return {
        "footprint_m": fp,
        "holes_m": [local([(x, -y) for x, y in h]) for h in holes_en],
        "footprint_area_m2": round(area, 1),
        "orientation_deg": round(bearing, 1),
        "elongation": round(elongation, 3) if elongation else None,
        "size_m": [round(max(p[0] for p in fp), 2), round(max(p[1] for p in fp), 2)],
        "centroid": [round(lat0, 7), round(lon0, 7)],
    }


# ---------------------------------------------------------------- choosing the outline

def name_score(tags: dict, name: str, title: str) -> int:
    want = {norm_name(name), norm_name(title)} - {""}
    have = {norm_name(tags.get(k, "")) for k in ("name", "name:en", "alt_name", "official_name", "old_name", "short_name")}
    have -= {""}
    if want & have:
        return 50
    wt = set(" ".join(want).split())
    for h in have:
        ht = set(h.split())
        if wt and ht and len(wt & ht) / len(wt | ht) >= 0.5:
            return 25
    return 0


def choose_outline(elements: list[dict], lat: float, lon: float, row: dict, wikidata: str | None,
                   radius: int) -> dict | None:
    """Best candidate: {el, outer, inners, match, distance_m}, or None if nothing plausible is near."""
    title = row.get("wiki_title") or row["name"]
    wp = f"en:{title}".lower().replace("_", " ")
    cands = []
    for el in elements:
        tags = el.get("tags") or {}
        if "building:part" in tags and "building" not in tags and tags.get("wikidata") != wikidata:
            continue  # parts give heights, not outlines
        outer, inners = element_rings(el)
        if not outer:
            continue
        pts, _ = project(outer, lat, lon)
        area = abs(shoelace(pts))
        if area < 4:
            continue
        inside = point_in_ring((lat, lon), outer)
        dist = 0.0 if inside else distance_to_ring(lat, lon, outer)
        score, match = 0.0, "nearest"
        # An article's id is often on the site or campus polygon rather than the building; that only wins for
        # campuses, or when no building near the point matches (CCTV: the 17 ha site vs the tower).
        site = "building" not in tags and row.get("type") != "campus"
        if wikidata and tags.get("wikidata") == wikidata:
            score, match = (35 if site else 100), "wikidata"
        elif tags.get("wikipedia", "").lower().replace("_", " ") == wp:
            score, match = (30 if site else 80), "wikipedia"
        ns = name_score(tags, row["name"], title)
        if ns and match == "nearest":
            match = "name"
        score += ns
        if inside:
            score += 30
            if match == "nearest":
                match = "contains"
        if "building" in tags:
            score += 10
        if area > 1e6 and row.get("type") != "campus":
            score -= 60
        if match in ("contains", "name") and dist > radius:
            continue
        if match == "nearest" and dist > NEAREST_MAX_M:
            continue  # an unrelated neighbour (Cristo Redentor has no outline; the nearest is a 23 m2 shed)
        score -= dist / 10
        cands.append({"el": el, "outer": outer, "inners": inners, "match": match, "distance_m": round(dist, 1),
                      "score": score, "area": area})
    if not cands:
        return None
    return max(cands, key=lambda c: (c["score"], -c["area"]))


def part_heights(elements: list[dict], outer) -> tuple[float | None, int | None]:
    """Tallest building:part (height, levels) whose centre lies inside the outline."""
    h_best = l_best = None
    for el in elements:
        tags = el.get("tags") or {}
        if "building:part" not in tags or el["type"] != "way":
            continue
        geom = [_pt(g) for g in el.get("geometry") or [] if g]
        if len(geom) < 3:
            continue
        c = (sum(p[0] for p in geom) / len(geom), sum(p[1] for p in geom) / len(geom))
        if not point_in_ring(c, outer):
            continue
        h = parse_height(tags.get("height"))
        lv = parse_levels(tags.get("building:levels"))
        if h:
            h_best = max(h_best or 0.0, h)
        if lv:
            l_best = max(l_best or 0, lv)
    return h_best, l_best


# ---------------------------------------------------------------- one building

def _save_json(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")


def collect_one(wiki, overpass, row: dict, raw_dir: Path) -> tuple[dict, list[tuple[Path, str]]]:
    """Fetch and derive one record. Returns (record, [(raw file, url)]). Raises on a building-level failure."""
    key, title = row["key"], row.get("wiki_title") or row["name"]
    saved: list[tuple[Path, str]] = []
    sources: list[str] = []

    s_url = summary_url(title)
    text = wiki.get_text(s_url)
    summary = json.loads(text) if text else {}
    if text:
        p = raw_dir / "wikipedia" / f"{key}.json"
        _save_json(p, text)
        saved.append((p, s_url))
    if summary.get("type") == "disambiguation":
        raise ValueError(f"wiki_title {title!r} is a disambiguation page")
    coords = summary.get("coordinates") or {}
    lat = float(row["lat"]) if row.get("lat") else coords.get("lat")
    lon = float(row["lon"]) if row.get("lon") else coords.get("lon")
    if lat is None or lon is None:
        raise ValueError(f"no coordinates (Wikipedia {'found' if text else 'missing'} for {title!r}; add lat/lon to the list)")
    wikidata = summary.get("wikibase_item")
    if text:
        page = (summary.get("content_urls") or {}).get("desktop", {}).get("page") or \
            f"https://en.wikipedia.org/wiki/{quote(title.replace(' ', '_'))}"
        sources.append(page)

    radius = RADIUS.get(row.get("type"), DEFAULT_RADIUS)
    o_url = overpass_url(overpass_query(lat, lon, radius, wikidata))
    o_text = overpass.get_text(o_url)
    if o_text is None:
        raise FetchError(f"Overpass 404: {o_url}")
    data = json.loads(o_text)
    if "runtime error" in (data.get("remark") or ""):
        raise FetchError(f"Overpass: {data['remark']}")
    p = raw_dir / "osm" / f"{key}.json"
    _save_json(p, o_text)
    saved.append((p, o_url))
    elements = data.get("elements") or []

    best = choose_outline(elements, lat, lon, row, wikidata, radius)
    rec = {
        "key": key, "name": row["name"], "city": row.get("city", ""), "country": row.get("country", ""),
        "type": row.get("type", ""), "lat": round(lat, 6), "lon": round(lon, 6),
        "height_m": None, "levels": None, "footprint_m": None, "footprint_area_m2": None, "orientation_deg": None,
        "wiki_title": title, "summary": trim_words(summary.get("extract", "")),
        "osm": None, "sources": sources, "license": LICENSE,
        "benchmark": row["benchmark"], "continent": row.get("continent", ""), "wikidata": wikidata,
        "height_source": None, "roof_shape": None, "osm_match": None, "osm_distance_m": None,
        "holes_m": [], "size_m": None, "elongation": None,
    }
    height = levels = None
    if best:
        el, tags = best["el"], best["el"].get("tags") or {}
        fp = footprint(best["outer"], best["inners"])
        rec.update({k: fp[k] for k in ("footprint_m", "holes_m", "footprint_area_m2", "orientation_deg", "elongation", "size_m")})
        rec["osm"] = {"type": el["type"], "id": el["id"]}
        rec["osm_match"], rec["osm_distance_m"] = best["match"], best["distance_m"]
        rec["roof_shape"] = tags.get("roof:shape")
        sources.append(f"https://www.openstreetmap.org/{el['type']}/{el['id']}")
        h_out = parse_height(tags.get("height"))
        h_part, l_part = part_heights(elements, best["outer"])
        levels = parse_levels(tags.get("building:levels")) or l_part
        if h_out or h_part:
            height = max(h_out or 0.0, h_part or 0.0)
            rec["height_source"] = "osm_height" if (h_out or 0) >= (h_part or 0) else "osm_building_part"
    if height is None and text:
        w_url = wikitext_url(title)
        try:
            w_text = wiki.get_text(w_url)
        except FetchError as e:
            log.warning("buildings %s: wikitext skipped: %s", key, e)
            w_text = None
        if w_text:
            p = raw_dir / "wikipedia" / f"{key}.wikitext.json"
            _save_json(p, w_text)
            saved.append((p, w_url))
            wt = (json.loads(w_text).get("parse") or {}).get("wikitext") or ""
            h_wiki, floors, field = infobox_height(wt)
            if h_wiki:
                height, rec["height_source"] = h_wiki, f"wikipedia_infobox:{field}"
            levels = levels or floors
    if height is None and levels:
        height, rec["height_source"] = levels * LEVEL_M, "osm_levels" if best and rec["osm"] else "wikipedia_floors"
    rec["height_m"] = round(height, 1) if height else None
    rec["levels"] = levels
    return rec, saved


# ---------------------------------------------------------------- the source

SUBSETS = ("all", "benchmark", "rest")


def collect(wiki, overpass, snap: Snapshot, list_path: Path = DEFAULT_LIST, limit: int | None = None,
            subset: str = "all", only: list[str] | None = None) -> list[dict]:
    """subset: all (benchmark rows first, so a --limit run still covers them), benchmark, or rest (non-benchmark).
    only: restrict to these keys (e.g. to re-fetch one building after fixing its row)."""
    rows = load_list(list_path)
    if only:
        unknown = sorted(set(only) - {r["key"] for r in rows})
        if unknown:
            raise ValueError(f"--only keys not in {Path(list_path).name}: {unknown}")
        rows = [r for r in rows if r["key"] in set(only)]
    bench = [r for r in rows if r["benchmark"]]
    rest = [r for r in rows if not r["benchmark"]]
    rows = {"all": bench + rest, "benchmark": bench, "rest": rest}[subset]
    if limit is not None:
        rows = rows[:limit]
    out_dir = snap.root / "buildings"
    out_dir.mkdir(parents=True, exist_ok=True)
    records, failures = [], []
    jsonl = out_dir / "buildings.jsonl"
    out = jsonl.open("w", encoding="utf-8")  # written as we go, so an interrupted run keeps what it fetched
    for i, row in enumerate(rows, start=1):
        try:
            rec, saved = collect_one(wiki, overpass, row, out_dir)
        except Exception as e:  # one building never fails the run
            log.warning("buildings %d/%d %s FAILED: %s: %s", i, len(rows), row["key"], type(e).__name__, e)
            failures.append({"key": row["key"], "error": f"{type(e).__name__}: {e}"})
            continue
        for path, url in saved:
            snap.add(path, "buildings", url, path.stat().st_size, sha256_file(path), building=row["key"])
        records.append(rec)
        out.write(json.dumps(rec, ensure_ascii=False) + "\n")
        out.flush()
        log.info("buildings %d/%d %s: footprint %s (%s), height %s (%s)", i, len(rows), row["key"],
                 f"{rec['footprint_area_m2']:.0f} m2" if rec["footprint_area_m2"] else "none", rec["osm_match"],
                 f"{rec['height_m']} m" if rec["height_m"] else "none", rec["height_source"])

    out.close()
    snap.add(jsonl, "buildings", "derived:wikipedia+overpass", jsonl.stat().st_size, sha256_file(jsonl),
             records=len(records))
    stats = coverage(records)
    log.info("buildings: %d records, %d failed; %s", len(records), len(failures), stats)
    if rows and not records:
        raise RuntimeError(f"all {len(rows)} buildings failed")
    snap.source_done("buildings", "ok", requested=len(rows), records=len(records), failures=failures,
                     coverage=stats, list=Path(list_path).name, subset=subset)
    return records


def coverage(records: list[dict]) -> dict:
    n = len(records)
    bench = [r for r in records if r.get("benchmark")]
    src: dict[str, int] = {}
    for r in records:
        s = (r.get("height_source") or "none").split(":")[0]
        src[s] = src.get(s, 0) + 1
    return {
        "records": n,
        "with_footprint": sum(1 for r in records if r.get("footprint_m")),
        "with_height": sum(1 for r in records if r.get("height_m")),
        "with_both": sum(1 for r in records if r.get("footprint_m") and r.get("height_m")),
        "benchmark": len(bench),
        "benchmark_with_footprint": sum(1 for r in bench if r.get("footprint_m")),
        "benchmark_with_height": sum(1 for r in bench if r.get("height_m")),
        "height_source": dict(sorted(src.items())),
        "osm_match": {m: sum(1 for r in records if (r.get("osm_match") or "none") == m)
                      for m in ("wikidata", "wikipedia", "name", "contains", "nearest", "none")},
    }
