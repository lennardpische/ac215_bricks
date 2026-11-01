"""A snapshot is one scrape run: /data/raw/<snapshot-id>/ plus manifest.json listing every file with its source
URL, sha256, size and license. /data/raw/LATEST holds the newest complete snapshot id, so downstream containers
(data-processor) read the same version the collector last finished, and record that id in their own outputs.

This is the Milestone 2 data versioning: immutable folders named by id, content hashes, and a pointer file. A
plain text file, not a symlink, because symlinks do not survive a GCS bucket."""

import hashlib
import json
import os
import platform
from datetime import datetime, timezone
from pathlib import Path

COLLECTOR = "brickedup-data-collector 0.1.0"

LICENSES = {
    "rebrickable": "Rebrickable database downloads (rebrickable.com/downloads); credited to Rebrickable, terms at rebrickable.com/terms",
    "ldraw-parts": "LDraw Parts Library, CC BY 2.0 (credit 'The LDraw Parts Library')",
    "omr": "LDraw Official Model Repository; each file's header names its author. Course research use only",
    "buildings": "Wikipedia text CC BY-SA 4.0 (credit the article); OpenStreetMap data (c) OpenStreetMap contributors, ODbL 1.0",
    "manuals": "LEGO building instructions, (c) The LEGO Group. Course research use only, never redistributed",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def new_snapshot_id(now: datetime | None = None) -> str:
    return (now or datetime.now(timezone.utc)).strftime("%Y%m%d-%H%M%S")


class Snapshot:
    def __init__(self, data_dir: Path, snapshot_id: str, args: dict | None = None):
        self.data_dir = Path(data_dir)
        self.id = snapshot_id
        self.root = self.data_dir / "raw" / snapshot_id
        self.root.mkdir(parents=True, exist_ok=True)
        self.files: list[dict] = []
        self.sources: dict[str, dict] = {}
        self.started = datetime.now(timezone.utc).isoformat(timespec="seconds")
        self.args = args or {}

    def add(self, path: Path, source: str, url: str, size: int, sha256: str, **extra) -> None:
        self.files.append({
            "path": str(Path(path).relative_to(self.root)),
            "source": source,
            "url": url,
            "bytes": size,
            "sha256": sha256,
            **extra,
        })

    def source_done(self, source: str, status: str, **info) -> None:
        self.sources[source] = {"status": status, "license": LICENSES.get(source, ""), **info}

    def write_manifest(self) -> Path:
        manifest = {
            "snapshot_id": self.id,
            "collector": COLLECTOR,
            "started": self.started,
            "finished": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "host": platform.node() or os.environ.get("HOSTNAME", ""),
            "args": self.args,
            "sources": self.sources,
            "file_count": len(self.files),
            "total_bytes": sum(f["bytes"] for f in self.files),
            "files": sorted(self.files, key=lambda f: f["path"]),
        }
        path = self.root / "manifest.json"
        path.write_text(json.dumps(manifest, indent=2) + "\n")
        return path

    def mark_latest(self) -> None:
        (self.data_dir / "raw" / "LATEST").write_text(self.id + "\n")
