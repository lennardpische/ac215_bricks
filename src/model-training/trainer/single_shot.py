"""Greedy single-shot predictions for a split, for the base model (adapter disabled) and the fine-tuned model in one
model load, written as model-evaluation pipeline-mode prediction files.

    uv run python -m trainer.single_shot --data-dir D --dataset spec-v3 --splits test,heldout-real \
        --run-name qwen05-spec-v3-r2 --base-run-name qwen05-base-spec-v3

writes D/models/<run-name>/predictions/<split>.jsonl and D/models/<base-run-name>/predictions/<split>.jsonl
({id, completion}). BrickSpec completions are cut to the JSON object; programs to the module.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from .best_of_n import completion_kind, extract_brickspec
from .data import extract_program, load_jsonl
from .infer import generate_programs, load_model


def clean(text: str) -> str:
    return extract_brickspec(text) if completion_kind(text) == "brickspec" or text.lstrip().startswith("{") else extract_program(text)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--data-dir", required=True)
    p.add_argument("--dataset", required=True)
    p.add_argument("--splits", default="test")
    p.add_argument("--run-name", required=True)
    p.add_argument("--base-run-name", help="also write base-model (adapter disabled) predictions under this run name")
    p.add_argument("--max-new-tokens", type=int, default=512)
    p.add_argument("--repetition-penalty", type=float, default=1.0)
    p.add_argument("--batch-size", type=int, default=8)
    p.add_argument("--dtype", default="bf16")
    p.add_argument("--device", default="auto")
    a = p.parse_args(argv)
    D = Path(a.data_dir)
    model, tok = load_model(D / "models" / a.run_name / "adapter", device=a.device, dtype=a.dtype)
    for split in a.splits.split(","):
        rows = load_jsonl(D / "processed" / "train" / a.dataset / f"{split}.jsonl")
        prompts = [r["prompt"] for r in rows]
        targets = [(a.run_name, False)] + ([(a.base_run_name, True)] if a.base_run_name else [])
        for run, base in targets:
            t = time.time()
            if base:
                with model.disable_adapter():
                    gens = generate_programs(model, tok, prompts, a.max_new_tokens, a.batch_size, a.repetition_penalty)
            else:
                gens = generate_programs(model, tok, prompts, a.max_new_tokens, a.batch_size, a.repetition_penalty)
            out = D / "models" / run / "predictions" / f"{split}.jsonl"
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text("".join(json.dumps({"id": r["id"], "completion": clean(g), "raw": g}) + "\n" for r, g in zip(rows, gens)))
            print(f"[single] {run} {split}: {len(rows)} in {time.time() - t:.0f} s -> {out}", file=sys.stderr, flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
