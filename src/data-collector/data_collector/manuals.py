"""LEGO building-instruction PDFs, the step-by-step images data-processor chunks and captions.

lego.com/<locale>/service/building-instructions/<set number> is a Next.js page whose embedded JSON lists every
booklet as {"isAdditionalInfoBooklet", "sequence": {"element", "total"}, "pdf": {"pdfUrl", "fileSize"}}. We read
that JSON instead of the rendered HTML because it is what the page itself is built from.

This is the most fragile source (the site can change without notice) and the heaviest (30-90 MB per booklet),
so every set is tried independently, failures are logged and skipped, and `--limit` keeps runs small.
PDFs are LEGO's copyright: kept in /data and the bucket for course research only, never committed."""

import json
import logging
import re

from .fetch import FetchError, Fetcher
from .snapshot import Snapshot

log = logging.getLogger(__name__)

PAGE = "https://www.lego.com/en-us/service/building-instructions/{num}"
BOOKLET_SPLIT = '"__typename":"BuildingInstruction"'
PDF_RE = re.compile(r'"pdfUrl":"([^"]+)","fileSize":"(\d*)"')
EXTRA_RE = re.compile(r'"isAdditionalInfoBooklet":(true|false)')
SEQ_RE = re.compile(r'"total":"(\d+)","element":"(\d+)"')


def base_number(set_num: str) -> str:
    """Rebrickable '21058-1' -> LEGO '21058'."""
    return set_num.split("-")[0]


def parse_booklets(page: str) -> list[dict]:
    booklets, seen = [], set()
    for chunk in page.split(BOOKLET_SPLIT)[1:]:
        pdf = PDF_RE.search(chunk)
        if not pdf:
            continue
        url = json.loads(f'"{pdf.group(1)}"')  # undo /-style escapes
        if url in seen:
            continue
        seen.add(url)
        extra, seq = EXTRA_RE.search(chunk), SEQ_RE.search(chunk)
        booklets.append({
            "url": url,
            "bytes": int(pdf.group(2) or 0),
            "additional_info": bool(extra and extra.group(1) == "true"),
            "booklet": int(seq.group(2)) if seq else len(booklets) + 1,
            "of": int(seq.group(1)) if seq else 0,
        })
    return booklets


def collect(fetcher: Fetcher, snap: Snapshot, set_nums: list[str], limit: int, max_mb: int = 150) -> list[str]:
    """Download building booklets (not the extra-info leaflets) for the first `limit` sets that have any."""
    got, missing, failed, tried = [], [], [], set()
    for set_num in set_nums:
        if len(got) >= limit:
            break
        num = base_number(set_num)
        if num in tried:
            continue
        tried.add(num)
        try:
            page = fetcher.get_text(PAGE.format(num=num))
        except FetchError as e:
            log.warning("manuals %s: page failed: %s", set_num, e)
            failed.append(set_num)
            continue
        booklets = [b for b in parse_booklets(page or "") if not b["additional_info"]]
        if not booklets:
            missing.append(set_num)
            log.info("manuals %s: no instructions on lego.com", set_num)
            continue
        ok = 0
        for b in booklets:
            dest = snap.root / "manuals" / set_num / f"booklet-{b['booklet']}.pdf"
            try:
                size, sha = fetcher.download(b["url"], dest, max_bytes=max_mb * 1_000_000)
            except FetchError as e:
                log.warning("manuals %s booklet %d: %s", set_num, b["booklet"], e)
                continue
            snap.add(dest, "manuals", b["url"], size, sha, set_num=set_num, booklet=b["booklet"], of=b["of"])
            log.info("manuals %-9s booklet %d/%s %5.1f MB", set_num, b["booklet"], b["of"] or "?", size / 1e6)
            ok += 1
        (got if ok else failed).append(set_num)
    status = "ok" if got or not (failed or missing) else ("failed" if failed else "empty")
    snap.source_done("manuals", status, sets=got, no_instructions=missing, failed=failed)
    return got
