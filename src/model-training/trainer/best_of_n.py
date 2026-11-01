"""Best-of-N decoding: sample N completions per prompt, compile each, keep the one that best matches the building.

    uv run python -m trainer.best_of_n --adapter D/models/R/adapter --split D/processed/train/V/test.jsonl \
        --n 8 --temperature 0.8 --top-p 0.95 --batch-size 4 --target 600 \
        --out D/models/R/best_of_n/test.jsonl --predictions D/models/R/predictions/test.jsonl

Works for both completion kinds:
- **BrickSpec** JSON (docs/milestone3/structured/SPEC.md): wrapped with the row's real footprint and height
  (row meta `footprint_m` / `height_m` / `name`, else parsed from the prompt's "Height: ... m" and
  "Footprint (...): [[...]]" lines) and compiled with `node js/run.js pipeline --spec-input`.
- **massing JS** programs: compiled with `--program`.

Score of a candidate (higher is better; anything that does not compile, fails validation or is EMPTY is -inf):

    score = shape_iou                                  # scale-invariant plan match vs the input footprint, 0..1
            - W_ASPECT * min(1, |aspect / spec_aspect - 1|)   # height / long side vs the building's
            - W_SIL * silhouette_error                 # vs a reference profile, when one is given (0..1)
            + 0.01 * validator_score / 100             # tie-break only

The best candidate is returned with every candidate's score (results jsonl), and `--predictions` writes the
{id, completion} file that `model-evaluation evaluate --dataset ... --run-name ...` reads. Generation is batched
(left padding, `num_return_sequences=N`); compiles run sequentially by default (`--workers` > 1 runs that many
node processes at once).
"""

from __future__ import annotations

import argparse
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Callable

from .data import extract_program, load_jsonl, prompt_text
from .infer import DEFAULT_COMPILER_DIR, _safe_key

W_ASPECT = 0.5
W_SIL = 0.5
NEG_INF = float("-inf")


def _geometry():
    """model_evaluation.geometry (shape IoU, aspect, silhouette): installed, or the sibling src/model-evaluation."""
    try:
        from model_evaluation import geometry  # type: ignore
    except ImportError:
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "model-evaluation"))
        from model_evaluation import geometry  # type: ignore
    return geometry


# ---------------------------------------------------------------- completions

_JSON_FENCE = re.compile(r"```(?:json)?\s*\n(.*?)```", re.S)


def completion_kind(text: str) -> str:
    """'brickspec' when the completion is a JSON object (optionally fenced), else 'program'."""
    m = _JSON_FENCE.search(text or "")
    t = (m.group(1) if m else (text or "")).strip()
    return "brickspec" if t.startswith("{") and "module.exports" not in t else "program"


def extract_brickspec(text: str) -> str:
    """The JSON object text of a BrickSpec completion: fence contents, else first '{' to the last '}'."""
    m = _JSON_FENCE.search(text or "")
    t = (m.group(1) if m else (text or "")).strip()
    i, j = t.find("{"), t.rfind("}")
    return t[i:j + 1] if i >= 0 and j > i else t


def row_geometry(row: dict) -> dict:
    """{name, city, height_m, footprint_m} for a dataset row: meta first, then the prompt text."""
    meta = row.get("meta") or {}
    prompt = row.get("prompt") or ""
    g = {"name": meta.get("name"), "city": meta.get("city"), "height_m": meta.get("height_m"), "footprint_m": meta.get("footprint_m")}
    if not g["name"]:
        m = re.search(r"Building:\s*([^,(\n]+)", prompt)
        g["name"] = m.group(1).strip() if m else (meta.get("building_key") or row.get("id") or "building")
    if not g["height_m"]:
        m = re.search(r"Height:\s*([0-9]+(?:\.[0-9]+)?)\s*m", prompt)
        g["height_m"] = float(m.group(1)) if m else None
    if not g["footprint_m"]:
        m = re.search(r"Footprint[^:\n]*:\s*(\[\s*\[.*?\]\s*\])", prompt, re.S)
        if m:
            try:
                g["footprint_m"] = json.loads(m.group(1))
            except json.JSONDecodeError:
                pass
    return g


# ---------------------------------------------------------------- compile + score

