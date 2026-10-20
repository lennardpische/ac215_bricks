"""Rebrickable catalogue: the daily CSV dumps (no login, no API key) plus a small per-theme extract.

Raw dumps land in rebrickable/<table>.csv.gz unchanged. For the chosen theme (default 252 = Architecture,
subthemes included) we also write plain CSVs a person can open:
  rebrickable/theme-<id>/sets.csv             set_num, name, year, theme_id, num_parts, img_url
  rebrickable/theme-<id>/inventory_parts.csv  set_num, part_num, color_id, quantity, is_spare
The theme's set list also decides which sets the OMR and manuals collectors fetch."""

import csv
import gzip
import logging
from pathlib import Path

from .fetch import Fetcher
from .snapshot import Snapshot, sha256_file

log = logging.getLogger(__name__)

CDN = "https://cdn.rebrickable.com/media/downloads/{table}.csv.gz"
TABLES = [
    "themes", "colors", "part_categories", "parts", "part_relationships", "elements",
    "sets", "minifigs", "inventories", "inventory_parts", "inventory_sets", "inventory_minifigs",
]
ARCHITECTURE = 252


def read_gz_csv(path: Path):
    with gzip.open(path, "rt", newline="", encoding="utf-8") as f:
        yield from csv.DictReader(f)


def theme_ids(themes: list[dict], root: int) -> set[int]:
    """root plus every descendant theme."""
    children: dict[int, list[int]] = {}
    for t in themes:
        if t["parent_id"]:
            children.setdefault(int(t["parent_id"]), []).append(int(t["id"]))
    found, todo = set(), [root]
    while todo:
        tid = todo.pop()
        if tid not in found:
            found.add(tid)
            todo.extend(children.get(tid, []))
    return found


def theme_sets(sets: list[dict], ids: set[int]) -> list[dict]:
    """Sets in the theme, newest first (then by set number): the order of the human-readable sets.csv."""
    rows = [s for s in sets if int(s["theme_id"]) in ids]
    return sorted(rows, key=lambda s: (-int(s["year"]), s["set_num"]))


def fetch_order(sets: list[dict], root: int) -> list[str]:
    """Which sets omr/manuals fetch first under --limit: the root theme's largest sets, then subthemes' largest.

    Our models are one building at ~1,500 pieces, so big single-building sets teach the techniques we need.
    Subthemes come last because they are other scales (Architecture's Skylines are micro-scale city panoramas
    where a skyscraper is a few bricks); newest-first, the original order, picked 6 Skylines out of 10."""
    return [s["set_num"] for s in sorted(sets, key=lambda s: (int(s["theme_id"]) != root, -int(s["num_parts"]), s["set_num"]))]


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def collect(fetcher: Fetcher, snap: Snapshot, theme: int = ARCHITECTURE) -> list[dict]:
    out = snap.root / "rebrickable"
    for table in TABLES:
        url = CDN.format(table=table)
        dest = out / f"{table}.csv.gz"
        size, sha = fetcher.download(url, dest)
        snap.add(dest, "rebrickable", url, size, sha)
        log.info("rebrickable %-20s %6.1f MB", table, size / 1e6)

    themes = list(read_gz_csv(out / "themes.csv.gz"))
    ids = theme_ids(themes, theme)
    sets = theme_sets(list(read_gz_csv(out / "sets.csv.gz")), ids)
    if not sets:
        raise ValueError(f"theme {theme} has no sets; check the id in themes.csv.gz")
    name = next((t["name"] for t in themes if int(t["id"]) == theme), "?")

    extract = out / f"theme-{theme}"
    write_csv(extract / "sets.csv", sets, ["set_num", "name", "year", "theme_id", "num_parts", "img_url"])

    # inventories map inventory_id -> set_num; keep each set's newest inventory version only.
    newest: dict[str, tuple[int, str]] = {}
    wanted = {s["set_num"] for s in sets}
    for inv in read_gz_csv(out / "inventories.csv.gz"):
        if inv["set_num"] in wanted and int(inv["version"]) > newest.get(inv["set_num"], (0, ""))[0]:
            newest[inv["set_num"]] = (int(inv["version"]), inv["id"])
    inv_to_set = {inv_id: set_num for set_num, (_, inv_id) in newest.items()}
    parts = [
        {**row, "set_num": inv_to_set[row["inventory_id"]]}
        for row in read_gz_csv(out / "inventory_parts.csv.gz")
        if row["inventory_id"] in inv_to_set
    ]
    write_csv(extract / "inventory_parts.csv", parts, ["set_num", "part_num", "color_id", "quantity", "is_spare"])

    for p in (extract / "sets.csv", extract / "inventory_parts.csv"):
        snap.add(p, "rebrickable", f"derived from {CDN.format(table='*')}", p.stat().st_size, sha256_file(p))
    log.info("rebrickable theme %d (%s): %d sets, %d inventory rows", theme, name, len(sets), len(parts))
    snap.source_done("rebrickable", "ok", tables=len(TABLES), theme=theme, theme_name=name, theme_sets=len(sets))
    return sets
