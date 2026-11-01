"""Scale-invariant metrics (shape IoU, aspect ratio), studio model.json, weak/1000 and engine-aware compare."""

import json

import pytest

from model_evaluation import geometry as G
from model_evaluation.compare import compare
from model_evaluation.evaluate import aggregate, building_metrics


def cells(w, d, x0=0, z0=0):
    return {(x0 + i, z0 + j) for i in range(w) for j in range(d)}


def test_shape_iou_ignores_size():
    # a 100 m square spec against a 10-stud square model: same shape at any scale
    assert G.shape_iou(cells(10, 10, 3, 4), [[0, 0], [100, 0], [100, 100], [0, 100]])["iou"] == pytest.approx(1.0)
    assert G.shape_iou(cells(40, 40), [[0, 0], [7, 0], [7, 7], [0, 7]])["iou"] == pytest.approx(1.0)


def test_shape_iou_rotation_and_wrong_shape():
    r = G.shape_iou(cells(5, 20), [[0, 0], [80, 0], [80, 20], [0, 20]])  # 4:1 spec along x, model along z
    assert r["iou"] == pytest.approx(1.0) and r["rotation_deg"] in (90, 270)
    # a square model vs a 4:1 spec: uniform scale cannot stretch it, so it must lose
    sq = G.shape_iou(cells(10, 10), [[0, 0], [80, 0], [80, 20], [0, 20]])["iou"]
    assert sq < 0.6


def test_spec_aspect_and_model_aspect():
    assert G.spec_aspect(100, [[0, 0], [50, 0], [50, 20], [0, 20]]) == pytest.approx(2.0)
    # 10x4 stud block, 50 plates tall = 20 studs -> aspect 20 / 10 = 2
    m = {"options": {"metersPerStud": 5.0}, "bounds": {"width": 12, "depth": 6},
         "bricks": [{"x": 0, "z": 0, "y": p, "w": 10, "d": 4, "h": 1} for p in range(50)]}
    g = G.model_geometry(m)
    assert g["aspect"] == pytest.approx(2.0) and g["long_side_studs"] == 10
    assert g["height_m"] == pytest.approx(100.0)


def studio_model(description="A test tower at 1 stud = 2 m."):
    parts = [{"t": "plate 6x12", "c": "darkgray", "x0": 0, "z0": 0, "y": 0, "r": 0, "rw": 12, "rd": 6}]  # baseplate-ish
    parts += [{"t": "brick 2x4", "c": "tan" if i % 2 else "white", "x0": 4, "z0": 1, "y": 1 + 3 * i, "r": 1, "rw": 2, "rd": 4} for i in range(10)]
    parts += [{"t": "figure", "c": "red", "x0": 0, "z0": 0, "y": 1, "r": 0, "rw": 1, "rd": 1}]  # setting: ignored
    parts += [{"t": "round brick 1x1", "c": "reddishbrown", "x0": 10, "z0": 4, "y": 1, "rw": 1, "rd": 1, "tag": "trunk0"}]
    return {"engine": "studio", "key": "t", "name": "Test tower", "description": description, "parts": parts,
            "bounds": {"minX": 0, "minZ": 0, "maxX": 12, "maxZ": 6, "maxY": 31}}


def test_studio_model_geometry():
    g = G.model_geometry(studio_model())
    assert g["scale_source"] == "stated" and g["meters_per_stud"] == 2.0
    assert g["ground_plate"] == 1.0 and g["height_plates"] == pytest.approx(30)  # 10 bricks on a 1-plate base
    assert g["building_cells"] == cells(2, 4, 4, 1)  # figure and tree trunk are setting
    assert g["height_m"] == pytest.approx(30 * 0.4 * 2.0)
    assert G.colours(studio_model()) == 5
    assert G.scale_of(studio_model(description="no scale here"))[0] is None


def test_studio_row_has_no_piece_target_and_weak_rate():
    spec = {"key": "t", "name": "T", "height_m": 24.0, "footprint_m": [[0, 0], [4, 0], [4, 8], [0, 8]], "aliases": []}
    v = {"valid": True, "score": 90, "collisions": 0, "floating": 0, "disconnected": 0, "weak": 3, "pieces": 12}
    r = building_metrics("t", studio_model(), v, spec, 1500, "studio")
    assert r["target"] is None and r["piece_error_pct"] is None and r["pieces"] == 12
    assert r["weak_per_1000"] == pytest.approx(250.0)
    assert r["shape_iou"] == pytest.approx(1.0)
    assert r["height_error_pct"] == pytest.approx(0.0)  # 24 m at the stated 2 m/stud
    assert r["aspect_error_pct"] == pytest.approx(0.0)  # 12 studs / 4 = 3 vs 24 m / 8 m = 3
    assert r["footprint_iou"] is None  # true-scale ground IoU is massing only
    noscale = building_metrics("t", studio_model("no scale"), v, spec, 1500, "studio")
    assert noscale["height_error_pct"] is None and noscale["shape_iou"] == pytest.approx(1.0)
    a = aggregate([r, noscale])
    assert a["mean_abs_piece_error_pct"] is None and a["n_with_scale"] == 1 and a["mean_weak_per_1000"] == pytest.approx(250)


def test_compare_marks_score_engine_specific(tmp_path):
    def rep(d, engine, score):
        d.mkdir()
        row = {"key": "t", "valid": True, "score": score, "pieces": 100, "weak_per_1000": 1.0, "shape_iou": 0.8,
               "aspect_error_pct": 5.0, "abs_aspect_error_pct": 5.0, "height_error_pct": None, "abs_height_error_pct": None}
        agg = aggregate([dict(row, compiled=True, has_spec=True, colours=3, collisions=0, floating=0, weak=0,
                              piece_error_pct=None, footprint_iou=None)])
        (d / "metrics.json").write_text(json.dumps({"meta": {"label": engine, "engine": engine, "target": 1500}, "aggregate": agg, "per_building": [row]}))
        return str(d)
    compare([rep(tmp_path / "a", "massing", 92), rep(tmp_path / "b", "studio", 88)], str(tmp_path / "c"))
    md = (tmp_path / "c" / "compare.md").read_text()
    assert "not comparable (engine-specific)" in md and "**Engines differ**" in md
    assert (tmp_path / "c" / "compare_shape_iou.png").exists()


def test_hero_cells_drop_low_neighbours_keep_twin_towers():
    hm = {}
    for c in cells(3, 3, 0, 0):
        hm[c] = 100.0       # tower one
    for c in cells(3, 3, 6, 0):
        hm[c] = 95.0        # tower two (separate mass, nearly as tall): kept
    for c in cells(3, 3, 20, 20):
        hm[c] = 30.0        # neighbour block above the threshold but under half the height: dropped
    for c in cells(30, 30, -5, -5):
        hm.setdefault(c, 1.0)  # baseplate
    got = G.hero_cells(hm, 1.0, 99.0)
    assert got == cells(3, 3, 0, 0) | cells(3, 3, 6, 0)
