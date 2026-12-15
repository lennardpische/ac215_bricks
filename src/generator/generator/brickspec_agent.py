"""The student agent (engine `brickspec`): best-of-N -> repair rounds -> teacher cascade -> keep best -> write.

The fine-tuned 0.5B student writes BrickSpec JSON (docs/milestone3/structured/SPEC.md) for a building whose real
footprint and height are given. Used single-shot it is poor, so it is wrapped in a loop where the compiler and
the shape metrics decide, never the model:

    round 0   sample N completions from the student, expand + compile each (`--spec-input`), score shape-first
              (trainer.best_of_n: shape_iou - 0.5 aspect - 0.5 silhouette, -inf if it does not build), keep best
    repair    while the best is below the bar (invalid, score < min_score, aspect_error > max_aspect, or
              silhouette_error > max_silhouette when a reference silhouette exists)
              and rounds are left: a new prompt = the student prompt + its best attempt + the concrete defects
              ("schema error: ...", "height 40% too short ...", "silhouette: top 30% far too wide ..."); sample N again
    cascade   still below the bar and --fallback teacher: the teacher (any LLMClient, normally Claude) gets the same
              prompt + the student's best + the defects, submits BrickSpec JSON, gets the defects back, up to
              `teacher_rounds`; if its spec builds and beats the student's, it wins (`escalated: true`) and is
              appended to $DATA_DIR/distill/escalations.jsonl as a training example (the distillation flywheel)

The answer is the best candidate over every round and both models. Files, under OUT/:
  <key>.spec.json       the winner as compiler input {name, city, height_m, footprint_m, spec}
                        (`compiler pipeline --spec-input OUT/<key>.spec.json`)
  <key>.trace.jsonl     every prompt, candidate (completion, score parts, defects), round best, teacher turn
  <key>.summary.json    outcome: winner, scores, rounds, candidates tried, escalated, stop reason
  <key>.compile/        the compiler outputs of every candidate (data/outputs/bon/<key>-<round>-c<i>/)
"""

from __future__ import annotations

import datetime as dt
import json
import time
from dataclasses import dataclass
from pathlib import Path

from . import retrieve, spec as specmod
from .agent import Trace
from .llm import LLMClient, Reply, ToolResult
from .student import StudentClient, import_trainer

NEG_INF = float("-inf")

SUBMIT_BRICKSPEC = {
    "name": "submit_brickspec",
    "description": ("Submit the complete BrickSpec JSON for this building (as a JSON text string). It is expanded with "
                    "the real footprint, compiled, validated and scored; the defects come back as this tool's result."),
    "input_schema": {
        "type": "object",
        "properties": {
            "brickspec": {"type": "string", "description": "the BrickSpec JSON object, as text"},
            "notes": {"type": "string", "description": "one sentence: what this version changes and why"},
        },
        "required": ["brickspec", "notes"],
        "additionalProperties": False,
    },
}

BRICKSPEC_REFERENCE = """BrickSpec v1: a short JSON object describing a building's vertical structure; the real footprint is given
and never written by you. A deterministic expander turns it into a massing program that the compiler builds.
Fields (only `tiers` required; unknown fields are an error):
- tiers: ordered from the ground, at most 12, each {"top_m": number, "inset_m": number} or {"top_m": number,
  "scale": 0<s<=1} (not both; neither = the full footprint). Every tier is the GROUND footprint shrunk by an inward
  polygon offset (inset_m, metres) or a centroid scale, from the previous tier's top to top_m. top_m > 0 and
  strictly increasing. The last tier's top + the roof height should be about the building's height.
- roof: {"type": flat|pyramid|hip|dome|spire|cone, "height_m": number, "scale": number} on top of the last tier.
- twist_deg (|x| <= 360), taper_top (0..0.9), courtyard_inset_m (> 0 hollows tiers to a ring of that width),
- towers: [{"u": 0..1, "v": 0..1, "r_m", "height_m", "roof": spire|dome|cone|flat}] (at most 8; u, v in the
  footprint's bounding box),
- colours: {"wall", "trim", "roof", "base", "glass"} with names like white, lightgray, darkgray, black, tan,
  darktan, reddishbrown, darkred, red, sandgreen, darkgreen, green, darkblue, blue, mediumblue, transblack,
  transclear, pearlgold, yellow, orange,
- bands_every_m: 0 (none) or >= 1.
Example: {"tiers": [{"top_m": 25, "inset_m": 0}, {"top_m": 85, "inset_m": 8}, {"top_m": 320, "scale": 0.45},
{"top_m": 381, "scale": 0.25}], "roof": {"type": "spire", "height_m": 62, "scale": 0.08},
"colours": {"wall": "tan", "trim": "white", "roof": "lightgray", "base": "darkgray"}}"""

