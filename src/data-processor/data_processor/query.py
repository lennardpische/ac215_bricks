"""Hybrid retrieval: dense vectors and BM25, fused by reciprocal rank.

The two methods fail in different places, which is the whole argument for running both.
Dense matches meaning -- "overhang" finds "cantilever" with no shared words. BM25 matches
tokens -- "1x6 plate" finds exactly that, where an embedding puts 1x4, 1x6 and 1x8 almost
on top of each other because they are all small flat tan rectangles.

Fusion is by rank, not score: a cosine distance of 0.57 and a BM25 score of 8.7 are not
on comparable scales, and normalising them is guesswork. Ranks always are comparable.
"""

import re

from rank_bm25 import BM25Okapi

# Lecture 5 gives RRF as  sum_j  w_j * 1 / (k + r_j(d)),  with w_j and k as hyperparameters.
# k damps rank differences: at k=0 first place is worth twice second, at k=60 they are almost
# equal and agreement between the two methods decides instead. The lecture works its example
# at k=0; 60 is the usual default in practice. Both are exposed as flags.
RRF_K = 60
RRF_W = 0.5         # equal weight to each retriever, as in the lecture's example
CANDIDATES = 50     # how many each method contributes before fusion


# Splits text into lowercase alphanumeric tokens, keeping part sizes like 1x4 intact.
def tokenize(text: str) -> list[str]:
    """Lowercase alphanumeric runs.

    Deliberately keeps "1x4" as one token rather than splitting on the x: part dimensions
    are the exact strings BM25 is here to catch.
    """
    return re.findall(r"[a-z0-9]+", text.lower())


# Returns every document in the collection, for BM25 to index at query time.
def _corpus(collection):
    """Every document in the collection, for BM25 to index.

    Built in memory at query time rather than persisted: a few thousand chunks index in
    milliseconds, and there is no second store to fall out of sync with Chroma.
    """
    got = collection.get(include=["documents", "metadatas"])
    return list(zip(got["ids"], got["documents"], got["metadatas"]))


# Searches by meaning, comparing the query vector to the stored vectors.
def dense_search(collection, query: str, n: int = CANDIDATES) -> list[dict]:
    res = collection.query(query_texts=[query], n_results=n)
    return [
        {"id": i, "document": d, "metadata": m, "score": 1.0 - dist}
        for i, d, m, dist in zip(
            res["ids"][0], res["documents"][0], res["metadatas"][0], res["distances"][0]
        )
    ]


# Searches by keyword, scoring documents on how often the query's terms appear.
def bm25_search(collection, query: str, n: int = CANDIDATES) -> list[dict]:
    corpus = _corpus(collection)
    if not corpus:
        return []
    bm25 = BM25Okapi([tokenize(doc) for _, doc, _ in corpus])
    scores = bm25.get_scores(tokenize(query))
    ranked = sorted(zip(corpus, scores), key=lambda p: -p[1])[:n]
    return [
        {"id": i, "document": d, "metadata": m, "score": float(s)}
        for (i, d, m), s in ranked
        if s > 0
    ]


# Fuses several rankings by reciprocal rank, so incomparable scores never meet.
def rrf(rankings: dict[str, list[dict]], k: int = RRF_K,
        weights: dict[str, float] | None = None) -> list[dict]:
    """Reciprocal rank fusion: score(d) = sum over lists of 1 / (k + rank_in_that_list).

    Each hit keeps the rank it held in each method, so a result can be explained:
    "dense had this 6th, BM25 had it 1st" is why fusion moved it up.
    """
    weights = weights or {}
    merged: dict[str, dict] = {}
    for name, ranking in rankings.items():
        w = weights.get(name, RRF_W)
        for rank, hit in enumerate(ranking, start=1):
            entry = merged.setdefault(hit["id"], {**hit, "score": 0.0, "ranks": {}})
            entry["score"] += w / (k + rank)
            entry["ranks"][name] = rank
    return sorted(merged.values(), key=lambda h: -h["score"])


# Runs the chosen retrieval mode and returns the top n hits.
def search(collection, query: str, n: int = 5, mode: str = "hybrid",
           candidates: int = CANDIDATES, k: int = RRF_K,
           weights: dict[str, float] | None = None) -> list[dict]:
    if mode == "dense":
        return dense_search(collection, query, candidates)[:n]
    if mode == "bm25":
        return bm25_search(collection, query, candidates)[:n]
    if mode == "hybrid":
        return rrf({
            "dense": dense_search(collection, query, candidates),
            "bm25": bm25_search(collection, query, candidates),
        }, k=k, weights=weights)[:n]
    raise ValueError(f"unknown mode {mode!r}; use dense, bm25 or hybrid")


# Returns a sort key that orders step labels by number rather than alphabetically.
def _step_order(step: str) -> tuple[int, float, str]:
    """Sorts "2" before "10".

    Step labels are stored as strings because a page can carry "4a" or a deduplicated
    "7-2", but sorting them as strings puts step 10 before step 2 -- which matters because
    expand_to_page exists to hand the next stage a page in build order.
    """
    m = re.match(r"(\d+)", step or "")
    return (0, int(m.group(1)), step) if m else (1, 0, step)


# Returns every chunk from the same page as a hit, for fuller context.
def expand_to_page(collection, hit: dict) -> list[dict]:
    """Every chunk from the same page as this hit, in step order.

    Retrieve narrow, return wide: the match is one precise step, but step 4 usually only
    makes sense given step 3, so the prompt downstream gets the whole page.
    """
    m = hit["metadata"]
    got = collection.get(
        # booklet as well as page: every booklet restarts at page 1, so set+page alone
        # would pull booklet 2's page 12 into the context for booklet 1's page 12.
        where={"$and": [{"set_num": m["set_num"]}, {"booklet": int(m["booklet"])},
                        {"page": int(m["page"])}]},
        include=["documents", "metadatas"],
    )
    rows = list(zip(got["ids"], got["documents"], got["metadatas"]))
    rows.sort(key=lambda r: _step_order(r[2].get("step", "")))
    return [{"id": i, "document": d, "metadata": mm} for i, d, mm in rows]
