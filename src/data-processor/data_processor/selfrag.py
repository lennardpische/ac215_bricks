"""Self-RAG (Lecture 5, slides 73-100), scoped to what a retrieval-only pipeline can use.

The lecture lists three limitations of advanced RAG; the first and third are ours:
relevance of a chunk to the query is not guaranteed, and retrieval is not always needed.
The second -- whether a generated answer is supported by its chunks -- cannot apply here,
because Milestone 2 has no generation step.

So two of the four reflection tokens are implemented:

    Retrieve  -- is retrieval worth doing for this query at all?
    IsREL     -- does this chunk actually help answer it?

IsSUP and IsUSE grade a generated response against its context, and arrive in Milestone 3
with the massing-program prompt.
"""

import json

MODEL = "claude-haiku-5-5"

RETRIEVE_SCHEMA = {
    "type": "object",
    "properties": {
        "retrieve": {"type": "boolean"},
        "reason": {"type": "string"},
    },
    "required": ["retrieve", "reason"],
    "additionalProperties": False,
}

RETRIEVE_SYSTEM = """You decide whether a question needs looking up in a library of LEGO \
building-step descriptions mined from official instruction booklets.

Answer true when the question is about how to physically build something out of bricks -- \
spanning a gap, supporting an overhang, hiding a seam, attaching a module, shaping a curve.

Answer false when the question is general knowledge, about architecture rather than \
construction, or something no build step could answer. Retrieving anyway would be slower \
and would pull in irrelevant context."""

REL_SCHEMA = {
    "type": "object",
    "properties": {
        "grades": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "index": {"type": "integer"},
                    "relevant": {"type": "boolean"},
                    "why": {"type": "string"},
                },
                "required": ["index", "relevant", "why"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["grades"],
    "additionalProperties": False,
}

REL_SYSTEM = """You judge whether each retrieved LEGO build-step description provides \
information that actually helps answer the query (the IsREL check).

Mark a candidate relevant only if the technique it describes bears on what was asked. \
Sharing vocabulary is not enough. Give a short reason either way."""


# The Retrieve token: decides whether this query needs the vector store at all.
def should_retrieve(client, query: str, *, model: str = MODEL) -> dict:
    r = client.messages.create(
        model=model, max_tokens=500, system=RETRIEVE_SYSTEM,
        output_config={"effort": "medium",
                       "format": {"type": "json_schema", "schema": RETRIEVE_SCHEMA}},
        messages=[{"role": "user", "content": query}],
    )
    return json.loads(next(b.text for b in r.content if b.type == "text"))


# The IsREL token: drops retrieved chunks that do not actually bear on the query.
def filter_relevant(client, query: str, hits: list[dict], *, model: str = MODEL) -> dict:
    """Returns {'kept': [...], 'dropped': [...]}, each hit carrying the reason it was judged."""
    if not hits:
        return {"kept": [], "dropped": []}

    listing = "\n\n".join(f"[{i}] {h['document']}" for i, h in enumerate(hits))
    r = client.messages.create(
        model=model, max_tokens=16000, system=REL_SYSTEM,
        output_config={"effort": "medium",
                       "format": {"type": "json_schema", "schema": REL_SCHEMA}},
        messages=[{"role": "user",
                   "content": f"Query: {query}\n\nCandidates:\n\n{listing}"}],
    )
    graded = {g["index"]: g for g in
              json.loads(next(b.text for b in r.content if b.type == "text"))["grades"]}

    kept, dropped = [], []
    for i, hit in enumerate(hits):
        g = graded.get(i, {"relevant": True, "why": "not graded"})
        h = dict(hit)
        h["isrel"] = g["relevant"]
        h["isrel_why"] = g["why"]
        (kept if g["relevant"] else dropped).append(h)
    return {"kept": kept, "dropped": dropped}
