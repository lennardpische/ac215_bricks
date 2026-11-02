"""BrickSpec v1 (docs/milestone3/structured/SPEC.md): js/spec.js expands {name, height_m, footprint_m, spec} into a
massing program; `compiler pipeline --spec-input FILE.json` compiles it like any other program.

Every valid case must compile valid, be non-empty, and match its input footprint: shape IoU >= 0.9, computed here
with an exact raster IoU (the expander records where it put the footprint, so the polygon is rasterised on the
model's own stud grid, no fitting needed)."""

import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[1] / "js" / "examples" / "esb.spec.json"


def run(tmp_path, *args):
    return subprocess.run([sys.executable, "-m", "compiler.cli", "--data-dir", str(tmp_path), *args], capture_output=True, text=True)


def in_poly(px, pz, poly):
    c = False
    j = len(poly) - 1
    for i in range(len(poly)):
        (xi, zi), (xj, zj) = poly[i], poly[j]
        if (zi > pz) != (zj > pz) and px < (xj - xi) * (pz - zi) / (zj - zi) + xi:
            c = not c
        j = i
    return c


def compile_spec(tmp_path, name, spec, footprint, height, target=500, version=None, expect_ok=True):
    f = tmp_path / f"{name}.spec.json"
    f.write_text(json.dumps({"name": name, "city": "Test", "height_m": height, "footprint_m": footprint, "spec": spec}))
    args = ["pipeline", "--spec-input", str(f), "--target", str(target), "--run-id", "t"]
    if version:
        args += ["--version", version]
    r = run(tmp_path, *args)
    if not expect_ok:
        return r
    assert r.returncode == 0, r.stderr + r.stdout
    out = tmp_path / "outputs" / "t" / name
    return {"model": json.loads((out / "model.json").read_text()), "validation": json.loads((out / "validation.json").read_text()),
            "info": json.loads((out / "brickspec.json").read_text()), "stdout": r.stdout}


def columns(model):
    """(x, z) -> top plate of the column."""
    top = {}
    for b in model["bricks"]:
        for i in range(b["w"]):
            for j in range(b["d"]):
                k = (b["x"] + i, b["z"] + j)
                top[k] = max(top.get(k, 0), b["y"] + b["h"])
    return top


def ground_slab(model):
    return 1 if model.get("version", "0") != "0" else 0


def building_cells(model):
    """Columns rising >= max(4 plates, 5% of the height) above the ground (the evaluator's rule)."""
    top = columns(model)
    g = ground_slab(model)
    h = max(top.values()) - g
    thr = g + max(4, 0.05 * h)
    return {k for k, t in top.items() if t >= thr}


def footprint_cells(res, polys=None):
    """Stud cells whose centre lies in the input footprint (as placed by the expander)."""
    m, info = res["model"], res["info"]
    mps, W, D = m["options"]["metersPerStud"], m["bounds"]["width"], m["bounds"]["depth"]
    offx, offz = (W * mps - info["site"]["width"]) / 2, (D * mps - info["site"]["depth"]) / 2
    sx, sz = info["shift"]
    polys = polys or [info["footprint_local"]]
    out = set()
    for x in range(W):
        for z in range(D):
            mx, mz = (x + 0.5) * mps - offx - sx, (z + 0.5) * mps - offz - sz
            if any(in_poly(mx, mz, p) for p in polys):
                out.add((x, z))
    return out


def iou(a, b):
    return len(a & b) / len(a | b) if (a or b) else 1.0


def model_height_m(model):
    top = columns(model)
    return (max(top.values()) - ground_slab(model)) * 0.4 * model["options"]["metersPerStud"]


def layer_cells(model, plate):
    cells = set()
    for b in model["bricks"]:
        if b["y"] <= plate < b["y"] + b["h"]:
            cells |= {(b["x"] + i, b["z"] + j) for i in range(b["w"]) for j in range(b["d"])}
    return cells


def assert_good(res, min_iou=0.9):
    v, m = res["validation"], res["model"]
    assert v["valid"] is True, v
    assert len(m["bricks"]) > 0
    score = iou(building_cells(m), footprint_cells(res))
    assert score >= min_iou, f"shape IoU {score:.3f} < {min_iou}"
    return score


RECT = [[0, 0], [129, 0], [129, 57], [0, 57]]


