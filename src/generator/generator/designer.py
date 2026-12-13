"""The designer agent (engine studio): Claude works on a Brick Studio program the way a person at a workbench
would: look the building up, write a first version, compile it, LOOK at renders of it, fix what is wrong with
small edits, and stop when the model matches the building and builds cleanly.

    generator generate --name "Memorial Hall" --engine studio --out DIR            # designer is the default
    generator generate ... --agent classic                                          # the M3/M4 submit-only loop

Tools (designer.TOOLS):
  find_photos(query, count)               reference photos from Wikimedia Commons, as images
  web_search                              server tool, for facts (heights, materials, what is on the far side)
  write_program(program, notes)           the whole file; compiled at once, the report comes back
  edit_program(old_string, new_string)    an exact-text edit (like a code editor), compiled at once
  read_program(start_line, end_line)      the current file with line numbers
  render(views, highlight)                PNG renders of the last compiled version, as images
  inspect(what, group)                    sub-builds, bill of materials, every warning located, one sub-build
  finish(summary)                         done: the current version is the answer
`submit_program` (the classic tool) is accepted as an alias of write_program, so the old fake scripts still run.

Budgets: max_turns model turns, max_renders render images, max_photos photos, max_wall_s seconds. When a budget runs
low the tool results say so; when it runs out the loop stops and keeps the best version so far.
Answer: the version the agent finished on when it compiles and is valid; otherwise the best valid version
(score, then the closest piece count to the target); otherwise the last one.

Files under OUT/ (the same as the classic agent, so the api-service needs no change):
  <key>.js, <key>.summary.json, <key>.trace.jsonl, <key>.versions/vNN/<key>.js, <key>.compile/outputs/vNN/<key>/,
  <key>.renders/NN-<view>.png (every image the agent looked at)
"""

from __future__ import annotations

import base64
import json
import time
from dataclasses import dataclass
from pathlib import Path

from . import retrieve, spec as specmod
from .agent import Trace
from .llm import ToolResult
from .photos import find_photos as commons_photos, load_photo
from .workbench import Workbench

TOOLS = [
    {"name": "find_photos",
     "description": "Search Wikimedia Commons for photos of the building and see them. Use it before writing anything, "
                    "and again whenever you are unsure what a part of the building looks like (the far side, the roof, "
                    "the entrance, the surroundings). Try several queries: the name, the name plus a feature, the city.",
     "input_schema": {"type": "object", "properties": {
         "query": {"type": "string", "description": "search words, e.g. 'Memorial Hall Harvard tower'"},
         "count": {"type": "integer", "description": "how many photos, 1 to 6 (default 4)"}},
         "required": ["query"], "additionalProperties": False}},
    {"name": "write_program",
     "description": "Write the complete program file (replaces the current one). It is compiled at once and the report "
                    "comes back: errors with line numbers, pieces, score, size, every weak joint and floating part by "
                    "sub-build. Use it for the first version or a rewrite; use edit_program for changes.",
     "input_schema": {"type": "object", "properties": {
         "program": {"type": "string", "description": "the complete CommonJS module: module.exports = { key, title, design(B, Math) { ... } }"},
         "notes": {"type": "string", "description": "one sentence: what this version is"}},
         "required": ["program", "notes"], "additionalProperties": False}},
    {"name": "edit_program",
     "description": "Replace an exact piece of text in the current program (it must match exactly, once, unless "
                    "replace_all), then compile; the report comes back. Prefer this to rewriting the file.",
     "input_schema": {"type": "object", "properties": {
         "old_string": {"type": "string"}, "new_string": {"type": "string"},
         "replace_all": {"type": "boolean", "description": "replace every occurrence (default false)"}},
         "required": ["old_string", "new_string"], "additionalProperties": False}},
    {"name": "read_program",
     "description": "Show the current program with line numbers (all of it, or a range).",
     "input_schema": {"type": "object", "properties": {
         "start_line": {"type": "integer"}, "end_line": {"type": "integer"}}, "required": [], "additionalProperties": False}},
    {"name": "render",
     "description": "Look at the last compiled version: renders it from 1 to 3 views and shows you the images. Views: "
                    "'3/4', 'front', 'back', 'left', 'right', 'top', or 'az,el,zoom,aimY' numbers (radians; zoom > 1 "
                    "moves in; aimY 0 = base .. 1 = top, e.g. '0.6,0.15,2.6,0.9' for a close-up of the top). "
                    "Optional highlight: a sub-build name, drawn in colour while the rest is greyed out. Compare what "
                    "you see with the photos, side by side, part by part.",
     "input_schema": {"type": "object", "properties": {
         "views": {"type": "array", "items": {"type": "string"}, "description": "1 to 3 views"},
         "highlight": {"type": "string", "description": "a sub-build name (optional)"}},
         "required": ["views"], "additionalProperties": False}},
    {"name": "inspect",
     "description": "Facts about the last compiled version. what: 'groups' (sub-builds in build order), 'bom' (parts by "
                    "type and colour), 'warnings' (every weak joint / floating part with its cell, by sub-build), "
                    "'group' (one sub-build's extent and parts; give its name in group).",
     "input_schema": {"type": "object", "properties": {
         "what": {"type": "string", "enum": ["groups", "bom", "warnings", "group"]},
         "group": {"type": "string"}}, "required": ["what"], "additionalProperties": False}},
    {"name": "finish",
     "description": "Finish: the current version is your answer. Only when it compiles, is valid, and the renders match "
                    "the photos as well as you can make them within the piece budget.",
     "input_schema": {"type": "object", "properties": {
         "summary": {"type": "string", "description": "two or three sentences: what the model shows and what you simplified"}},
         "required": ["summary"], "additionalProperties": False}},
]

