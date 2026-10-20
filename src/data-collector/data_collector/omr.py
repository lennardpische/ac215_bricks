"""LDraw Official Model Repository (library.ldraw.org/omr): official LEGO sets as LDraw files, the same format
our compiler exports, so they are the ground truth for how real designers use parts.

The OMR has no API, no bulk download, and its search box only works through JavaScript. What it does have is
one page per set at /omr/sets/<page-id> (ids 1..~4600) linking the set's .mpd directly. So:
  `data-collector omr-index` crawls those pages once (~1 hour) and writes seeds/omr_index.csv, committed to git;
  `data-collector scrape` joins that index with the Rebrickable theme's set numbers and downloads the matches.
The OMR pages carry no theme, which is why the join goes through Rebrickable's sets.csv."""

import csv
import html
import logging
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from .fetch import FetchError, Fetcher
from .snapshot import Snapshot

log = logging.getLogger(__name__)

SITE = "https://library.ldraw.org"
SET_PAGE = SITE + "/omr/sets/{id}"
DEFAULT_INDEX = Path(__file__).resolve().parent.parent / "seeds" / "omr_index.csv"
INDEX_FIELDS = ["set_num", "name", "page_id", "model_id", "file", "url"]

MODEL_RE = re.compile(r'/media/omr_models/(\d+)/([^"?/]+\.(?:mpd|ldr))', re.I)
TITLE_RE = re.compile(r'alt="(\d+[a-z]?-\d+) - ([^"]*)"', re.I)


def parse_set_page(page: str, page_id: int) -> list[dict]:
    """One row per model file on a set page; [] when the page has no downloadable model."""
    title = TITLE_RE.search(page)
    if not title:
        return []
    set_num, name = title.group(1), html.unescape(title.group(2)).strip()
    rows, seen = [], set()
    for model_id, fname in MODEL_RE.findall(page):
        if (model_id, fname) in seen:
            continue
        seen.add((model_id, fname))
        rows.append({
            "set_num": set_num, "name": name, "page_id": page_id, "model_id": model_id, "file": fname,
            "url": f"{SITE}/media/omr_models/{model_id}/{fname}",
        })
    return rows


def build_index(fetcher: Fetcher, out: Path, max_id: int = 5000, workers: int = 4) -> int:
    def one(page_id: int) -> list[dict]:
        try:
            page = fetcher.get_text(SET_PAGE.format(id=page_id))
        except FetchError as e:
            log.warning("omr page %d skipped: %s", page_id, e)
            return []
        return parse_set_page(page, page_id) if page else []

    rows: list[dict] = []
    with ThreadPoolExecutor(workers) as pool:
        for i, found in enumerate(pool.map(one, range(1, max_id + 1)), start=1):
            rows.extend(found)
            if i % 250 == 0:
                log.info("omr index: %d/%d pages, %d models", i, max_id, len(rows))
    rows.sort(key=lambda r: (r["set_num"], r["file"]))
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=INDEX_FIELDS)
        w.writeheader()
        w.writerows(rows)
    log.info("omr index: %d models across %d sets -> %s", len(rows), len({r["set_num"] for r in rows}), out)
    return len(rows)


def load_index(path: Path) -> list[dict]:
    with Path(path).open(newline="") as f:
        return list(csv.DictReader(f))


def pick(index: list[dict], set_nums: list[str], limit: int) -> list[dict]:
    """Index rows for the first `limit` sets (in set_nums order) that the OMR has."""
    by_set: dict[str, list[dict]] = {}
    for row in index:
        by_set.setdefault(row["set_num"], []).append(row)
    chosen = [s for s in set_nums if s in by_set][:limit]
    return [row for s in chosen for row in by_set[s]]


def collect(fetcher: Fetcher, snap: Snapshot, set_nums: list[str], limit: int, index_path: Path = DEFAULT_INDEX) -> list[str]:
    if not Path(index_path).exists():
        raise FileNotFoundError(f"{index_path} missing; build it with `data-collector omr-index`")
    rows = pick(load_index(index_path), set_nums, limit)
    got, failed = set(), []
    for row in rows:
        dest = snap.root / "omr" / row["set_num"] / row["file"]
        try:
            size, sha = fetcher.download(row["url"], dest)
        except FetchError as e:
            log.warning("omr %s %s failed: %s", row["set_num"], row["file"], e)
            failed.append(row["set_num"])
            continue
        lines = dest.read_text(errors="replace").splitlines()
        part_lines = sum(1 for line in lines if line.startswith("1 "))
        snap.add(dest, "omr", row["url"], size, sha, set_num=row["set_num"], name=row["name"], part_lines=part_lines)
        got.add(row["set_num"])
        log.info("omr %-9s %-40s %5d part lines", row["set_num"], row["name"][:40], part_lines)
    status = "ok" if got or not rows else "failed"
    snap.source_done("omr", status, sets=sorted(got), failed=sorted(set(failed)), index=Path(index_path).name)
    return sorted(got)
