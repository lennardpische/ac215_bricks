"""Offline tests for the training-data builder (workstream F). The compile tests need `node` (as the compiler does)."""

import shutil
from pathlib import Path

import pytest

from data_builder import split as S
from data_builder.build_procedural import generate
from data_builder.compile_filter import compile_program, keep, reject_reason
from data_builder.curated import load_curated
from data_builder.families import FAMILIES

CODE_MARKERS = ("module.exports", "api.primitives", "prism(", "frustum(", "=>", "return ")
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")


def test_generator_is_deterministic_per_seed():
    a = generate(36, seed=7)
    b = generate(36, seed=7)
    c = generate(36, seed=8)
    assert [(s.key, s.prompt, s.program) for s in a] == [(s.key, s.prompt, s.program) for s in b]
    assert [s.program for s in a] != [s.program for s in c]
    assert {s.family for s in a} == set(FAMILIES)          # round-robin covers every family


def test_prompts_do_not_leak_the_program():
    for s in generate(48, seed=3):
        assert not any(m in s.prompt for m in CODE_MARKERS), s.key
    for c in load_curated():
        for p in c["prompts"]:
            assert not any(m in p for m in CODE_MARKERS), c["key"]


def test_curated_specs_have_programs_and_teachers():
    cur = load_curated()
    assert len(cur) >= 50
    assert all(c["path"].exists() and c["prompts"] and c["teacher"] for c in cur)
    assert set(S.TEST_CURATED + S.VAL_CURATED) <= {c["key"] for c in cur}


@needs_node
def test_filter_keeps_valid_and_drops_invalid(tmp_path: Path):
    good = tmp_path / "good-block.js"
    good.write_text("""module.exports = (api) => { const { prism, rect } = api.primitives; return {
  name: "Block", city: "Test", site: { width: 12, depth: 12, height: 12 },
  scheme: { wall: 71, trim: 72, roof: 72, base: 72, glass: 40 }, facade(b, ctx) { return 71; },
  build() { return prism({ footprint: rect(1, 1, 10, 10), y0: 0, height: 10 }); } }; };""")
    floating = tmp_path / "floating-block.js"          # a second block hovering 12 m up with nothing under it
    floating.write_text(good.read_text().replace("height: 12 }", "height: 24 }").replace(
        "return prism({ footprint: rect(1, 1, 10, 10), y0: 0, height: 10 });",
        "return api.primitives.union(prism({ footprint: rect(0, 0, 5, 5), y0: 0, height: 5 }), "
        "prism({ footprint: rect(7, 7, 5, 5), y0: 12, height: 5 }));"))
    broken = tmp_path / "broken-block.js"
    broken.write_text("module.exports = (api) => { return { name: 'x', build() { return ( } }; };")
    rg = compile_program(good, tmp_path / "w", target=100)
    rf = compile_program(floating, tmp_path / "w", target=100)
    rb = compile_program(broken, tmp_path / "w", target=100)
    assert keep(rg) and rg.pieces > 0
    # the compiler drops the unsupported block and still calls the model valid; the fidelity rule catches it
    assert not keep(rf) and reject_reason(rf) == "dropped_cells"
    assert not keep(rb) and not rb.ok


def _rows(keys_sources):
    return [{"completion": f"// {k}", "meta": {"building_key": k, "source": src}} for k, src in keys_sources]


def test_split_has_no_key_overlap_and_holds_out_family():
    samples = generate(240, seed=215)
    cur = load_curated()
    splits = {"train": [], "val": [], "test": []}
    for s in samples:
        sp, why = S.assign(s.key, "procedural", s.family)
        if s.family in S.HELDOUT_FAMILIES:
            assert sp == "test" and why == "heldout_family"
        splits[sp].append({"completion": s.program, "meta": {"building_key": s.key}})
    for c in cur:
        sp, _ = S.assign(c["key"], "curated", c["family"])
        for j, p in enumerate(c["prompts"]):   # paraphrases of one building share its split
            splits[sp].append({"completion": c["path"].read_text(), "meta": {"building_key": c["key"]}})
    S.check_no_leakage(splits)
    keys = {n: {r["meta"]["building_key"] for r in rows} for n, rows in splits.items()}
    assert not (keys["train"] & keys["val"]) and not (keys["train"] & keys["test"]) and not (keys["val"] & keys["test"])
    assert all(len(v) for v in keys.values())


