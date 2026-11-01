"""Curated teacher examples: real buildings written as massing programs (distillation set).

Programs live in curated/<key>.js; their spec prompts (several paraphrases per building, all kept in the same split)
and provenance live in curated/specs.jsonl, one line per building:

    {"key", "name", "family", "teacher", "prompts": [...], "sources": "..."}

teacher is "claude-opus-5-5 (agent)" for the programs written for this dataset, and
"human (massing.js, Milestone 1)" for the 13 BUILDINGS entries converted by convert_builtin.py.
"""

from __future__ import annotations

import json
from pathlib import Path

CURATED_DIR = Path(__file__).resolve().parent / "curated"


def load_curated(curated_dir: Path | None = None) -> list[dict]:
    d = curated_dir or CURATED_DIR
    specs_file = d / "specs.jsonl"
    if not specs_file.exists():
        return []
    out = []
    for line in specs_file.read_text().splitlines():
        if not line.strip():
            continue
        s = json.loads(line)
        p = d / f"{s['key']}.js"
        if not p.exists():
            raise FileNotFoundError(f"curated spec {s['key']} has no program {p}")
        out.append({**s, "path": p})
    keys = [c["key"] for c in out]
    dup = {k for k in keys if keys.count(k) > 1}
    if dup:
        raise ValueError(f"duplicate curated keys: {sorted(dup)}")
    return out