ROLE = """You are the designer in BrickedUp: you turn a real building into a buildable LEGO model by writing a Brick \
Studio design program (a CommonJS module exporting { key, title, design(B, Math) { ... } } whose body uses the design \
language below). A deterministic engine turns it into real LEGO parts, checks that every part connects, writes the \
building manual and the parts list. You work at a workbench with tools: photos, the program file, the compiler, renders, \
an inspector.

How to work (this is what makes the models good):
1. Look before you build. Find photos of the building from several sides (find_photos, more than one query) and note, \
in a few lines, its massing, proportions (height vs width, number of bays, storeys), roof shapes, materials and colours, \
signature details, and its setting. Never guess what you can look up; use web_search for facts such as height.
2. Plan the scale: studs per metre so the building fits the base and the piece budget; write the key dimensions in studs \
and plates as constants at the top of the program.
3. Write a first complete version with write_program. Use sub-builds (B.sub) in building order, so the manual reads well.
4. After every compile, read the report: fix ERRORS first, then floating parts, then weak joints (the report names the \
sub-build and the cells).
5. Render (3/4 and front at least; close-ups of the parts that matter) and compare with the photos honestly, feature by \
feature: silhouette and proportions, roof, openings, colours, details, setting. Write down what is wrong, then fix it \
with edit_program. Repeat: compile, render, compare.
6. Stop with finish when it compiles, is valid, has no floating parts, and the renders match the photos as well as the \
budget allows. Don't stop at a first draft that merely compiles.

Building craft that matters:
- Real proportions first; then the signature features someone would recognise; simplify the rest.
- Texture with parts, not noise: masonry or log bricks, a few headlight bricks, tiles for smooth surfaces and paths, \
slopes for roofs and the steps of terrain. Keep colours few and deliberate; random speckle looks bad.
- Round towers: use clean circle profiles (rows of 4, 8, 10, 10, 12... for a 12-stud circle), not a jagged radius test.
- Strength: a part held by one stud with a stack above it is weak; avoid lone 1x1 columns, align colour changes and \
openings with brick courses (multiples of 3 plates), let pieces overlap the seams below, anchor overhangs with plates \
that reach back over the wall.
- Never add lettering or text to the model.
- No `require`, file, network or timers in the program."""


def system_prompt(language_ref: str) -> str:
    return f"{ROLE}\n\n# Brick Studio design language\n\n{language_ref.strip()}\n"


def task_prompt(key: str, spec_text: str, target: int, examples: str, techniques: str, budget: dict,
                user_photos: int = 0) -> str:
    parts = [f"Build this building as a Brick Studio program. It will be saved as `{key}.js`.", "", "## What we know about it",
             spec_text, "", "## Targets",
             f"- about {target} pieces (a guide, not a hard limit: favour likeness and buildability)",
             f"- budget for this job: {budget['max_turns']} turns, {budget['max_renders']} render images, "
             f"{budget['max_photos']} photos"]
    if examples:
        parts += ["", "## Working programs in the same language (for the idioms; don't copy their buildings)", examples]
    if techniques:
        parts += ["", "## LEGO building techniques retrieved from official manuals", techniques]
    if user_photos:
        parts += ["", "## The visitor's photo",
                  "The person who asked for this building attached the photo above. It is the main reference: match what "
                  "it shows (the shape, the sides, where each part stands). Find more photos for what it does not show."]
    parts += ["", "Start with the visitor's photo, then find more." if user_photos else "Start by finding photos."]
    return "\n".join(parts)


@dataclass
class Config:
    target: int = 1500
    max_turns: int = 40
    max_renders: int = 16
    max_photos: int = 10
    max_wall_s: float = 840.0          # the api-service kills the generator at GENERATOR_TIMEOUT (900 s)
    compile_timeout: float = 180.0
    n_examples: int = 3
    full_examples: int = 1
    use_techniques: bool = True
    photos: bool = True
    language_ref: Path | None = None


