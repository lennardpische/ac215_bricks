"""Command-line entrypoint for the data-collector container.

    data-collector scrape [--limit 15] [--sources rebrickable,omr,manuals] [--theme 252] [--upload-gcs]
    data-collector scrape --sets 21058-1,31153-1 --sources omr,manuals     # explicit sets, no Rebrickable
    data-collector scrape --sources buildings [--buildings-list seeds/buildings.csv] [--limit N] [--subset all|benchmark|rest]
    data-collector upload  --snapshot-id 20261019-213000                    # push an existing snapshot to GCS
    data-collector download [--snapshot-id ID] [--only manuals,omr]         # pull a published snapshot from GCS
    data-collector omr-index [--max-id 5000]                                # rebuild seeds/omr_index.csv (~1 hour)

NEED RAW DATA FOR ANOTHER CONTAINER (data-processor, api-service, ...)? Use `download` (`make pull-data`), not
`scrape`. It copies the snapshot the team already published to gs://$GCS_BUCKET_DATA/raw/ into ./data/raw/ and
sets ./data/raw/LATEST, so your container reads /data/raw/$(cat LATEST)/ as usual. It is faster than scraping,
does not hit lego.com / Rebrickable again, and guarantees everyone uses the same data version.

`scrape` writes one immutable snapshot, $DATA_DIR/raw/<snapshot-id>/, with manifest.json (source URL, sha256,
size and license of every file) and collect.log, then points $DATA_DIR/raw/LATEST at it. Sources:
  rebrickable   catalogue CSV dumps + the theme's sets and part inventories     (always small, ~40 MB)
  omr           LDraw models of the theme's sets, from the LDraw OMR            (--limit sets)
  manuals       LEGO instruction PDFs of the theme's sets, OMR-matched first    (--limit sets, 30-90 MB each)
  ldraw-parts   the LDraw parts library complete.zip                             (opt-in, ~150 MB)
  buildings     Wikipedia summary + OSM footprint/height per seeds/buildings.csv (opt-in, --limit buildings;
                Overpass at most 1 request / 2 s, all requests sequential)

Exit code is non-zero if any requested source failed outright, so `make run` stops before data-processor reads
a broken snapshot; single sets that fail are logged and skipped.
"""

import argparse
import logging
import os
import sys
from pathlib import Path

from . import buildings, gcs, ldraw_parts, manuals, omr, rebrickable
from .fetch import API_USER_AGENT, Fetcher
from .snapshot import Snapshot, new_snapshot_id

log = logging.getLogger("data_collector")
SOURCES = ["rebrickable", "omr", "manuals", "ldraw-parts", "buildings"]
SETS_LIMIT = 15
OVERPASS_DELAY = 2.0
DEFAULT_SOURCES = "rebrickable,omr,manuals"


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="data-collector", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--data-dir", default=os.environ.get("DATA_DIR", "./data"), help="root of the shared data folder (default: $DATA_DIR or ./data)")
    parser.add_argument("--delay", type=float, default=1.0, help="seconds between HTTP requests (default 1.0; Rebrickable bans faster clients)")
    sub = parser.add_subparsers(dest="command", required=True)

    def gcs_args(p: argparse.ArgumentParser) -> None:
        p.add_argument("--bucket", default=os.environ.get("GCS_BUCKET_DATA"), help="GCS bucket (default: $GCS_BUCKET_DATA)")
        p.add_argument("--project", default=os.environ.get("GCP_PROJECT_ID"), help="GCP project (default: $GCP_PROJECT_ID)")

    p = sub.add_parser("scrape", help="fetch sources into a new /data/raw/<snapshot-id>/")
    p.add_argument("--limit", type=int, default=None, help=f"max sets for omr and manuals (default {SETS_LIMIT}); max buildings for buildings (default all)")
    p.add_argument("--sources", default=DEFAULT_SOURCES, help=f"comma-separated subset of {','.join(SOURCES)} (default {DEFAULT_SOURCES})")
    p.add_argument("--theme", type=int, default=rebrickable.ARCHITECTURE, help="Rebrickable theme id, subthemes included (default 252 = Architecture)")
    p.add_argument("--sets", help="comma-separated set numbers (e.g. 21058-1) to use instead of the theme's sets")
    p.add_argument("--snapshot-id", help="folder name under raw/ (default: UTC timestamp, e.g. 20261019-213000)")
    p.add_argument("--omr-index", type=Path, default=omr.DEFAULT_INDEX, help="OMR index CSV (default: seeds/omr_index.csv)")
    p.add_argument("--max-pdf-mb", type=int, default=150, help="skip instruction PDFs larger than this (default 150)")
    p.add_argument("--buildings-list", type=Path, default=buildings.DEFAULT_LIST, help="buildings seed CSV (default: seeds/buildings.csv)")
    p.add_argument("--only", help="buildings: comma-separated keys to fetch (default: the whole list)")
    p.add_argument("--subset", choices=buildings.SUBSETS, default="all", help="buildings: all (benchmark rows first), benchmark, or rest")
    p.add_argument("--upload-gcs", action="store_true", help="after a successful scrape, copy the snapshot to gs://$GCS_BUCKET_DATA/raw/")
    gcs_args(p)

    p = sub.add_parser("upload", help="copy an existing snapshot to GCS")
    p.add_argument("--snapshot-id", help="default: the id in raw/LATEST")
    gcs_args(p)

    p = sub.add_parser("download", help="get the team's published raw data from GCS into ./data/raw/ (use this, not scrape, to feed other containers)",
                       description="Pull gs://$GCS_BUCKET_DATA/raw/<id>/ into $DATA_DIR/raw/<id>/ and set $DATA_DIR/raw/LATEST. "
                                   "This is how teammates' containers get input without re-scraping.")
    p.add_argument("--snapshot-id", help="default: the bucket's raw/LATEST (the newest published snapshot)")
    p.add_argument("--only", help="comma-separated top-level folders, e.g. manuals,omr (default: everything; manifest.json always comes)")
    gcs_args(p)

    p = sub.add_parser("omr-index", help="crawl library.ldraw.org/omr/sets/* into a set -> model URL index")
    p.add_argument("--max-id", type=int, default=5000, help="highest OMR set page id to try (default 5000)")
    p.add_argument("--workers", type=int, default=4)
    p.add_argument("--out", type=Path, default=omr.DEFAULT_INDEX)
    return parser


