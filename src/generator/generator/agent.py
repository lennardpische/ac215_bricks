"""The agent loop: spec -> retrieve -> draft -> inner fix loop -> critique loop -> keep-best -> write.

The model proposes; the compiler, validator and metrics decide what is true (docs/agent-design, "Proposed agent
design"). Two bounded loops:
  inner  compile/validation errors go back as the tool result, up to `max_fix` attempts per draft or revision
  outer  once a version builds, the critic's defect list asks for a revision, up to `max_critique` rounds;
         stops early when there is nothing left to fix or quality has not improved for 2 rounds
Every version is saved and scored; the answer is the best one, not the last.

Files, under OUT/:
  <key>.js              the best program
  <key>.trace.jsonl     one JSON object per event (spec, retrieval, every LLM turn and tool call, compiles, scores)
  <key>.summary.json    the outcome
  <key>.versions/vNN/<key>.js and <key>.compile/outputs/vNN/<key>/ (the compiler's outputs for each version)
"""

from __future__ import annotations

import hashlib
import json
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

from . import compile as compiler
from . import prompts, retrieve, spec as specmod
from .critique import Critic, MetricsCritic
from .llm import SUBMIT_PROGRAM, LLMClient, Reply, ToolResult

FENCED = re.compile(r"```(?:js|javascript)?\s*\n(.*?)```", re.S)


class Trace:
    def __init__(self, path: Path):
        self.path = path
        self.t0 = time.monotonic()
        path.write_text("")

    def __call__(self, event: str, **data) -> None:
        row = {"t": round(time.monotonic() - self.t0, 3), "event": event, **data}
        with self.path.open("a") as f:
            f.write(json.dumps(row, default=str) + "\n")


@dataclass
class Version:
    n: int
    phase: str                 # draft | fix | revise
    program: str
    notes: str
    path: str
    result: dict
    quality: float
    defects: list[str] = field(default_factory=list)


@dataclass
class Config:
    engine: str = "massing"
    target: int = 1500
    max_fix: int = 5
    max_critique: int = 0
    stall_rounds: int = 2
    compile_timeout: float = 180.0
    version: str = "0"            # compiler --version (massing.js detail level)
    n_examples: int = 4
    full_examples: int = 2
    use_techniques: bool = True
    language_ref: Path | None = None
    data_dir: Path | None = None  # compiler data dir; default OUT/<key>.compile


def _program_from(reply: Reply) -> tuple[str | None, str, str | None, list[ToolResult]]:
    """(program, notes, tool_call_id or None, results for extra tool calls). Text fallback: a ```js block."""
    subs = [c for c in reply.tool_calls if c.name == "submit_program"]
    extra = [ToolResult(c.id, f"unknown tool {c.name}; the only tool is submit_program", True)
             for c in reply.tool_calls if c.name != "submit_program"]
    extra += [ToolResult(c.id, "ignored: only the last submit_program in a turn is compiled", True) for c in subs[:-1]]
    if subs:
        c = subs[-1]
        return c.input.get("program"), c.input.get("notes", ""), c.id, extra
    m = FENCED.findall(reply.text or "")
    if m:
        return max(m, key=len), "(from a fenced code block in text)", None, extra
    return None, "", None, extra


