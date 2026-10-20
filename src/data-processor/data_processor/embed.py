"""chunks.jsonl -> ChromaDB.

Chroma embeds each document itself, with all-MiniLM-L6-v2 (384 dimensions) run through
onnxruntime. We never compute a vector by hand: the same function has to encode both the
stored chunks and the query, and letting Chroma own it is what guarantees that.

upsert rather than add, keyed on the chunk id, so re-running after a partial caption pass
updates rows instead of duplicating them.
"""

import sys

from . import chunks, store

BATCH = 100


# Upserts records into ChromaDB in batches, letting Chroma compute the vectors.
def embed_records(records: list[dict], collection=None, batch: int = BATCH, log=sys.stderr) -> int:
    """Upsert records into the collection. Returns how many went in."""
    col = collection if collection is not None else store.collection()
    total = 0
    for i in range(0, len(records), batch):
        window = records[i:i + batch]
        col.upsert(
            ids=[chunks.chunk_id(r["set_num"], r["booklet"], r["page"], r.get("step"))
                 for r in window],
            documents=[chunks.document(r) for r in window],
            metadatas=[chunks.metadata(r) for r in window],
        )
        total += len(window)
        if log:
            print(f"  embedded {total}/{len(records)}", file=log)
    return total