def test_leakage_check_catches_a_shared_building():
    leaked = {"train": _rows([("pisa", "curated")]), "val": [], "test": _rows([("pisa", "curated")])}
    leaked["test"][0]["completion"] = "// different text, same building"
    with pytest.raises(ValueError):
        S.check_no_leakage(leaked)


def _fake_compile_many(paths, work_dir, **kw):
    """Every program compiles; the second sample of each procedural family scores too low and is dropped."""
    from data_builder.compile_filter import CompileResult

    return {p.stem: CompileResult(p.stem, True, True, 60 if p.stem.endswith("-0001") else 95, 40, [], built_cells=100)
            for p in paths}


def test_build_writes_splits_manifest_stats_and_copy(tmp_path, monkeypatch):
    import json

    from data_builder import build_dataset as BD

    monkeypatch.setattr(BD, "compile_many", _fake_compile_many)
    stats = BD.build(tmp_path, "t", n=24, seed=1, copy_to=tmp_path / "committed", log=lambda *a: None)
    root = tmp_path / "processed" / "train" / "t"
    rows = {s: [json.loads(line) for line in (root / f"{s}.jsonl").read_text().splitlines()] for s in ("train", "val", "test")}
    manifest = [json.loads(line) for line in (root / "manifest.jsonl").read_text().splitlines()]
    assert len(manifest) == 24 + len(load_curated())
    dropped = [m for m in manifest if m["status"] != "kept"]
    assert dropped and all(m["status"] == "score<80" and m["split"] is None for m in dropped)
    assert stats["by_source"]["curated"]["keep_rate"] == 1.0
    assert any(r["meta"]["split_reason"] == "heldout_real_building" for r in rows["test"])
    assert all("#p" in r["id"] for r in rows["train"] if r["meta"]["source"] == "curated")
    assert stats["splits"]["train"]["examples"] == len(rows["train"])
    assert (tmp_path / "committed" / "train.jsonl").exists() and (tmp_path / "committed" / "stats.json").exists()

    BD.copy_committed(root, tmp_path / "sampled", stats, log=lambda *a: None, limit_bytes=1)   # too big: sample only
    assert (tmp_path / "sampled" / "sample.jsonl").exists() and not (tmp_path / "sampled" / "train.jsonl").exists()


def test_length_stats():
    from data_builder.build_dataset import _length_stats, approx_tokens

    assert _length_stats([]) == {} and approx_tokens("") == 1
    assert _length_stats([5, 1, 3]) == {"min": 1, "p50": 3, "mean": 3, "p95": 5, "max": 5}


def test_cli_procedural_build_and_convert(tmp_path, monkeypatch):
    from data_builder import build_dataset, cli, convert_builtin

    assert cli.main(["--data-dir", str(tmp_path), "procedural", "--n", "5"]) == 0
    assert len(list((tmp_path / "processed" / "train" / "procedural-preview" / "programs").glob("*.js"))) == 5
    seen = {}
    monkeypatch.setattr(build_dataset, "build", lambda *a, **kw: seen.update(args=a, kw=kw))
    assert cli.main(["--data-dir", str(tmp_path), "build", "--version", "v9", "--n", "7"]) == 0
    assert seen["args"][1:4] == ("v9", None, 7) and seen["kw"] == {"max_dropped": 0.05}
    monkeypatch.setattr(convert_builtin, "main", lambda argv: 0)
    assert cli.main(["convert-builtin"]) == 0


def test_convert_builtin_reproduces_the_committed_curated_programs(tmp_path):
    from data_builder import convert_builtin as CB

    assert CB.main(["--out", str(tmp_path)]) == 0
    curated = Path(CB.__file__).parent / "curated"
    for name in CB.BUILTIN_KEYS.values():
        prog = (tmp_path / f"{name}.js").read_text()
        assert prog.startswith("module.exports = (api) => {") and "BUILDINGS." not in prog
        assert prog == (curated / f"{name}.js").read_text(), name
    with pytest.raises(KeyError):
        CB.extract_entry("const BUILDINGS = {};", "nope")


def test_build_procedural_main(tmp_path, capsys):
    from data_builder import build_procedural as BP

    assert BP.main(["--n", "3", "--out", str(tmp_path)]) == 0
    assert len((tmp_path / "samples.jsonl").read_text().splitlines()) == 3 and "wrote 3 programs" in capsys.readouterr().out