def test_rectangle_tower_with_setbacks(tmp_path):
    spec = json.loads(EXAMPLE.read_text())["spec"]
    res = compile_spec(tmp_path, "esb", spec, RECT, 443, target=600)
    assert_good(res)
    assert [t["method"] for t in res["info"]["tiers"]] == ["full", "inset", "scale", "scale"]
    assert abs(model_height_m(res["model"]) - 443) / 443 < 0.08
    # setbacks: each tier is smaller than the one below
    areas = [t["area_m2"] for t in res["info"]["tiers"]]
    assert areas == sorted(areas, reverse=True) and areas[-1] < 0.1 * areas[0]


def test_example_file_compiles_through_cli(tmp_path):
    r = run(tmp_path, "pipeline", "--spec-input", str(EXAMPLE), "--target", "400", "--run-id", "ex")
    assert r.returncode == 0, r.stderr
    out = tmp_path / "outputs" / "ex"
    assert (out / "esb" / "esb.ldr").exists() and (out / "esb" / "esb-parts.csv").exists()
    assert any(line.startswith("esb,") for line in (out / "metrics.csv").read_text().splitlines())


L_SHAPE = [[0, 0], [80, 0], [80, 30], [30, 30], [30, 70], [0, 70]]


def test_l_shape_inset_keeps_the_l(tmp_path):
    spec = {"tiers": [{"top_m": 20}, {"top_m": 60, "inset_m": 5}, {"top_m": 90, "inset_m": 10}], "roof": {"type": "flat"}}
    res = compile_spec(tmp_path, "lblock", spec, L_SHAPE, 90)
    assert_good(res)
    assert [t["method"] for t in res["info"]["tiers"]] == ["full", "inset", "inset"]
    # the inset tier is still an L (exact polygon offset): rasterised offset L vs the model's mid-height layer
    m = res["model"]
    mps = m["options"]["metersPerStud"]
    plate = int(40 / (0.4 * mps))
    inset_l = [[5, 5], [75, 5], [75, 25], [25, 25], [25, 65], [5, 65]]
    assert iou(layer_cells(m, plate), footprint_cells(res, [inset_l])) >= 0.85


def test_courtyard_ring(tmp_path):
    fp = [[0, 0], [80, 0], [80, 80], [0, 80]]
    spec = {"tiers": [{"top_m": 24}], "courtyard_inset_m": 30, "roof": {"type": "hip", "height_m": 8}}
    res = compile_spec(tmp_path, "cloister", spec, fp, 32, version="0.3")
    assert_good(res)
    m = res["model"]
    cells = building_cells(m)
    hole = footprint_cells(res, [[[35, 35], [45, 35], [45, 45], [35, 45]]])
    assert hole and not (cells & hole), "the courtyard must be open"
    ring = footprint_cells(res) - footprint_cells(res, [[[30, 30], [50, 30], [50, 50], [30, 50]]])
    assert iou(cells, ring) >= 0.9


def octagon(cx, cz, r, n=16):
    return [[cx + r * math.cos(2 * math.pi * i / n), cz + r * math.sin(2 * math.pi * i / n)] for i in range(n)]


def test_dome(tmp_path):
    fp = octagon(30, 30, 30)
    spec = {"tiers": [{"top_m": 20}, {"top_m": 32, "scale": 0.8}], "roof": {"type": "dome", "scale": 1.0},
            "colours": {"wall": "white", "roof": "sandgreen", "trim": "tan"}}
    res = compile_spec(tmp_path, "rotunda", spec, fp, 56)
    assert_good(res)
    m = res["model"]
    assert {b["color"] for b in m["bricks"]} >= {15, 378}
    assert res["info"]["roof_height_m"] == pytest.approx(0.5 * 0.8 * 60 * math.cos(math.pi / 16), rel=0.05)
    # the dome narrows: a layer near the top is much smaller than the drum
    mps = m["options"]["metersPerStud"]
    drum, top = layer_cells(m, int(26 / (0.4 * mps))), layer_cells(m, int(50 / (0.4 * mps)))
    assert 0 < len(top) < 0.6 * len(drum)


def test_spire(tmp_path):
    fp = [[0, 0], [40, 0], [40, 40], [0, 40]]
    spec = {"tiers": [{"top_m": 120}, {"top_m": 150, "scale": 0.6}], "roof": {"type": "spire", "height_m": 70, "scale": 0.35}}
    res = compile_spec(tmp_path, "spire", spec, fp, 220)
    assert_good(res)
    assert abs(model_height_m(res["model"]) - 220) / 220 < 0.1


