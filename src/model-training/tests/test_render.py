import shutil

import pytest

from trainer.render import compile_keep, ldraw_colors, render_model


def test_colors_parsed():
    c = ldraw_colors()
    assert c.get(71, "").startswith("#") and len(c) >= 10


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_compile_and_render(tmp_path):
    from conftest import PROGRAM

    v, mj, err = compile_keep(PROGRAM, "stepped-tower", tmp_path)
    assert v["valid"] and mj is not None and not err
    assert render_model(mj, tmp_path / "x.png") > 100 and (tmp_path / "x.png").stat().st_size > 5000
    v, mj, err = compile_keep("module.exports = (api) => { return {", "broken", tmp_path)
    assert mj is None and "SyntaxError" in err