def compile_candidate(text: str, row: dict, key: str, workdir: Path, target: int = 600,
                      compiler_dir: str | Path | None = None, timeout: int = 180) -> dict:
    """Compile one completion; returns {kind, compiled, valid, pieces, score, errors, model} (model = model.json)."""
    compiler_dir = Path(compiler_dir or os.environ.get("COMPILER_DIR") or DEFAULT_COMPILER_DIR)
    node = shutil.which("node")
    kind = completion_kind(text)
    res = {"kind": kind, "compiled": False, "valid": False, "pieces": 0, "score": 0, "errors": [], "model": None}
    if node is None:
        res["errors"] = ["node not found on PATH"]
        return res
    key = _safe_key(key)
    src = workdir / "inputs"
    src.mkdir(parents=True, exist_ok=True)
    data = workdir / "data"
    if kind == "brickspec":
        body = extract_brickspec(text)
        try:
            spec = json.loads(body)
        except json.JSONDecodeError:
            spec = body  # the expander reports the JSON error
        g = row_geometry(row)
        f = src / f"{key}.json"
        f.write_text(json.dumps({**g, "spec": spec}))
        flag = "--spec-input"
    else:
        f = src / f"{key}.js"
        f.write_text(extract_program(text))
        flag = "--program"
    out = data / "outputs" / "bon" / key
    for stale in ("model.json", "validation.json"):
        (out / stale).unlink(missing_ok=True)
    cmd = [node, str(compiler_dir / "js" / "run.js"), "pipeline", flag, str(f), "--run-id", "bon", "--data-dir", str(data),
           "--target", str(target)]
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        res["errors"] = [f"timeout {timeout}s"]
        return res
    if not (out / "model.json").exists() or not (out / "validation.json").exists():
        res["errors"] = [l.strip() for l in (proc.stderr or proc.stdout or "").strip().splitlines()[-6:]]
        return res
    model = json.loads((out / "model.json").read_text())
    v = json.loads((out / "validation.json").read_text())
    pieces = len(model.get("bricks") or [])
    res.update(compiled=True, valid=bool(v.get("valid")) and pieces > 0, pieces=pieces, score=v.get("score") or 0,
               errors=list(v.get("errors") or []) + ([] if pieces else ["empty model (0 pieces)"]), model=model)
    return res


def score_candidate(result: dict, footprint, height_m: float | None, reference_profile: list[float] | None = None,
                    w_aspect: float = W_ASPECT, w_sil: float = W_SIL) -> dict:
    """{score, shape_iou, aspect_error, silhouette_error}; score is -inf for anything not compiled, invalid or empty."""
    out = {"score": NEG_INF, "shape_iou": None, "aspect_error": None, "silhouette_error": None}
    model = result.get("model")
    if not result.get("compiled") or not result.get("valid") or (result.get("pieces") or 0) <= 0 or not model:
        return out
    G = _geometry()
    g = G.model_geometry(model)
    if footprint:
        out["shape_iou"] = G.shape_iou(g["building_cells"], footprint)["iou"]
    sa = G.spec_aspect(height_m, footprint) if footprint and height_m else None
    if sa and g["aspect"]:
        out["aspect_error"] = abs(g["aspect"] / sa - 1.0)
    if reference_profile:
        out["silhouette_error"] = G.silhouette_error(G.silhouette_profile(model), reference_profile)
    s = out["shape_iou"] or 0.0
    if out["aspect_error"] is not None:
        s -= w_aspect * min(1.0, out["aspect_error"])
    if out["silhouette_error"] is not None:
        s -= w_sil * out["silhouette_error"]
    s += 0.01 * (result.get("score") or 0) / 100.0
    out["score"] = s
    return out


def rerank(scored: list[dict]) -> list[int]:
    """Candidate indices from best to worst by `score` (-inf last; ties keep sampling order)."""
    return sorted(range(len(scored)), key=lambda i: (-(scored[i]["score"]) if scored[i]["score"] != NEG_INF else math.inf, i))


def best_of_n_for_row(row: dict, completions: list[str], *, target: int = 600, compiler_dir=None, workdir: Path | None = None,
                      reference_profile: list[float] | None = None, workers: int = 1,
                      compile_fn: Callable[..., dict] = compile_candidate) -> dict:
    """Compile + score every completion for one row; returns {id, best, best_index, candidates: [...]}."""
    g = row_geometry(row)
    tmp = None
    if workdir is None:
        tmp = tempfile.TemporaryDirectory()
        workdir = Path(tmp.name)
    rid = _safe_key(str(row.get("id", "row")))
    try:
        def one(i_text):
            i, text = i_text
            r = compile_fn(text, row, f"{rid}-c{i}", Path(workdir), target=target, compiler_dir=compiler_dir)
            sc = score_candidate(r, g["footprint_m"], g["height_m"], reference_profile)
            return {"index": i, "kind": r["kind"], "compiled": r["compiled"], "valid": r["valid"], "pieces": r["pieces"],
                    "validator_score": r["score"], "errors": r["errors"][:5], **sc, "completion": text}
        items = list(enumerate(completions))
        if workers > 1:
            with ThreadPoolExecutor(max_workers=workers) as ex:
                cands = list(ex.map(one, items))
        else:
            cands = [one(x) for x in items]
    finally:
        if tmp is not None:
            tmp.cleanup()
    order = rerank(cands)
    best = cands[order[0]] if cands else None
    return {"id": row.get("id"), "best_index": best["index"] if best else None, "best": best,
            "best_valid": bool(best and best["score"] != NEG_INF), "order": order, "candidates": cands}


