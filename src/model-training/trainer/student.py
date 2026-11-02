"""Student generations for distillation: the fine-tuned model writes one program per real building, the compiler
grades it, and a teacher (another workstream) later corrects the failures.

    uv run python -m trainer.student --adapter D/models/R/adapter \
        --buildings docs/milestone3/data/buildings.jsonl,docs/milestone3/data/buildings-rest40.jsonl \
        --exclude-from docs/milestone3/data/train-v1/val.jsonl,docs/milestone3/data/train-v1/test.jsonl \
        --out docs/milestone3/training/distill/student-r0.jsonl

Buildings whose key appears as meta.building_key in the excluded splits (v1 val/test) are skipped, so the teacher
never sees held-out buildings. Prompts follow the v1 curated style (name, city, height, footprint size, type, a
short summary).
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import tempfile
import time
from pathlib import Path

from .data import extract_program
from .infer import generate_programs, load_model
from .render import compile_keep

ALWAYS_EXCLUDE = {"chrysler", "gherkin", "turning-torso", "pantheon", "pisa", "bank-of-china", "taj-mahal",
                  "brandenburg-gate", "willis", "transamerica", "jin-mao", "hagia-sophia", "flatiron", "washington"}


def _first_sentence(text: str, max_words: int = 30) -> str:
    s = re.split(r"(?<=[.!?])\s+", (text or "").strip())[0]
    words = s.split()
    return " ".join(words[:max_words]).rstrip(",;") + ("..." if len(words) > max_words else "")


def prompt_for(b: dict) -> str:
    parts = [f"{b['name']} in {b.get('city') or b.get('country') or 'an unknown city'}"]
    desc = []
    if b.get("type"):
        desc.append(f"a {b['type']}")
    if b.get("height_m"):
        desc.append(f"{b['height_m']:.0f} m tall")
    fp = b.get("footprint_m") or []
    if fp:
        xs, zs = [p[0] for p in fp], [p[1] for p in fp]
        w, d = max(xs) - min(xs), max(zs) - min(zs)
        shape = "roughly rectangular" if len(fp) <= 5 else f"{len(fp)}-sided"
        desc.append(f"on a {shape} footprint about {w:.0f} x {d:.0f} m")
    if b.get("levels"):
        desc.append(f"{b['levels']} levels")
    out = parts[0] + ": " + ", ".join(desc) + "."
    summ = _first_sentence(b.get("summary", ""))
    if summ:
        out += " " + summ
    return out


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--adapter", required=True)
    p.add_argument("--buildings", required=True, help="comma-separated buildings.jsonl files")
    p.add_argument("--exclude-from", default="", help="comma-separated contract jsonl files whose building_keys are excluded")
    p.add_argument("--out", required=True)
    p.add_argument("--max-new-tokens", type=int, default=700)
    p.add_argument("--repetition-penalty", type=float, default=1.1)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--dtype", default="auto")
    p.add_argument("--device", default="auto")
    p.add_argument("--limit", type=int)
    a = p.parse_args(argv)

    excl = set(ALWAYS_EXCLUDE)
    for f in filter(None, a.exclude_from.split(",")):
        for line in Path(f).read_text().splitlines():
            if line.strip():
                excl.add((json.loads(line).get("meta") or {}).get("building_key"))
    seen, recs = set(), []
    for f in a.buildings.split(","):
        for line in Path(f).read_text().splitlines():
            if not line.strip():
                continue
            b = json.loads(line)
            if b["key"] in excl or b["key"] in seen:
                continue
            seen.add(b["key"])
            recs.append(b)
    recs = recs[: a.limit] if a.limit else recs
    print(f"[student] {len(recs)} buildings (excluded {len(excl)} held-out keys)", file=sys.stderr, flush=True)

    model, tok = load_model(a.adapter, device=a.device, dtype=a.dtype)
    prompts = [prompt_for(b) for b in recs]
    t = time.time()
    gens = generate_programs(model, tok, prompts, a.max_new_tokens, a.batch_size, a.repetition_penalty)
    print(f"[student] generated {len(gens)} in {time.time() - t:.0f} s", file=sys.stderr, flush=True)
    del model

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    rows = []
    for b, pr, g in zip(recs, prompts, gens):
        prog = extract_program(g)
        with tempfile.TemporaryDirectory() as td:
            v, _, err = compile_keep(prog, f"student-{b['key']}", Path(td))
        if not err and not v.get("valid"):
            err = "; ".join(v.get("errors") or [])[-300:]
        rows.append({"id": f"student-r0-{b['key']}", "key": b["key"], "name": b["name"], "prompt": pr, "completion": prog,
                     "meta": {"building_key": b["key"], "engine": "massing", "source": "student"},
                     "compiled": bool(v.get("compiled")), "valid": bool(v.get("valid")), "score": v.get("score"),
                     "pieces": v.get("pieces"), "error": "" if v.get("valid") else err})
        print(f"[student] {b['key']} valid={rows[-1]['valid']} score={rows[-1]['score']}", file=sys.stderr, flush=True)
    out.write_text("".join(json.dumps(r) + "\n" for r in rows))
    n = len(rows)
    print(json.dumps({"out": str(out), "n": n, "compiled": sum(r["compiled"] for r in rows),
                      "valid": sum(r["valid"] for r in rows), "valid_rate": round(sum(r["valid"] for r in rows) / max(1, n), 3)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