TEACHER_SYSTEM = (
    "You are the teacher in BrickedUp, a pipeline that turns real buildings into buildable LEGO models. A small "
    "student model tried to describe a building in BrickSpec and fell short; you write a better BrickSpec. Match the "
    "real building's massing: how its plan area changes with height (setbacks, tapers, crowns, spires), its height "
    "and its signature features. Deliver every version by calling the `submit_brickspec` tool with the whole JSON "
    "object as text; after each submission you get the compiler's defects back.\n\n" + BRICKSPEC_REFERENCE
)


@dataclass
class Config:
    n: int = 4                     # samples per student round
    repair_rounds: int = 2         # student repair rounds after round 0
    fallback: str = "none"         # none | teacher
    teacher_rounds: int = 2        # teacher submissions (first + fixes)
    min_score: float = 0.6         # quality bar: best_of_n score
    max_silhouette: float = 0.4    # quality bar: silhouette error (only when a reference profile exists)
    max_aspect: float = 0.3        # quality bar: |aspect / building aspect - 1| (height vs plan; the score caps it at 0.5)
    max_samples: int | None = None  # total student samples budget (default n * (repair_rounds + 1))
    target: int = 600
    workers: int = 1               # parallel compiles per round
    compiler_dir: Path | None = None
    escalations: Path | None = None  # default $DATA_DIR/distill/escalations.jsonl
    rag: bool = False              # put LEGO-manual techniques (the Claude path's ChromaDB index) in the student prompt
    rag_n: int = 3                 # how many technique chunks


# ---------------------------------------------------------------- prompt (SPEC.md "Student input")

def _num(x) -> str:
    x = float(x)
    return str(int(round(x))) if abs(x - round(x)) < 0.05 else f"{x:.1f}"


def simplify_footprint(fp: list, max_points: int = 16) -> list[list[float]]:
    """Visvalingam: drop the vertex spanning the smallest triangle until at most max_points remain."""
    pts = [list(map(float, p[:2])) for p in fp]
    if len(pts) > 1 and pts[0] == pts[-1]:
        pts = pts[:-1]

    def area(a, b, c):
        return abs((b[0] - a[0]) * (c[1] - a[1]) - (c[0] - a[0]) * (b[1] - a[1])) / 2

    while len(pts) > max(3, max_points):
        k = min(range(len(pts)), key=lambda i: area(pts[i - 1], pts[i], pts[(i + 1) % len(pts)]))
        del pts[k]
    return pts


def footprint_text(fp: list) -> str:
    return "[" + ",".join(f"[{_num(x)},{_num(z)}]" for x, z in simplify_footprint(fp)) + "]"


def student_prompt(spec: dict) -> str:
    """The student input exactly as SPEC.md shows it (the training format)."""
    head = f"Building: {spec['name']}" + (f", {spec['city']}" if spec.get("city") else "")
    if spec.get("type"):
        head += f" (type: {spec['type']})"
    roof = spec.get("height_roof_m") or spec.get("height_m")
    tip = spec.get("height_tip_m")
    height = f"Height: {_num(roof)} m (roof), {_num(tip)} m (tip)" if tip and roof and abs(float(tip) - float(roof)) > 0.5 \
        else f"Height: {_num(tip or roof)} m"
    lines = [head, height, f"Footprint (local metres, x east, z south, simplified): {footprint_text(spec['footprint_m'])}"]
    desc = " ".join(str(spec.get("description") or spec.get("summary") or "").split()[:60])
    if desc:
        lines.append(f"Description: {desc}")
    lines.append("Write the BrickSpec JSON.")
    return "\n".join(lines)


def with_techniques(base: str, techniques: str) -> str:
    """The student prompt with retrieved techniques inserted before its final instruction, so repair_prompt (which
    keeps everything before that instruction) carries them into every repair round too."""
    if not techniques:
        return base
    body = base.rsplit("\nWrite the BrickSpec JSON.", 1)[0]
    return f"{body}\n{techniques}\nWrite the BrickSpec JSON."


