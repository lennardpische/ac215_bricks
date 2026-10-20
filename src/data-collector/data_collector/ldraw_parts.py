"""LDraw parts library (complete.zip, ~150 MB): geometry of every official part, CC BY 2.0. Opt-in
(`--sources ...,ldraw-parts`) because it changes monthly and nothing in Milestone 2 reads it yet; the validator
in Milestone 3 will, for real stud/collision geometry."""

import logging

from .fetch import Fetcher
from .snapshot import Snapshot

log = logging.getLogger(__name__)

COMPLETE = "https://library.ldraw.org/library/updates/complete.zip"


def collect(fetcher: Fetcher, snap: Snapshot) -> None:
    dest = snap.root / "ldraw-parts" / "complete.zip"
    size, sha = fetcher.download(COMPLETE, dest)
    snap.add(dest, "ldraw-parts", COMPLETE, size, sha)
    log.info("ldraw-parts complete.zip %.1f MB", size / 1e6)
    snap.source_done("ldraw-parts", "ok")
