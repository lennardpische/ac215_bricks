"""Command-line entrypoint for the generator container: the program-writing agent.

    generator generate --name "Lowell House" [--spec SPEC.json] --engine studio|massing [--model M]
                       [--max-fix 5] [--max-critique 0..6] --out DIR
    generator generate ... --client fake --fake-script SCRIPT.json      # offline, scripted model turns
    generator generate ... --client openai-compat --base-url http://host:8000/v1 --model brickedup

Writes DIR/<key>.js (the best program), DIR/<key>.trace.jsonl, DIR/<key>.summary.json. The key is the spec's
`key`, or the name lowercased with non-alphanumerics as dashes ("Lowell House" -> lowell-house).
Exit code 0 when the best program compiles and validates, 1 otherwise, 2 on bad arguments.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from . import agent, spec as specmod
from .llm import DEFAULT_MODEL, FakeClient, make_client


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="generator", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    g = sub.add_parser("generate", help="write, compile, fix and critique one building's program")
    g.add_argument("--name", required=True, help='building name, e.g. "Lowell House"')
    g.add_argument("--spec", type=Path, help="spec JSON (buildings-dataset row shape); otherwise looked up by name")
    g.add_argument("--engine", choices=["massing", "studio"], default="massing")
    g.add_argument("--client", choices=["anthropic", "fake", "openai-compat"], default="anthropic")
    g.add_argument("--model", help=f"model id (default {DEFAULT_MODEL} for anthropic)")
    g.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"], help="anthropic only")
    g.add_argument("--no-fallbacks", action="store_true", help="anthropic: no server-side refusal fallback (needed off the Claude API)")
    g.add_argument("--base-url", help="openai-compat endpoint (default $OPENAI_COMPAT_BASE_URL or http://localhost:8000/v1)")
    g.add_argument("--fake-script", type=Path, help="fake client: JSON list of turns (program strings, "
                   '{"program_file": path}, {"program": ..., "notes": ...} or {"text": ...})')
    g.add_argument("--max-fix", type=int, default=5, help="inner loop: fix attempts per draft/revision (default 5)")
    g.add_argument("--max-critique", type=int, default=0, choices=range(0, 7), metavar="0..6",
                   help="outer loop: critique/revise rounds (default 0)")
    g.add_argument("--target", type=int, default=1500, help="piece budget (default 1500; a spec's target_pieces wins)")
    g.add_argument("--version", default="0", help="compiler --version (default 0)")
    g.add_argument("--lookup", choices=["dataset", "online", "none"], default="dataset",
                   help="where to find a spec when --spec is not given (default: $DATA_DIR buildings.jsonl)")
    g.add_argument("--data-dir", type=Path, default=Path(os.environ.get("DATA_DIR", "./data")),
                   help="shared data folder, for the buildings dataset (default $DATA_DIR or ./data)")
    g.add_argument("--compile-dir", type=Path, help="compiler data dir (default OUT/<key>.compile)")
    g.add_argument("--language-ref", type=Path, help="language reference file (default: ENCODING.md or studio/LANGUAGE.md)")
    g.add_argument("--no-techniques", action="store_true", help="skip ChromaDB technique retrieval")
    g.add_argument("--out", type=Path, required=True)
    return p


def load_script(path: Path) -> list:
    items = json.loads(path.read_text())
    out = []
    for it in items:
        if isinstance(it, dict) and "program_file" in it:
            f = Path(it["program_file"])
            f = f if f.is_absolute() else path.parent / f
            out.append({"program": f.read_text(), "notes": it.get("notes", f"from {f.name}")})
        else:
            out.append(it)
    return out


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    if a.client == "fake":
        if not a.fake_script:
            print("generator: --client fake needs --fake-script", file=sys.stderr)
            return 2
        client = FakeClient(load_script(a.fake_script), model=a.model or "fake-model")
    elif a.client == "anthropic":
        client = make_client("anthropic", a.model, effort=a.effort, fallbacks=not a.no_fallbacks)
    else:
        client = make_client("openai-compat", a.model, base_url=a.base_url)

    sources = []
    if a.lookup == "dataset":
        sources = [specmod.DatasetSpecSource.default(a.data_dir)]
    elif a.lookup == "online":
        sources = [specmod.DatasetSpecSource.default(a.data_dir), specmod.OnlineSpecSource()]
    cfg = agent.Config(engine=a.engine, target=a.target, max_fix=a.max_fix, max_critique=a.max_critique,
                       version=a.version, language_ref=a.language_ref, data_dir=a.compile_dir,
                       use_techniques=not a.no_techniques)
    try:
        s = agent.generate(a.name, client, a.out, cfg, spec_file=a.spec, spec_sources=sources)
    except FileNotFoundError as e:
        print(f"generator: {e}", file=sys.stderr)
        return 2
    print(json.dumps({k: s.get(k) for k in ("key", "program", "best_version", "versions", "critique_rounds", "compiled",
                                             "valid", "score", "pieces", "quality", "stop_reason", "human_review")}, indent=2))
    return 0 if s.get("compiled") and s.get("valid") else 1


if __name__ == "__main__":
    sys.exit(main())