def generate(name: str, client: LLMClient, out: Path, cfg: Config | None = None, spec_file: Path | None = None,
             spec_sources: list = (), critic: Critic | None = None, runner=None) -> dict:
    cfg = cfg or Config()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    critic = critic or MetricsCritic()
    t_start = time.monotonic()

    # 1. spec
    spec = specmod.resolve(name, spec_file, list(spec_sources))
    key = spec["key"]
    target = int(spec.get("target_pieces") or cfg.target)
    trace = Trace(out / f"{key}.trace.jsonl")
    trace("start", key=key, name=name, engine=cfg.engine, client=client.name, model=client.model,
          config={k: str(v) for k, v in cfg.__dict__.items()}, target=target)
    trace("spec", spec=spec)

    # 2. retrieve
    lang, lang_path = retrieve.language_reference(cfg.engine, cfg.language_ref)
    try:
        ex_text, ex_keys = retrieve.examples_block(spec, cfg.engine, cfg.n_examples, cfg.full_examples)
    except Exception as e:     # examples help but are not required
        ex_text, ex_keys = "", []
        trace("retrieve_error", what="examples", error=f"{type(e).__name__}: {e}")
    tech_text, tech_info = ("", {"skipped": "disabled"})
    if cfg.use_techniques:
        tech_text, tech_info = retrieve.techniques(f"{spec.get('type') or ''} {name} {spec.get('summary') or ''}"[:300])
    system = prompts.system_prompt(cfg.engine, lang)
    trace("retrieve", language_ref=lang_path, system_sha256=hashlib.sha256(system.encode()).hexdigest()[:16],
          system_chars=len(system), examples=ex_keys, techniques=tech_info)

    # 3. draft
    session = client.start(system=system, tools=[SUBMIT_PROGRAM])
    task = prompts.task_prompt(cfg.engine, key, specmod.describe(spec), target, ex_text, tech_text)
    trace("llm_request", kind="task", text=task)
    reply = session.send_user(task)

    versions: list[Version] = []
    data_dir = Path(cfg.data_dir) if cfg.data_dir else out / f"{key}.compile"
    fixes, rounds, phase, stalled, best_q = 0, 0, "draft", 0, -1.0
    stop = "unknown"
    usage = {"input_tokens": 0, "output_tokens": 0, "turns": 0}

    while True:
        usage["turns"] += 1
        for k in ("input_tokens", "output_tokens"):
            usage[k] += int(reply.usage.get(k) or 0)
        program, notes, call_id, extra = _program_from(reply)
        trace("llm_reply", text=reply.text, stop_reason=reply.stop_reason, model=reply.model, usage=reply.usage,
              tool_calls=[{"id": c.id, "name": c.name, "notes": c.input.get("notes"),
                           "program_chars": len(c.input.get("program") or "")} for c in reply.tool_calls])

        if program is None:
            if fixes >= cfg.max_fix:
                stop = "no_program" if not versions else "fix_budget_exhausted"
                break
            fixes += 1
            trace("llm_request", kind="no_tool_call", text=prompts.NO_TOOL_CALL)
            reply = (session.send_tool_results(extra, prompts.NO_TOOL_CALL) if extra
                     else session.send_user(prompts.NO_TOOL_CALL))
            continue

        # 4. verify
        n = len(versions) + 1
        vdir = out / f"{key}.versions" / f"v{n:02d}"
        vdir.mkdir(parents=True, exist_ok=True)
        pfile = vdir / f"{key}.js"
        pfile.write_text(program)
        trace("tool_call", version=n, phase=phase, tool="submit_program", tool_call_id=call_id, notes=notes,
              program=program)
        kw = {"runner": runner} if runner else {}
        res = compiler.run(cfg.engine, pfile, data_dir, f"v{n:02d}", target, cfg.compile_timeout, cfg.version, **kw)
        trace("compile", version=n, result=res.to_dict())
        crit = critic.critique(spec, res, target) if res.ok else None
        q = crit.quality if crit else 0.0
        versions.append(Version(n, phase, program, notes, str(pfile), res.to_dict(), q, crit.defects if crit else []))
        trace("score", version=n, quality=q, parts=crit.parts if crit else {"compiled": False},
              defects=crit.defects if crit else [])

        fb = compiler.feedback(res, program=pfile)
        results = extra + ([ToolResult(call_id, fb, is_error=not res.ok)] if call_id else [])

        def send(text: str | None) -> Reply:
            trace("llm_request", kind=phase, tool_result=fb, text=text)
            if results:
                return session.send_tool_results(results, text)
            return session.send_user(fb + ("\n\n" + text if text else ""))

        builds = res.ok and res.valid
        if not builds:                                   # inner loop
            if fixes >= cfg.max_fix:
                stop = "fix_budget_exhausted"
                break
            fixes += 1
            phase = "fix"
            reply = send(None)
            continue

        # 5. critique (outer loop)
        if q > best_q + 1e-9:
            best_q, stalled = q, 0
        elif phase == "revise":
            stalled += 1
        if rounds >= cfg.max_critique:
            stop = "built" if cfg.max_critique == 0 else "critique_budget_exhausted"
            break
        if crit.done:
            stop = "no_defects"
            break
        if stalled >= cfg.stall_rounds:
            stop = "stalled"
            break
        rounds += 1
        fixes = 0                                        # each revision gets its own inner-loop budget
        phase = "revise"
        trace("critique", round=rounds, defects=crit.defects, quality=q)
        reply = send(prompts.revise_prompt(crit.defects, rounds, cfg.max_critique))

    # 6. keep the best
    summary: dict = {"key": key, "name": spec["name"], "engine": cfg.engine, "client": client.name, "model": client.model,
                     "target": target, "versions": len(versions), "critique_rounds": rounds, "stop_reason": stop,
                     "usage": usage, "wall_s": round(time.monotonic() - t_start, 2), "spec_source": spec.get("spec_source"),
                     "examples": ex_keys, "techniques": tech_info}
    if versions:
        best = max(versions, key=lambda v: (v.quality, -v.n))
        (out / f"{key}.js").write_text(best.program)
        r = best.result
        summary.update({
            "program": str(out / f"{key}.js"), "best_version": best.n, "quality": best.quality,
            "compiled": r["ok"], "valid": r["valid"], "score": r["score"], "pieces": r["pieces"], "scale": r["scale"],
            "size_m": r["size_m"], "errors": r["errors"], "compile_dir": r["out_dir"],
            "history": [{"version": v.n, "phase": v.phase, "compiled": v.result["ok"], "valid": v.result["valid"],
                         "score": v.result["score"], "pieces": v.result["pieces"], "quality": v.quality}
                        for v in versions],
            "human_review": not (r["ok"] and r["valid"]) or stop == "stalled",
        })
        trace("best", version=best.n, quality=best.quality)
    else:
        summary.update({"program": None, "compiled": False, "valid": False, "human_review": True, "history": []})
    (out / f"{key}.summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    trace("end", stop_reason=stop, best_version=summary.get("best_version"), quality=summary.get("quality"))
    return summary