def test_twist_rotates_the_upper_tiers(tmp_path):
    fp = [[0, 0], [50, 0], [50, 50], [0, 50]]
    base = {"tiers": [{"top_m": 30}, {"top_m": 200, "scale": 0.6}], "roof": {"type": "flat"}}
    straight = compile_spec(tmp_path, "straight", base, fp, 200, target=500)
    twisted = compile_spec(tmp_path, "twisted", dict(base, twist_deg=45), fp, 200, target=500)
    assert_good(twisted)
    m0, m1 = straight["model"], twisted["model"]
    p0 = int(190 / (0.4 * m0["options"]["metersPerStud"]))
    p1 = int(190 / (0.4 * m1["options"]["metersPerStud"]))
    top0, top1 = layer_cells(m0, p0), layer_cells(m1, p1)
    assert top0 and top1
    # 45 degrees near the top: a diamond, not the square of the untwisted tower (normalised bounding boxes differ)
    def fill(cells):
        xs, zs = [c[0] for c in cells], [c[1] for c in cells]
        return len(cells) / ((max(xs) - min(xs) + 1) * (max(zs) - min(zs) + 1))
    assert fill(top0) > 0.9 and fill(top1) < 0.75


def test_corner_towers(tmp_path):
    fp = [[0, 0], [100, 0], [100, 60], [0, 60]]
    spec = {"tiers": [{"top_m": 25}], "roof": {"type": "flat"},
            "towers": [{"u": u, "v": v, "r_m": 5, "height_m": 60, "roof": "cone"} for u in (0.08, 0.92) for v in (0.12, 0.88)]}
    res = compile_spec(tmp_path, "minarets", spec, fp, 70)
    assert_good(res)
    m = res["model"]
    mps = m["options"]["metersPerStud"]
    high = layer_cells(m, int(45 / (0.4 * mps)))
    assert high, "towers rise above the block"
    xs = sorted({c[0] for c in high})
    assert max(xs) - min(xs) > 0.6 * m["bounds"]["width"], "towers sit at both ends"
    assert len(res["info"]["towers"]) == 4


def test_pyramid_taper_bands_and_version_03(tmp_path):
    fp = [[0, 0], [60, 0], [60, 40], [0, 40]]
    spec = {"tiers": [{"top_m": 20}, {"top_m": 90}], "taper_top": 0.4, "roof": {"type": "pyramid", "height_m": 15},
            "bands_every_m": 15, "colours": {"wall": "darkblue", "trim": "white", "roof": "pearlgold", "base": "black"}}
    res = compile_spec(tmp_path, "taper", spec, fp, 105, version="0.3")
    assert_good(res)
    colours = {b["color"] for b in res["model"]["bricks"]}
    assert {272, 15, 297} <= colours


def test_inset_collapse_falls_back_to_scale(tmp_path):
    u = [[0, 0], [60, 0], [60, 40], [45, 40], [45, 12], [15, 12], [15, 40], [0, 40]]
    spec = {"tiers": [{"top_m": 20}, {"top_m": 40, "inset_m": 7}]}
    res = compile_spec(tmp_path, "ushape", spec, u, 40)
    assert_good(res, min_iou=0.85)
    assert res["info"]["tiers"][1]["method"].startswith("inset collapsed")
    assert "collapses" in res["stdout"]


@pytest.mark.parametrize("spec,needle", [
    ({"tiers": [{"top_m": 50}], "colors": {}}, 'unknown field "colors" (did you mean "colours"?)'),
    ({"tiers": [{"top_m": 50}, {"top_m": 40}]}, "strictly increasing"),
    ({"tiers": [{"top_m": 50, "scale": 1.5}]}, "tiers[0].scale must be <= 1"),
    ({"tiers": [{"top_m": 50, "scale": 0.5, "inset_m": 2}]}, "not both"),
    ({"tiers": []}, "non-empty"),
    ({"roof": {"type": "flat"}}, "spec.tiers is required"),
    ({"tiers": [{"top_m": 50}], "roof": {"type": "onion"}}, "roof.type must be one of"),
    ({"tiers": [{"top_m": 50}], "taper_top": 0.95}, "taper_top must be <= 0.9"),
    ({"tiers": [{"top_m": 50}], "towers": [{"u": 1.2, "v": 0, "r_m": 3, "height_m": 9}]}, "towers[0].u must be <= 1"),
    ({"tiers": [{"top_m": 50}], "colours": {"wall": "chartreuse"}}, "unknown colour"),
    ({"tiers": [{"top_m": "50"}]}, "tiers[0].top_m must be a number"),
    ('{"tiers": [{"top_m": 50}', "not valid JSON"),
])
def test_schema_errors(tmp_path, spec, needle):
    r = compile_spec(tmp_path, "bad", spec, RECT, 60, expect_ok=False)
    assert r.returncode != 0
    assert needle in r.stderr, r.stderr
    assert not (tmp_path / "outputs" / "t" / "bad" / "model.json").exists()


