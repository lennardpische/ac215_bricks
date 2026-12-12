import json

from generator import spec as S


def test_slug():
    assert S.slug("Lowell House") == "lowell-house"
    assert S.slug("  Château  d'Eau!! ") == "ch-teau-d-eau"
    assert S.slug("???") == "building"


def test_resolve_order(tmp_path, obelisk):
    spec_file, _ = obelisk
    s = S.resolve("Anything", spec_file)
    assert s["key"] == "obelisk" and s["height_m"] == 169.3
    fake = S.FakeSpecSource({"lowell house": {"name": "Lowell House", "height_m": 50}})
    assert S.resolve("Lowell House", None, [fake])["spec_source"] == "FakeSpecSource"
    s = S.resolve("Nowhere Hall", None, [fake])
    assert s["spec_source"] == "name-only" and s["key"] == "nowhere-hall"


def test_dataset_source(tmp_path):
    snap = tmp_path / "raw" / "2026-11-01"
    (snap / "buildings").mkdir(parents=True)
    (tmp_path / "raw" / "LATEST").write_text("2026-11-01\n")
    rows = [{"key": "lowell", "name": "Lowell House", "height_m": 48}, {"key": "esb", "name": "Empire State Building"}]
    (snap / "buildings" / "buildings.jsonl").write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    src = S.DatasetSpecSource.default(tmp_path)
    assert src.lookup("lowell house")["height_m"] == 48
    assert src.lookup("esb")["name"] == "Empire State Building"
    assert src.lookup("Nope") is None
    assert S.DatasetSpecSource(tmp_path / "missing.jsonl").lookup("x") is None


def test_describe_and_bbox(obelisk):
    s = S.resolve("x", obelisk[0])
    text = S.describe(s)
    assert "height (m): 169.3" in text and "16.8 x 16.8" not in text and "17 x 17 m" in text
    assert S.footprint_bbox(s) == (16.8, 16.8)


def test_local_metres_origin_at_min_corner():
    pts = S.local_metres([(42.0, -71.0), (42.0, -70.999), (42.001, -70.999), (42.001, -71.0)])
    assert min(p[0] for p in pts) == 0 and min(p[1] for p in pts) == 0
    assert 80 < max(p[0] for p in pts) < 85 and 105 < max(p[1] for p in pts) < 115


def test_online_lookup_keeps_the_place_when_overpass_times_out():
    import httpx

    class Resp:
        def __init__(self, code, body):
            self.status_code, self._body = code, body

        def json(self):
            return self._body

    class Http:
        def get(self, url, params=None):
            if "wikipedia" in url:
                return Resp(404, {})
            return Resp(200, [{"lat": "42.368", "lon": "-71.115", "osm_type": "way", "osm_id": 1, "extratags": {}}])

        def post(self, url, data=None):
            raise httpx.ReadTimeout("Overpass at capacity")

    s = S.OnlineSpecSource(http=Http()).lookup("Mather House Cambridge")
    assert s["sources"] == ["osm"] and s["lat"] == 42.368 and "footprint_m" not in s and "lookup_error" not in s


def _nominatim_only(hit):
    import httpx

    class Resp:
        def __init__(self, code, body):
            self.status_code, self._body = code, body

        def json(self):
            return self._body

    class Http:
        def get(self, url, params=None):
            return Resp(404, {}) if "wikipedia" in url else Resp(200, [hit])

        def post(self, url, data=None):
            raise httpx.ReadTimeout("Overpass at capacity")

    return S.OnlineSpecSource(http=Http())


MATHER = {"lat": "42.3684", "lon": "-71.1156", "osm_type": "way", "osm_id": 29681544, "extratags": {},
          "boundingbox": ["42.3679", "42.3690", "-71.1163", "-71.1149"]}


def test_overpass_down_falls_back_to_the_bounding_box_and_a_default_height():
    s = _nominatim_only(MATHER).lookup("Mather House Cambridge")
    w, d = S.footprint_bbox(s)
    assert s["footprint_source"] == "osm-bbox" and 100 < w < 130 and 110 < d < 135   # ~115 m x ~122 m
    assert s["height_m"] == S.DEFAULT_HEIGHT_M and s["height_source"] == "default"


def test_height_comes_from_the_levels_tag_when_there_is_no_height_tag():
    s = _nominatim_only({**MATHER, "extratags": {"building:levels": "6"}}).lookup("Mather House Cambridge")
    assert s["height_m"] == 19.2 and s["height_source"] == "osm-levels"
    s = _nominatim_only({**MATHER, "extratags": {"height": "63 m"}}).lookup("Mather House Cambridge")
    assert s["height_m"] == 63 and "height_source" not in s


def test_no_footprint_from_a_point_or_a_whole_campus():
    point = {**MATHER, "osm_type": "node", "boundingbox": ["42.3684", "42.3684", "-71.1156", "-71.1156"]}
    campus = {**MATHER, "boundingbox": ["42.36", "42.38", "-71.13", "-71.10"]}
    for hit in (point, campus):
        s = _nominatim_only(hit).lookup("x")
        assert "footprint_m" not in s and "height_m" not in s
    assert S.bbox_footprint(None) is None and S.bbox_footprint(["a", "b"]) is None
