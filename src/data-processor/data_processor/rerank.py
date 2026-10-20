"""Post-retrieval re-ranking (Lecture 5, slides 55-69).

The retriever is fast and lossy: a bi-encoder compresses every chunk into 384 numbers
before it has ever seen the query, so "a simple score like cosine similarity might miss
key details". A re-ranker reads the query and the chunk *together* and scores the pair,
which is more accurate and far slower -- hence the two stages: retrieve 50 cheaply, then
re-rank those 50 carefully into the top 5.

The lecture's re-ranker is a cross-encoder (a BERT-like model over the pair). We use
Claude instead, for one reason: the usual cross-encoder ships with PyTorch, whose
linux wheel is 555 MB before its CUDA dependencies -- enough to roughly double a 2.2 GB
image. A single call that scores all candidates at
once costs less than loading that dependency, and the stage is off by default.
"""

import json

MODEL = "claude-haiku-5-5"      # a grading task; the capable model is spent on captioning

SCHEMA = {
    "type": "object",
    "properties": {
        "scores": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer", "description": "the candidate's number"},
                    "relevance": {"type": "integer",
                                  "description": "0 = unrelated, 100 = directly answers it"},
                },
                "required": ["index", "relevance"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["scores"],
    "additionalProperties": False,
}

SYSTEM = """You score how well each candidate LEGO building-technique description answers \
a query, so the best few can be shown.

Score 0-100 on whether the candidate describes the technique being asked about -- not on \
whether it mentions similar words. A step that places a brick near an overhang is not an \
answer to "how do I support an overhang"; a step that spans one with a plate is.

Return a score for every candidate index you are given, and nothing else."""


# Scores every candidate against the query in one call and returns the best n, reordered.
def rerank(client, query: str, hits: list[dict], *, n: int = 5, model: str = MODEL) -> list[dict]:
    """Re-order hits by relevance judged on the (query, chunk) pair rather than on vectors."""
    if not hits:
        return []

    listing = "\n\n".join(f"[{i}] {h['document']}" for i, h in enumerate(hits))
    response = client.messages.create(
        model=model,
        max_tokens=4000,
        system=SYSTEM,
        output_config={"effort": "medium",
                       "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user",
                   "content": f"Query: {query}\n\nCandidates:\n\n{listing}"}],
    )
    text = next(b.text for b in response.content if b.type == "text")
    scored = {s["index"]: s["relevance"] for s in json.loads(text)["scores"]}

    out = []
    for i, hit in enumerate(hits):
        h = dict(hit)
        h["relevance"] = scored.get(i, 0)
        out.append(h)
    # Stable on ties, so the retriever's own order breaks them.
    out.sort(key=lambda h: -h["relevance"])
    return out[:n]