def test_all_schema_errors_are_listed_at_once(tmp_path):
    spec = {"tiers": [{"top_m": 50}, {"top_m": 50}], "twist": 30, "roof": {"type": "dome", "height_m": -1}}
    r = compile_spec(tmp_path, "bad2", spec, RECT, 60, expect_ok=False)
    assert r.returncode != 0
    for needle in ("strictly increasing", 'unknown field "twist"', "roof.height_m must be >= 0"):
        assert needle in r.stderr, r.stderr


def test_bad_footprint_and_engine_combination(tmp_path):
    r = compile_spec(tmp_path, "flat", {"tiers": [{"top_m": 10}]}, [[0, 0], [10, 0], [20, 0]], 10, expect_ok=False)
    assert r.returncode != 0 and "zero area" in r.stderr
    r = run(tmp_path, "pipeline", "--engine", "studio", "--spec-input", str(EXAMPLE), "--run-id", "x")
    assert r.returncode != 0 and "--spec-input" in r.stderr
    r = run(tmp_path, "pipeline", "--spec-input", str(tmp_path / "nope.json"))
    assert r.returncode != 0 and "not found" in r.stderr


# ---------------------------------------------------------------- BrickSpec v2 (masses, bridges, lean, openings, shell, ogive)
# Each case compiles valid and non-empty; the renders were checked by eye (docs/milestone3/structured/teacher-v2-gallery.png).
def heights_at(model):
    return columns(model)


def compile_v2(tmp_path, name, spec, fp, h):
    res = compile_spec(tmp_path, name, spec, fp, h)
    assert res["validation"]["valid"], res["validation"]
    assert len(res["model"]["bricks"]) > 0
    return res


def test_v2_twin_masses_and_skybridge(tmp_path):
    fp = [[0, 0], [100, 0], [100, 30], [0, 30]]
    tower = {"tiers": [{"top_m": 150, "scale": 0.9}, {"top_m": 180, "scale": 0.6}], "roof": {"type": "spire", "height_m": 30}}
    spec = {"tiers": [{"top_m": 10}], "masses": [dict(part=[0, 0.4], **tower), dict(part=[0.6, 1], **tower)],
            "bridges": [{"from": 0, "to": 1, "at_m": 80, "height_m": 6, "width_m": 6}]}
    res = compile_v2(tmp_path, "twins", spec, fp, 210)
    top = columns(res["model"])
    xs = sorted({x for (x, z), t in top.items() if t > 0.8 * max(top.values())})
    # two separate tall towers: a gap in x between the tall columns
    assert max(b - a for a, b in zip(xs, xs[1:])) > 3
    assert len(res["info"]["masses"]) == 2


def test_v2_masses_without_main_tiers_rect_and_circle(tmp_path):
    spec = {"masses": [{"rect": [0, 0, 0.3, 1], "tiers": [{"top_m": 60}]}, {"circle": [0.8, 0.5, 8], "tiers": [{"top_m": 40}], "roof": {"type": "dome"}}]}
    compile_v2(tmp_path, "mr", spec, RECT, 60)


def test_v2_lean_moves_the_top(tmp_path):
    fp = [[0, 0], [16, 0], [16, 16], [0, 16]]
    res = compile_v2(tmp_path, "lean", {"tiers": [{"top_m": 56}], "lean_deg": 8, "lean_dir_deg": 180}, fp, 56)
    m = res["model"]
    ymax = max(b["y"] + b["h"] for b in m["bricks"])
    def zc(sel):
        cells = [(b["z"] + b["d"] / 2) for b in m["bricks"] if sel(b)]
        return sum(cells) / len(cells)
    assert zc(lambda b: b["y"] >= 0.8 * ymax) > zc(lambda b: b["y"] < 0.2 * ymax) + 1   # leans south (+z)


