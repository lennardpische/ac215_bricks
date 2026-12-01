"""ChromaDB: where the vectors live.

Two ways to reach it, because the container and a laptop are different situations:
  - CHROMA_HOST set (docker compose sets it to the chromadb service) -> HTTP client
  - otherwise -> a persistent on-disk client under /data/processed/chroma (or CHROMA_PATH)

Same collection either way, so `embed` in the container and `query` on your laptop are
talking about the same thing as long as ./data is the shared folder.
"""

import os
from pathlib import Path

import chromadb

from . import config

COLLECTION = "manual_steps"


def collection_name() -> str:
    """The collection to work in. `CHROMA_COLLECTION` overrides the default.

    This exists so tests can take their own namespace. A test that writes through `collection()` writes into
    whatever Chroma `CHROMA_HOST` points at, and the integration suites both seed and delete what they find --
    pointed at the compose stack, that destroys the real `manual_steps` index. The name is read on every call,
    not captured at import, so it can be set per test.
    """
    return os.environ.get("CHROMA_COLLECTION") or COLLECTION


def local_path():
    """The on-disk index used when CHROMA_HOST is unset. `CHROMA_PATH` overrides it: the api-service image bakes
    the index in at /app/rag/chroma, outside /data, so a bind-mounted ./data cannot hide it."""
    p = os.environ.get("CHROMA_PATH")
    return Path(p) if p else config.data_dir() / "processed" / "chroma"


# Connects to ChromaDB over HTTP in the container, or to a local folder otherwise.
def client():
    host = os.environ.get("CHROMA_HOST")
    if host:
        return chromadb.HttpClient(host=host, port=int(os.environ.get("CHROMA_PORT", "8000")))
    path = local_path()
    path.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(path))


# Returns the chunk collection, created with cosine distance.
def collection(c=None):
    """The collection, created with cosine distance.

    Chroma's default is squared L2. For normalized sentence embeddings that ranks the
    same, but cosine distance is bounded 0..2 and reads as a similarity, so the numbers
    we print in the README mean something. It also keeps the ranking correct if the
    embedding model is ever swapped for one that does not normalize.
    """
    c = c or client()
    return c.get_or_create_collection(name=collection_name(), metadata={"hnsw:space": "cosine"})
