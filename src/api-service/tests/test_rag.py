"""RAG inside this image: the generator's technique retrieval finds LEGO-manual steps in the baked-in index.

The Dockerfile installs data_processor and builds the index at CHROMA_PATH from the committed captions. If either
is missing (a laptop venv without data_processor), these skip; in the image they must run.
"""

import os

import pytest

pytest.importorskip("data_processor")
pytest.importorskip("generator")

from generator import retrieve  # noqa: E402

needs_index = pytest.mark.skipif(not os.environ.get("CHROMA_PATH"), reason="no baked-in RAG index (CHROMA_PATH unset)")


@needs_index
def test_generation_retrieves_techniques_from_the_manuals(monkeypatch):
    monkeypatch.delenv("CHROMA_HOST", raising=False)
    text, info = retrieve.techniques("cantilevered overhang supported by a slab", n=3)
    assert "skipped" not in info, info
    assert len(info["ids"]) == 3
    assert text.startswith("Techniques from official LEGO manuals (retrieved):")


@needs_index
def test_an_empty_chroma_host_still_uses_the_baked_in_index(monkeypatch):
    """compose sets CHROMA_HOST= (empty) for this service, so .env's CHROMA_HOST=chromadb cannot redirect it."""
    monkeypatch.setenv("CHROMA_HOST", "")
    _, info = retrieve.techniques("tower with a pointed roof", n=2)
    assert "skipped" not in info, info
