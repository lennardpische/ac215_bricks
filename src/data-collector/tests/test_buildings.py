"""buildings source, offline: outline choice, height fallbacks, local-metre footprint, manifest, failures."""

import json
import math

import fakes
import pytest

from data_collector import buildings, cli
from data_collector.snapshot import sha256_file


@pytest.fixture
def seed(tmp_path):
    path = tmp_path / "buildings.csv"
    path.write_text(fakes.BUILDINGS_CSV)
    return path


def run(tmp_path, monkeypatch, seed, *extra, fail=()):
    made = []

    def fetcher(**_):
        made.append(fakes.BuildingsFetcher(fail=fail))
        return made[-1]

    monkeypatch.setattr(cli, "Fetcher", fetcher)
    data = tmp_path / "data"
    code = cli.main(["--data-dir", str(data), "--delay", "0", "scrape", "--sources", "buildings",
                     "--buildings-list", str(seed), "--snapshot-id", "b1", *extra])
    root = data / "raw" / "b1"
    path = root / "buildings" / "buildings.jsonl"
    recs = {r["key"]: r for r in map(json.loads, path.read_text().splitlines())} if path.exists() else {}
    return code, root, recs, made


def test_scrape_buildings_end_to_end(tmp_path, monkeypatch, seed):
    code, root, recs, made = run(tmp_path, monkeypatch, seed)
    assert code == 0
    assert list(recs) == ["test-tower", "test-hall", "courtyard"], "benchmark first; the missing one skipped"

    t = recs["test-tower"]
    assert t["osm"] == {"type": "way", "id": 11} and t["osm_match"] == "wikidata", "the building, not the site"
    assert t["height_m"] == 200.0 and t["height_source"] == "osm_building_part"
    assert t["levels"] == 40 and t["roof_shape"] == "flat"
    assert t["footprint_area_m2"] == pytest.approx(800, rel=0.01)
    assert t["size_m"] == pytest.approx([40, 20], abs=0.05)
    assert t["orientation_deg"] == pytest.approx(90, abs=0.5), "long axis east-west"
    assert min(p[0] for p in t["footprint_m"]) == 0 and min(p[1] for p in t["footprint_m"]) == 0
    assert len(t["summary"].split()) <= buildings.SUMMARY_WORDS + 1
    assert t["benchmark"] is True and t["wikidata"] == "Q1"
    assert "openstreetmap.org/way/11" in t["sources"][1] and "ODbL" in t["license"]
    for key in ("key", "name", "city", "country", "type", "lat", "lon", "height_m", "levels", "footprint_m",
                "footprint_area_m2", "orientation_deg", "wiki_title", "summary", "osm", "sources", "license"):
        assert key in t, key

    h = recs["test-hall"]
    assert h["osm"]["id"] == 20 and h["osm_match"] == "name"
    assert h["height_m"] == 30.0 and h["height_source"] == "wikipedia_infobox:height" and h["levels"] == 4
    assert h["orientation_deg"] == pytest.approx(0, abs=0.5) or h["orientation_deg"] == pytest.approx(180, abs=0.5)

    c = recs["courtyard"]
    assert c["osm"] == {"type": "relation", "id": 30} and c["osm_match"] == "contains"
    assert c["height_m"] == 7.0 and c["height_source"] == "osm_levels"
    assert c["footprint_area_m2"] == pytest.approx(2500 - 400, rel=0.01) and len(c["holes_m"]) == 1
    assert c["summary"] == "" and c["sources"] == ["https://www.openstreetmap.org/relation/30"]

    overpass = made[-1]  # created after the main and Wikipedia clients
    assert all("overpass-api.de" in u for u in overpass.calls) and len(overpass.calls) == 3

    m = json.loads((root / "manifest.json").read_text())
    src = m["sources"]["buildings"]
    assert src["status"] == "ok" and src["records"] == 3 and src["requested"] == 4
    assert [f["key"] for f in src["failures"]] == ["missing"]
    assert src["coverage"]["with_footprint"] == 3 and src["coverage"]["with_height"] == 3
    assert "CC BY-SA" in src["license"] and "ODbL" in src["license"]
    paths = {f["path"] for f in m["files"]}
    assert {"buildings/buildings.jsonl", "buildings/osm/test-tower.json", "buildings/wikipedia/test-hall.wikitext.json"} <= paths
    for f in m["files"]:
        assert sha256_file(root / f["path"]) == f["sha256"], f["path"]
    assert (tmp_path / "data" / "raw" / "LATEST").read_text().strip() == "b1"


def test_subset_and_limit(tmp_path, monkeypatch, seed):
    _, _, recs, _ = run(tmp_path, monkeypatch, seed, "--subset", "rest", "--limit", "1")
    assert list(recs) == ["test-hall"]


