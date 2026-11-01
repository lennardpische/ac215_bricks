import json

from generator import compile as C
from generator.critique import MetricsCritic, quality


def test_compiler_cmd_engine_flag_only_for_studio(tmp_path):
    m = C.compiler_cmd("massing", tmp_path / "a.js", tmp_path, "v01", 500)
    s = C.compiler_cmd("studio", tmp_path / "a.js", tmp_path, "v01", 500)
    assert "--engine" not in m and m[1:4] == ["-m", "compiler.cli", "--data-dir"]
    assert s[s.index("--engine") + 1] == "studio" and s.index("--engine") > s.index("pipeline")


def test_read_outputs_studio_shape(tmp_path):
    (tmp_path / "validation.json").write_text(json.dumps({"valid": True, "score": 88, "collisions": 0, "floating": 0,
        "disconnected": 0, "weak": 2, "errors": [], "warnings": ["w"], "lively": {"depth": 0.3}, "pieces": 777}))
    r = C.read_outputs("studio", tmp_path)
    assert r.valid and r.pieces == 777 and r.lively == {"depth": 0.3} and r.counts["weak"] == 2 and r.size_m is None
    assert "liveliness" in C.feedback(C.CompileResult(**{**r.__dict__, "ok": True}))


def test_clean_log_keeps_message_and_own_frames(tmp_path):
    prog = tmp_path / "x.js"
    log = f"pipeline: 1 building(s), target 5\n{prog}:4\nTypeError: boom\n    at build ({prog}:4:2)\n    at compile (/c/massing.js:1:1)\n\nNode.js v24\n"
    out = C.clean_log(log, prog)
    assert out == "x.js:4\nTypeError: boom\n    at build (x.js:4:2)"


def res(**kw):
    base = dict(ok=True, returncode=0, log="", valid=True, score=95, pieces=400, counts={"floating": 0},
                size_m={"width": 17, "depth": 17, "height": 170})
    return C.CompileResult(**{**base, **kw})


SPEC = {"height_m": 169.3, "footprint_m": [[0, 0], [16.8, 0], [16.8, 16.8], [0, 16.8]]}


def test_quality_orders_versions_sensibly():
    good, _ = quality(SPEC, res(), 400)
    short, parts = quality(SPEC, res(size_m={"width": 17, "depth": 17, "height": 110}), 400)
    many, _ = quality(SPEC, res(pieces=900), 400)
    invalid, _ = quality(SPEC, res(valid=False), 400)
    failed, _ = quality(SPEC, res(ok=False), 400)
    assert good > short > 0 and good > many and good > invalid and failed == 0
    assert parts["dim_err"]["height"] > 0.3


def test_metrics_critic_defects():
    c = MetricsCritic().critique(SPEC, res(pieces=700, score=70, counts={"floating": 2},
                                           size_m={"width": 30, "depth": 17, "height": 170}), 400)
    text = " | ".join(c.defects)
    assert "floating" in text and "below 90" in text and "+75%" in text and "plan is 30x17" in text
    assert not c.done
    assert MetricsCritic().critique(SPEC, res(), 400).done
