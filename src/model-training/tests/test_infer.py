"""trainer.infer without a real model: a fake tokenizer/model pair stands in for transformers, so generation,
batching and the evaluate loop run on CPU in milliseconds. compile_program uses the real compiler (node)."""

import json
import shutil
import subprocess

import pytest

from trainer import infer as I

torch = pytest.importorskip("torch")
needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="compiler needs node")


class Enc(dict):
    def to(self, device):
        return self


class FakeTok:
    """Each prompt encodes to 3 tokens; decode turns generated ids back into 'tok<id>' strings."""
    chat_template = None
    padding_side = "right"
    pad_token = None
    eos_token = "<e>"
    pad_token_id = None
    eos_token_id = 0

    def __init__(self):
        self.calls = []

    def __call__(self, text, return_tensors=None, padding=False, add_special_tokens=True):
        texts = [text] if isinstance(text, str) else text
        self.calls.append((len(texts), self.padding_side))
        ids = torch.tensor([[1, 2, 3]] * len(texts))
        return Enc(input_ids=ids, attention_mask=torch.ones_like(ids))

    def decode(self, seq, skip_special_tokens=True):
        return " ".join(f"tok{int(t)}" for t in seq)


class FakeModel:
    device = "cpu"

    def __init__(self):
        self.kwargs = []

    def generate(self, input_ids, attention_mask=None, **kw):
        self.kwargs.append(kw)
        new = torch.full((input_ids.shape[0], 2), 7)
        return torch.cat([input_ids, new], 1)


def test_pick_device_respects_an_explicit_choice():
    assert I.pick_device("cpu") == "cpu"
    assert I.pick_device("auto") in {"cuda", "mps", "cpu"}


def test_base_model_found_in_run_card_then_adapter_config(tmp_path):
    a = tmp_path / "run" / "adapter"
    a.mkdir(parents=True)
    assert I._base_from_card(a) is None
    (a / "adapter_config.json").write_text(json.dumps({"base_model_name_or_path": "from-adapter"}))
    assert I._base_from_card(a) == "from-adapter"
    (a.parent / "run_card.json").write_text(json.dumps({"config": {"base_model": "from-parent-card"}}))
    assert I._base_from_card(a) == "from-parent-card"
    (a / "run_card.json").write_text(json.dumps({"config": {"base_model": "from-card"}}))
    assert I._base_from_card(a) == "from-card"


def test_load_model_without_a_base_is_an_error(tmp_path):
    with pytest.raises(ValueError, match="base model unknown"):
        I.load_model(tmp_path, device="cpu")


def test_generate_program_greedy_and_sampled():
    tok, model = FakeTok(), FakeModel()
    assert I.generate_program(model, tok, "a tower", max_new_tokens=5) == "tok7 tok7"   # prompt tokens cut off
    assert model.kwargs[-1]["do_sample"] is False and model.kwargs[-1]["pad_token_id"] == 0
    I.generate_program(model, tok, "a tower", temperature=0.7)
    assert model.kwargs[-1]["do_sample"] is True and model.kwargs[-1]["temperature"] == 0.7


def test_generate_programs_batches_left_padded_and_restores_the_tokenizer():
    tok, model = FakeTok(), FakeModel()
    out = I.generate_programs(model, tok, ["a", "b", "c", "d", "e"], max_new_tokens=4, batch_size=2, repetition_penalty=1.1)
    assert out == ["tok7 tok7"] * 5
    assert [n for n, _ in tok.calls] == [2, 2, 1] and all(side == "left" for _, side in tok.calls)
    assert tok.padding_side == "right" and tok.pad_token == "<e>"
    assert model.kwargs[0]["repetition_penalty"] == 1.1


def test_safe_key():
    assert I._safe_key("Taj Mahal #p0") == "taj-mahal-p0"
    assert I._safe_key("!!!") == "program"


def test_compile_program_without_node(monkeypatch):
    monkeypatch.setattr(I.shutil, "which", lambda name: None)
    assert I.compile_program("x", "k")["errors"] == ["node not found on PATH"]


