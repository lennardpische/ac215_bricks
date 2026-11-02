"""BrickSpec -> Brick Studio (js/spec_studio.js): `compiler pipeline --engine studio --spec-input FILE` converts the spec
into a studio design program and builds it with the Brick Studio engine (docs/milestone3/studio-conv/README.md).

Every case must compile valid (0 errors: nothing unconnected, no collisions), be non-empty and land in the piece
window; the v3 style fields (facade, setting, crown) are validated and ignored by the massing expander."""

import json
import math
import subprocess
import sys
from pathlib import Path

import pytest

EXAMPLE = Path(__file__).resolve().parents[1] / "js" / "examples" / "esb.spec.json"
RECT = [[0, 0], [40, 0], [40, 24], [0, 24]]
CIRCLE = [[18 + 18 * math.cos(2 * math.pi * k / 24), 18 + 18 * math.sin(2 * math.pi * k / 24)] for k in range(24)]


def run(tmp_path, *args):
    return subprocess.run([sys.executable, "-m", "compiler.cli", "--data-dir", str(tmp_path), *args], capture_output=True, text=True)


def studio(tmp_path, name, spec, footprint, height):
    f = tmp_path / f"{name}.spec.json"
    f.write_text(json.dumps({"name": name, "city": "Test", "height_m": height, "footprint_m": footprint, "spec": spec}))
    r = run(tmp_path, "pipeline", "--engine", "studio", "--spec-input", str(f), "--run-id", "s")
    out = tmp_path / "outputs" / "s" / name
    return r, out


CASES = {
    # v1: setback tower with a spire (the bundled example is ESB; this is a generic one)
    "setback": ({"tiers": [{"top_m": 20}, {"top_m": 80, "inset_m": 4}, {"top_m": 120, "scale": 0.5}],
                 "roof": {"type": "spire", "height_m": 30, "scale": 0.3},
                 "colours": {"wall": "tan", "trim": "white", "roof": "lightgray"}}, RECT, 150),
    # v3 style fields: brick, grid windows, hip roof (real slopes), park, clock crown
    "brick-hall": ({"tiers": [{"top_m": 18}], "roof": {"type": "hip", "height_m": 9},
                    "colours": {"wall": "reddishbrown", "trim": "white", "roof": "darkgray"},
                    "facade": {"windows": "grid", "bays_m": 3, "material": "brick"}, "setting": "park", "crown": "finial"}, RECT, 27),
    # round tower with a dome and a lantern crown
    "rotunda": ({"tiers": [{"top_m": 30}], "roof": {"type": "dome", "height_m": 14},
                 "colours": {"wall": "white", "trim": "tan", "roof": "sandgreen"}, "facade": {"material": "stone", "windows": "tall"}}, CIRCLE, 44),
    # v2 twin masses + skybridge, glass curtain wall, street
    "twins": ({"tiers": [{"top_m": 8}],
               "masses": [{"part": [0, 0.4], "tiers": [{"top_m": 120, "scale": 0.9}], "roof": {"type": "spire", "height_m": 20, "scale": 0.4}},
                          {"part": [0.6, 1], "tiers": [{"top_m": 120, "scale": 0.9}], "roof": {"type": "spire", "height_m": 20, "scale": 0.4}}],
               "bridges": [{"from": 0, "to": 1, "at_m": 60, "height_m": 6, "width_m": 5}],
               "colours": {"wall": "lightgray", "glass": "transclear"}, "facade": {"material": "glass", "windows": "ribbon"}, "setting": "street"},
              [[0, 0], [60, 0], [60, 24], [0, 24]], 140),
    # v2 openings: a gate with five passages, plain stone, plaza
    "gate": ({"tiers": [{"top_m": 20}, {"top_m": 26, "scale": 0.9}],
              "openings": [{"face": "n", "count": 5, "width_m": 5, "height_m": 12, "kind": "rect"}],
              "colours": {"wall": "tan", "trim": "white"}, "setting": "plaza", "crown": "none"}, [[0, 0], [62, 0], [62, 11], [0, 11]], 26),
}


@pytest.mark.parametrize("name", list(CASES) + ["esb-example"])
def test_studio_conversion_compiles_valid(tmp_path, name):
    if name == "esb-example":
        f = tmp_path / "esb.spec.json"
        f.write_text(EXAMPLE.read_text())
        r = run(tmp_path, "pipeline", "--engine", "studio", "--spec-input", str(f), "--run-id", "s")
        out = tmp_path / "outputs" / "s" / "esb"
    else:
        spec, fp, h = CASES[name]
        r, out = studio(tmp_path, name, spec, fp, h)
    assert r.returncode == 0, r.stderr + r.stdout
    v = json.loads((out / "validation.json").read_text())
    assert v["engine"] == "studio"
    assert v["valid"], v["errors"][:3]
    assert v["pieces"] >= 1000, v["pieces"]
    assert v["pieces"] <= 5000, v["pieces"]
    src = (out / "program.js").read_text()
    assert "require(" not in src  # self-contained: runs in the Brick Studio app too
    info = json.loads((out / "brickspec-studio.json").read_text())
    assert info["mps"] > 0 and info["pieces"] == v["pieces"]


def test_style_fields_validated_and_ignored_by_massing(tmp_path):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    base = {"tiers": [{"top_m": 30}], "colours": {"wall": "tan"}}
    styled = dict(base, facade={"windows": "tall", "bays_m": 4, "material": "stone"}, setting="park", crown="clock")
    # the massing engine builds the same model with or without the style fields
    pieces = []
    for name, spec in (("plain", base), ("styled", styled)):
        f = tmp_path / f"{name}.spec.json"
        f.write_text(json.dumps({"name": name, "height_m": 30, "footprint_m": RECT, "spec": spec}))
        r = run(tmp_path, "pipeline", "--spec-input", str(f), "--target", "400", "--run-id", "m")
        assert r.returncode == 0, r.stderr
        m = json.loads((tmp_path / "outputs" / "m" / name / "model.json").read_text())
        pieces.append(len(m["bricks"]) if "bricks" in m else m.get("pieces"))
    assert pieces[0] == pieces[1]
    # bad values are listed, all at once
    bad = dict(base, facade={"windows": "round", "material": "wood", "bay": 3}, setting="desert", crown="dome")
    f = tmp_path / "bad.spec.json"
    f.write_text(json.dumps({"name": "bad", "height_m": 30, "footprint_m": RECT, "spec": bad}))
    for engine in ("massing", "studio"):
        r = run(tmp_path, "pipeline", "--engine", engine, "--spec-input", str(f), "--run-id", "b")
        assert r.returncode != 0
        for needle in ("facade.windows must be one of", "facade.material must be one of", 'unknown field "bay"',
                       "spec.setting must be one of", "spec.crown must be one of"):
            assert needle in r.stderr, r.stderr
