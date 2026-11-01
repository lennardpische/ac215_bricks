"""Reading the compiler's output folders: $DATA_DIR/outputs/<run-id>/<building>/.

Everything that turns a URL into a path goes through `building_dir` or `file_path`, which only accept plain
lowercase ids and a fixed set of file names. The compiler itself does not sanitise --run-id, so this is the one
place that stops a request for ../../.env.
"""

import csv
import json
import re
from pathlib import Path

from . import settings

# Lowercase letters, digits, '-' and '_' (studio keys may use '_'); never '.', '/' or uppercase.
ID = re.compile(r"^[a-z0-9][a-z0-9_-]{0,127}$")


class BadPath(ValueError):
    pass


def files_for(building: str) -> dict[str, str]:
    """The four files `compiler pipeline` writes per building, by the name the API uses for them."""
    return {"model": "model.json", "validation": "validation.json", "ldr": f"{building}.ldr", "parts": f"{building}-parts.csv"}


def building_dir(run_id: str, building: str) -> Path:
    for value in (run_id, building):
        if not ID.match(value):
            raise BadPath(f"not a valid id: {value!r}")
    return settings.outputs_dir() / run_id / building


def file_path(run_id: str, building: str, name: str) -> Path:
    if name not in files_for(building).values():
        raise BadPath(f"not an output file: {name!r}")
    return building_dir(run_id, building) / name


def is_complete(run_id: str, building: str) -> bool:
    d = building_dir(run_id, building)
    return all((d / f).is_file() for f in files_for(building).values())


def complete_key(run_id: str) -> str | None:
    """The one building folder under outputs/<run_id>/ with all four files, or None (used for program runs,
    where the compiler, not the API, picks the key)."""
    run_dir = building_dir(run_id, "x").parent
    if not run_dir.is_dir():
        return None
    keys = sorted(p.name for p in run_dir.iterdir() if p.is_dir() and ID.match(p.name) and is_complete(run_id, p.name))
    return keys[0] if keys else None


VALIDATION_KEYS = ("valid", "score", "collisions", "floating", "disconnected", "weak", "errors", "warnings")


def summary(run_id: str, building: str) -> dict:
    """What the page shows for one compiled building: scale, pieces, colours, dropped cells and the validator.

    Written against the M3 contract for both engines: the massing model.json has `bricks` and `options`; for a
    studio model any of those may be missing, so every field falls back (pieces from validation.json's
    `pieces`, which studio adds). Studio's `lively` metrics are passed through as they are.
    """
    d = building_dir(run_id, building)
    model = json.loads((d / "model.json").read_text())
    val = json.loads((d / "validation.json").read_text())
    bricks = model.get("bricks") or []
    options = model.get("options") or {}
    out = {
        "run_id": run_id,
        "building": building,
        "name": model.get("name") or model.get("title") or building,
        "scale": options.get("scale"),
        "pieces": len(bricks) if bricks else val.get("pieces", 0),
        "colours": len({b.get("color") for b in bricks if isinstance(b, dict)}),
        "dropped_cells": model.get("droppedCells", 0),
        "target": options.get("targetPieces"),
        "version": model.get("version"),
        "validation": {k: val.get(k) for k in VALIDATION_KEYS},
        "files": {kind: f"/api/outputs/{run_id}/{building}/{name}" for kind, name in files_for(building).items()},
    }
    if "lively" in val:
        out["lively"] = val["lively"]
    return out


def runs() -> list[dict]:
    """Every compiled building on disk, from each run's metrics.csv (the benchmark table), newest run first.

    Includes runs made outside the app, e.g. `make pipeline` writes run `latest`.
    """
    root = settings.outputs_dir()
    rows = []
    run_dirs = [p for p in root.iterdir() if p.is_dir() and ID.match(p.name)] if root.is_dir() else []
    for run in sorted(run_dirs, key=lambda p: p.stat().st_mtime, reverse=True):
        metrics = run / "metrics.csv"
        if not metrics.is_file():
            continue
        with metrics.open(newline="") as f:
            for row in csv.DictReader(f):
                if ID.match(row["building"]) and is_complete(run.name, row["building"]):
                    rows.append({"run_id": run.name, **row})
    return rows
