"""chunks.jsonl -> ChromaDB.

Chroma embeds each document itself, with all-MiniLM-L6-v2 (384 dimensions) run through
onnxruntime. We never compute a vector by hand: the same function has to encode both the
stored chunks and the query, and letting Chroma own it is what guarantees that.

upsert rather than add, keyed on the chunk id, so re-running after a partial caption pass
updates rows instead of duplicating them.
"""

import functools
import sys

from . import chunks, store

BATCH = 100

# all-MiniLM-L6-v2 reads 256 word-pieces and silently drops the rest. document() puts the
# parts list last precisely so that tail is what falls off -- Chroma stores the full text,
# so BM25 still matches every part name from the untruncated document, and only the dense
# vector loses them. Narrative overflowing this is the case worth knowing about, and until
# now nothing measured it: the caption prompt's 120-word cap is the only other guard, and
# it is calibrated to this limit rather than the other way round. A model with a 512-piece
# window (bge-small-en-v1.5) would end it, either by writing an embedding function around
# that model's ONNX export or in one line through sentence-transformers and a torch
# dependency -- a trade worth making only once the count below says it is costing us.
LIMIT = 256


# Returns a function counting the word-pieces the embedder sees, or None if unavailable.
@functools.lru_cache(maxsize=1)
def piece_counter():
    """A word-piece counter built on its own tokenizer instance.

    Its own, because counting needs truncation and padding switched off and the embedding
    function's tokenizer must keep both: sharing the object would quietly change the
    vectors being written.
    """
    try:
        from chromadb.utils import embedding_functions
        ef = embedding_functions.ONNXMiniLM_L6_V2()
        ef(["warm"])                       # first call loads the model and tokenizer
        tok = ef.tokenizer
        tok.no_truncation()
        tok.no_padding()
        return lambda text: len(tok.encode(text).ids)
    except Exception:
        return None                        # counting is diagnostic; never fail an embed over it


# Returns (chunk id, word-pieces) for every record whose document overflows the window.
def over_limit(records: list[dict], count, limit: int = LIMIT) -> list[tuple[str, int]]:
    out = []
    for r in records:
        n = count(chunks.document(r))
        if n > limit:
            out.append((chunks.chunk_id(r["set_num"], r["booklet"], r["page"],
                                        r.get("step")), n))
    return out


# Warns about any chunk the embedder will read only part of.
def report_truncation(records: list[dict], log=sys.stderr, limit: int = LIMIT) -> int:
    """Prints one line per over-long chunk and returns how many there were."""
    count = piece_counter()
    if not count or not log:
        return 0
    long = over_limit(records, count, limit)
    for cid, n in long:
        print(f"  truncated  {cid}  {n} word-pieces, {n - limit} past the {limit} "
              f"the embedder reads", file=log)
    if long:
        print(f"  {len(long)}/{len(records)} chunks exceed {limit} word-pieces -- the tail "
              f"of each is missing from its vector (BM25 still reads it in full)", file=log)
    return len(long)


# Upserts records into ChromaDB in batches, letting Chroma compute the vectors.
def embed_records(records: list[dict], collection=None, batch: int = BATCH, log=sys.stderr) -> int:
    """Upsert records into the collection. Returns how many went in."""
    col = collection if collection is not None else store.collection()
    report_truncation(records, log=log)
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
