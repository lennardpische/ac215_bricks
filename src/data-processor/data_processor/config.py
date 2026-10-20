"""Where the raw data is.

Mirrors the layout data-collector publishes, so this container never guesses at paths:
/data/raw/LATEST -> snapshot id; /data/raw/<id>/manifest.json lists every file with its
source and set_num. See src/data-collector/README.md.
"""

import csv
import json
import os
from pathlib import Path

# Returns the path to the data directory after we pull it from the GCP bucket.
def data_dir() -> Path:
    """/data in the container, ./data when running locally (DATA_DIR=./data)."""
    return Path(os.environ.get("DATA_DIR", "/data"))

# Returns the information found within LATEST.
def snapshot_id(root: Path | None = None) -> str:
    """The snapshot data-collector last published.

    Recorded in every chunk we write, so a retrieved result traces back to an exact
    data version -- the point of the pointer file rather than a date comparison.
    """
    raw = (root or data_dir()) / "raw"
    latest = raw / "LATEST"
    if not latest.exists():
        raise FileNotFoundError(f"{latest} missing -- run `make pull-data` first")
    return latest.read_text().strip()

# Returns the path to the snapshot directory for a given snapshot id.
def snapshot_dir(root: Path | None = None, snap: str | None = None) -> Path:
    root = root or data_dir()
    return root / "raw" / (snap or snapshot_id(root))

# Returns the contents of the manifest.json file for a given snapshot id.
def manifest(root: Path | None = None, snap: str | None = None) -> dict:
    return json.loads((snapshot_dir(root, snap) / "manifest.json").read_text())

# Returns a list of every instruction PDF in the snapshot, newest-first by set number.
def booklets(root: Path | None = None, snap: str | None = None) -> list[dict]:
    """Every instruction PDF in the snapshot, newest-first by set number.

    Read from the manifest rather than globbing: the manifest is the record of what was
    fetched and from where, and globbing would silently pick up anything else on disk.
    """
    snapshot = snapshot_dir(root, snap)
    files = manifest(root, snap)["files"]
    out = []
    for f in files:
        if f.get("source") != "manuals":
            continue
        out.append({
            "set_num": f["set_num"],
            "booklet": f.get("booklet", 1),
            "of": f.get("of", 1),
            "path": snapshot / f["path"],
        })
    return sorted(out, key=lambda b: (b["set_num"], b["booklet"]))

# Returns a mapping from set number to its corresponding name, year, and number of parts.
def set_names(root: Path | None = None, snap: str | None = None) -> dict[str, dict]:
    """set_num -> {name, year, num_parts} from the Rebrickable theme extract.

    Chunk metadata carries the building's real name so retrieval output reads
    "Fallingwater, page 52" rather than "21005-1, page 52".
    """
    path = snapshot_dir(root, snap) / "rebrickable" / "theme-252" / "sets.csv"
    if not path.exists():
        return {}
    with path.open() as fh:
        return {
            row["set_num"]: {
                "name": row["name"],
                "year": int(row["year"]),
                "num_parts": int(row["num_parts"]),
            }
            for row in csv.DictReader(fh)
        }


# Returns the path this container writes to, namespaced by snapshot id.
def processed_dir(root: Path | None = None, snap: str | None = None) -> Path:
    """Where this container's outputs go, namespaced by snapshot.

    Keyed by snapshot id so captions from two different scrapes never mix, and so a
    result can always be traced back to the data version it came from.
    """
    root = root or data_dir()
    return root / "processed" / (snap or snapshot_id(root))


# Returns the path to chunks.jsonl for a given snapshot.
def chunks_path(root: Path | None = None, snap: str | None = None) -> Path:
    return processed_dir(root, snap) / "chunks.jsonl"


# Returns the path to pages.jsonl, the per-page run log, for a given snapshot.
def pages_path(root: Path | None = None, snap: str | None = None) -> Path:
    return processed_dir(root, snap) / "pages.jsonl"
