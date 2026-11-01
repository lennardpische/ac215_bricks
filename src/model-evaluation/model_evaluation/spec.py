"""Building specs (the ground truth geometry), tolerant of the buildings dataset format.

Primary format is workstream E's `buildings.jsonl` (docs/milestone3/PLAN.md, "Buildings dataset"): one JSON
object per line with key, name, height_m, footprint_m ([[x,z],...] local metres), footprint_area_m2, ...
Also accepted: a JSON list of such objects, or a JSON object {key: entry}. Field aliases: height / height_m /
roof_height_m; footprint / footprint_m / footprint_polygon_m; a missing key is derived from the name.
Blank lines and lines starting with '#' or '//' are skipped; malformed lines are reported and skipped.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", str(s).lower())


def _num(v):
    try:
        f = float(v)
        return f if f > 0 else None
    except (TypeError, ValueError):
        return None


def normalise(entry: dict) -> dict:
    e = dict(entry)
    e["key"] = e.get("key") or e.get("id") or slug(e.get("name", ""))
    e["height_m"] = _num(e.get("height_m", e.get("height", e.get("roof_height_m"))))
    fp = e.get("footprint_m", e.get("footprint", e.get("footprint_polygon_m")))
    e["footprint_m"] = fp if fp else None
    e["footprint_area_m2"] = _num(e.get("footprint_area_m2", e.get("area_m2")))
    e["aliases"] = [slug(a) for a in (e.get("aliases") or [])]
    return e


def load_specs(path: str | Path | None) -> list[dict]:
    if not path:
        return []
    p = Path(path)
    text = p.read_text()
    entries: list[dict] = []
    stripped = text.lstrip()
    if stripped.startswith("[") or (stripped.startswith("{") and "\n{" not in stripped.strip()):
        try:
            data = json.loads(text)
            if isinstance(data, dict) and ({"key", "name", "height_m", "footprint_m"} & set(data)):
                data = [data]  # a one-line jsonl file
            elif isinstance(data, dict):
                data = [dict(v, key=v.get("key", k)) for k, v in data.items() if isinstance(v, dict)]
            return [normalise(d) for d in data if isinstance(d, dict)]
        except json.JSONDecodeError:
            pass
    for n, line in enumerate(text.splitlines(), 1):
        line = line.strip()
        if not line or line.startswith("#") or line.startswith("//"):
            continue
        try:
            d = json.loads(line)
        except json.JSONDecodeError as err:
            print(f"model-evaluation: {p}:{n}: skipped malformed line ({err.msg})", file=sys.stderr)
            continue
        if isinstance(d, dict):
            entries.append(normalise(d))
    return entries


def find_spec(specs: list[dict], key: str, name: str | None = None) -> dict | None:
    """Exact key, then slug of key/name against slugs of key, name and aliases."""
    for s in specs:
        if s["key"] == key:
            return s
    wanted = {slug(key)} | ({slug(name)} if name else set())
    for s in specs:
        if wanted & ({slug(s["key"]), slug(s.get("name", ""))} | set(s["aliases"])):
            return s
    return None
