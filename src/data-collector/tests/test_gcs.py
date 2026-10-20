"""upload/download round trip against an in-memory bucket (no GCP needed)."""

import base64
import hashlib

import pytest

from data_collector import gcs


class Blob:
    def __init__(self, bucket, name):
        self.bucket, self.name = bucket, name

    @property
    def md5_hash(self):
        return base64.b64encode(hashlib.md5(self.bucket.store[self.name]).digest()).decode()

    def upload_from_filename(self, path, timeout=None):
        self.bucket.store[self.name] = open(path, "rb").read()

    def upload_from_string(self, text, content_type=None):
        self.bucket.store[self.name] = text.encode()

    def download_to_filename(self, path, timeout=None):
        open(path, "wb").write(self.bucket.store[self.name])

    def download_as_text(self):
        return self.bucket.store[self.name].decode()


class Bucket:
    name = "test-bucket"

    def __init__(self):
        self.store: dict[str, bytes] = {}

    def blob(self, name):
        return Blob(self, name)

    def get_blob(self, name):
        return Blob(self, name) if name in self.store else None

    def list_blobs(self, prefix=""):
        return [Blob(self, n) for n in sorted(self.store) if n.startswith(prefix)]


def make_snapshot(data_dir, sid="s1"):
    root = data_dir / "raw" / sid
    for rel, body in {"manifest.json": "{}", "collect.log": "log", "manuals/21058-1/booklet-1.pdf": "%PDF",
                      "omr/21058-1/21058-1.mpd": "0 FILE", "rebrickable/sets.csv.gz": "gz"}.items():
        (root / rel).parent.mkdir(parents=True, exist_ok=True)
        (root / rel).write_text(body)
    return root


def test_upload_then_download_reproduces_snapshot(tmp_path):
    bucket = Bucket()
    src = make_snapshot(tmp_path / "laptop-a")
    assert gcs.upload_snapshot(tmp_path / "laptop-a", "s1", bucket) == 5
    assert bucket.store["raw/LATEST"] == b"s1\n"
    assert gcs.upload_snapshot(tmp_path / "laptop-a", "s1", bucket) == 0, "unchanged files are not re-sent"

    b_dir = tmp_path / "laptop-b"
    assert gcs.download_snapshot(b_dir, bucket) == "s1", "defaults to the bucket's LATEST"
    assert (b_dir / "raw" / "LATEST").read_text() == "s1\n"
    for f in src.rglob("*"):
        if f.is_file():
            assert (b_dir / "raw" / "s1" / f.relative_to(src)).read_text() == f.read_text()


def test_download_only_some_folders_keeps_manifest(tmp_path):
    bucket = Bucket()
    make_snapshot(tmp_path / "a")
    gcs.upload_snapshot(tmp_path / "a", "s1", bucket)
    gcs.download_snapshot(tmp_path / "b", bucket, only=["manuals"])
    root = tmp_path / "b" / "raw" / "s1"
    assert (root / "manuals/21058-1/booklet-1.pdf").exists() and (root / "manifest.json").exists()
    assert not (root / "omr").exists() and not (root / "rebrickable").exists()


def test_download_from_empty_bucket_says_what_to_do(tmp_path):
    with pytest.raises(FileNotFoundError, match="scrape --upload-gcs"):
        gcs.download_snapshot(tmp_path, Bucket())