def rag_query(spec: dict) -> str:
    """The retrieval query: the same fields the Claude path searches with (type, name, summary)."""
    return f"{spec.get('type') or ''} {spec['name']} {spec.get('summary') or spec.get('description') or ''}".strip()[:300]


def repair_prompt(base: str, best: dict | None, defects: list[str]) -> str:
    """The base prompt, the best attempt so far and what is wrong with it, then the same final instruction."""
    body = base.rsplit("\nWrite the BrickSpec JSON.", 1)[0]
    parts = [body]
    if best is not None:
        sc = "does not build" if best.get("score") in (None, NEG_INF) else f"score {best['score']:.2f}"
        parts.append(f"Previous attempt ({sc}):\n{(best.get('completion') or '').strip()}")
    parts.append("Problems:\n" + "\n".join(f"- {d}" for d in defects))
    parts.append("Write the corrected BrickSpec JSON.")
    return "\n".join(parts)


# ---------------------------------------------------------------- compile + score + defects

def _compiler_dir(cfg: Config) -> Path | None:
    if cfg.compiler_dir:
        return Path(cfg.compiler_dir)
    try:
        from compiler import cli
        return cli.JS_ENTRY.parent.parent
    except Exception:       # the trainer falls back to $COMPILER_DIR / src/compiler
        return None


def _band_mean(p: list[float], lo: int, hi: int) -> float:
    seg = p[lo:hi]
    return sum(seg) / len(seg) if seg else 0.0


SIL_PARTS = (("bottom 30%", 0, 3), ("middle 40%", 3, 7), ("top 30%", 7, 10))


def defects_for(cand: dict, model: dict | None, geo: dict, ref_profile: list[float] | None, G) -> list[str]:
    """Concrete, actionable defects of one candidate, in the order the student should fix them."""
    bon, _ = import_trainer()
    out: list[str] = []
    if not cand["compiled"] and is_program(cand.get("completion") or ""):
        return ["schema error: the reply is a JavaScript massing program, not BrickSpec; reply with one BrickSpec JSON "
                'object only ({"tiers": [...], "roof": {...}, ...}), no module.exports']
    if not cand["compiled"]:
        body = bon.extract_brickspec(cand.get("completion") or "")
        try:
            obj = json.loads(body)
        except json.JSONDecodeError as e:
            return [f"schema error: not valid JSON ({e.msg} at line {e.lineno} column {e.colno}); reply with one JSON object only"]
        if not isinstance(obj, dict):
            return ["schema error: the reply must be one JSON object with a `tiers` list"]
        for line in cand.get("errors_full") or cand.get("errors") or []:
            s = line.strip()
            if not s or s.startswith("compiler: BrickSpec errors in") or s.startswith("Node.js"):
                continue
            out.append(f"schema error: {s.removeprefix('compiler: ')}")
        return out or ["schema error: the spec did not expand or compile (no detail from the compiler)"]
    if not cand["valid"]:
        if not cand.get("pieces"):
            return ["empty model (0 pieces): the tiers produce no solid; give tiers with top_m > 0 and a non-zero scale"]
        return [f"validator: {e}" for e in (cand.get("errors") or [])[:4]] or ["validator: the model failed validation"]
    g = G.model_geometry(model) if model else {}
    H = geo.get("height_m")
    hm = g.get("height_m")
    if H and hm:
        rel = hm / float(H) - 1.0
        if abs(rel) > 0.15:
            out.append(f"height {abs(rel) * 100:.0f}% too {'short' if rel < 0 else 'tall'} (model {hm:.0f} m vs {float(H):.0f} m): "
                       f"the last tier's top_m plus the roof height_m should be about {float(H):.0f}")
    elif cand.get("aspect_error") is not None and cand["aspect_error"] > 0.2:
        out.append(f"proportions: height/width off by {cand['aspect_error'] * 100:.0f}% vs the building")
    iou = cand.get("shape_iou")
    if iou is not None and iou < 0.7:
        out.append(f"plan: footprint shape IoU {iou:.2f}; the base tier should be the full footprint (inset_m 0) "
                   "and insets small relative to the plan")
    if ref_profile and model:
        prof = G.silhouette_profile(model)
        if prof:
            for label, lo, hi in SIL_PARTS:
                mp, mr = _band_mean(prof, lo, hi), _band_mean(ref_profile, lo, hi)
                d = mp - mr
                if abs(d) > 0.25:
                    how = "far too" if abs(d) > 0.4 else "too"
                    if d > 0:
                        out.append(f"silhouette: {label} {how} wide ({mp:.2f} of the widest band vs {mr:.2f} in the reference): "
                                   "use a smaller scale or a larger inset_m there")
                    else:
                        out.append(f"silhouette: {label} {how} narrow ({mp:.2f} of the widest band vs {mr:.2f} in the reference): "
                                   "use a larger scale or a smaller inset_m there")
    return out


