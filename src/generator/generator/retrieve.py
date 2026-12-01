"""Stage 2 (retrieve): what the designer sees before drafting, besides the language reference.

  examples    working programs in the same language, most similar first: full code for the top `full`, the
              header (first lines) for the rest. Massing: the compiler's own massing.js programs, turned into
              program files by js/massing_examples.js (only the ones that compile standalone), plus
              js/examples/stepped-tower.js. Studio: src/compiler/studio/programs/*.js (workstream B), when present.
  techniques  manual-step chunks from ChromaDB (data-processor's `manual_steps`), when data_processor is
              installed and a Chroma index is reachable; otherwise skipped, and the trace says why.

Paths default to the installed compiler package (so they work in the container: /compiler/...) and can be
overridden with env GENERATOR_STUDIO_DIR (the folder holding LANGUAGE.md and programs/).
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

from compiler import cli as compiler_cli

COMPILER_JS = compiler_cli.JS_ENTRY.parent                      # src/compiler/js
MASSING_JS = COMPILER_JS / "massing.js"
ENCODING_MD = COMPILER_JS / "ENCODING.md"
EXAMPLE_PROGRAM = COMPILER_JS / "examples" / "stepped-tower.js"
EXTRACTOR = Path(__file__).resolve().parent / "js" / "massing_examples.js"

# massing.js entries whose code only uses api.primitives (+ DEG), so they compile as standalone program files.
# The others (burj, petronas, shanghai, lowell, patneff) call private helpers (inPoly, lerp, BUILDINGS...).
# tests/test_retrieve.py compiles every one of these.
SELF_CONTAINED = ["cctv", "citic", "willis", "esb", "taipei", "washington", "giza", "arc"]

# What a building type suggests about which example to show (words in spec type/name/summary -> example keys).
TYPE_HINTS = {
    "tower": ["willis", "citic", "taipei", "esb"], "skyscraper": ["willis", "citic", "taipei", "esb"],
    "office": ["willis", "esb", "cctv"], "cantilever": ["cctv"], "lean": ["cctv"],
    "obelisk": ["washington"], "monument": ["washington", "arc", "giza"], "memorial": ["washington"],
    "pyramid": ["giza"], "tomb": ["giza"], "arch": ["arc"], "gate": ["arc"],
    "house": ["arc", "esb"], "hall": ["arc", "esb"], "residence": ["arc", "esb"], "college": ["arc", "esb"],
    "church": ["arc", "taipei"], "museum": ["arc", "cctv"], "pagoda": ["taipei"],
}


def studio_dir() -> Path:
    env = os.environ.get("GENERATOR_STUDIO_DIR")
    return Path(env) if env else COMPILER_JS.parent / "studio"


def language_reference(engine: str, path: Path | None = None) -> tuple[str, str]:
    """(text, path) of the language reference for the engine. Studio's LANGUAGE.md is provided by workstream A."""
    if engine == "massing":
        p = Path(path) if path else ENCODING_MD
    elif engine == "studio":
        p = Path(path) if path else studio_dir() / "LANGUAGE.md"
    else:
        raise ValueError(f"unknown engine {engine!r}")
    if not p.exists():
        raise FileNotFoundError(
            f"language reference for the {engine} engine not found: {p}. "
            + ("Workstream A adds src/compiler/studio/LANGUAGE.md; set GENERATOR_STUDIO_DIR or pass --language-ref."
               if engine == "studio" else ""))
    return p.read_text(), str(p)


@dataclass
class Example:
    key: str
    name: str
    source: str
    meta: dict = field(default_factory=dict)

    def header(self, n: int = 12) -> str:
        return "\n".join(self.source.splitlines()[:n]) + "\n  // ... (rest omitted)"