LOG_FORMAT = logging.Formatter("%(asctime)s %(levelname)-7s %(message)s", datefmt="%Y-%m-%dT%H:%M:%S")


def setup_logging() -> None:
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    if not any(getattr(h, "_data_collector", False) for h in root.handlers):
        stdout = logging.StreamHandler(sys.stdout)
        stdout.setFormatter(LOG_FORMAT)
        stdout._data_collector = True
        root.addHandler(stdout)
    logging.getLogger("httpx").setLevel(logging.WARNING)


def parse_sources(text: str) -> list[str]:
    chosen = [s.strip() for s in text.split(",") if s.strip()]
    unknown = [s for s in chosen if s not in SOURCES]
    if unknown or not chosen:
        raise SystemExit(f"data-collector: unknown source(s) {unknown or text!r}; choose from {','.join(SOURCES)}")
    return chosen


def manuals_order(set_nums: list[str], index_path: Path) -> list[str]:
    """Sets the OMR also has go first: a manual paired with its 3D model is worth more than either alone."""
    try:
        in_omr = {row["set_num"] for row in omr.load_index(index_path)}
    except FileNotFoundError:
        return set_nums
    return [s for s in set_nums if s in in_omr] + [s for s in set_nums if s not in in_omr]


def scrape(args) -> int:
    sources = parse_sources(args.sources)
    if args.limit is not None and args.limit < 0:
        raise SystemExit("data-collector: --limit must be >= 0")
    needs_sets = {"omr", "manuals"} & set(sources)
    if needs_sets and "rebrickable" not in sources and not args.sets:
        raise SystemExit(f"data-collector: {','.join(sorted(needs_sets))} need a set list: add rebrickable to --sources or pass --sets")
    if args.upload_gcs and not args.bucket:
        raise SystemExit("data-collector: --upload-gcs needs --bucket or GCS_BUCKET_DATA in .env")

    data_dir = Path(args.data_dir)
    snap = Snapshot(data_dir, args.snapshot_id or new_snapshot_id(), args={
        "sources": sources, "limit": args.limit, "theme": args.theme, "sets": args.sets,
        **({"buildings_list": args.buildings_list.name, "subset": args.subset, "only": args.only} if "buildings" in sources else {}),
    })
    file_log = logging.FileHandler(snap.root / "collect.log")
    file_log.setFormatter(LOG_FORMAT)
    logging.getLogger().addHandler(file_log)
    try:
        return _scrape(args, snap, sources, needs_sets, data_dir)
    finally:
        logging.getLogger().removeHandler(file_log)
        file_log.close()