def is_program(text: str) -> bool:
    """A JS massing program instead of BrickSpec (what a JS-trained adapter writes). trainer.best_of_n would compile it
    with --program; here it is a schema error, because the engine's output must be BrickSpec."""
    bon, _ = import_trainer()
    return "module.exports" in text or bon.completion_kind(text) != "brickspec"


NOT_BRICKSPEC = {"kind": "program", "compiled": False, "valid": False, "pieces": 0, "score": 0, "model": None,
                 "errors": ["not BrickSpec: the reply is a JavaScript program"]}


def below_bar(c: dict | None, cfg: Config) -> bool:
    if c is None or c.get("score") is None or c["score"] == NEG_INF:
        return True
    if c["score"] < cfg.min_score:
        return True
    if c.get("aspect_error") is not None and c["aspect_error"] > cfg.max_aspect:
        return True
    return c.get("silhouette_error") is not None and c["silhouette_error"] > cfg.max_silhouette


def evaluate(texts: list[str], geo: dict, key: str, tag: str, source: str, workdir: Path, cfg: Config,
             ref_profile: list[float] | None, prompt: str = "") -> list[dict]:
    """Compile + score every text (trainer.best_of_n), then add round/source/defects. Models are not kept."""
    bon, _ = import_trainer()
    G = bon._geometry()
    models: dict[str, dict] = {}

    def compile_fn(text, row, k, wd, target=600, compiler_dir=None):
        r = dict(NOT_BRICKSPEC) if is_program(text) else bon.compile_candidate(text, row, k, wd, target=target, compiler_dir=compiler_dir)
        models[k] = r
        return r

    row = {"id": f"{key}-{tag}", "prompt": prompt, "meta": {k: geo.get(k) for k in ("name", "city", "height_m", "footprint_m")}}
    res = bon.best_of_n_for_row(row, texts, target=cfg.target, compiler_dir=_compiler_dir(cfg), workdir=workdir,
                                reference_profile=ref_profile, workers=cfg.workers, compile_fn=compile_fn)
    rid = bon._safe_key(row["id"])
    out = []
    for c in res["candidates"]:
        full = models.get(f"{rid}-c{c['index']}") or {}
        c = {**c, "errors_full": full.get("errors") or c.get("errors"), "round": tag, "source": source,
             "id": f"{tag}-c{c['index']}", "compile_dir": str(Path(workdir) / "data" / "outputs" / "bon" / f"{rid}-c{c['index']}")}
        c["defects"] = defects_for(c, full.get("model"), geo, ref_profile, G)
        c.pop("errors_full", None)
        out.append(c)
    return out


def best_of(cands: list[dict]) -> dict | None:
    """Highest score; -inf last; ties keep the earliest (student before teacher, earlier rounds first)."""
    if not cands:
        return None
    return max(enumerate(cands), key=lambda ic: (ic[1]["score"] if ic[1]["score"] is not None else NEG_INF, -ic[0]))[1]


def reference_profile(spec: dict, ref_file: Path | None, geo: dict, workdir: Path, cfg: Config) -> tuple[list | None, str | None]:
    """The silhouette reference: spec['reference_profile'] (10 numbers), else a gold BrickSpec (--reference-spec
    FILE: a BrickSpec object or a spec-input file with `spec`) compiled once. None when neither is given."""
    if spec.get("reference_profile"):
        return list(map(float, spec["reference_profile"])), "spec.reference_profile"
    ref = ref_file or None
    gold = spec.get("reference_spec")
    if ref:
        gold = json.loads(Path(ref).read_text())
        gold = gold.get("spec", gold) if isinstance(gold, dict) else gold
    if not gold:
        return None, None
    bon, _ = import_trainer()
    row = {"id": "reference", "meta": {k: geo.get(k) for k in ("name", "city", "height_m", "footprint_m")}}
    r = bon.compile_candidate(json.dumps(gold), row, f"{spec['key']}-reference", workdir, target=cfg.target,
                              compiler_dir=_compiler_dir(cfg))
    if not (r["valid"] and r["model"]):
        return None, f"reference did not build: {r['errors'][:2]}"
    return bon._geometry().silhouette_profile(r["model"]), str(ref or "spec.reference_spec")