def massing_examples(keys: list[str] = SELF_CONTAINED) -> list[Example]:
    node = shutil.which("node")
    if node is None:
        raise RuntimeError("`node` not found on PATH; needed to read the compiler's example programs")
    out = subprocess.run([node, str(EXTRACTOR), str(MASSING_JS), ",".join(keys)], capture_output=True, text=True,
                         check=True, timeout=30)
    exs = [Example(e["key"], e["name"], e["source"], {"city": e["city"], "site": e["site"]}) for e in json.loads(out.stdout)]
    exs.append(Example("stepped-tower", "Stepped tower (example program)", EXAMPLE_PROGRAM.read_text(),
                       {"site": {"width": 40, "depth": 40, "height": 90}}))
    return exs


def studio_examples(programs_dir: Path | None = None) -> list[Example]:
    d = Path(programs_dir) if programs_dir else studio_dir() / "programs"
    if not d.is_dir():
        return []
    exs = []
    for f in sorted(d.glob("*.js")):
        src = f.read_text()
        m = re.search(r"title\s*:\s*[\"'`]([^\"'`]+)", src)
        exs.append(Example(f.stem, m.group(1) if m else f.stem, src, {"file": str(f)}))
    return exs


def _words(text: str) -> set[str]:
    return set(re.findall(r"[a-z]+", text.lower()))


def rank(spec: dict, examples: list[Example]) -> list[Example]:
    """Most similar first: type hints, shared words, then closeness in height and aspect ratio."""
    words = _words(" ".join(str(spec.get(k, "")) for k in ("name", "type", "summary")))
    hinted: list[str] = []
    for w in words:
        hinted += TYPE_HINTS.get(w, [])
    h = spec.get("height_m")

    def score(e: Example) -> float:
        s = 0.0
        if e.key in hinted:
            s += 3.0 - 0.5 * hinted.index(e.key) / max(1, len(hinted))
        s += 0.5 * len(words & _words(e.name + " " + e.source[:400]))
        site = e.meta.get("site") or {}
        if h and site.get("height"):
            s += 2.0 / (1.0 + abs(float(h) - site["height"]) / max(float(h), 1.0) * 4)
        if e.key == "stepped-tower":
            s += 0.75     # the documented minimal program; a good default when nothing else fits
        return s

    return sorted(examples, key=lambda e: -score(e))


def examples_block(spec: dict, engine: str, n: int = 4, full: int = 2) -> tuple[str, list[str]]:
    exs = massing_examples() if engine == "massing" else studio_examples()
    if not exs:
        return "", []
    ranked = rank(spec, exs)[:n]
    parts = []
    for i, e in enumerate(ranked):
        body = e.source if i < full else e.header()
        parts.append(f"### Example: {e.name} (`{e.key}`)\n```js\n{body.rstrip()}\n```")
    return "\n\n".join(parts), [e.key for e in ranked]


def techniques(query: str, n: int = 4) -> tuple[str, dict]:
    """Manual-step chunks from Chroma via data_processor, or ("", {skipped: why})."""
    try:
        from data_processor import query as dpq, store   # optional: not a dependency of this package
    except ImportError:
        return "", {"skipped": "data_processor not installed (uv pip install -e ../data-processor to enable)"}
    try:
        if not os.environ.get("CHROMA_HOST"):
            from data_processor import config
            local = os.environ.get("CHROMA_PATH") or config.data_dir() / "processed" / "chroma"
            if not Path(local).exists():
                return "", {"skipped": f"no CHROMA_HOST and no local index at {local}"}
        coll = store.collection()
        hits = dpq.search(coll, query, n=n, mode="hybrid")
    except Exception as e:
        return "", {"skipped": f"chroma query failed: {type(e).__name__}: {e}"}
    if not hits:
        return "", {"skipped": "no hits", "query": query}
    lines = [f"- {h['document'].strip()[:400]}" for h in hits]
    return "Techniques from official LEGO manuals (retrieved):\n" + "\n".join(lines), {
        "query": query, "ids": [h["id"] for h in hits]}
