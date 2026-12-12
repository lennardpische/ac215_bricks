"""Smoke sample generator: every family writes a program and a matching prompt; invalid programs are dropped."""

import json
import random
import shutil
from pathlib import Path

import pytest

from trainer import smoke_data as SD

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="compiler needs node")
COMPILER = Path(__file__).resolve().parents[2] / "compiler"


@pytest.mark.parametrize("fam", SD.FAMILIES, ids=lambda f: f.__name__)
def test_family_writes_a_module_and_a_prompt(fam):
    sdesc, scheme = SD.SCHEMES[0]
    name, prompt, program = fam(random.Random(1), 3, sdesc, scheme)
    assert name.endswith(" 3") and program.startswith("module.exports = (api) => {") and program.endswith("};\n")
    assert f"wall: {scheme['wall']}" in program and sdesc.capitalize() in prompt
    assert "module.exports" not in prompt


def test_build_drops_invalid_programs(monkeypatch):
    calls = []

    def fake(program, key, compiler_dir, workdir):
        calls.append(key)
        return {"valid": key != "smoke-001", "score": 97, "pieces": 50}
    monkeypatch.setattr(SD, "compile_and_validate", fake)
    rows = SD.build(4, seed=1, compiler_dir=COMPILER)
    assert len(calls) == 4 and [r["id"] for r in rows] == ["smoke-000", "smoke-002", "smoke-003"]
    assert rows[0]["meta"]["family"] == "stepped" and rows[0]["meta"]["smoke"] is True
    assert SD.build(4, seed=1, compiler_dir=COMPILER) == rows   # seeded


def test_main_writes_three_splits(monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(SD, "compile_and_validate", lambda *a, **kw: {"valid": True, "score": 90, "pieces": 9})
    assert SD.main(["--data-dir", str(tmp_path), "--n", "30", "--version", "s"]) == 0
    d = tmp_path / "processed" / "train" / "s"
    counts = {s: len((d / f"{s}.jsonl").read_text().splitlines()) for s in ("train", "val", "test")}
    assert counts == {"train": 24, "val": 3, "test": 3}
    assert json.loads(capsys.readouterr().out)["train"] == 24


@needs_node
def test_real_compile_of_a_generated_program(tmp_path):
    _, _, program = SD.stepped(random.Random(0), 0, *SD.SCHEMES[0])
    v = SD.compile_and_validate(program, "smoke-000", COMPILER, tmp_path)
    assert v["valid"] and v["pieces"] > 0
    bad = SD.compile_and_validate("module.exports = (", "smoke-bad", COMPILER, tmp_path)
    assert not bad["valid"] and bad["pieces"] == 0
