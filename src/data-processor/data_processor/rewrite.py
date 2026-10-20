"""Query manipulation (Lecture 5, slides 38-41), the other half of pre-retrieval.

The lecture names two problems with a raw query: it can be *cluttered* -- buried in
irrelevant context -- or *ambiguous*, lacking the detail needed to find anything. Both
are fixed by rewriting it before it reaches the retriever.

For this corpus the useful rewrite is a translation. Chunks are written in builder's
vocabulary, because the captioning prompt asks for it: spanning, bridging, cantilevering,
locking, offsetting. A question arrives in other terms -- "the compiler keeps dropping
cells where the tower steps out" -- and the gap between those two vocabularies is exactly
what dense retrieval is worst at closing.

Slide 41 is the warning: its rewritten query invents specifics the user never mentioned
and ends up "completely made up by the LLM". So the prompt below forbids adding
constraints, and the CLI prints both versions, so any drift is visible rather than silent.
"""

import json

MODEL = "claude-haiku-5-5"

SCHEMA = {
    "type": "object",
    "properties": {
        "rewritten": {"type": "string", "description": "the query to search with"},
        "changed": {"type": "boolean", "description": "false if the original was already fine"},
        "why": {"type": "string", "description": "one short clause naming what changed"},
    },
    "required": ["rewritten", "changed", "why"],
    "additionalProperties": False,
}

SYSTEM = """You rewrite a question so it searches well against descriptions of LEGO \
building steps, mined from official instruction booklets.

Those descriptions are written in builder's terms: a plate *spans* an opening, *bridges* a \
gap, *cantilevers* over a support, *locks* two layers together, *offsets* a wall by a half \
stud, *closes* a hollow section. Rewrite the question into that vocabulary.

Two fixes, and nothing else:

- Cluttered: strip the surrounding story and keep the question. "I'm building the Empire \
State Building and the compiler keeps dropping cells where it steps back, what do I do" \
becomes "supporting a section that steps out past the wall below".
- Vague: name the construction problem the question implies. "how do I do the top bit" \
becomes "building a tapered upper section" only if the question makes that clear.

Do not add constraints the question did not contain -- no part sizes, no building names, \
no piece counts that were not mentioned. Inventing detail sends the search somewhere the \
user never asked about. If the question is already a clear technique question, return it \
unchanged and set changed to false."""


# Rewrites a query into the vocabulary the chunks are written in, before it reaches the retriever.
def rewrite_query(client, query: str, *, model: str = MODEL) -> dict:
    """Returns {'rewritten', 'changed', 'why'}; the caller decides whether to use it."""
    r = client.messages.create(
        model=model, max_tokens=1000, system=SYSTEM,
        output_config={"effort": "medium",
                       "format": {"type": "json_schema", "schema": SCHEMA}},
        messages=[{"role": "user", "content": query}],
    )
    out = json.loads(next(b.text for b in r.content if b.type == "text"))
    # A rewrite that came back empty is worse than no rewrite.
    if not (out.get("rewritten") or "").strip():
        return {"rewritten": query, "changed": False, "why": "empty rewrite ignored"}
    return out