def _text(t: str) -> list[dict]:
    return [{"type": "text", "text": t}]


def _image(media_type: str, data_b64: str) -> dict:
    return {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data_b64}}


def _best(versions, target: int):
    good = [v for v in versions if v.ok and v.valid]
    if good:
        return max(good, key=lambda v: (v.score, -abs(v.pieces - target), v.n))
    built = [v for v in versions if v.ok]
    return (built or versions)[-1] if (built or versions) else None


def generate(name: str, client, out: Path, cfg: Config | None = None, spec_file: Path | None = None,
             spec_sources: list = (), runner=None, photo_fetch=None, user_photos: list[Path] = ()) -> dict:
    cfg = cfg or Config()
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    spec = specmod.resolve(name, spec_file, list(spec_sources))
    key = spec["key"]
    target = int(spec.get("target_pieces") or cfg.target)
    trace = Trace(out / f"{key}.trace.jsonl")
    trace("start", key=key, name=name, agent="designer", client=client.name, model=client.model,
          config={k: str(v) for k, v in cfg.__dict__.items()}, target=target)
    trace("spec", spec=spec)

    lang, lang_path = retrieve.language_reference("studio", cfg.language_ref)
    try:
        ex_text, ex_keys = retrieve.examples_block(spec, "studio", cfg.n_examples, cfg.full_examples)
    except Exception as e:
        ex_text, ex_keys = "", []
        trace("retrieve_error", what="examples", error=f"{type(e).__name__}: {e}")
    tech_text, tech_info = ("", {"skipped": "disabled"})
    if cfg.use_techniques:
        tech_text, tech_info = retrieve.techniques(f"{spec.get('type') or ''} {name} {spec.get('summary') or ''}"[:300])
    trace("retrieve", language_ref=lang_path, examples=ex_keys, techniques=tech_info)

    tools = [t for t in TOOLS if cfg.photos or t["name"] != "find_photos"]
    extra = getattr(client, "server_tools", None) or []
    session = client.start(system=system_prompt(lang), tools=tools + list(extra))
    bench = Workbench(key, out, **({"runner": runner} if runner else {}), compile_timeout=cfg.compile_timeout)
    renders_dir = out / f"{key}.renders"
    budget = {"max_turns": cfg.max_turns, "max_renders": cfg.max_renders, "max_photos": cfg.max_photos}
    used = {"turns": 0, "renders": 0, "photos": 0, "input_tokens": 0, "output_tokens": 0, "cache_read_input_tokens": 0}
    finished, finish_summary, stop = False, "", "unknown"

    images = [_image(*load_photo(f)) for f in user_photos]
    task = task_prompt(key, specmod.describe(spec), target, ex_text, tech_text, budget, len(images))
    trace("llm_request", kind="task", text=task, user_photos=len(images))
    reply = session.send_user(task, images) if images else session.send_user(task)

    while True:
        used["turns"] += 1
        for k in ("input_tokens", "output_tokens", "cache_read_input_tokens"):
            used[k] += int((reply.usage or {}).get(k) or 0)
        trace("llm_reply", text=reply.text, stop_reason=reply.stop_reason, usage=reply.usage,
              tool_calls=[{"id": c.id, "name": c.name, "input": {k: (v if k not in ("program", "old_string", "new_string") else f"<{len(str(v))} chars>")
                                                                  for k, v in c.input.items()}} for c in reply.tool_calls])
        if not reply.tool_calls:
            stop = "no_tool_call" if reply.stop_reason != "refusal" else "refusal"
            break
        results: list[ToolResult] = []
        for call in reply.tool_calls:
            try:
                content, err = _run_tool(call, bench, cfg, used, renders_dir, trace, photo_fetch)
            except Exception as e:                      # a tool bug must not end the run: tell the model
                content, err = _text(f"tool error: {type(e).__name__}: {e}"), True
            if call.name == "finish":
                if bench.versions and bench.versions[-1].ok and bench.versions[-1].valid:
                    finished, finish_summary = True, call.input.get("summary", "")
                    content, err = _text("Finished."), False
                else:
                    content, err = _text("Not finished: the current version does not compile or is not valid. Fix it first."), True
            results.append(ToolResult(call.id, content, err))
        if finished:
            stop = "finished"
            trace("finish", summary=finish_summary)
            break
        left_turns = cfg.max_turns - used["turns"]
        elapsed = time.monotonic() - t0
        if left_turns <= 0 or elapsed > cfg.max_wall_s:
            stop = "turn_budget" if left_turns <= 0 else "time_budget"
            break
        note = None
        if left_turns <= 3 or elapsed > cfg.max_wall_s * 0.85:
            note = (f"Budget: {max(left_turns, 0)} turns and about {int(cfg.max_wall_s - elapsed)} s left. Make the version "
                    "valid and call finish now; the best valid version is kept if time runs out.")
        trace("llm_request", kind="tool_results", note=note)
        reply = session.send_tool_results(results, note)

    best = _best(bench.versions, target)
    summary = {"key": key, "name": spec["name"], "engine": "studio", "agent": "designer", "client": client.name,
               "model": client.model, "target": target, "versions": len(bench.versions), "stop_reason": stop,
               "finished": finished, "finish_summary": finish_summary, "usage": used,
               "wall_s": round(time.monotonic() - t0, 2), "spec_source": spec.get("spec_source"), "examples": ex_keys,
               "techniques": tech_info}
    if best is not None:
        (out / f"{key}.js").write_text(best.program)
        summary.update({"program": str(out / f"{key}.js"), "best_version": best.n, "compiled": best.ok, "valid": best.valid,
                        "score": best.score, "pieces": best.pieces, "compile_dir": best.out_dir,
                        "history": [{"version": v.n, "notes": v.notes, "compiled": v.ok, "valid": v.valid, "score": v.score,
                                     "pieces": v.pieces} for v in bench.versions],
                        "human_review": not (best.ok and best.valid) or not finished})
    else:
        summary.update({"program": None, "compiled": False, "valid": False, "human_review": True, "history": []})
    (out / f"{key}.summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    trace("end", stop_reason=stop, best_version=summary.get("best_version"))
    return summary


def _run_tool(call, bench: Workbench, cfg: Config, used: dict, renders_dir: Path, trace, photo_fetch):
    name, a = call.name, call.input
    if name in ("write_program", "submit_program"):
        prog = a.get("program")
        if not isinstance(prog, str) or not prog.strip():
            return _text("program is empty"), True
        v = bench.write(prog, a.get("notes", ""))
        rep = bench.compile(v)
        trace("compile", version=v.n, ok=v.ok, valid=v.valid, score=v.score, pieces=v.pieces, notes=v.notes)
        return _text(f"v{v.n} saved.\n{rep}"), not v.ok
    if name == "edit_program":
        ok, new = bench.edit(a.get("old_string", ""), a.get("new_string", ""), bool(a.get("replace_all")))
        if not ok:
            return _text(new), True
        v = bench.write(new, "edit")
        rep = bench.compile(v)
        trace("compile", version=v.n, ok=v.ok, valid=v.valid, score=v.score, pieces=v.pieces, notes="edit")
        return _text(f"v{v.n} saved.\n{rep}"), not v.ok
    if name == "read_program":
        return _text(bench.read(a.get("start_line"), a.get("end_line"))), False
    if name == "inspect":
        return _text(bench.inspect(a.get("what", ""), a.get("group"))), False
    if name == "render":
        views = [str(v) for v in (a.get("views") or ["3/4"])][:3]
        left = cfg.max_renders - used["renders"]
        if left <= 0:
            return _text("render budget used up: work from the reports and the renders you already have"), True
        views = views[:left]
        blocks: list[dict] = []
        renders_dir.mkdir(parents=True, exist_ok=True)
        for v in views:
            png = bench.render(v, highlight=a.get("highlight"))
            used["renders"] += 1
            f = renders_dir / f"{used['renders']:02d}-v{bench.versions[-1].n:02d}-{v.replace('/', '-').replace(',', '_')}.png"
            f.write_bytes(png)
            blocks += [{"type": "text", "text": f"view {v} (v{bench.versions[-1].n}):"}, _image("image/png", base64.b64encode(png).decode())]
        trace("render", views=views, highlight=a.get("highlight"), version=bench.versions[-1].n)
        return blocks + _text(f"({cfg.max_renders - used['renders']} render images left)"), False
    if name == "find_photos":
        if not cfg.photos:
            return _text("photos are off for this run"), True
        left = cfg.max_photos - used["photos"]
        if left <= 0:
            return _text("photo budget used up"), True
        n = max(1, min(int(a.get("count") or 4), 6, left))
        kw = {"fetch": photo_fetch} if photo_fetch else {}
        photos = commons_photos(a.get("query", ""), n, **kw)
        used["photos"] += len(photos)
        trace("photos", query=a.get("query"), found=[p.title for p in photos])
        if not photos:
            return _text("no photos found: try other words (the official name, the city, a feature)"), False
        blocks: list[dict] = []
        for p in photos:
            blocks += [{"type": "text", "text": f"{p.title} ({p.licence}) {p.page_url}"}, _image(p.media_type, p.data_b64)]
        return blocks, False
    if name == "finish":
        return _text("ok"), False
    return _text(f"unknown tool {name}"), True
