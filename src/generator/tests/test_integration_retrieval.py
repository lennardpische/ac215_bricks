"""Integration: the generator retrieving from a real ChromaDB, with the LLM faked.

`test_retrieve.py::test_techniques_with_a_mocked_index` builds a fake `data_processor` module out of
`types.ModuleType` and hands it a `search` that returns a literal. It proves `techniques()` formats whatever it
is given, not that the real package still looks like that. A companion unit test added later,
`test_the_mocked_index_is_held_to_the_real_data_processor_api`, binds the calls `techniques()` makes against the
real signatures and so catches a rename -- but only where `data_processor` is importable, which is not the
generator image.

These tests use the real `data_processor` against a real on-disk Chroma, so the whole seam is live: Chroma
computes the vectors, `query.search` runs its own hybrid ranking over them, and `retrieve.techniques` consumes
the hits by the keys they actually have. The last test then follows the text one step further, into the prompt
the model is sent -- retrieval that never reaches the LLM is retrieval that does nothing, and nothing between
`techniques()` and `prompts.task_prompt` is checked anywhere else.

`data_processor` is deliberately NOT a dependency of this package, not even a dev one: its path source cannot
resolve inside the generator build context, so declaring it breaks `uv sync --frozen` and the image stops
building (see pyproject). `make test-integration` supplies it at run time with `--with-editable
../data-processor`. It therefore stays out of the generator image, so in production `techniques()` takes the
documented degradation path and returns a `skipped` reason instead of failing -- which one test covers.

The LLM is a `FakeClient` throughout: no API key, no network. Run with

    uv run pytest -m integration
"""

import json
import uuid

import pytest

from generator import agent, retrieve as R
from generator.llm import FakeClient

pytestmark = pytest.mark.integration

SNAPSHOT = "test-snapshot"


@pytest.fixture(scope="module")
def monkeypatch_module():
    """pytest's own `monkeypatch` is function-scoped; the HTTP fixture below is module-scoped."""
    mp = pytest.MonkeyPatch()
    yield mp
    mp.undo()

# Manual chunks an obelisk query should reach. The first is the target; the rest are a corpus, not padding --
# retrieval into a collection of one is vacuous, and BM25 scores a term present in most of a tiny corpus at or
# below zero, so below about four documents the lexical half returns nothing at all.
CHUNKS = [
    ("21005-1", "Fallingwater", 1, 20, "7",
     "Taper the tower by stepping each course in one stud per side, keeping the obelisk square as it rises.",
     ["Brick 2 x 2 White", "Plate 2 x 2 White"]),
    ("21005-1", "Fallingwater", 1, 21, "8",
     "Cap the shaft with four slope bricks meeting at the top to form a pyramidion.",
     ["Slope 45 2 x 2 White"]),
    ("10234-1", "Sydney Opera House", 1, 12, "1",
     "Attach the first shell rib to the podium using the hinge plates.", ["Hinge Plate 1 x 4 White"]),
    ("10234-1", "Sydney Opera House", 1, 13, "2",
     "Repeat the rib assembly for the second shell, mirrored.", ["Hinge Plate 1 x 4 White"]),
    ("10189-1", "Taj Mahal", 1, 30, "4",
     "Build the dome in rings of curved slopes, each ring one plate higher than the last.", ["Slope Curved 4 x 1"]),
    ("10189-1", "Taj Mahal", 1, 31, "5",
     "Set the four minarets on their bases, one at each corner of the plinth.", ["Brick Round 1 x 1 White"]),
]

TAPER = "21005-1/b1/p020/s7"      # chunks.chunk_id for the first record above


def records():
    return [{"set_num": s, "name": n, "booklet": b, "page": p, "step": st, "text": t, "parts": list(parts),
             "snapshot_id": SNAPSHOT, "source": "step", "model": "test", "page_type": "step",
             "needs_review": False}
            for s, n, b, p, st, t, parts in CHUNKS]


@pytest.fixture(scope="module")
def indexed(tmp_path_factory):
    """A real Chroma index under DATA_DIR, built through data_processor's own embed path.

    DATA_DIR rather than CHROMA_HOST because that is the branch `techniques()` guards with its
    `processed/chroma` existence check, and it needs no compose service. The HTTP branch is covered at the
    bottom of this file.

    The patched environment is released before the value is handed back, not held for the life of the module:
    every test below sets DATA_DIR for itself, and a module-scoped fixture that kept CHROMA_HOST deleted would
    silently skip the HTTP tests further down.
    """
    dp_embed = pytest.importorskip("data_processor.embed", reason="data_processor is supplied at run time "
                                   "(--with-editable ../data-processor); it is not a dependency of this package")
    store = pytest.importorskip("data_processor.store")
    data_dir = tmp_path_factory.mktemp("dp-data")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATA_DIR", str(data_dir))
        mp.delenv("CHROMA_HOST", raising=False)
        try:
            col = store.collection()
        except Exception as e:                      # chromadb itself unusable here
            pytest.skip(f"a real ChromaDB is not available here: {e}")
        try:
            dp_embed.embed_records(records(), collection=col, log=None)
        except Exception as e:
            # Only the embedding model's first use can fail environmentally (it downloads on demand);
            # anything else is a real regression and must fail rather than skip.
            if "onnx" in str(e).lower() or "download" in str(e).lower() or isinstance(e, (OSError, ConnectionError)):
                pytest.skip(f"the embedding model is not available here: {e}")
            raise
    return data_dir