def test_only_keys(tmp_path, monkeypatch, seed):
    _, _, recs, _ = run(tmp_path, monkeypatch, seed, "--only", "courtyard")
    assert list(recs) == ["courtyard"]


def test_overpass_down_skips_building_not_run(tmp_path, monkeypatch, seed):
    code, _, recs, _ = run(tmp_path, monkeypatch, seed, fail=[f"{fakes.TOWER[0]:.6f}"])
    assert code == 0 and "test-tower" not in recs and "test-hall" in recs


def test_all_buildings_failing_fails_the_source(tmp_path, monkeypatch, seed):
    code, root, recs, _ = run(tmp_path, monkeypatch, seed, fail=["overpass-api.de"])
    assert code == 1 and recs == {}
    assert json.loads((root / "manifest.json").read_text())["sources"]["buildings"]["status"] == "failed"
    assert not (tmp_path / "data" / "raw" / "LATEST").exists()


@pytest.mark.parametrize("text, metres", [
    ("443.2", 443.2), ("381 m", 381), ("1250 ft", 381), ("12'6\"", 3.81), ("40;55", 55), ("tall", None), (None, None),
])
def test_parse_height(text, metres):
    got = buildings.parse_height(text)
    assert (got is None and metres is None) or got == pytest.approx(metres, abs=0.01)


def test_infobox_height():
    wt = "{{Infobox skyscraper\n| architectural = {{convert|828|m|ft|0|abbr=on}}\n| roof = 739 m\n| floor_count = 163<ref>a</ref>\n}}"
    assert buildings.infobox_height(wt) == (828.0, 163, "architectural")
    assert buildings.infobox_height("| height = 555 ft 5 in")[0] == pytest.approx(169.2, abs=0.1), "feet only"
    assert buildings.infobox_height("no infobox") == (None, None, None)


def test_footprint_rotated_rectangle():
    lat, lon = 40.0, -74.0
    a = math.radians(30)  # long axis 30 deg east of north
    ring = []
    for x, z in [(-10, -50), (10, -50), (10, 50), (-10, 50), (-10, -50)]:
        e, n = x * math.cos(a) + z * math.sin(a), -x * math.sin(a) + z * math.cos(a)
        ring.append((lat + n * fakes.M_LAT, lon + e * fakes.m_lon(lat)))
    fp = buildings.footprint(ring)
    assert fp["footprint_area_m2"] == pytest.approx(2000, rel=0.005)
    assert fp["orientation_deg"] == pytest.approx(30, abs=0.5)
    assert fp["elongation"] == pytest.approx(5, rel=0.01)
    assert min(p[0] for p in fp["footprint_m"]) == 0 and min(p[1] for p in fp["footprint_m"]) == 0


def test_assemble_rings_reverses_segments():
    a, b, c, d = (0, 0), (0, 1), (1, 1), (1, 0)
    rings = buildings.assemble_rings([[a, b], [d, c], [c, b], [d, a]])
    assert len(rings) == 1 and rings[0][0] == rings[0][-1] and len(rings[0]) == 5


def test_trim_words_and_list_checks(tmp_path):
    assert buildings.trim_words("One two. " * 60).endswith(".")
    assert len(buildings.trim_words("w " * 200).split()) == buildings.SUMMARY_WORDS + 1
    bad = tmp_path / "bad.csv"
    bad.write_text("key,name,type\na,A,tower\na,B,tower\n")
    with pytest.raises(ValueError, match="duplicate"):
        buildings.load_list(bad)
    bad.write_text("key,name,type\na,A,bridge\n")
    with pytest.raises(ValueError, match="unknown building types"):
        buildings.load_list(bad)


def test_shipped_seed_list():
    rows = buildings.load_list(buildings.DEFAULT_LIST)
    assert len(rows) >= 300
    bench = [r for r in rows if r["benchmark"]]
    assert len(bench) == 50 and len({r["type"] for r in bench}) == len(buildings.TYPES)
    assert {"cctv", "citic", "willis", "esb", "burj", "petronas", "shanghai", "taipei", "washington", "giza", "arc",
            "patneff"} <= {r["key"] for r in bench}, "the 12 Milestone 1 landmarks"
    assert sum(1 for r in rows if r.get("university")) >= 40


def test_far_unnamed_neighbour_is_not_a_footprint():
    lat, lon = fakes.TOWER
    near = {"type": "way", "id": 1, "tags": {"building": "yes"}, "geometry": fakes.rect(lat, lon, 4, 4, dx=8)}
    far = {"type": "way", "id": 2, "tags": {"building": "yes"}, "geometry": fakes.rect(lat, lon, 4, 4, dx=30)}
    row = {"name": "Statue", "type": "monument", "wiki_title": "Statue"}
    assert buildings.choose_outline([far], lat, lon, row, None, 80) is None
    assert buildings.choose_outline([near, far], lat, lon, row, None, 80)["el"]["id"] == 1