def test_v2_openings_cut_passages(tmp_path):
    fp = [[0, 0], [60, 0], [60, 12], [0, 12]]
    res = compile_v2(tmp_path, "gate", {"tiers": [{"top_m": 20}], "openings": [{"face": "n", "count": 5, "width_m": 6, "height_m": 12, "kind": "arch"}]}, fp, 20)
    m = res["model"]
    low = {(x, z) for b in m["bricks"] if 1 <= b["y"] <= 3 for x in range(b["x"], b["x"] + b["w"]) for z in range(b["z"], b["z"] + b["d"])}
    top = columns(m)
    assert len(low) < 0.75 * len(top)   # ground level has passages, the attic above is full


def test_v2_shell_and_ogive_roofs(tmp_path):
    compile_v2(tmp_path, "shell", {"tiers": [{"top_m": 8}], "roof": {"type": "shell", "height_m": 30, "count": 3, "dir_deg": 180}}, RECT, 38)
    res = compile_v2(tmp_path, "ogive", {"tiers": [{"top_m": 40}], "roof": {"type": "ogive", "height_m": 100}},
                     [[28 + 28 * math.cos(a * math.pi / 8), 28 + 28 * math.sin(a * math.pi / 8)] for a in range(16)], 140)
    assert max(b["y"] + b["h"] for b in res["model"]["bricks"]) > 0


@pytest.mark.parametrize("spec,needle", [
    ({"masses": [{"tiers": [{"top_m": 10}]}]}, "needs exactly one of part, rect, circle, poly"),
    ({"masses": [{"part": [0.5, 0.2], "tiers": [{"top_m": 10}]}]}, "masses[0].part must be"),
    ({"masses": [{"rect": [0, 0, 1, 1]}]}, "masses[0].tiers is required"),
    ({"tiers": [{"top_m": 10}], "bridges": [{"from": 0, "to": 1, "at_m": 5, "height_m": 2, "width_m": 3}]}, "bridges[0].from = 0 but there are 0 masses"),
    ({"tiers": [{"top_m": 10}], "lean_deg": 45}, "spec.lean_deg must be <= 30"),
    ({"tiers": [{"top_m": 10}], "openings": [{"face": "up", "width_m": 2, "height_m": 3}]}, "openings[0].face must be one of"),
    ({"tiers": [{"top_m": 10}], "roof": {"type": "dome", "count": 3}}, 'count and dir_deg are only for type "shell"'),
    ({"tiers": [{"top_m": 10}], "lean": 4}, 'unknown field "lean" (did you mean "lean_deg"?)'),
])
def test_v2_schema_errors(tmp_path, spec, needle):
    r = compile_spec(tmp_path, "bad", spec, RECT, 60, expect_ok=False)
    assert r.returncode != 0
    assert needle in r.stderr, r.stderr


# Nelson's Column's star footprint (spec-v5 aug2-gate_diag-081-nelsons-column): its four arms lie on the diagonals,
# so two diagonal arches through the middle cut away the whole base. That used to leave a floating body whose bricks
# were all dropped at every scale, and the scale search ground on to the finest grid (compile timeout in the gate).
NELSON = [[1.5, 5.5], [0, 8], [5, 11], [8.5, 23.5], [6, 28.5], [8.5, 29.5], [11, 25], [23, 21.5], [28.5, 24.5], [30, 22],
          [24.5, 19], [21.5, 6.5], [24.5, 1.5], [22, 0], [19, 5.5], [6.5, 8.5]]


def diag_gate(top, w, h, faces=("ne", "se")):
    return {"tiers": [{"top_m": top, "inset_m": 0}],
            "openings": [{"face": f, "count": 1, "width_m": w, "height_m": h, "kind": "arch"} for f in faces]}


def test_v2_diagonal_arches_that_cut_away_the_base_fail_fast(tmp_path):
    f = tmp_path / "nelson.spec.json"
    f.write_text(json.dumps({"name": "nelson", "height_m": 32.3, "footprint_m": NELSON, "spec": diag_gate(32.3, 13.6, 18.5)}))
    r = subprocess.run([sys.executable, "-m", "compiler.cli", "--data-dir", str(tmp_path), "pipeline", "--spec-input", str(f),
                        "--target", "600", "--run-id", "t"], capture_output=True, text=True, timeout=60)
    assert r.returncode != 0
    assert "openings cut away the whole base" in r.stderr, r.stderr


def test_v2_diagonal_arches_on_a_star_that_leave_legs_still_compile(tmp_path):
    compile_v2(tmp_path, "nelson-ok", diag_gate(22, 10.7, 11.1, ("sw", "nw")), NELSON, 22)