@pytest.fixture
def local_index(indexed, monkeypatch):
    """Point `techniques()` at the on-disk index, explicitly. CHROMA_HOST may be set in the environment (it is
    in CI, and when these are run against a server), and it takes priority inside `store.client()`."""
    monkeypatch.setenv("DATA_DIR", str(indexed))
    monkeypatch.delenv("CHROMA_HOST", raising=False)
    return indexed


def test_techniques_returns_real_hits_from_a_real_index(local_index):
    """The live path: Chroma's vectors, data_processor's hybrid ranking, our formatting. A fake cannot show
    that the hit dicts still carry the keys `techniques()` reads off them."""
    text, info = R.techniques("monument obelisk Washington Monument tapering square shaft", n=4)
    assert "skipped" not in info, info
    assert info["ids"], "no hits from the real index"
    assert TAPER in info["ids"], f"the tapering chunk should rank; got {info['ids']}"
    assert text.startswith("Techniques from official LEGO manuals (retrieved):")
    assert "stepping each course" in text


def test_every_retrieved_line_is_a_real_document_from_the_index(local_index):
    """Each formatted line must be a chunk that is actually in the collection, not something assembled on the
    way out: the generator shows these to the model as fact."""
    text, _ = R.techniques("pyramidion cap on a square shaft", n=4)
    lines = text.splitlines()[1:]
    assert lines, "no lines to check"
    for line in lines:
        # chunks.document() prefixes "<name> (<set>), step <n>: " and appends the parts list, so the stored
        # step text is in the middle of the line rather than at its start.
        assert any(body in line for _s, _n, _b, _p, _st, body, _parts in CHUNKS), line


def test_without_an_index_it_degrades_instead_of_failing(tmp_path, monkeypatch):
    """Production behaviour, and it has two shapes depending on where this runs.

    In the generator image `data_processor` is not installed at all, so `techniques()` returns on its import
    guard. Under `make test-integration` the package is present but there is no index and no CHROMA_HOST, so
    the `processed/chroma` existence check catches it instead. Both are correct; the contract they share is
    that the generator carries on with empty text and a recorded reason, and never raises.

    This test deliberately does not skip when the package is missing: the no-package path is the one that runs
    in CI, so it is the one most worth asserting.
    """
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("CHROMA_HOST", raising=False)
    text, info = R.techniques("anything at all")
    assert text == ""
    assert info["skipped"]
    try:
        import data_processor         # noqa: F401
    except ImportError:
        assert "not installed" in info["skipped"], info
    else:
        assert "no CHROMA_HOST and no local index" in info["skipped"], info


def test_the_retrieved_text_reaches_the_prompt_the_model_is_sent(indexed, obelisk, tmp_path, monkeypatch):
    """The whole point of retrieval, end to end: index -> data_processor -> techniques() -> task prompt.

    The LLM is a FakeClient, so `seen[0]` is verbatim what a real model would have received. Nothing else
    checks that `tech_text` survives the trip through `prompts.task_prompt`.
    """
    monkeypatch.setenv("DATA_DIR", str(indexed))
    monkeypatch.delenv("CHROMA_HOST", raising=False)
    spec_file, (_, _, fixed) = obelisk
    client = FakeClient([fixed])
    cfg = agent.Config(engine="massing", target=400, max_fix=0, n_examples=2, full_examples=1,
                       use_techniques=True, data_dir=tmp_path / "compile")

    summary = agent.generate("Washington Monument", client, tmp_path / "out", cfg, spec_file=spec_file)

    assert client.seen, "the model was never sent anything"
    task = client.seen[0]["text"]
    assert "Techniques from official LEGO manuals (retrieved):" in task
    assert "stepping each course" in task, "the retrieved chunk did not reach the prompt"
    assert summary["key"] == "obelisk"


