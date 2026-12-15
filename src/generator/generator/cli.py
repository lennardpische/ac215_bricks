"""Command-line entrypoint for the generator container: the program-writing agent.

    generator generate --name "Lowell House" [--spec SPEC.json] --engine studio|massing [--model M]
                       [--max-fix 5] [--max-critique 0..6] --out DIR
    generator generate ... --client fake --fake-script SCRIPT.json      # offline, scripted model turns
    generator generate ... --client openai-compat --base-url http://host:8000/v1 --model brickedup
    generator generate --name "Empire State Building" --engine brickspec --client student \
                       --student-adapter D/models/R/adapter --n 8 --repair-rounds 2 --fallback teacher --out DIR
    generator generate ... --engine brickspec --client fake --fake-script ROUNDS.json [--teacher-fake SCRIPT.json]

engine brickspec (the student agent, generator/brickspec_agent.py): best-of-N BrickSpec samples from the fine-tuned
student, repair rounds with the concrete defects, optional teacher cascade. Writes DIR/<key>.spec.json (compiler
`--spec-input`), DIR/<key>.trace.jsonl, DIR/<key>.summary.json; accepted teacher specs are appended to
$DATA_DIR/distill/escalations.jsonl.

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

from . import agent, brickspec_agent, designer, spec as specmod
from .llm import DEFAULT_MODEL, FakeClient, default_claude_client, make_client
from .student import FakeStudent, HFStudent, RemoteStudent


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="generator", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="command", required=True)
    g = sub.add_parser("generate", help="write, compile, fix and critique one building's program")
    g.add_argument("--name", required=True, help='building name, e.g. "Lowell House"')
    g.add_argument("--spec", type=Path, help="spec JSON (buildings-dataset row shape); otherwise looked up by name")
    g.add_argument("--engine", choices=["massing", "studio", "brickspec"], default="massing",
                   help="massing / studio: the program-writing agent; brickspec: the student agent (BrickSpec JSON)")
    g.add_argument("--agent", choices=["designer", "classic"], default=None,
                   help="engine studio: designer (default; photos, edits, renders, inspector, finish) or classic (submit-only "
                        "loop). engine massing always uses classic")
    g.add_argument("--max-turns", type=int, default=40, help="designer: model turns (default 40)")
    g.add_argument("--max-renders", type=int, default=16, help="designer: render images (default 16)")
    g.add_argument("--max-wall", type=float, default=float(os.environ.get("DESIGNER_MAX_WALL_S", "840")),
                   help="designer: seconds before it stops and keeps the best version (default 840, $DESIGNER_MAX_WALL_S)")
    g.add_argument("--no-photos", action="store_true", help="designer: no Wikimedia Commons photo search")
    g.add_argument("--photo", type=Path, action="append", default=[],
                   help="designer: a photo of the building from the user, the main reference (JPEG, PNG, GIF or WebP, under 5 MB)")
    g.add_argument("--no-web-search", action="store_true", help="designer: no web search server tool")
    g.add_argument("--client", choices=["anthropic", "vertex", "fake", "openai-compat", "student"], default=None,
                   help="the LLM (default: anthropic, or vertex when $CLAUDE_PROVIDER=vertex or only a GCP project is set; student for --engine brickspec). With brickspec, fake = FakeStudent "
                        "from --fake-script (a JSON list of rounds, each a list of completions)")
    g.add_argument("--model", help=f"model id (default {DEFAULT_MODEL} for vertex / anthropic)")
    g.add_argument("--effort", default="high", choices=["low", "medium", "high", "xhigh", "max"], help="vertex / anthropic only")
    g.add_argument("--no-fallbacks", action="store_true", help="anthropic: no server-side refusal fallback (vertex never uses it)")
    g.add_argument("--base-url", help="openai-compat endpoint (default $OPENAI_COMPAT_BASE_URL or http://localhost:8000/v1)")
    g.add_argument("--fake-script", type=Path, help="fake client: JSON list of turns (program strings, "
                   '{"program_file": path}, {"program": ..., "notes": ...} or {"text": ...})')
    g.add_argument("--max-fix", type=int, default=5, help="inner loop: fix attempts per draft/revision (default 5)")
    g.add_argument("--max-critique", type=int, default=0, choices=range(0, 7), metavar="0..6",
                   help="outer loop: critique/revise rounds (default 0)")
    g.add_argument("--target", type=int, help="piece budget (default 1500, brickspec 600; a spec's target_pieces wins for massing/studio)")
    g.add_argument("--version", default="0", help="compiler --version (default 0)")
    g.add_argument("--lookup", choices=["dataset", "online", "none"], default="dataset",
                   help="where to find a spec when --spec is not given (default: $DATA_DIR buildings.jsonl)")
    g.add_argument("--data-dir", type=Path, default=Path(os.environ.get("DATA_DIR", "./data")),
                   help="shared data folder, for the buildings dataset (default $DATA_DIR or ./data)")
    g.add_argument("--compile-dir", type=Path, help="compiler data dir (default OUT/<key>.compile)")
    g.add_argument("--language-ref", type=Path, help="language reference file (default: ENCODING.md or studio/LANGUAGE.md)")
    g.add_argument("--no-techniques", action="store_true", help="skip ChromaDB technique retrieval")
    g.add_argument("--out", type=Path, required=True)
    b = g.add_argument_group("engine brickspec (student agent)")
    b.add_argument("--student-base", default=os.environ.get("STUDENT_BASE"), help="student base model id (default $STUDENT_BASE, or the adapter's run card)")
    b.add_argument("--student-adapter", default=os.environ.get("STUDENT_ADAPTER"), help="LoRA adapter dir (default $STUDENT_ADAPTER)")
    b.add_argument("--student-url", default=os.environ.get("QWEN_URL") or None,
                   help="the Qwen server (src/model-deploy) to sample from instead of loading the model here (default $QWEN_URL)")
    b.add_argument("--student-fake", type=Path, default=os.environ.get("STUDENT_FAKE") or None,
                   help="use a FakeStudent from this rounds file instead of the HF model (default $STUDENT_FAKE)")
    b.add_argument("--device", default=os.environ.get("STUDENT_DEVICE", "auto"))
    b.add_argument("--n", type=int, default=4, help="samples per student round (default 4, at most 16)")
    b.add_argument("--repair-rounds", type=int, default=2, choices=range(0, 6), metavar="0..5", help="student repair rounds (default 2)")
    b.add_argument("--max-samples", type=int, help="total student samples budget (default n x (repair_rounds + 1))")
    b.add_argument("--temperature", type=float, default=0.8)
    b.add_argument("--top-p", type=float, default=0.95)
    b.add_argument("--max-new-tokens", type=int, help="per sample (default 512; with --student-url the server's default)")
    b.add_argument("--min-score", type=float, default=0.6, help="quality bar: best-of-N score (default 0.6)")
    b.add_argument("--max-silhouette", type=float, default=0.4, help="quality bar: silhouette error, when a reference exists (default 0.4)")
    b.add_argument("--max-aspect", type=float, default=0.3, help="quality bar: height/plan aspect error (default 0.3)")
    b.add_argument("--reference-spec", type=Path, help="gold BrickSpec (or spec-input file) whose silhouette is the reference")
    b.add_argument("--fallback", choices=["none", "teacher"], default="none", help="escalate to the teacher below the bar (default none)")
    b.add_argument("--teacher-rounds", type=int, default=2, help="teacher submissions (default 2)")
    b.add_argument("--teacher-fake", type=Path, default=os.environ.get("TEACHER_FAKE") or None,
                   help="teacher = FakeClient from this script (default $TEACHER_FAKE; otherwise anthropic with --model)")
    b.add_argument("--workers", type=int, default=1, help="parallel compiles per round (default 1)")
    b.add_argument("--student-rag", action=argparse.BooleanOptionalAction, default=os.environ.get("STUDENT_RAG", "0") == "1",
                   help="put retrieved LEGO-manual techniques in the student prompt (default $STUDENT_RAG == 1)")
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


def _sources(a) -> list:
    if a.lookup == "dataset":
        return [specmod.DatasetSpecSource.default(a.data_dir)]
    if a.lookup == "online":
        return [specmod.DatasetSpecSource.default(a.data_dir), specmod.OnlineSpecSource()]
    return []


def main_brickspec(a) -> int:
    if not 1 <= a.n <= 16:
        print("generator: --n must be 1..16", file=sys.stderr)
        return 2
    client = a.client or "student"
    if client not in ("student", "fake"):
        print("generator: --engine brickspec takes --client student (or fake)", file=sys.stderr)
        return 2
    script = a.fake_script if client == "fake" else a.student_fake
    if client == "fake" and not script:
        print("generator: --client fake needs --fake-script", file=sys.stderr)
        return 2
    try:
        if script:
            student = FakeStudent.from_file(script)
        elif a.student_url:
            student = RemoteStudent(a.student_url, temperature=a.temperature, top_p=a.top_p, max_new_tokens=a.max_new_tokens)
        else:
            student = HFStudent(a.student_base, a.student_adapter, a.device, temperature=a.temperature, top_p=a.top_p,
                                max_new_tokens=a.max_new_tokens or 512)
    except ValueError as e:
        print(f"generator: {e}", file=sys.stderr)
        return 2
    teacher = None
    if a.fallback == "teacher":
        teacher = (FakeClient(load_script(a.teacher_fake), model=a.model or "fake-teacher") if a.teacher_fake
                   else make_client(default_claude_client(), a.model, effort=a.effort, fallbacks=not a.no_fallbacks))
    cfg = brickspec_agent.Config(n=a.n, repair_rounds=a.repair_rounds, fallback=a.fallback, teacher_rounds=a.teacher_rounds,
                                 min_score=a.min_score, max_silhouette=a.max_silhouette, max_aspect=a.max_aspect, max_samples=a.max_samples,
                                 target=a.target or 600, workers=a.workers, rag=a.student_rag)
    try:
        s = brickspec_agent.generate(a.name, student, a.out, cfg, spec_file=a.spec, spec_sources=_sources(a), teacher=teacher,
                                     data_dir=a.data_dir, reference_spec=a.reference_spec)
    except (FileNotFoundError, ValueError) as e:
        print(f"generator: {e}", file=sys.stderr)
        return 2
    print(json.dumps({k: s.get(k) for k in ("key", "spec_input", "winner", "best_score", "shape_iou", "silhouette_error", "rounds",
                                             "student_samples", "candidates_tried", "usable", "escalated", "escalation_accepted",
                                             "valid", "pieces", "stop_reason", "defects", "human_review")}, indent=2))
    return 0 if s.get("valid") else 1


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    if a.photo and a.engine != "studio":
        print("generator: --photo needs --engine studio (the designer is the agent that looks at photos)", file=sys.stderr)
        return 2
    if a.engine == "brickspec":
        return main_brickspec(a)
    from .claude_client import make_designer_client, provider_from_env, web_search_tool
    a.client = a.client or provider_from_env()
    use_designer = a.engine == "studio" and (a.agent or "designer") == "designer" and a.client in ("anthropic", "vertex", "fake")
    if a.photo and not use_designer:
        print("generator: --photo needs the designer agent (engine studio, client anthropic, vertex or fake)", file=sys.stderr)
        return 2
    if use_designer:
        if a.client == "fake":
            if not a.fake_script:
                print("generator: --client fake needs --fake-script", file=sys.stderr)
                return 2
            client = FakeClient(load_script(a.fake_script), model=a.model or "fake-model")
        else:
            client = make_designer_client(a.client, a.model, effort=a.effort)
            if not a.no_web_search:
                client.server_tools = [web_search_tool(a.client)]
        cfg = designer.Config(target=a.target or 1500, max_turns=a.max_turns, max_renders=a.max_renders,
                              max_wall_s=a.max_wall, photos=not a.no_photos, use_techniques=not a.no_techniques,
                              language_ref=a.language_ref)
        try:
            s = designer.generate(a.name, client, a.out, cfg, spec_file=a.spec, spec_sources=_sources(a), user_photos=a.photo)
        except (FileNotFoundError, ValueError) as e:
            print(f"generator: {e}", file=sys.stderr)
            return 2
        print(json.dumps({k: s.get(k) for k in ("key", "program", "agent", "best_version", "versions", "finished", "compiled",
                                                 "valid", "score", "pieces", "stop_reason", "human_review", "usage")}, indent=2))
        return 0 if s.get("compiled") and s.get("valid") else 1
    if a.client == "student":
        print("generator: --client student needs --engine brickspec", file=sys.stderr)
        return 2
    if a.client == "fake":
        if not a.fake_script:
            print("generator: --client fake needs --fake-script", file=sys.stderr)
            return 2
        client = FakeClient(load_script(a.fake_script), model=a.model or "fake-model")
    elif a.client in ("vertex", "anthropic"):
        try:
            client = make_client(a.client, a.model, effort=a.effort, fallbacks=not a.no_fallbacks)
        except ValueError as e:
            print(f"generator: {e}", file=sys.stderr)
            return 2
    else:
        client = make_client("openai-compat", a.model, base_url=a.base_url)

    sources = _sources(a)
    cfg = agent.Config(engine=a.engine, target=a.target or 1500, max_fix=a.max_fix, max_critique=a.max_critique,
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
