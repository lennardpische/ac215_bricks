"""Canned caption responses and a stand-in collection, so tests need no API and no server."""


def caption(page_type="build_instructions", steps=(), needs_review=False, reason=""):
    return {"page_type": page_type, "needs_review": needs_review,
            "review_reason": reason, "steps": list(steps)}


def step(label, text="a plate is added", parts=()):
    return {"label": label, "text": text, "parts": list(parts)}


# Page 85 of Fallingwater: two callouts side by side, so two independent steps.
TWO_CALLOUTS = caption(steps=[
    step("3", "A 2x3 plate squares off the near-left end.", ["1x tan 2x3 plate"]),
    step("4", "Two 1x2 tiles continue the smooth run.", ["2x tan 1x2 tile"]),
])

# Page 52: one callout over six sub-steps, folded into a single step 10.
SUB_STEPS = caption(steps=[step("10", "Six sub-steps build a module off-model.",
                                ["1x tan 4x6 plate"])])

# Page 95 seen alone: no callout, so nothing can be attributed to it.
CONTINUATION = caption("continuation", needs_review=True,
                       reason="no callout; cannot tell what attaches")

COVER = caption("non_instruction")


DEFAULT_META = {"set_num": "21005-1", "booklet": 1, "page": 1, "step": "1"}


class FakeCollection:
    """Enough of a Chroma collection for the retrieval functions.

    `docs` maps id -> text, or id -> (text, metadata) when a test needs to tell rows
    apart. `get` honours a `where` of {"$and": [{field: value}, ...]} because the code
    under test filters on one -- a fake that ignored it would pass a broken filter.
    """

    def __init__(self, docs):
        self._docs = {k: (v if isinstance(v, tuple) else (v, DEFAULT_META))
                      for k, v in docs.items()}

    # Returns True if a row's metadata satisfies a Chroma $and of equality clauses.
    @staticmethod
    def _matches(meta, where):
        if not where:
            return True
        return all(meta.get(f) == v
                   for clause in where["$and"] for f, v in clause.items())

    def get(self, include=None, where=None, **kw):
        ids = [i for i, (_, m) in self._docs.items() if self._matches(m, where)]
        return {"ids": ids, "documents": [self._docs[i][0] for i in ids],
                "metadatas": [self._docs[i][1] for i in ids]}

    def upsert(self, ids, documents, metadatas):
        for i, d, m in zip(ids, documents, metadatas):
            self._docs[i] = (d, m)

    def count(self):
        return len(self._docs)

    def query(self, query_texts, n_results=10, **kw):
        """Ranks by naive word overlap -- enough to give dense_search a plausible order."""
        q = set(query_texts[0].lower().split())
        scored = sorted(self._docs.items(),
                        key=lambda kv: -len(q & set(kv[1][0].lower().split())))[:n_results]
        return {"ids": [[i for i, _ in scored]],
                "documents": [[v[0] for _, v in scored]],
                "metadatas": [[v[1] for _, v in scored]],
                "distances": [[0.1 * n for n in range(len(scored))]]}


class FakeBlock:
    type = "text"

    def __init__(self, text):
        self.text = text


class FakeResponse:
    stop_reason = "end_turn"
    stop_details = None
    model = "fake"

    def __init__(self, payload):
        import json
        self.content = [FakeBlock(json.dumps(payload))]
        self.usage = type("U", (), {"input_tokens": 1, "output_tokens": 1})()


class FakeClient:
    """Returns canned JSON, so the re-ranker and Self-RAG can be tested without the API."""

    def __init__(self, payload):
        self._payload = payload
        self.calls = 0
        self.messages = self

    def create(self, **kw):
        self.calls += 1
        self.last = kw
        return FakeResponse(self._payload)


def hits(*texts):
    return [{"id": f"h{i}", "document": t,
             "metadata": {"name": "Fallingwater", "page": 85, "step": str(i)}}
            for i, t in enumerate(texts)]


class SequenceClient(FakeClient):
    """Returns a different canned payload per call, for testing multi-call flows."""

    def __init__(self, payloads):
        super().__init__(None)
        self._payloads = list(payloads)

    def create(self, **kw):
        self.calls += 1
        self.last = kw
        return FakeResponse(self._payloads.pop(0))
