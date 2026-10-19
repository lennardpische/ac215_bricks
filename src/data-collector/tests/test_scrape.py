"""End-to-end `scrape` against the offline FakeFetcher: folder layout, manifest, LATEST, and failure handling."""

import csv
import json

import fakes
import pytest

from data_collector import cli
from data_collector.snapshot import sha256_file


@pytest.fixture
def index(tmp_path):
    path = tmp_path / "omr_index.csv"
    path.write_text(
        "set_num,name,page_id,model_id,file,url\n"
        "21058-1,Great Pyramid of Giza,4515,77,21058-1.mpd,https://library.ldraw.org/media/omr_models/77/21058-1.mpd\n"
    )
    return path


def scrape(tmp_path, monkeypatch, index, *extra, fail=()):
    monkeypatch.setattr(cli, "Fetcher", lambda **_: fakes.FakeFetcher(fail=fail))
    data = tmp_path / "data"
    code = cli.main(["--data-dir", str(data), "scrape", "--snapshot-id", "t1", "--omr-index", str(index), *extra])
    return code, data / "raw" / "t1", data / "raw" / "LATEST"


def test_scrape_writes_snapshot_manifest_and_latest(tmp_path, monkeypatch, index):
    code, root, latest = scrape(tmp_path, monkeypatch, index)
    assert code == 0
    assert latest.read_text().strip() == "t1"

    sets = list(csv.DictReader((root / "rebrickable/theme-252/sets.csv").open()))
    assert [s["set_num"] for s in sets] == ["21058-1", "21042-1", "21028-1"]
    parts = list(csv.DictReader((root / "rebrickable/theme-252/inventory_parts.csv").open()))
    assert {(p["set_num"], p["part_num"]) for p in parts} == {("21058-1", "3001"), ("21042-1", "3003")}, "newest inventory only"

    assert (root / "omr/21058-1/21058-1.mpd").read_text() == fakes.MPD
    assert sorted(p.name for p in (root / "manuals/21058-1").iterdir()) == ["booklet-1.pdf", "booklet-2.pdf"], "no extra-info leaflet"

    m = json.loads((root / "manifest.json").read_text())
    assert m["snapshot_id"] == "t1" and m["file_count"] == len(m["files"])
    assert {s: v["status"] for s, v in m["sources"].items()} == {"rebrickable": "ok", "omr": "ok", "manuals": "ok"}
    assert m["sources"]["manuals"]["no_instructions"] == ["21042-1", "21028-1"]
    for f in m["files"]:
        assert sha256_file(root / f["path"]) == f["sha256"], f["path"]
    assert "raw/LATEST -> t1" in (root / "collect.log").read_text()


def test_limit_caps_sets(tmp_path, monkeypatch, index):
    code, root, _ = scrape(tmp_path, monkeypatch, index, "--limit", "0")
    assert code == 0
    assert not (root / "omr").exists() and not (root / "manuals").exists()


def test_failed_source_exits_nonzero_and_keeps_latest(tmp_path, monkeypatch, index):
    code, root, latest = scrape(tmp_path, monkeypatch, index, fail=["cdn.rebrickable.com"])
    assert code == 1
    assert not latest.exists(), "a broken snapshot must not become LATEST"
    m = json.loads((root / "manifest.json").read_text())
    assert m["sources"]["rebrickable"]["status"] == "failed"


def test_one_bad_manual_is_skipped_not_fatal(tmp_path, monkeypatch, index):
    code, root, _ = scrape(tmp_path, monkeypatch, index, "--sources", "manuals", "--sets", "21058-1", fail=["222.pdf"])
    assert code == 0
    assert [p.name for p in (root / "manuals/21058-1").iterdir()] == ["booklet-1.pdf"]


def test_explicit_sets_without_rebrickable(tmp_path, monkeypatch, index):
    code, root, _ = scrape(tmp_path, monkeypatch, index, "--sources", "omr", "--sets", "21058-1")
    assert code == 0 and (root / "omr/21058-1/21058-1.mpd").exists() and not (root / "rebrickable").exists()


@pytest.mark.parametrize("args, message", [
    (["scrape", "--sources", "nope"], "unknown source"),
    (["scrape", "--sources", "omr"], "need a set list"),
    (["scrape", "--upload-gcs", "--bucket", ""], "--upload-gcs needs"),
])
def test_bad_arguments_explain_themselves(tmp_path, args, message):
    with pytest.raises(SystemExit) as e:
        cli.main(["--data-dir", str(tmp_path), *args])
    assert message in str(e.value)


def test_no_command_is_an_error():
    with pytest.raises(SystemExit) as e:
        cli.main([])
    assert e.value.code != 0