def _scrape(args, snap: Snapshot, sources: list[str], needs_sets: set[str], data_dir: Path) -> int:
    log.info("snapshot %s -> %s (sources: %s, limit %s)", snap.id, snap.root, ",".join(sources), args.limit)
    set_limit = SETS_LIMIT if args.limit is None else args.limit
    fetcher = Fetcher(delay=args.delay)
    set_nums = [s.strip() for s in args.sets.split(",") if s.strip()] if args.sets else []
    failed = []

    def run(name, fn):
        try:
            return fn()
        except Exception as e:  # one broken source must not hide the others' results
            log.error("%s failed: %s: %s", name, type(e).__name__, e)
            snap.source_done(name, "failed", error=f"{type(e).__name__}: {e}")
            failed.append(name)

    try:
        if "rebrickable" in sources:
            theme_sets = run("rebrickable", lambda: rebrickable.collect(fetcher, snap, args.theme))
            if theme_sets and not set_nums:
                set_nums = rebrickable.fetch_order(theme_sets, args.theme)
        if needs_sets and not set_nums:
            log.error("no set list (rebrickable failed and no --sets); skipping %s", ",".join(sorted(needs_sets)))
            failed.extend(sorted(needs_sets))
        else:
            if "omr" in sources:
                run("omr", lambda: omr.collect(fetcher, snap, set_nums, set_limit, args.omr_index))
            if "manuals" in sources:
                order = manuals_order(set_nums, args.omr_index)
                run("manuals", lambda: manuals.collect(fetcher, snap, order, set_limit, args.max_pdf_mb))
        if "ldraw-parts" in sources:
            run("ldraw-parts", lambda: ldraw_parts.collect(fetcher, snap))
        if "buildings" in sources:
            run("buildings", lambda: _buildings(args, snap))
    finally:
        fetcher.close()

    failed += [name for name, s in snap.sources.items() if s["status"] == "failed" and name not in failed]
    manifest = snap.write_manifest()
    total = sum(f["bytes"] for f in snap.files)
    log.info("manifest %s: %d files, %.1f MB", manifest, len(snap.files), total / 1e6)
    if failed:
        log.error("snapshot %s incomplete, failed: %s; raw/LATEST not updated", snap.id, ",".join(failed))
        return 1
    snap.mark_latest()
    log.info("raw/LATEST -> %s", snap.id)
    if args.upload_gcs:
        gcs.upload_snapshot(data_dir, snap.id, gcs.open_bucket(args.bucket, args.project))
    return 0


def _buildings(args, snap: Snapshot) -> None:
    # Own clients: a descriptive API User-Agent, and Overpass at no more than one request every 2 s.
    wiki = Fetcher(delay=args.delay, user_agent=API_USER_AGENT)
    overpass = Fetcher(delay=max(args.delay, OVERPASS_DELAY), retries=5, timeout=120.0, user_agent=API_USER_AGENT)
    try:
        buildings.collect(wiki, overpass, snap, args.buildings_list, args.limit, args.subset,
                          [k.strip() for k in args.only.split(",") if k.strip()] if args.only else None)
    finally:
        wiki.close()
        overpass.close()


def upload(args) -> int:
    if not args.bucket:
        raise SystemExit("data-collector: upload needs --bucket or GCS_BUCKET_DATA in .env")
    data_dir = Path(args.data_dir)
    snapshot_id = args.snapshot_id
    if not snapshot_id:
        latest = data_dir / "raw" / "LATEST"
        if not latest.exists():
            raise SystemExit(f"data-collector: no --snapshot-id and no {latest}; run `scrape` first")
        snapshot_id = latest.read_text().strip()
    gcs.upload_snapshot(data_dir, snapshot_id, gcs.open_bucket(args.bucket, args.project))
    return 0


def download(args) -> int:
    if not args.bucket:
        raise SystemExit("data-collector: download needs --bucket or GCS_BUCKET_DATA in .env")
    only = [s.strip() for s in args.only.split(",") if s.strip()] if args.only else None
    gcs.download_snapshot(Path(args.data_dir), gcs.open_bucket(args.bucket, args.project), args.snapshot_id, only)
    return 0


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    setup_logging()
    if args.command == "scrape":
        return scrape(args)
    if args.command == "upload":
        return upload(args)
    if args.command == "download":
        return download(args)
    fetcher = Fetcher(delay=args.delay)
    try:
        omr.build_index(fetcher, args.out, args.max_id, args.workers)
    finally:
        fetcher.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
