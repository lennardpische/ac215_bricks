import json

import pytest

from trainer.data import (FALLBACK_TEMPLATE, PadCollator, encode_example, extract_program, load_jsonl,
                          messages_for, prompt_text)


class CharTok:
    """Stand-in tokenizer: one id per character, no chat template."""
    chat_template = None
    eos_token_id = 0

    def __call__(self, text, add_special_tokens=False):
        return {"input_ids": [ord(c) % 250 + 1 for c in text]}


def test_load_contract_filters_invalid_and_studio(tmp_path):
    p = tmp_path / "x.jsonl"
    rows = [{"id": "a", "prompt": "p", "completion": "c", "meta": {"engine": "massing", "valid": True}},
            {"id": "b", "prompt": "p", "completion": "c", "meta": {"engine": "studio"}},
            {"id": "c", "prompt": "p", "completion": "c", "meta": {"valid": False}}]
    p.write_text("\n".join(json.dumps(r) for r in rows) + "\n\n")
    assert [r["id"] for r in load_jsonl(p)] == ["a"]


def test_load_contract_rejects_missing_keys(tmp_path):
    p = tmp_path / "x.jsonl"
    p.write_text(json.dumps({"id": "a", "prompt": "p"}) + "\n")
    with pytest.raises(ValueError):
        load_jsonl(p)


def test_prompt_masking_and_eos():
    tok = CharTok()
    e = encode_example(tok, {"prompt": "spec", "completion": "prog"}, max_length=10_000)
    n_prompt = len(FALLBACK_TEMPLATE.format(system=__import__("trainer.data").data.SYSTEM_PROMPT, prompt="spec"))
    assert e["labels"][:n_prompt] == [-100] * n_prompt
    assert e["labels"][n_prompt:] == e["input_ids"][n_prompt:]
    assert e["input_ids"][-1] == 0 and len(e["input_ids"]) == n_prompt + 5


def test_too_long_is_dropped_not_truncated():
    assert encode_example(CharTok(), {"prompt": "spec", "completion": "x" * 50}, max_length=20) is None


def test_chat_template_used_when_present():
    class T(CharTok):
        chat_template = "x"

        def apply_chat_template(self, msgs, tokenize, add_generation_prompt):
            assert add_generation_prompt and msgs[-1]["role"] == "user"
            return "<chat>" + msgs[-1]["content"]

    assert prompt_text(T(), "hello") == "<chat>hello"
    assert [m["role"] for m in messages_for("a", "b")] == ["system", "user", "assistant"]


def test_collator_pads():
    torch = pytest.importorskip("torch")
    b = PadCollator(pad_token_id=9)([{"input_ids": [1, 2, 3], "attention_mask": [1, 1, 1], "labels": [-100, 2, 3]},
                                     {"input_ids": [4], "attention_mask": [1], "labels": [4]}])
    assert b["input_ids"].tolist() == [[1, 2, 3], [4, 9, 9]]
    assert b["labels"].tolist()[1] == [4, -100, -100]
    assert b["attention_mask"].dtype == torch.long


def test_extract_program():
    assert extract_program("Sure!\n```js\nmodule.exports = 1;\n```\nbye") == "module.exports = 1;\n"
    assert extract_program("blah module.exports = 2;") == "module.exports = 2;\n"


def test_brickspec_prompts_get_brickspec_system():
    from trainer.data import SYSTEM_PROMPT, SYSTEM_PROMPT_BRICKSPEC, messages_for

    assert messages_for("Building: X\nWrite the BrickSpec JSON.")[0]["content"] == SYSTEM_PROMPT_BRICKSPEC
    assert messages_for("Stepped tower, 90 m")[0]["content"] == SYSTEM_PROMPT
