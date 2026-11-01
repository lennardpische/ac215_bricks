"""Training-data contract -> chat-formatted, prompt-masked token sequences.

Contract (docs/milestone3/PLAN.md): one JSON object per line,
    {id, prompt, completion, meta: {source, building_key, engine: "massing", valid, score, pieces}}
`prompt` is a short building spec in words + numbers; `completion` is a massing program file.

Each example becomes a chat: system (the task + the language rules), user (the spec), assistant (the program).
Loss is computed on the assistant tokens only (prompt tokens are labelled -100), so the model learns to write
programs, not to reproduce specs. Examples longer than max_length are dropped, never truncated: half a
program is a broken program.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

REQUIRED_KEYS = ("id", "prompt", "completion")

SYSTEM_PROMPT = (
    "You write BrickedUp massing programs. Given a building spec, reply with ONE CommonJS module and nothing "
    "else: `module.exports = (api) => { const { prism, union, ... } = api.primitives; return { name, city, "
    "scheme, site: { width, depth, height }, facade(b, ctx) { ... }, build() { ... } }; };`. Units are metres; "
    "primitives: prism, profiledTower, twistedTower, frustum, stages, sweep, union, subtract, cylinder, dome, "
    "rect, chamferedSquare, roundedTriangle, polygonOf, starPlan, profile. No require, no I/O."
)

# BrickSpec v1 (docs/milestone3/structured/SPEC.md): the prompt carries the real footprint + height; the model writes
# only the short JSON. Selected automatically for prompts that end with "Write the BrickSpec JSON."
SYSTEM_PROMPT_BRICKSPEC = (
    "You design LEGO-scale building massings as BrickSpec JSON. The footprint polygon and height are given; never "
    "repeat them. Reply with ONE JSON object and nothing else: {\"tiers\": [{\"top_m\", \"inset_m\" or \"scale\"}, ...] "
    "(from the ground, top_m increasing), optional \"roof\" {type: flat|pyramid|hip|dome|spire|cone, height_m, scale}, "
    "\"twist_deg\", \"taper_top\", \"courtyard_inset_m\", \"towers\" [{u, v, r_m, height_m, roof}], \"colours\" "
    "{wall, trim, roof, base, glass}, \"bands_every_m\"}. Last tier top + roof height = the building height."
)
BRICKSPEC_MARKER = "Write the BrickSpec JSON"


def system_prompt_for(prompt: str) -> str:
    return SYSTEM_PROMPT_BRICKSPEC if BRICKSPEC_MARKER in (prompt or "") else SYSTEM_PROMPT


# Used when a tokenizer has no chat template (e.g. tiny test models).
FALLBACK_TEMPLATE = "### System:\n{system}\n\n### Spec:\n{prompt}\n\n### Program:\n"


def load_jsonl(path: str | Path, limit: int | None = None) -> list[dict]:
    rows = []
    with Path(path).open() as f:
        for n, line in enumerate(f, 1):
            line = line.strip()
            if not line:
                continue
            row = json.loads(line)
            missing = [k for k in REQUIRED_KEYS if not isinstance(row.get(k), str) or not row.get(k)]
            if missing:
                raise ValueError(f"{path}:{n}: missing/empty contract keys {missing}")
            meta = row.get("meta") or {}
            if meta.get("engine", "massing") != "massing":
                continue
            if meta.get("valid") is False:
                continue
            rows.append(row)
            if limit and len(rows) >= limit:
                break
    return rows


def messages_for(prompt: str, completion: str | None = None) -> list[dict]:
    msgs = [{"role": "system", "content": system_prompt_for(prompt)}, {"role": "user", "content": prompt}]
    if completion is not None:
        msgs.append({"role": "assistant", "content": completion})
    return msgs


def prompt_text(tokenizer, prompt: str) -> str:
    """The text the model sees before it starts writing the program (generation prompt included)."""
    if getattr(tokenizer, "chat_template", None):
        return tokenizer.apply_chat_template(messages_for(prompt), tokenize=False, add_generation_prompt=True)
    return FALLBACK_TEMPLATE.format(system=system_prompt_for(prompt), prompt=prompt)


def encode_example(tokenizer, row: dict, max_length: int) -> dict | None:
    """Token ids + labels with the prompt masked. Returns None if the example does not fit."""
    p_text = prompt_text(tokenizer, row["prompt"])
    p_ids = tokenizer(p_text, add_special_tokens=False)["input_ids"]
    c_ids = tokenizer(row["completion"], add_special_tokens=False)["input_ids"]
    eos = tokenizer.eos_token_id
    if eos is not None:
        c_ids = c_ids + [eos]
    ids = p_ids + c_ids
    if len(ids) > max_length:
        return None
    return {"input_ids": ids, "attention_mask": [1] * len(ids), "labels": [-100] * len(p_ids) + c_ids}


def encode_rows(tokenizer, rows: list[dict], max_length: int) -> tuple[list[dict], int]:
    out, dropped = [], 0
    for r in rows:
        e = encode_example(tokenizer, r, max_length)
        if e is None:
            dropped += 1
        else:
            out.append(e)
    return out, dropped


@dataclass
class PadCollator:
    """Right-pads a batch; labels padded with -100."""
    pad_token_id: int

    def __call__(self, features: list[dict]) -> dict:
        import torch

        n = max(len(f["input_ids"]) for f in features)
        batch = {"input_ids": [], "attention_mask": [], "labels": []}
        for f in features:
            k = n - len(f["input_ids"])
            batch["input_ids"].append(list(f["input_ids"]) + [self.pad_token_id] * k)
            batch["attention_mask"].append(list(f["attention_mask"]) + [0] * k)
            batch["labels"].append(list(f["labels"]) + [-100] * k)
        return {k: torch.tensor(v, dtype=torch.long) for k, v in batch.items()}


_FENCE = re.compile(r"```(?:js|javascript)?\s*\n(.*?)```", re.S)


def extract_program(text: str) -> str:
    """Pull the program out of a generation: strip code fences / chatter before `module.exports`."""
    m = _FENCE.search(text)
    if m:
        text = m.group(1)
    i = text.find("module.exports")
    if i > 0:
        text = text[i:]
    return text.strip() + "\n"
