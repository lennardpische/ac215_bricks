"""Inference with a trained adapter, plus the evaluation hook for workstream I.

    # one spec -> one program (optionally compiled + validated by the real compiler)
    brickedup-infer generate --adapter $DATA_DIR/models/<run>/adapter --spec "Stepped tower, 90 m ..." --out x.js --compile

    # a whole split -> results.jsonl + summary.json (valid rate, mean score, ...)
    brickedup-infer evaluate --adapter $DATA_DIR/models/<run>/adapter --split $DATA_DIR/processed/train/<v>/test.jsonl \
        --out-dir $DATA_DIR/models/<run>/eval --compile

Python API for src/model-evaluation (workstream I):

    from trainer.infer import load_model, generate_program, compile_program, evaluate_split
    model, tok = load_model(adapter_dir)                      # base model read from the run card
    results, summary = evaluate_split(model, tok, rows, compile=True, compiler_dir=...)
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

from .data import extract_program, load_jsonl, prompt_text

DEFAULT_COMPILER_DIR = Path(__file__).resolve().parents[2] / "compiler"


def pick_device(pref: str = "auto") -> str:
    import torch

    if pref != "auto":
        return pref
    if torch.cuda.is_available():
        return "cuda"
    if getattr(torch.backends, "mps", None) and torch.backends.mps.is_available():
        return "mps"
    return "cpu"


def _base_from_card(adapter_dir: Path) -> str | None:
    for p in (adapter_dir / "run_card.json", adapter_dir.parent / "run_card.json"):
        if p.exists():
            return json.loads(p.read_text())["config"]["base_model"]
    cfg = adapter_dir / "adapter_config.json"
    if cfg.exists():
        return json.loads(cfg.read_text()).get("base_model_name_or_path")
    return None


def load_model(adapter_dir: str | Path | None, base_model: str | None = None, device: str = "auto", dtype: str = "auto"):
    """Base model + LoRA adapter (or the bare base model if adapter_dir is None), eval mode."""
    import torch
    from transformers import AutoModelForCausalLM, AutoTokenizer

    device = pick_device(device)
    adapter_dir = Path(adapter_dir) if adapter_dir else None
    base_model = base_model or (adapter_dir and _base_from_card(adapter_dir))
    if not base_model:
        raise ValueError("base model unknown: pass --base or point --adapter at a run produced by brickedup-train")
    tok_src = str(adapter_dir) if adapter_dir and (adapter_dir / "tokenizer_config.json").exists() else base_model
    tok = AutoTokenizer.from_pretrained(tok_src)
    dt = {"fp32": torch.float32, "bf16": torch.bfloat16, "fp16": torch.float16}.get(dtype) or (torch.bfloat16 if device == "cuda" else torch.float32)
    model = AutoModelForCausalLM.from_pretrained(base_model, dtype=dt)
    if adapter_dir:
        from peft import PeftModel

        model = PeftModel.from_pretrained(model, str(adapter_dir))
    model.to(device).eval()
    return model, tok


def generate_program(model, tok, spec: str, max_new_tokens: int = 768, temperature: float = 0.0) -> str:
    import torch

    text = prompt_text(tok, spec)
    enc = tok(text, return_tensors="pt", add_special_tokens=False).to(model.device)
    kw = dict(max_new_tokens=max_new_tokens, pad_token_id=tok.pad_token_id or tok.eos_token_id)
    if temperature > 0:
        kw.update(do_sample=True, temperature=temperature, top_p=0.95)
    else:
        kw.update(do_sample=False)
    with torch.no_grad():
        out = model.generate(**enc, **kw)
    return tok.decode(out[0, enc["input_ids"].shape[1]:], skip_special_tokens=True)


def generate_programs(model, tok, specs: list[str], max_new_tokens: int = 768, batch_size: int = 8,
                      repetition_penalty: float = 1.0) -> list[str]:
    """Greedy generation for many specs, batched with left padding (much faster than one at a time on MPS/GPU)."""
    import torch

    old_side = tok.padding_side
    tok.padding_side = "left"
    if tok.pad_token is None:
        tok.pad_token = tok.eos_token
    outs = []
    try:
        for i in range(0, len(specs), batch_size):
            texts = [prompt_text(tok, s) for s in specs[i:i + batch_size]]
            enc = tok(texts, return_tensors="pt", padding=True, add_special_tokens=False).to(model.device)
            with torch.no_grad():
                out = model.generate(**enc, max_new_tokens=max_new_tokens, do_sample=False,
                                     repetition_penalty=repetition_penalty, pad_token_id=tok.pad_token_id)
            n = enc["input_ids"].shape[1]
            outs += [tok.decode(o[n:], skip_special_tokens=True) for o in out]
    finally:
        tok.padding_side = old_side
    return outs


def _safe_key(s: str) -> str:
    return re.sub(r"[^a-z0-9-]+", "-", s.lower()).strip("-")[:48] or "program"


def compile_program(program: str, key: str, compiler_dir: str | Path | None = None, workdir: str | Path | None = None,
                    target: int = 600, timeout: int = 120) -> dict:
    """Compile + validate one program with the real compiler (node js/run.js pipeline).

    Returns {"compiled": bool, "valid": bool, "score": int, "pieces": int, "errors": [...], ...validation.json}.
    """
    compiler_dir = Path(compiler_dir or os.environ.get("COMPILER_DIR") or DEFAULT_COMPILER_DIR)
    node = shutil.which("node")
    if node is None:
        return {"compiled": False, "valid": False, "score": 0, "pieces": 0, "errors": ["node not found on PATH"]}
    key = _safe_key(key)
    tmp = None
    if workdir is None:
        tmp = tempfile.TemporaryDirectory()
        workdir = tmp.name
    workdir = Path(workdir)
    try:
        prog = workdir / "programs" / f"{key}.js"
        prog.parent.mkdir(parents=True, exist_ok=True)
        prog.write_text(program)
        data = workdir / "data"
        cmd = [node, str(compiler_dir / "js" / "run.js"), "pipeline", "--program", str(prog), "--run-id", "eval",
               "--data-dir", str(data), "--target", str(target)]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            return {"compiled": False, "valid": False, "score": 0, "pieces": 0, "errors": [f"timeout {timeout}s"]}
        vpath = data / "outputs" / "eval" / key / "validation.json"
        if not vpath.exists():
            err = (proc.stderr or proc.stdout or "").strip().splitlines()[-3:]
            return {"compiled": False, "valid": False, "score": 0, "pieces": 0, "errors": err}
        v = json.loads(vpath.read_text())
        v["compiled"] = True
        v["pieces"] = 0
        mpath = data / "outputs" / "eval" / "metrics.csv"
        if mpath.exists():
            for row in csv.DictReader(mpath.open()):
                if row.get("building") == key:
                    v["pieces"] = int(row.get("pieces") or 0)
        if v.get("valid") and v["pieces"] <= 0:  # the validator passes an empty model; it is not a building
            v["valid"] = False
            v["errors"] = list(v.get("errors") or []) + ["empty model (0 pieces)"]
        return v
    finally:
        if tmp is not None:
            tmp.cleanup()


def evaluate_split(model, tok, rows: list[dict], compile: bool = True, compiler_dir=None, max_new_tokens: int = 768,
                   temperature: float = 0.0, log=print) -> tuple[list[dict], dict]:
    """Generate a program for every row's prompt; compile it; return per-row results and a summary."""
    results = []
    t0 = time.time()
    for i, r in enumerate(rows):
        t = time.time()
        raw = generate_program(model, tok, r["prompt"], max_new_tokens=max_new_tokens, temperature=temperature)
        prog = extract_program(raw)
        res = {"id": r.get("id", f"row-{i}"), "prompt": r["prompt"], "program": prog, "gen_seconds": round(time.time() - t, 2)}
        if compile:
            v = compile_program(prog, res["id"], compiler_dir)
            res.update({k: v.get(k) for k in ("compiled", "valid", "score", "pieces", "errors")})
        results.append(res)
        if log:
            log(f"[eval] {i + 1}/{len(rows)} {res['id']} compiled={res.get('compiled')} valid={res.get('valid')} score={res.get('score')}")
    n = max(1, len(results))
    summary = {"n": len(results), "seconds": round(time.time() - t0, 1)}
    if compile:
        summary.update({
            "compile_rate": sum(bool(r.get("compiled")) for r in results) / n,
            "valid_rate": sum(bool(r.get("valid")) for r in results) / n,
            "mean_score": sum((r.get("score") or 0) for r in results) / n,
        })
    return results, summary


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="brickedup-infer", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("generate", "evaluate"):
        s = sub.add_parser(name)
        s.add_argument("--adapter", help="adapter dir from brickedup-train (omit with --base for the untuned baseline)")
        s.add_argument("--base", help="base model id (default: from the run card)")
        s.add_argument("--device", default="auto")
        s.add_argument("--max-new-tokens", type=int, default=768)
        s.add_argument("--temperature", type=float, default=0.0)
        s.add_argument("--compile", action="store_true", help="compile + validate with the compiler (needs node)")
        s.add_argument("--compiler-dir", default=None)
        if name == "generate":
            s.add_argument("--spec", help="building spec text")
            s.add_argument("--spec-file", help="file holding the spec (text, or JSON with a 'prompt' field)")
            s.add_argument("--out", help="write the program here (default: stdout)")
        else:
            s.add_argument("--split", required=True, help="contract jsonl (e.g. test.jsonl)")
            s.add_argument("--limit", type=int)
            s.add_argument("--out-dir", required=True)
    a = p.parse_args(argv)
    model, tok = load_model(a.adapter, a.base, a.device)
    if a.cmd == "generate":
        spec = a.spec
        if a.spec_file:
            txt = Path(a.spec_file).read_text()
            try:
                spec = json.loads(txt)["prompt"]
            except (json.JSONDecodeError, KeyError, TypeError):
                spec = txt
        if not spec:
            p.error("--spec or --spec-file required")
        prog = extract_program(generate_program(model, tok, spec, a.max_new_tokens, a.temperature))
        if a.out:
            Path(a.out).write_text(prog)
        else:
            sys.stdout.write(prog)
        if a.compile:
            v = compile_program(prog, Path(a.out).stem if a.out else "generated", a.compiler_dir)
            print(json.dumps({k: v.get(k) for k in ("compiled", "valid", "score", "pieces", "errors")}), file=sys.stderr)
        return 0
    rows = load_jsonl(a.split, a.limit)
    results, summary = evaluate_split(model, tok, rows, a.compile, a.compiler_dir, a.max_new_tokens, a.temperature,
                                      log=lambda s: print(s, file=sys.stderr))
    out = Path(a.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    with (out / "results.jsonl").open("w") as f:
        for r in results:
            f.write(json.dumps(r) + "\n")
    summary.update({"adapter": a.adapter, "base": a.base, "split": a.split})
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary))
    return 0


if __name__ == "__main__":
    sys.exit(main())
