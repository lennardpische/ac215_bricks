"""Stage 1: the spec sheet. What the agent knows about the building before it writes anything.

A spec is a dict in the buildings-dataset shape (docs/milestone3/PLAN.md, workstream E):
  {key, name, city, country, type, lat, lon, height_m, levels, footprint_m: [[x,z],...], footprint_area_m2,
   orientation_deg, wiki_title, summary, osm, sources, license}
every field but `name` optional. Where it comes from, first match wins:
  1. --spec FILE.json                     (a human-edited spec, or one row of buildings.jsonl)
  2. a SpecSource lookup by name          (DatasetSpecSource over buildings.jsonl; OnlineSpecSource behind --lookup online)
  3. the name alone                       (the model works from what it knows; summary says so)
"""

from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path
from typing import Protocol


def slug(name: str) -> str:
    """Output key from a name: lowercase, [a-z0-9-] only (the api-service's id rule), e.g. "lowell-house"."""
    s = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return s or "building"


class SpecSource(Protocol):
    def lookup(self, name: str) -> dict | None: ...


class DatasetSpecSource:
    """Rows of workstream E's buildings.jsonl, matched by key or case-insensitive name."""

    def __init__(self, path: Path):
        self.path = Path(path)

    def lookup(self, name: str) -> dict | None:
        if not self.path.exists():
            return None
        want = name.strip().lower()
        for line in self.path.read_text().splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if want in (str(row.get("key", "")).lower(), str(row.get("name", "")).lower()) or slug(name) == row.get("key"):
                return row
        return None

    @staticmethod
    def default(data_dir: Path) -> "DatasetSpecSource":
        """$DATA_DIR/raw/LATEST names the current snapshot (the data-collector convention)."""
        raw = Path(data_dir) / "raw"
        latest = raw / "LATEST"
        snap = latest.read_text().strip() if latest.exists() else ""
        return DatasetSpecSource(raw / snap / "buildings" / "buildings.jsonl")


class FakeSpecSource:
    def __init__(self, rows: dict[str, dict]):
        self.rows = {k.lower(): v for k, v in rows.items()}

    def lookup(self, name: str) -> dict | None:
        return self.rows.get(name.lower())


class OnlineSpecSource:
    """Wikipedia summary + OSM (Nominatim, then Overpass for the outline and height tags). UNTESTED here:
    this machine was kept offline. Read-only HTTP; respect the services' usage policies (User-Agent, 1 req/s)."""

    UA = "BrickedUp-generator/1.0 (https://github.com/lennardpische/ac215_bricks)"  # contact URL: see photos.UA

    def __init__(self, http=None):
        import httpx
        self.http = http or httpx.Client(timeout=30, headers={"User-Agent": self.UA})

    def lookup(self, name: str) -> dict | None:
        spec: dict = {"name": name, "sources": []}
        try:
            r = self.http.get(f"https://en.wikipedia.org/api/rest_v1/page/summary/{name.replace(' ', '_')}")
            if r.status_code == 200:
                w = r.json()
                spec["wiki_title"] = w.get("title")
                spec["summary"] = " ".join((w.get("extract") or "").split()[:80])
                if w.get("coordinates"):
                    spec["lat"], spec["lon"] = w["coordinates"]["lat"], w["coordinates"]["lon"]
                spec["sources"].append("wikipedia")
            r = self.http.get("https://nominatim.openstreetmap.org/search",
                              params={"q": name, "format": "jsonv2", "limit": 1, "extratags": 1})
            hits = r.json() if r.status_code == 200 else []
            if hits:
                h = hits[0]
                spec.setdefault("lat", float(h["lat"]))
                spec.setdefault("lon", float(h["lon"]))
                tags = h.get("extratags") or {}
                if tags.get("height"):
                    spec["height_m"] = _num(tags["height"])
                if tags.get("building:levels"):
                    spec["levels"] = _num(tags["building:levels"])
                if h.get("osm_type") == "way":
                    fp = self._outline(int(h["osm_id"]))
                    if fp:
                        spec["footprint_m"], spec["footprint_source"] = fp, "osm-outline"
                if "footprint_m" not in spec:
                    # Overpass down, or not a way: Nominatim's bounding box is the building's extent, right place and
                    # size if not shape. Without some footprint engine brickspec (Qwen) cannot run at all.
                    fp = bbox_footprint(h.get("boundingbox"))
                    if fp:
                        spec["footprint_m"], spec["footprint_source"] = fp, "osm-bbox"
                if "footprint_m" in spec and not spec.get("height_m"):
                    if spec.get("levels"):
                        spec["height_m"], spec["height_source"] = round(spec["levels"] * LEVEL_M, 1), "osm-levels"
                    else:
                        spec["height_m"], spec["height_source"] = DEFAULT_HEIGHT_M, "default"
                spec["osm"] = {"type": h.get("osm_type"), "id": h.get("osm_id")}
                spec["sources"].append("osm")
        except Exception as e:   # the lookup is best effort; the agent can work from the name
            spec["lookup_error"] = f"{type(e).__name__}: {e}"
        return spec if spec["sources"] else None

    def _outline(self, way_id: int) -> list[list[float]] | None:
        import httpx

        q = f"[out:json];way({way_id});out geom;"
        try:   # Overpass is often at capacity: a timeout costs the outline, not the place Nominatim already found
            r = self.http.post("https://overpass-api.de/api/interpreter", data={"data": q})
        except httpx.HTTPError:
            return None
        if r.status_code != 200:
            return None
        els = r.json().get("elements") or []
        if not els or not els[0].get("geometry"):
            return None
        return local_metres([(p["lat"], p["lon"]) for p in els[0]["geometry"]])


