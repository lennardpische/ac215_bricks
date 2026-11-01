"""Before/after evaluation: base model (adapter disabled) vs fine-tuned (adapter on), same prompts, same decoding.

    uv run python -m trainer.before_after --data-dir D --dataset v1 --run-name R \
        [--per-reason heldout_real_building=27,heldout_family=11,heldout_building=10] [--max-new-tokens 700]

1. Picks a fixed, stratified subset of D/processed/train/<V>/test.jsonl by meta.split_reason (deterministic:
   seeded shuffle per stratum) and writes it as dataset <V>-sub<N> (test.jsonl), so workstream I's pipeline mode
   evaluates exactly these rows.
2. Loads base + adapter once; generates greedily for every prompt with the adapter disabled (base) and enabled.
3. Compiles + validates every program with the real compiler (trainer.infer.compile_program).
4. Writes D/models/R/predictions/test.jsonl ({id, completion}, fine-tuned) and predictions/base-test.jsonl,
   D/models/R/before_after/{results.jsonl, table.json, table.md}.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
import time
from collections import defaultdict
from pathlib import Path

from .data import extract_program, load_jsonl
from .infer import compile_program, generate_programs, load_model


def pick_subset(rows: list[dict], per_reason: dict[str, int], seed: int = 215) -> list[dict]:
    by = defaultdict(list)
    for r in rows:
        by[(r.get("meta") or {}).get("split_reason", "unknown")].append(r)
    out = []
    for reason, n in per_reason.items():
        rs = sorted(by.get(reason, []), key=lambda r: r["id"])
        random.Random(f"{seed}-{reason}").shuffle(rs)
        out += rs[:n]
    return out


def summarize(results: list[dict], model: str) -> dict:
    groups = defaultdict(list)
    for r in results:
        groups[r["split_reason"]].append(r[model])
        groups["ALL"].append(r[model])
    table = {}
    for g, rs in groups.items():
        n = len(rs)
        # the validator passes an EMPTY model (0 bricks, score 100): an empty model is NOT valid
        raw_valid = [x for x in rs if x.get("valid")]
        valid = [x for x in raw_valid if (x.get("pieces") or 0) > 0]
        table[g] = {"n": n, "compile_rate": round(sum(bool(x.get("compiled")) for x in rs) / n, 3),
                    "valid_rate": round(len(valid) / n, 3),
                    "valid_nonempty_rate": round(len(valid) / n, 3),  # same as valid_rate (kept for older readers)
                    "validator_pass_rate": round(len(raw_valid) / n, 3),  # the validator's own flag, empty models included
                    "mean_score": round(sum((x.get("score") or 0) for x in rs) / n, 1),
                    "mean_score_valid": round(sum(x["score"] for x in valid) / len(valid), 1) if valid else None,
                    "mean_pieces_valid": round(sum(x.get("pieces") or 0 for x in valid) / len(valid)) if valid else None}
    return table


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-dir", required=True)
    p.add_argument("--dataset", default="v1")
    p.add_argument("--run-name", required=True)
    p.add_argument("--per-reason", default="heldout_real_building=27,heldout_family=11,heldout_building=10")
    p.add_argument("--max-new-tokens", type=int, default=700)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--device", default="auto")
    p.add_argument("--dtype", default="auto", help="auto | fp32 | bf16 (base weights at inference)")
    p.add_argument("--repetition-penalty", type=float, default=1.0, help="HF repetition_penalty, same for base and fine-tuned")
    p.add_argument("--subset-file", help="reuse an existing subset jsonl (e.g. processed/train/v1-sub40/test.jsonl) instead of sampling")
    p.add_argument("--compiler-dir", default=None)
    a = p.parse_args(argv)

    D = Path(a.data_dir)
    per = {k: int(v) for k, v in (x.split("=") for x in a.per_reason.split(","))}
    if a.subset_file:
        rows = load_jsonl(a.subset_file)
        sub = Path(a.subset_file).parent
    else:
        rows = pick_subset(load_jsonl(D / "processed" / "train" / a.dataset / "test.jsonl"), per)
        sub = D / "processed" / "train" / f"{a.dataset}-sub{len(rows)}"
        sub.mkdir(parents=True, exist_ok=True)
        (sub / "test.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows))
    print(f"[ba] {len(rows)} prompts -> {sub}/test.jsonl", file=sys.stderr, flush=True)

    run = D / "models" / a.run_name
    model, tok = load_model(run / "adapter", device=a.device, dtype=a.dtype)
    specs = [r["prompt"] for r in rows]
    gens, secs = {}, {}
    for name in ("base", "finetuned"):
        t = time.time()
        if name == "base":
            with model.disable_adapter():
                gens[name] = generate_programs(model, tok, specs, a.max_new_tokens, a.batch_size, a.repetition_penalty)
        else:
            gens[name] = generate_programs(model, tok, specs, a.max_new_tokens, a.batch_size, a.repetition_penalty)
        secs[name] = round(time.time() - t, 1)
        print(f"[ba] generated {name} in {secs[name]} s", file=sys.stderr, flush=True)
    del model

    results = []
    for i, r in enumerate(rows):
        res = {"id": r["id"], "split_reason": r["meta"].get("split_reason"), "family": r["meta"].get("family"),
               "source": r["meta"].get("source"), "prompt": r["prompt"], "reference": r["completion"]}
        for name in ("base", "finetuned"):
            prog = extract_program(gens[name][i])
            v = compile_program(prog, f"{name}-{r['id']}", a.compiler_dir)
            res[name] = {"program": prog, **{k: v.get(k) for k in ("compiled", "valid", "score", "pieces", "errors")}}
        results.append(res)
        print(f"[ba] {i + 1}/{len(rows)} {r['id']} base valid={res['base']['valid']} ft valid={res['finetuned']['valid']} "
              f"score={res['finetuned']['score']}", file=sys.stderr, flush=True)

    pred = run / "predictions"
    pred.mkdir(parents=True, exist_ok=True)
    for name, fn in (("finetuned", "test.jsonl"), ("base", "base-test.jsonl")):
        (pred / fn).write_text("".join(json.dumps({"id": r["id"], "completion": r[name]["program"]}) + "\n" for r in results))
    out = run / "before_after"
    out.mkdir(parents=True, exist_ok=True)
    (out / "results.jsonl").write_text("".join(json.dumps(r) + "\n" for r in results))
    table = {"subset": str(sub / "test.jsonl"), "n": len(rows), "per_reason": per, "max_new_tokens": a.max_new_tokens,
             "decoding": "greedy", "repetition_penalty": a.repetition_penalty, "dtype": a.dtype, "generation_seconds": secs, "compile_target": 600,
             "base": summarize(results, "base"), "finetuned": summarize(results, "finetuned")}
    (out / "table.json").write_text(json.dumps(table, indent=2))
    lines = ["| split_reason | n | model | compile rate | valid rate | mean score (all) | mean score (valid) | mean pieces (valid) |",
             "|---|---|---|---|---|---|---|---|"]
    for g in [*dict.fromkeys(r["split_reason"] for r in results), "ALL"]:
        for m in ("base", "finetuned"):
            t = table[m].get(g)
            if t:
                lines.append(f"| {g} | {t['n']} | {m} | {t['compile_rate']:.0%} | {t['valid_rate']:.0%} | {t['mean_score']} | "
                             f"{t['mean_score_valid']} | {t['mean_pieces_valid']} |")
    (out / "table.md").write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0


if __name__ == "__main__":
    sys.exit(main())