def test_the_trace_records_which_chunks_were_retrieved(indexed, obelisk, tmp_path, monkeypatch):
    """The trace is the audit trail for a generated building: it must name the chunks the model was shown,
    so a bad suggestion can be traced back to the manual page it came from."""
    monkeypatch.setenv("DATA_DIR", str(indexed))
    monkeypatch.delenv("CHROMA_HOST", raising=False)
    spec_file, (_, _, fixed) = obelisk
    cfg = agent.Config(engine="massing", target=400, max_fix=0, n_examples=2, full_examples=1,
                       use_techniques=True, data_dir=tmp_path / "compile")
    out = tmp_path / "out"

    agent.generate("Washington Monument", FakeClient([fixed]), out, cfg, spec_file=spec_file)

    (trace_file,) = out.glob("*.trace.jsonl")
    events = [json.loads(ln) for ln in trace_file.read_text().splitlines()]
    (retrieve_event,) = [e for e in events if e.get("event") == "retrieve"]
    ids = retrieve_event["techniques"]["ids"]
    assert ids and all(i.count("/") == 3 for i in ids), ids      # set/booklet/page/step chunk ids
    assert TAPER in ids


# ---------------------------------------------------------------- over HTTP, as compose runs it

# `techniques()` branches on CHROMA_HOST: when it is set it skips the local `processed/chroma` existence check
# and goes straight to `store.collection()`, which builds an HttpClient. That is the branch every deployed
# service takes -- docker compose sets CHROMA_HOST=chromadb on this service -- and it is a different client
# against a different Chroma implementation than the on-disk tests above.
#
# Skips when nothing is listening, so it runs in a compose-backed CI job and stays quiet on a laptop:
#
#     uv run chroma run --path /tmp/chroma --port 8111 &
#     CHROMA_HOST=localhost CHROMA_PORT=8111 uv run pytest -m integration

def _reachable_client():
    """A live HTTP client, or None if CHROMA_HOST is unset, data_processor is missing, or nothing answers.

    Only those three cases return None. Anything that goes wrong *after* a server has answered is a real
    failure and is left to raise, because a fixture that turns every error into a skip can go green for
    reasons that are bugs.
    """
    import os
    if not os.environ.get("CHROMA_HOST"):
        return None
    try:
        import chromadb
        import data_processor                                      # noqa: F401
    except ImportError:
        return None
    try:
        client = chromadb.HttpClient(host=os.environ["CHROMA_HOST"],
                                     port=int(os.environ.get("CHROMA_PORT", "8000")))
        client.heartbeat()
    except Exception:
        return None
    return client


@pytest.fixture(scope="module")
def served(monkeypatch_module):
    """The corpus in a collection of this run's own, over HTTP.

    Never the default `manual_steps`: a server reached over CHROMA_HOST is somebody's real index, and this
    fixture writes into whatever it is given. Pointed at the compose stack it destroyed the corpus `make embed`
    had built. `CHROMA_COLLECTION` keeps the production path (`store.collection()`) while sending it somewhere
    disposable, and the collection is dropped afterwards.
    """
    client = _reachable_client()
    if client is None:
        pytest.skip("no CHROMA_HOST, nothing listening there, or no data_processor "
                    "(set CHROMA_HOST/CHROMA_PORT and install data_processor to run these)")
    from data_processor import embed as dp_embed, store

    name = f"test_integration_{uuid.uuid4().hex[:12]}"
    monkeypatch_module.setenv("CHROMA_COLLECTION", name)
    col = store.collection(client)
    assert col.name == name, f"the override did not take: working in {col.name!r}"
    dp_embed.embed_records(records(), collection=col, log=None)
    try:
        yield col
    finally:
        try:
            client.delete_collection(name)
        except Exception as e:
            print(f"warning: could not drop the test collection {name}: {e}")


def test_techniques_reaches_a_chroma_server_over_http(served, tmp_path, monkeypatch):
    """With CHROMA_HOST set and no local index anywhere, retrieval must still work: the host branch has to be
    taken, and `store.collection()` has to reach the server rather than making a folder."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))       # deliberately empty: no processed/chroma here
    text, info = R.techniques("monument obelisk Washington Monument tapering square shaft", n=4)
    assert "skipped" not in info, info
    assert TAPER in info["ids"]
    assert "stepping each course" in text
    assert not (tmp_path / "processed" / "chroma").exists(), "it fell back to a local index despite CHROMA_HOST"


def test_the_served_chunks_reach_the_prompt(served, obelisk, tmp_path, monkeypatch):
    """The compose path end to end: chromadb service -> data_processor -> techniques() -> the model's prompt."""
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    spec_file, (_, _, fixed) = obelisk
    client = FakeClient([fixed])
    cfg = agent.Config(engine="massing", target=400, max_fix=0, n_examples=2, full_examples=1,
                       use_techniques=True, data_dir=tmp_path / "compile")
    agent.generate("Washington Monument", client, tmp_path / "out", cfg, spec_file=spec_file)
    assert "stepping each course" in client.seen[0]["text"]