def _num(s) -> float | None:
    m = re.match(r"\s*([0-9.]+)", str(s))
    return float(m.group(1)) if m else None


LEVEL_M = 3.2              # storey height for building:levels -> height_m
DEFAULT_HEIGHT_M = 15.0    # a found building with no height or levels tag: about four storeys
BBOX_SIDE_M = (4.0, 400.0)  # a bounding box outside this is a point (a node) or a whole campus, not a building


def bbox_footprint(bb) -> list[list[float]] | None:
    """Nominatim boundingbox [south, north, west, east] (strings) -> a rectangle in local metres, or None."""
    try:
        s, n, w, e = (float(v) for v in bb)
    except (TypeError, ValueError):
        return None
    fp = local_metres([(s, w), (s, e), (n, e), (n, w)])
    sides = (max(p[0] for p in fp), max(p[1] for p in fp))
    return fp if all(BBOX_SIDE_M[0] <= v <= BBOX_SIDE_M[1] for v in sides) else None


def local_metres(latlon: list[tuple[float, float]]) -> list[list[float]]:
    """lat/lon ring -> local metres [x east, z south], origin at the min corner (the dataset convention)."""
    lat0 = sum(p[0] for p in latlon) / len(latlon)
    kx = 111_320 * math.cos(math.radians(lat0))
    pts = [(lon * kx, -lat * 110_574) for lat, lon in latlon]
    mx, mz = min(p[0] for p in pts), min(p[1] for p in pts)
    return [[round(x - mx, 1), round(z - mz, 1)] for x, z in pts]


def footprint_bbox(spec: dict) -> tuple[float, float] | None:
    fp = spec.get("footprint_m")
    if not fp:
        return None
    xs, zs = [p[0] for p in fp], [p[1] for p in fp]
    return (max(xs) - min(xs), max(zs) - min(zs))


def resolve(name: str, spec_file: Path | None = None, sources: list[SpecSource] = ()) -> dict:
    if spec_file:
        spec = json.loads(Path(spec_file).read_text())
        spec.setdefault("name", name)
        spec.setdefault("spec_source", str(spec_file))
    else:
        spec = None
        for src in sources:
            spec = src.lookup(name)
            if spec:
                spec = {**spec, "spec_source": type(src).__name__}
                break
        if not spec:
            spec = {"name": name, "spec_source": "name-only",
                    "summary": "No dataset row or lookup result: work from what is generally known about the building."}
    spec["key"] = slug(spec.get("key") or spec["name"])
    return spec


def describe(spec: dict) -> str:
    """The spec sheet as the prompt shows it: the numbers first, then the words."""
    lines = [f"Building: {spec['name']}" + (f" ({spec.get('city')}, {spec.get('country')})" if spec.get("city") else "")]
    for k, label in [("type", "type"), ("height_m", "height (m)"), ("levels", "storeys"),
                     ("footprint_area_m2", "footprint area (m2)"), ("orientation_deg", "orientation (deg)")]:
        if spec.get(k) not in (None, ""):
            lines.append(f"- {label}: {spec[k]}")
    bb = footprint_bbox(spec)
    if bb:
        lines.append(f"- footprint bounding box: {bb[0]:.0f} x {bb[1]:.0f} m")
        lines.append(f"- footprint polygon (local metres, x east, z south): {json.dumps(spec['footprint_m'])}")
    for k in ("features", "colours", "materials"):
        if spec.get(k):
            lines.append(f"- {k}: {spec[k] if isinstance(spec[k], str) else ', '.join(map(str, spec[k]))}")
    if spec.get("summary"):
        lines.append(f"\nSummary: {spec['summary']}")
    return "\n".join(lines)


def data_dir_default() -> Path:
    return Path(os.environ.get("DATA_DIR", "./data"))
