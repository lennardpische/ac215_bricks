"""Move snapshots between the local data folder and the team bucket.

    upload:   $DATA_DIR/raw/<id>/  ->  gs://<bucket>/raw/<id>/, then gs://<bucket>/raw/LATEST
    download: gs://<bucket>/raw/<id>/  ->  $DATA_DIR/raw/<id>/, then $DATA_DIR/raw/LATEST

`download` is how every OTHER container gets its input on a laptop: instead of re-scraping the internet, a
teammate pulls the snapshot the collector already published (`make pull-data`), and their container reads
/data/raw/LATEST exactly as if they had scraped it themselves.

Credentials: google-cloud-storage finds them itself. On a laptop that is the JSON key named by
GOOGLE_APPLICATION_CREDENTIALS (docker-compose mounts ~/secrets read-only at /secrets); on the VM it is the
attached service account, with no key file at all. Nothing secret is read or logged here."""

import base64
import hashlib
import logging
from pathlib import Path

log = logging.getLogger(__name__)

# Always downloaded with a snapshot, whatever --only says: they describe the snapshot itself.
SNAPSHOT_META = ("manifest.json", "collect.log")


def md5_b64(path: Path) -> str:
    """The checksum format GCS reports in blob.md5_hash, so local and remote files can be compared."""
    h = hashlib.md5()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return base64.b64encode(h.digest()).decode()


def open_bucket(bucket_name: str, project: str | None = None):
    from google.cloud import storage  # imported here so scraping works without GCP installed/configured

    return storage.Client(project=project).bucket(bucket_name)


def upload_snapshot(data_dir: Path, snapshot_id: str, bucket) -> int:
    root = Path(data_dir) / "raw" / snapshot_id
    if not (root / "manifest.json").exists():
        raise FileNotFoundError(f"{root}/manifest.json missing; is {snapshot_id} a finished snapshot?")
    sent = skipped = 0
    for path in sorted(p for p in root.rglob("*") if p.is_file() and not p.name.endswith(".part")):
        name = f"raw/{snapshot_id}/{path.relative_to(root).as_posix()}"
        existing = bucket.get_blob(name)  # None if absent; re-running an upload only sends what changed
        if existing is not None and existing.md5_hash == md5_b64(path):
            skipped += 1
            continue
        blob = bucket.blob(name)
        blob.upload_from_filename(str(path), timeout=600)
        sent += 1
        log.info("gcs  up   %s (%.1f MB)", blob.name, path.stat().st_size / 1e6)
    # LATEST last, so a reader of the bucket never points at a half-uploaded snapshot.
    bucket.blob("raw/LATEST").upload_from_string(snapshot_id + "\n", content_type="text/plain")
    log.info("gcs  gs://%s/raw/%s: %d uploaded, %d already there; raw/LATEST -> %s", bucket.name, snapshot_id, sent, skipped, snapshot_id)
    return sent


def remote_latest(bucket) -> str:
    blob = bucket.get_blob("raw/LATEST")
    if blob is None:
        raise FileNotFoundError(f"gs://{bucket.name}/raw/LATEST missing; nobody has run `scrape --upload-gcs` yet")
    return blob.download_as_text().strip()


def download_snapshot(data_dir: Path, bucket, snapshot_id: str | None = None, only: list[str] | None = None) -> str:
    """Pull gs://<bucket>/raw/<id>/ into data_dir/raw/<id>/ and point data_dir/raw/LATEST at it.

    snapshot_id: default is the bucket's raw/LATEST. only: top-level folders to fetch (e.g. ["manuals", "omr"]);
    default everything. Files already present with the same md5 are skipped, so re-running is cheap."""
    snapshot_id = snapshot_id or remote_latest(bucket)
    prefix = f"raw/{snapshot_id}/"
    root = Path(data_dir) / "raw" / snapshot_id
    got = skipped = 0
    blobs = list(bucket.list_blobs(prefix=prefix))
    if not any(b.name == prefix + "manifest.json" for b in blobs):
        raise FileNotFoundError(f"gs://{bucket.name}/{prefix}manifest.json missing; not a finished snapshot")
    for blob in blobs:
        rel = blob.name[len(prefix):]
        if only and rel not in SNAPSHOT_META and rel.split("/", 1)[0] not in only:
            continue
        dest = root / rel
        if dest.exists() and md5_b64(dest) == blob.md5_hash:
            skipped += 1
            continue
        dest.parent.mkdir(parents=True, exist_ok=True)
        tmp = dest.with_name(dest.name + ".part")
        blob.download_to_filename(str(tmp), timeout=600)
        tmp.replace(dest)
        got += 1
        log.info("gcs  down %s (%.1f MB)", rel, dest.stat().st_size / 1e6)
    (Path(data_dir) / "raw" / "LATEST").write_text(snapshot_id + "\n")
    log.info("gcs  gs://%s/%s -> %s: %d downloaded, %d already here; raw/LATEST -> %s", bucket.name, prefix, root, got, skipped, snapshot_id)
    return snapshot_id
