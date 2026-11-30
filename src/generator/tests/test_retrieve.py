import builtins
import inspect

import pytest

from generator import compile as C, retrieve as R


def test_language_reference_massing_is_encoding_md():
    text, path = R.language_reference("massing")
    assert path.endswith("ENCODING.md") and "Program files" in text


def test_language_reference_studio_missing_then_from_env(tmp_path, monkeypatch):
    monkeypatch.setenv("GENERATOR_STUDIO_DIR", str(tmp_path))
    with pytest.raises(FileNotFoundError, match="LANGUAGE.md"):
        R.language_reference("studio")
    (tmp_path / "LANGUAGE.md").write_text("# Brick Studio design language\nB.box(...)")
    text, path = R.language_reference("studio")
    assert "Brick Studio" in text and path == str(tmp_path / "LANGUAGE.md")


@pytest.mark.parametrize("key", R.SELF_CONTAINED)
def test_every_massing_example_compiles_as_a_program_file(tmp_path, key):
    (ex,) = [e for e in R.massing_examples([key]) if e.key == key]
    f = tmp_path / f"{key}.js"
    f.write_text(ex.source)
    res = C.run("massing", f, tmp_path, "ex", target=200)
    assert res.ok and res.valid, res.log[-500:]


def test_rank_prefers_type_and_height(obelisk):
    from generator.spec import resolve
    ranked = R.rank(resolve("x", obelisk[0]), R.massing_examples())
    assert ranked[0].key == "washington"
    tower = R.rank({"name": "Some Tower", "type": "skyscraper", "height_m": 440}, R.massing_examples())
    assert tower[0].key == "willis"


def test_examples_block_full_then_headers(obelisk):
    from generator.spec import resolve
    text, keys = R.examples_block(resolve("x", obelisk[0]), "massing", n=3, full=1)
    assert len(keys) == 3 and text.count("```js") == 3 and text.count("(rest omitted)") == 2


def test_studio_examples_from_dir(tmp_path, monkeypatch):
    (tmp_path / "programs").mkdir()
    (tmp_path / "programs" / "lowell.js").write_text('module.exports = { key: "lowell", title: "Lowell House", design(B, Math) {} };')
    monkeypatch.setenv("GENERATOR_STUDIO_DIR", str(tmp_path))
    text, keys = R.examples_block({"name": "Lowell House"}, "studio")
    assert keys == ["lowell"] and "Lowell House" in text
    monkeypatch.setenv("GENERATOR_STUDIO_DIR", str(tmp_path / "none"))
    assert R.examples_block({"name": "x"}, "studio") == ("", [])


def test_techniques_skip_without_data_processor(monkeypatch):
    real = builtins.__import__

    def no_dp(name, *a, **k):
        if name.startswith("data_processor"):
            raise ImportError(name)
        return real(name, *a, **k)

    monkeypatch.setattr(builtins, "__import__", no_dp)
    text, info = R.techniques("cantilever")
    assert text == "" and "not installed" in info["skipped"]


def test_techniques_with_a_mocked_index(monkeypatch):
    import sys
    import types
    dp = types.ModuleType("data_processor")
    q, st, cfg = (types.ModuleType(f"data_processor.{n}") for n in ("query", "store", "config"))
    st.collection = lambda: "COLL"
    q.search = lambda coll, query, n, mode: [{"id": "s1", "document": "Stack 1x2 plates offset to make a cantilever."}]
    dp.query, dp.store, dp.config = q, st, cfg
    monkeypatch.setitem(sys.modules, "data_processor", dp)
    for n, m in (("query", q), ("store", st), ("config", cfg)):
        monkeypatch.setitem(sys.modules, f"data_processor.{n}", m)
    monkeypatch.setenv("CHROMA_HOST", "chromadb")
    text, info = R.techniques("cantilever")
    assert "cantilever" in text and info["ids"] == ["s1"]


def test_the_mocked_index_is_held_to_the_real_data_processor_api():
    """test_techniques_with_a_mocked_index fabricates data_processor out of types.ModuleType, so nothing ties
    its fake to the package it stands in for: rename a parameter in the real query.search and that test keeps
    passing while generator retrieval dies. This binds the exact calls techniques() makes against the real
    signatures, which costs nothing -- no Chroma, no index, no vectors -- and fails the moment the API moves.

    importorskip because data_processor is not a dependency of this package at all (declaring it breaks the
    image build) and is absent from the generator image, where techniques() is meant to take its documented
    degradation path instead. So this guard protects dev machines and `make test-integration`, not CI's matrix.
    """
    dpq = pytest.importorskip("data_processor.query")
    store = pytest.importorskip("data_processor.store")
    inspect.signature(store.collection).bind()
    inspect.signature(dpq.search).bind("COLL", "cantilever", n=4, mode="hybrid")
