"""RAG inside this image: the generator's technique retrieval finds LEGO-manual steps in the baked-in index.

The Dockerfile installs data_processor and builds the index at CHROMA_PATH from the committed captions. If either
is missing inside the image, these fail; outside it (no CHROMA_PATH) they skip.
"""

import os

import pytest

# Skip only outside the image (no CHROMA_PATH). Inside it, a missing data_processor or index must FAIL, not skip.
# A marker, not a module-level importorskip: a skip at collection time shows up even under `-m integration`, and
# the Integration workflow fails on any skip. Unmarked tests are just deselected there.
needs_index = pytest.mark.skipif(not os.environ.get("CHROMA_PATH"), reason="outside the api-service image: no baked-in RAG index")


@needs_index
def test_generation_retrieves_techniques_from_the_manuals(monkeypatch):
    from generator import retrieve
    monkeypatch.delenv("CHROMA_HOST", raising=False)
    text, info = retrieve.techniques("cantilevered overhang supported by a slab", n=3)
    assert "skipped" not in info, info
    assert len(info["ids"]) == 3
    assert text.startswith("Techniques from official LEGO manuals (retrieved):")


@needs_index
def test_an_empty_chroma_host_still_uses_the_baked_in_index(monkeypatch):
    """compose sets CHROMA_HOST= (empty) for this service, so .env's CHROMA_HOST=chromadb cannot redirect it."""
    from generator import retrieve
    monkeypatch.setenv("CHROMA_HOST", "")
    _, info = retrieve.techniques("tower with a pointed roof", n=2)
    assert "skipped" not in info, info
