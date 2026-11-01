"""2-step LoRA train on a tiny random Llama (a few MB). Skipped if the model cannot be downloaded."""
import json
import os
import shutil

import pytest

TINY = "hf-internal-testing/tiny-random-LlamaForCausalLM"


@pytest.fixture(scope="module")
def tiny_available():
    pytest.importorskip("torch")
    try:
        from transformers import AutoTokenizer

        AutoTokenizer.from_pretrained(TINY)
    except Exception as e:  # offline / no network
        pytest.skip(f"cannot load {TINY}: {e}")


def test_two_step_train_and_infer(tiny_available, contract_dir, monkeypatch):
    from trainer.config import parse_config
    from trainer.infer import compile_program, load_model, generate_program
    from trainer.train import train

    monkeypatch.setenv("WANDB_MODE", "offline")
    monkeypatch.setenv("WANDB_SILENT", "true")
    cfg = parse_config(["--data-dir", str(contract_dir), "--data-version", "t1", "--base-model", TINY,
                        "--max-steps", "2", "--batch-size", "1", "--grad-accum", "1", "--logging-steps", "1",
                        "--eval-steps", "1", "--max-length", "4096", "--n-samples", "1",
                        "--sample-max-new-tokens", "8", "--device", "cpu", "--run-name", "tiny",
                        "--target-modules", "q_proj,v_proj"], env={})
    card = train(cfg)
    out = contract_dir / "models" / "tiny"
    assert card["metrics"]["global_step"] == 2
    assert (out / "adapter" / "adapter_config.json").exists()
    assert (out / "loss.png").stat().st_size > 1000
    assert json.loads((out / "run_card.json").read_text())["config"]["base_model"] == TINY
    assert any((out / "wandb").glob("offline-run-*")), "wandb offline run dir missing"
    rows = [json.loads(l) for l in (out / "metrics.jsonl").read_text().splitlines()]
    assert any("loss" in r for r in rows) and any("eval_loss" in r for r in rows)
    model, tok = load_model(out / "adapter", device="cpu")
    assert isinstance(generate_program(model, tok, "a tower", max_new_tokens=4), str)


@pytest.mark.skipif(shutil.which("node") is None, reason="node not installed")
def test_compile_program_on_example():
    from conftest import PROGRAM
    from trainer.infer import compile_program

    v = compile_program(PROGRAM, "stepped-tower")
    assert v["compiled"] and v["valid"] and v["pieces"] > 0
    bad = compile_program("module.exports = 3;", "bad")
    assert not bad["valid"]