# ---------------------------------------------------------------- teacher

def _teacher_submission(reply: Reply) -> tuple[str | None, str | None]:
    """(text, tool_call_id). Accepts submit_brickspec{brickspec}, any tool with program/spec, or JSON in text."""
    for c in reversed(reply.tool_calls):
        v = c.input.get("brickspec", c.input.get("spec", c.input.get("program")))
        if v is not None:
            return (v if isinstance(v, str) else json.dumps(v)), c.id
    if reply.text and "{" in reply.text:
        return reply.text, None
    return None, (reply.tool_calls[-1].id if reply.tool_calls else None)


def teacher_message(base: str, student_best: dict | None, defects: list[str]) -> str:
    parts = [base.rsplit("\nWrite the BrickSpec JSON.", 1)[0]]
    if student_best is not None:
        sc = "does not build" if student_best.get("score") in (None, NEG_INF) else f"score {student_best['score']:.2f}"
        parts.append(f"The student model's best attempt ({sc}):\n{(student_best.get('completion') or '').strip()}")
    if defects:
        parts.append("Its problems:\n" + "\n".join(f"- {d}" for d in defects))
    parts.append("Write a better BrickSpec JSON for this building and submit it with submit_brickspec.")
    return "\n\n".join(parts)


def _feedback(c: dict) -> str:
    sc = "does not build" if c["score"] in (None, NEG_INF) else f"score {c['score']:.3f} (shape_iou {c.get('shape_iou')}, " \
         f"aspect_error {c.get('aspect_error')}, silhouette_error {c.get('silhouette_error')})"
    d = "\n".join(f"- {x}" for x in c["defects"]) or "- none"
    return f"Result: {sc}, pieces {c.get('pieces')}.\nDefects:\n{d}"


# ---------------------------------------------------------------- the loop

def _public(c: dict | None) -> dict | None:
    if c is None:
        return None
    keep = ("id", "round", "source", "index", "score", "shape_iou", "aspect_error", "silhouette_error", "compiled", "valid",
            "pieces", "validator_score", "defects")
    return {k: (None if (k == "score" and c.get(k) == NEG_INF) else c.get(k)) for k in keep}


