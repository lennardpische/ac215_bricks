"""The chunk record, and the text that actually gets embedded.

One record per build step, not per page: a page can carry several steps, and blending
them gives one vector that is partly about each. The page stays in the metadata, so a
hit can be expanded back to its whole page for context (retrieve narrow, return wide).

Written as JSON Lines because the caption pass appends as it goes -- an interrupted run
keeps everything captioned so far.
"""

import json
from pathlib import Path

# Creates a chunk id for each unique page-callout combination.
def chunk_id(set_num: str, booklet: int, page: int, step: str | None) -> str:
    """Stable, unique id.

    Step numbers restart for every sub-assembly (Fallingwater has five separate runs and
    at least five "step 10"s), so the step alone cannot identify a chunk. The page can.
    """
    base = f"{set_num}/b{booklet}/p{page:03d}"
    return f"{base}/s{step}" if step else base

# Builds the string that gets embedded, including the building name, parts, and step number.
def document(rec: dict) -> str:
    """The string that gets embedded.

    The building name and step are folded into the text, not left in metadata alone:
    metadata is filterable but invisible to the embedder, so a query naming Fallingwater
    would otherwise match nothing. Parts are included because exact tokens like "1x4" are
    what BM25 keys on -- the half of hybrid search that dense retrieval is worst at.
    """
    head = f"{rec['name']} ({rec['set_num']})"
    if rec.get("step"):
        head += f", step {rec['step']}"
    body = rec["text"]
    parts = rec.get("parts") or []
    tail = f" Parts: {', '.join(parts)}." if parts else ""
    return f"{head}: {body}{tail}"

# Builds the Chroma metadata dictionary.
def metadata(rec: dict) -> dict:
    """Chroma metadata values must be str/int/float/bool -- no lists, so parts is joined."""
    return {
        "set_num": rec["set_num"],
        "name": rec["name"],
        "booklet": int(rec["booklet"]),
        "page": int(rec["page"]),
        "step": str(rec.get("step") or ""),
        "parts": ", ".join(rec.get("parts") or []),
        "snapshot_id": rec["snapshot_id"],
        "source": rec.get("source", "step"),
        "model": rec.get("model", ""),
        "page_type": rec.get("page_type", ""),
        "needs_review": bool(rec.get("needs_review", False)),
    }

# Appends chunk records to chunks.jsonl (where the captions land), one JSON object per record.
def write(path: Path, records) -> int:
    """Append records as JSON Lines. Returns how many were written."""
    path.parent.mkdir(parents=True, exist_ok=True)
    n = 0
    with path.open("a") as fh:
        for rec in records:
            fh.write(json.dumps(rec) + "\n")
            n += 1
    return n

# Loads chunks.jsonl from disk into a list of records. Returns [] if it doesn't exist.
def read(path: Path) -> list[dict]:
    """Records from chunks.jsonl, one per id, the last write winning.

    Two things this has to survive, both of them normal rather than exceptional:

    A killed run can leave half a line at the end of the file. Skipping it keeps the
    promise the module docstring makes -- that an interrupted run keeps everything
    captioned so far -- which a hard JSONDecodeError would break for the whole corpus.

    The file is append-only, so the same id can legitimately appear twice: a resumed run
    that re-captions a page together with its continuation writes a better version of a
    record it already wrote. Keeping the last is exactly what `upsert` does downstream,
    so the file and the collection agree instead of drifting.
    """
    if not path.exists():
        return []
    latest: dict[str, dict] = {}
    for line in path.read_text().splitlines():
        if not line.strip():
            continue
        try:
            rec = json.loads(line)
        except json.JSONDecodeError:
            continue                  # truncated final line from a killed run
        latest[chunk_id(rec["set_num"], rec["booklet"], rec["page"], rec.get("step"))] = rec
    return list(latest.values())

# Turns one caption response into zero or more chunk records, one per step.
def from_caption(caption: dict, *, set_num: str, name: str, booklet: int, page: int,
                 snapshot_id: str, model: str) -> list[dict]:
    """One caption response -> zero or more chunk records.

    This is where a page fans out. The model returns a list of steps; each becomes its own
    row. A cover or an unaccompanied continuation returns none.

    The model is told nothing about where the image came from, so everything locating the
    chunk -- set, booklet, page, snapshot -- is supplied here by the caller that rendered
    it. That split is deliberate: the model describes, the loop attributes.
    """
    records = []
    used: set[str] = set()
    for i, step in enumerate(caption.get("steps") or [], start=1):
        text = (step.get("text") or "").strip()
        if not text:
            continue                      # nothing to embed; the page log records the skip

        label = (str(step.get("label") or "")).strip() or f"u{i}"
        # Two entries claiming the same number on one page would collide on id and the
        # second would silently overwrite the first. Suffix instead.
        if label in used:
            label = f"{label}-{i}"
        used.add(label)

        records.append({
            "set_num": set_num,
            "name": name,
            "booklet": int(booklet),
            "page": int(page),
            "step": label,
            "text": text,
            "parts": list(step.get("parts") or []),
            "snapshot_id": snapshot_id,
            "page_type": caption.get("page_type", ""),
            "needs_review": bool(caption.get("needs_review", False)),
            "source": "step",
            "model": model,
        })
    return records