def to_json(res: dict) -> str:
    """One results line; -inf scores are written as null (strict JSON)."""
    def fix(c):
        return dict(c, score=None) if c and c.get("score") == NEG_INF else c
    return json.dumps(dict(res, best=fix(res.get("best")), candidates=[fix(c) for c in res.get("candidates", [])]))


# ---------------------------------------------------------------- sampling

def sample_completions(model, tok, prompts: list[str], n: int = 8, temperature: float = 0.8, top_p: float = 0.95,
                       max_new_tokens: int = 512, batch_size: int = 4, prompt_fn: Callable = prompt_text) -> list[list[str]]:
    """N sampled completions per prompt, batched with left padding (prompt-major order from num_return_sequences)."""
    import torch

    old_side = tok.padding_side
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    outs: list[list[str]] = []
    try:
        for i in range(0, len(prompts), batch_size):
            texts = [prompt_fn(tok, p) for p in prompts[i:i + batch_size]]
            enc = tok(texts, return_tensors="pt", padding=True, add_special_tokens=False).to(model.device)
            with torch.no_grad():
                gen = model.generate(**enc, max_new_tokens=max_new_tokens, do_sample=True, temperature=temperature,
                                     top_p=top_p, num_return_sequences=n, pad_token_id=tok.pad_token_id)
            k = enc["input_ids"].shape[1]
            dec = [tok.decode(o[k:], skip_special_tokens=True) for o in gen]
            outs += [dec[j * n:(j + 1) * n] for j in range(len(texts))]
    finally:
        tok.padding_side = old_side
    return outs


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="best-of-n", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--adapter", help="adapter dir from brickedup-train (omit with --base for the untuned model)")
    p.add_argument("--base", help="base model id (default: from the run card)")
    p.add_argument("--split", required=True, help="contract jsonl (prompt + meta; footprint/height in meta or the prompt)")
    p.add_argument("--limit", type=int)
    p.add_argument("--n", type=int, default=8, help="samples per prompt (default 8)")
    p.add_argument("--temperature", type=float, default=0.8)
    p.add_argument("--top-p", type=float, default=0.95)
    p.add_argument("--max-new-tokens", type=int, default=512)
    p.add_argument("--batch-size", type=int, default=4, help="prompts per generate call (each returns N sequences)")
    p.add_argument("--target", type=int, default=600, help="compile piece budget (default 600)")
    p.add_argument("--workers", type=int, default=1, help="parallel compiles (default 1)")
    p.add_argument("--device", default="auto")
    p.add_argument("--dtype", default="auto")
    p.add_argument("--compiler-dir", default=None)
    p.add_argument("--out", required=True, help="results jsonl: best + every candidate's score")
    p.add_argument("--predictions", help="also write {id, completion} (the best) for model-evaluation pipeline mode")
    a = p.parse_args(argv)

    from .infer import load_model

    rows = load_jsonl(a.split, a.limit)
    model, tok = load_model(a.adapter, a.base, a.device, a.dtype)
    gens = sample_completions(model, tok, [r["prompt"] for r in rows], a.n, a.temperature, a.top_p, a.max_new_tokens, a.batch_size)
    del model
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    results = []
    with out.open("w") as fh:
        for r, comps in zip(rows, gens):
            res = best_of_n_for_row(r, comps, target=a.target, compiler_dir=a.compiler_dir, workers=a.workers)
            fh.write(to_json(res) + "\n")
            results.append(res)
            b = res["best"] or {}
            print(f"[bon] {r.get('id')} best #{res['best_index']} score={b.get('score')} shape_iou={b.get('shape_iou')} "
                  f"valid={b.get('valid')} ({sum(c['score'] != NEG_INF for c in res['candidates'])}/{len(comps)} usable)",
                  file=sys.stderr, flush=True)
    if a.predictions:
        pp = Path(a.predictions)
        pp.parent.mkdir(parents=True, exist_ok=True)
        pp.write_text("".join(json.dumps({"id": r["id"], "completion": (r["best"] or {}).get("completion", "")}) + "\n" for r in results))
    n = max(1, len(results))
    print(json.dumps({"n": len(results), "samples_per_prompt": a.n, "temperature": a.temperature, "top_p": a.top_p,
                      "best_valid_rate": round(sum(r["best_valid"] for r in results) / n, 3)}))
    return 0


if __name__ == "__main__":
    sys.exit(main())