def test_compile_program_timeout(monkeypatch, tmp_path):
    monkeypatch.setattr(I.shutil, "which", lambda name: "/usr/bin/node")

    def slow(*a, **kw):
        raise subprocess.TimeoutExpired("node", 1)
    monkeypatch.setattr(I.subprocess, "run", slow)
    assert I.compile_program("x", "k", workdir=tmp_path, timeout=1)["errors"] == ["timeout 1s"]


@needs_node
def test_compile_program_real_compiler():
    from conftest import PROGRAM

    v = I.compile_program(PROGRAM, "Stepped Tower")
    assert v["compiled"] and v["valid"] and v["pieces"] > 0
    bad = I.compile_program("module.exports = (api) => { return {", "broken")
    assert not bad["compiled"] and not bad["valid"] and bad["errors"]


def test_empty_model_is_not_valid(monkeypatch, tmp_path):
    """The validator passes a model with 0 bricks; compile_program must not. The compiler run is faked."""
    monkeypatch.setattr(I.shutil, "which", lambda name: "/usr/bin/node")

    def fake_run(cmd, **kw):
        data = tmp_path / "data" / "outputs" / "eval"
        (data / "empty").mkdir(parents=True)
        (data / "empty" / "validation.json").write_text(json.dumps({"valid": True, "score": 100, "errors": []}))
        (data / "metrics.csv").write_text("building,pieces\nempty,0\n")
        return subprocess.CompletedProcess(cmd, 0, "", "")
    monkeypatch.setattr(I.subprocess, "run", fake_run)
    v = I.compile_program("x", "empty", workdir=tmp_path)
    assert v["compiled"] and not v["valid"] and v["errors"] == ["empty model (0 pieces)"]


def test_evaluate_split_summary(monkeypatch):
    progs = iter(["module.exports = 1;", "module.exports = 2;"])
    monkeypatch.setattr(I, "generate_program", lambda m, t, p, max_new_tokens, temperature: next(progs))
    monkeypatch.setattr(I, "compile_program", lambda prog, key, cdir: {
        "compiled": True, "valid": "1" in prog, "score": 90 if "1" in prog else 0, "pieces": 10, "errors": []})
    logs = []
    results, summary = I.evaluate_split(None, None, [{"id": "a", "prompt": "p"}, {"prompt": "q"}], log=logs.append)
    assert [r["id"] for r in results] == ["a", "row-1"] and len(logs) == 2
    assert summary["n"] == 2 and summary["compile_rate"] == 1 and summary["valid_rate"] == 0.5 and summary["mean_score"] == 45
    _, no_compile = I.evaluate_split(None, None, [], compile=False, log=None)
    assert "valid_rate" not in no_compile


def test_main_generate_and_evaluate(monkeypatch, tmp_path, capsys, contract_dir):
    monkeypatch.setattr(I, "load_model", lambda adapter, base, device: (FakeModel(), FakeTok()))
    monkeypatch.setattr(I, "generate_program", lambda *a, **kw: "Sure:\n```js\nmodule.exports = 1;\n```")
    monkeypatch.setattr(I, "compile_program", lambda *a, **kw: {"compiled": True, "valid": True, "score": 99, "pieces": 3, "errors": []})
    spec = tmp_path / "spec.json"
    spec.write_text(json.dumps({"prompt": "a tower"}))
    out = tmp_path / "x.js"
    assert I.main(["generate", "--base", "b", "--spec-file", str(spec), "--out", str(out), "--compile"]) == 0
    assert out.read_text().startswith("module.exports = 1;")
    assert json.loads(capsys.readouterr().err)["valid"] is True
    plain = tmp_path / "spec.txt"
    plain.write_text("just text")
    assert I.main(["generate", "--base", "b", "--spec-file", str(plain)]) == 0
    assert capsys.readouterr().out.startswith("module.exports")
    with pytest.raises(SystemExit):
        I.main(["generate", "--base", "b"])

    split = contract_dir / "processed" / "train" / "t1" / "val.jsonl"
    assert I.main(["evaluate", "--base", "b", "--split", str(split), "--out-dir", str(tmp_path / "eval"), "--compile"]) == 0
    summary = json.loads((tmp_path / "eval" / "summary.json").read_text())
    assert summary["n"] == 2 and summary["valid_rate"] == 1 and summary["split"] == str(split)
    assert len((tmp_path / "eval" / "results.jsonl").read_text().splitlines()) == 2