def generate(name: str, student: StudentClient, out: Path, cfg: Config | None = None, spec_file: Path | None = None,
             spec_sources: list = (), teacher: LLMClient | None = None, data_dir: Path | None = None,
             reference_spec: Path | None = None) -> dict:
    cfg = cfg or Config()
    if cfg.n < 1 or cfg.repair_rounds < 0 or cfg.teacher_rounds < 0:
        raise ValueError("n must be >= 1, repair_rounds and teacher_rounds >= 0")
    if cfg.fallback not in ("none", "teacher"):
        raise ValueError(f"fallback must be none or teacher, not {cfg.fallback!r}")
    if cfg.fallback == "teacher" and teacher is None:
        raise ValueError("fallback=teacher needs a teacher client")
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.monotonic()
    spec = specmod.resolve(name, spec_file, list(spec_sources))
    key = spec["key"]
    if not spec.get("footprint_m") or not spec.get("height_m"):
        raise ValueError(f"Qwen needs the building's outline and height, and none was found for '{name}' "
                         f"({spec.get('spec_source')}: {'no footprint' if not spec.get('footprint_m') else 'no height'}). "
                         f"Try the full name with the city, or use Claude.")
    fp = spec["footprint_m"]
    fp = simplify_footprint(fp, 256) if len(fp) > 256 else fp
    geo = {"name": spec["name"], "city": spec.get("city"), "height_m": float(spec["height_m"]), "footprint_m": fp}
    workdir = out / f"{key}.compile"
    workdir.mkdir(parents=True, exist_ok=True)
    budget = cfg.max_samples if cfg.max_samples is not None else cfg.n * (cfg.repair_rounds + 1)
    trace = Trace(out / f"{key}.trace.jsonl")
    trace("start", key=key, name=name, engine="brickspec", client=student.name, model=student.model,
          teacher=getattr(teacher, "model", None) if cfg.fallback == "teacher" else None,
          config={k: str(v) for k, v in cfg.__dict__.items()}, sample_budget=budget)
    trace("spec", spec=spec)
    ref, ref_src = reference_profile(spec, reference_spec, geo, workdir, cfg)
    trace("reference", profile=ref, source=ref_src)

    base = student_prompt(spec)
    if cfg.rag:
        tech_text, tech_info = retrieve.techniques(rag_query(spec), n=cfg.rag_n)
        trace("retrieve", techniques=tech_info)
        base = with_techniques(base, tech_text)
    cands: list[dict] = []
    history: list[dict] = []
    used = 0
    prompt = base
    stop = "unknown"
    best = None
    for rnd in range(cfg.repair_rounds + 1):
        k = min(cfg.n, budget - used)
        if k <= 0:
            stop = "sample_budget_exhausted"
            break
        trace("student_request", round=rnd, n=k, prompt=prompt)
        texts = student.sample(prompt, k)
        used += k
        new = evaluate(texts, geo, key, f"r{rnd}", "student", workdir, cfg, ref, prompt)
        for c in new:
            trace("candidate", **{**_public(c), "completion": c["completion"], "errors": c["errors"]})
        cands += new
        rb = best_of(new)
        best = best_of(cands)
        history.append({"round": rnd, "source": "student", "samples": k, "returned": len(texts),
                        "usable": sum(c["score"] != NEG_INF for c in new),
                        "round_best": None if rb is None or rb["score"] == NEG_INF else round(rb["score"], 4),
                        "best_so_far": None if best is None or best["score"] == NEG_INF else round(best["score"], 4)})
        trace("round_best", **history[-1], best=_public(best))
        if not below_bar(best, cfg):
            stop = "accepted" if rnd == 0 else "repaired"
            break
        if rnd == cfg.repair_rounds:
            stop = "repair_budget_exhausted"
            break
        defects = (best or {}).get("defects") or ["the student returned no completion; write one BrickSpec JSON object"]
        if best is not None and not best["defects"] and below_bar(best, cfg):
            defects = [f"overall shape score {best['score']:.2f} is below {cfg.min_score}; match the building's massing more closely"]
        prompt = repair_prompt(base, best, defects)
        trace("repair", round=rnd + 1, defects=defects, from_candidate=(best or {}).get("id"))

    student_best = best
    escalated, accepted_escalation, escalation_row = False, False, None
    if cfg.fallback == "teacher" and below_bar(best, cfg) and cfg.teacher_rounds > 0:
        escalated = True
        defects = (student_best or {}).get("defects") or []
        session = teacher.start(system=TEACHER_SYSTEM, tools=[SUBMIT_BRICKSPEC])
        msg = teacher_message(base, student_best, defects)
        trace("teacher_request", round=0, text=msg)
        reply = session.send_user(msg)
        teacher_cands: list[dict] = []
        for t in range(cfg.teacher_rounds):
            text, call_id = _teacher_submission(reply)
            trace("teacher_reply", round=t, text=reply.text, tool_calls=[c.name for c in reply.tool_calls], usage=reply.usage,
                  submitted=text is not None)
            if text is None:
                fb = "No BrickSpec was submitted. Call submit_brickspec with the whole JSON object as text."
                c = None
            else:
                c = evaluate([text], geo, key, f"t{t}", "teacher", workdir, cfg, ref, base)[0]
                trace("candidate", **{**_public(c), "completion": c["completion"], "errors": c["errors"]})
                teacher_cands.append(c)
                fb = _feedback(c)
            history.append({"round": f"t{t}", "source": "teacher", "samples": 1, "returned": int(text is not None),
                            "usable": int(bool(c) and c["score"] != NEG_INF),
                            "round_best": None if not c or c["score"] == NEG_INF else round(c["score"], 4)})
            if c is not None and not below_bar(c, cfg):
                break
            if t == cfg.teacher_rounds - 1:
                break
            trace("teacher_request", round=t + 1, tool_result=fb)
            reply = (session.send_tool_results([ToolResult(call_id, fb, is_error=bool(c is None or c["score"] == NEG_INF))])
                     if call_id else session.send_user(fb))
        cands += teacher_cands
        tbest = best_of(teacher_cands)
        best = best_of(cands)
        if tbest is not None and tbest["score"] != NEG_INF and best is tbest:
            accepted_escalation = True
            escalation_row = _escalation_row(key, spec, geo, base, tbest, student_best, teacher, student, cfg)
            path = cfg.escalations or (Path(data_dir or specmod.data_dir_default()) / "distill" / "escalations.jsonl")
            path.parent.mkdir(parents=True, exist_ok=True)
            with path.open("a") as f:
                f.write(json.dumps(escalation_row) + "\n")
            trace("escalation_written", path=str(path), id=escalation_row["id"])
            stop = "escalated_accepted" if not below_bar(tbest, cfg) else "escalated_below_bar"
        else:
            stop = "escalated_no_improvement"

    summary: dict = {
        "key": key, "name": spec["name"], "engine": "brickspec", "client": student.name, "model": student.model,
        "teacher": getattr(teacher, "model", None) if escalated else None, "target": cfg.target,
        "n": cfg.n, "repair_rounds": cfg.repair_rounds, "fallback": cfg.fallback,
        "rounds": sum(1 for h in history if h["source"] == "student"), "student_samples": used, "sample_budget": budget,
        "candidates_tried": len(cands), "usable": sum(c["score"] != NEG_INF for c in cands),
        "bar": {"min_score": cfg.min_score, "max_silhouette": cfg.max_silhouette, "max_aspect": cfg.max_aspect, "reference": ref_src},
        "escalated": escalated, "escalation_accepted": accepted_escalation,
        "escalation_id": escalation_row["id"] if escalation_row else None,
        "stop_reason": stop, "history": history, "spec_source": spec.get("spec_source"),
        "student_best": _public(student_best), "best": _public(best), "wall_s": None,
    }
    if best is not None:
        bon, _ = import_trainer()
        body = bon.extract_brickspec(best["completion"])
        try:
            spec_obj = json.loads(body)
        except json.JSONDecodeError:
            spec_obj = body
        f = out / f"{key}.spec.json"
        f.write_text(json.dumps({**geo, "spec": spec_obj}, indent=2) + "\n")
        ok = best["score"] != NEG_INF
        summary.update({"spec_input": str(f), "brickspec": spec_obj, "winner": best["source"], "best_score": _public(best)["score"],
                        "compiled": bool(best["compiled"]), "valid": bool(best["valid"]) and ok, "pieces": best["pieces"],
                        "score": best["validator_score"], "shape_iou": best["shape_iou"], "silhouette_error": best["silhouette_error"],
                        "below_bar": below_bar(best, cfg), "defects": best["defects"],
                        "human_review": not ok or below_bar(best, cfg)})
        trace("best", **_public(best))
    else:
        summary.update({"spec_input": None, "winner": None, "best_score": None, "compiled": False, "valid": False,
                        "human_review": True, "below_bar": True})
    summary["wall_s"] = round(time.monotonic() - t0, 2)
    (out / f"{key}.summary.json").write_text(json.dumps(summary, indent=2, default=str) + "\n")
    trace("end", stop_reason=stop, winner=summary.get("winner"), best_score=summary.get("best_score"), escalated=escalated)
    return summary


