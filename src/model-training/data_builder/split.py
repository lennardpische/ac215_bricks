"""Train / val / test split by building, never by example.

* A building key (procedural program or curated real building) lives in exactly one split, so paraphrased prompts
  of the same curated building never straddle splits.
* test = (a) every example of the held-out procedural family (``HELDOUT_FAMILIES``): unseen building type;
         (b) ~6% of the other procedural buildings, chosen by a hash of the key: unseen buildings of seen types;
         (c) the held-out real buildings in ``TEST_CURATED``: unseen real landmarks.
* val   = ~6% of procedural keys by hash + the curated keys in ``VAL_CURATED``.
"""

from __future__ import annotations

import hashlib

HELDOUT_FAMILIES = ["arch_gate"]
# Real buildings kept out of training. Chosen to cover each primitive (setbacks, profile, twist, dome, lean, sweep).
TEST_CURATED = ["chrysler", "gherkin", "turning-torso", "pantheon", "pisa", "bank-of-china", "taj-mahal",
                "brandenburg-gate", "willis"]
VAL_CURATED = ["transamerica", "jin-mao", "hagia-sophia", "flatiron", "washington"]

VAL_FRAC = 0.06
TEST_FRAC = 0.06


def _bucket(key: str) -> float:
    return int(hashlib.sha256(key.encode()).hexdigest()[:8], 16) / 0xFFFFFFFF


def assign(key: str, source: str, family: str) -> tuple[str, str]:
    """Returns (split, reason)."""
    if source == "curated":
        if key in TEST_CURATED:
            return "test", "heldout_real_building"
        if key in VAL_CURATED:
            return "val", "heldout_real_building"
        return "train", "train"
    if family in HELDOUT_FAMILIES:
        return "test", "heldout_family"
    b = _bucket(key)
    if b < TEST_FRAC:
        return "test", "heldout_building"
    if b < TEST_FRAC + VAL_FRAC:
        return "val", "heldout_building"
    return "train", "train"


def check_no_leakage(splits: dict[str, list[dict]]) -> None:
    """Raise if a building key, or an identical completion, appears in more than one split."""
    seen_key: dict[str, str] = {}
    seen_prog: dict[str, str] = {}
    for name, rows in splits.items():
        for r in rows:
            k = r["meta"]["building_key"]
            if seen_key.setdefault(k, name) != name:
                raise ValueError(f"building {k} is in both {seen_key[k]} and {name}")
            h = hashlib.sha256(r["completion"].encode()).hexdigest()
            if seen_prog.setdefault(h, name) != name:
                raise ValueError(f"identical program in {seen_prog[h]} and {name} ({k})")
