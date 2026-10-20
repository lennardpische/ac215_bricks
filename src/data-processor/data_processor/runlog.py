"""pages.jsonl: one line per attempt at one page.

chunks.jsonl only records pages that produced chunks, so it cannot answer "have we done
this page?" -- covers, continuations and non-instruction pages produce nothing and would
be re-captioned on every resumed run. This file records every page whatever the outcome.

Append-only, like chunks.jsonl: a page that failed twice and then succeeded has three
lines, and state is derived by folding them. A crash can lose the last line but cannot
corrupt the ones before it.
"""

import json
from collections import Counter
from pathlib import Path


# Appends one attempt at one page to pages.jsonl.
def log_page(path: Path, **fields) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a") as fh:
        fh.write(json.dumps(fields) + "\n")


# Reads every logged attempt back, skipping any truncated final line from a killed run.
def read(path: Path) -> list[dict]:
    if not path.exists():
        return []
    out = []
    for line in path.read_text().splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out


# Returns the (set_num, booklet, page) keys that have at least one successful attempt.
def done(path: Path) -> set[tuple[str, int, int]]:
    return {(r["set_num"], int(r["booklet"]), int(r["page"]))
            for r in read(path) if r.get("ok")}


# Counts attempts per page, so a page that keeps failing is eventually given up on.
def attempts(path: Path) -> Counter:
    return Counter((r["set_num"], int(r["booklet"]), int(r["page"])) for r in read(path))