def _escalation_row(key, spec, geo, prompt, tbest, student_best, teacher, student, cfg) -> dict:
    """A training-data contract row (docs/milestone3/PLAN.md): {id, prompt, completion, meta}. The prompt is the plain
    student prompt (not the repair one), so the row trains the single-shot task the student failed."""
    bon, _ = import_trainer()
    try:
        completion = json.dumps(json.loads(bon.extract_brickspec(tbest["completion"])), indent=2)
    except json.JSONDecodeError:
        completion = bon.extract_brickspec(tbest["completion"])
    now = dt.datetime.now(dt.timezone.utc)
    sb = student_best or {}
    return {
        "id": f"escalation-{key}-{now.strftime('%Y%m%dT%H%M%S')}",
        "prompt": prompt, "completion": completion,
        "meta": {"source": "escalation", "kind": "brickspec", "engine": "massing", "building_key": key,
                 "name": geo["name"], "city": geo.get("city"), "height_m": geo["height_m"], "footprint_m": geo["footprint_m"],
                 "valid": True, "score": tbest["validator_score"], "pieces": tbest["pieces"], "bon_score": tbest["score"],
                 "shape_iou": tbest["shape_iou"], "silhouette_error": tbest["silhouette_error"],
                 "meets_bar": not below_bar(tbest, cfg), "teacher_model": getattr(teacher, "model", None),
                 "student_model": student.model,
                 "student_best_score": None if sb.get("score") in (None, NEG_INF) else sb["score"],
                 "student_defects": sb.get("defects"), "created": now.isoformat(timespec="seconds")},
    }
