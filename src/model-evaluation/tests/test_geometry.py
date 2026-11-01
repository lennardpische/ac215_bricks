"""IoU, rasterisation, scale and height on hand-made inputs (no compiler)."""

import math

import pytest

from model_evaluation import geometry as G


def square_cells(n, x0=0, z0=0):
    return {(x0 + i, z0 + j) for i in range(n) for j in range(n)}


def test_iou_known_squares():
    a, b = square_cells(10), square_cells(10, 5, 0)  # half overlap: 50 / 150
    assert G.iou(a, b) == pytest.approx(50 / 150)
    assert G.iou(a, a) == 1.0 and G.iou(a, square_cells(3, 20, 20)) == 0.0


def test_rasterise_square_counts_cells():
    cells = G.rasterise([__import__("numpy").array([[0, 0], [10, 0], [10, 10], [0, 10]], float)], 1.0)
    assert len(cells) == 100


def test_footprint_iou_perfect_match_any_position():
    # 20 m square at 2 m per stud = 10 x 10 studs, model placed anywhere on the grid
    fp = [[0, 0], [20, 0], [20, 20], [0, 20]]
    r = G.footprint_iou(square_cells(10, 7, 3), fp, 2.0)
    assert r["iou"] == pytest.approx(1.0)


def test_footprint_iou_best_rotation_for_rectangles():
    fp = [[0, 0], [40, 0], [40, 10], [0, 10]]           # 40 x 10 m along x
    model = {(i, j) for i in range(10) for j in range(40)}  # 10 x 40 studs along z at 1 m/stud
    r = G.footprint_iou(model, fp, 1.0)
    assert r["iou"] == pytest.approx(1.0) and r["rotation_deg"] in (90, 270)


def test_footprint_iou_half_size_square():
    fp = [[0, 0], [10, 0], [10, 10], [0, 10]]           # 100 cells vs a 5x5 model -> 25 / 100
    r = G.footprint_iou(square_cells(5), fp, 1.0)
    assert r["iou"] == pytest.approx(0.25)


def test_multipolygon_footprint():
    two = [[[0, 0], [4, 0], [4, 4], [0, 4]], [[10, 0], [14, 0], [14, 4], [10, 4]]]
    assert len(G.as_polygons(two)) == 2
    model = square_cells(4) | square_cells(4, 10, 0)
    assert G.footprint_iou(model, two, 1.0)["iou"] == pytest.approx(1.0)


def test_meters_per_stud_sources():
    assert G.meters_per_stud({"options": {"metersPerStud": 2.5}}) == 2.5
    assert G.meters_per_stud({"options": {"scale": "1:500"}}) == pytest.approx(4.0)  # 500 * 8 mm
    assert G.meters_per_stud({"bricks": []}) is None


def test_height_from_top_plate_and_scale():
    # three bricks stacked (h=3 plates each) + a plate on top = 10 plates; 10 * 0.4 * 2 m = 8 m
    bricks = [{"x": 0, "z": 0, "y": 3 * i, "w": 2, "d": 2, "h": 3} for i in range(3)] + [{"x": 0, "z": 0, "y": 9, "w": 2, "d": 2, "h": 1}]
    g = G.model_geometry({"options": {"metersPerStud": 2.0}, "bounds": {"width": 4, "depth": 4}, "bricks": bricks})
    assert g["height_m"] == pytest.approx(8.0)
    assert g["ground_cells"] == square_cells(2) and g["slab_plates"] == 0


def test_ground_slab_is_excluded():
    slab = [{"x": 0, "z": 0, "y": 0, "w": 6, "d": 6, "h": 1}]
    tower = [{"x": 2, "z": 2, "y": 1 + 3 * i, "w": 2, "d": 2, "h": 3} for i in range(5)]
    g = G.model_geometry({"options": {"metersPerStud": 1.0}, "bounds": {"width": 6, "depth": 6}, "bricks": slab + tower})
    assert g["slab_plates"] == 1
    assert g["height_m"] == pytest.approx(15 * 0.4)
    assert g["ground_cells"] == square_cells(2, 2, 2)
    assert g["ground_area_m2"] == pytest.approx(4.0)


def test_polygon_area():
    import numpy as np
    assert G.polygon_area(np.array([[0, 0], [3, 0], [3, 2], [0, 2]], float)) == pytest.approx(6)
    circ = np.array([[math.cos(t), math.sin(t)] for t in np.linspace(0, 2 * math.pi, 200, endpoint=False)])
    assert G.polygon_area(circ) == pytest.approx(math.pi, rel=1e-3)
