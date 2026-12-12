"""The evaluation entry points (single_shot, before_after, subsample) end to end, with the model faked: they must read
the contract layout, run base and fine-tuned generations, and write the files model-evaluation reads."""

import contextlib
import json

from trainer import before_after as BA
from trainer import single_shot as SS
from trainer import subsample as SUB


class AdapterModel:
    """Stands in for a PeftModel: generations made inside disable_adapter() come from the base model."""
    base = False

    @contextlib.contextmanager
    def disable_adapter(self):
        self.base = True
        try:
            yield
        finally:
            self.base = False


def fake_generate(model, tok, prompts, *a):
    off = 100 if model.base else 0   # base answers 101, 102, ...; fine-tuned 1, 2, ...
    return [f'{{"tiers": [{{"top_m": {off + i + 1}}}]}} trailing' for i in range(len(prompts))]


def test_single_shot_writes_predictions_for_base_and_finetuned(contract_dir, monkeypatch):
    monkeypatch.setattr(SS, "load_model", lambda adapter, device, dtype: (AdapterModel(), None))
    monkeypatch.setattr(SS, "generate_programs", fake_generate)
    assert SS.main(["--data-dir", str(contract_dir), "--dataset", "t1", "--splits", "train,val",
                    "--run-name", "ft", "--base-run-name", "base"]) == 0
    m = contract_dir / "models"
    ft = [json.loads(line) for line in (m / "ft" / "predictions" / "val.jsonl").read_text().splitlines()]
    base = [json.loads(line) for line in (m / "base" / "predictions" / "train.jsonl").read_text().splitlines()]
    assert [r["id"] for r in ft] == ["ex-4", "ex-5"] and ft[0]["completion"] == '{"tiers": [{"top_m": 1}]}'
    assert ft[0]["raw"].endswith("trailing") and base[0]["completion"] == '{"tiers": [{"top_m": 101}]}' and len(base) == 4


def test_before_after_end_to_end(contract_dir, monkeypatch, capsys):
    test = contract_dir / "processed" / "train" / "t1" / "test.jsonl"
    rows = [{"id": f"t{i}", "prompt": f"p{i}", "completion": "module.exports = 0;",
             "meta": {"split_reason": "heldout_family" if i % 2 else "heldout_building", "family": "f", "source": "procedural"}}
            for i in range(6)]
    test.write_text("".join(json.dumps(r) + "\n" for r in rows))
    monkeypatch.setattr(BA, "load_model", lambda adapter, device, dtype: (AdapterModel(), None))
    monkeypatch.setattr(BA, "generate_programs", lambda model, tok, specs, *a: [
        "module.exports = 'base';" if model.base else "module.exports = 'ft';"] * len(specs))
    monkeypatch.setattr(BA, "compile_program", lambda prog, key, cdir: (
        {"compiled": True, "valid": True, "score": 92, "pieces": 30, "errors": []} if "ft" in prog
        else {"compiled": False, "valid": False, "score": 0, "pieces": 0, "errors": ["SyntaxError"]}))
    assert BA.main(["--data-dir", str(contract_dir), "--dataset", "t1", "--run-name", "r",
                    "--per-reason", "heldout_family=2,heldout_building=2"]) == 0
    assert len((contract_dir / "processed" / "train" / "t1-sub4" / "test.jsonl").read_text().splitlines()) == 4
    run = contract_dir / "models" / "r"
    table = json.loads((run / "before_after" / "table.json").read_text())
    assert table["n"] == 4 and table["base"]["ALL"]["valid_rate"] == 0 and table["finetuned"]["ALL"]["valid_rate"] == 1
    assert json.loads((run / "predictions" / "test.jsonl").read_text().splitlines()[0])["completion"].startswith("module.exports = 'ft'")
    assert "| ALL | 4 | finetuned | 100% | 100% |" in (run / "before_after" / "table.md").read_text()

    # --subset-file reuses that subset instead of sampling again
    sub = contract_dir / "processed" / "train" / "t1-sub4" / "test.jsonl"
    assert BA.main(["--data-dir", str(contract_dir), "--run-name", "r", "--subset-file", str(sub)]) == 0


def test_subsample_main_copies_eval_splits(contract_dir, capsys):
    assert SUB.main(["--data-dir", str(contract_dir), "--base", "t1", "--fraction", "0.5", "--out", "t1-half"]) == 0
    out = contract_dir / "processed" / "train" / "t1-half"
    info = json.loads((out / "subsample.json").read_text())
    assert info["rows"] == 2 and info["of"] == 4 and info["by_source"]["procedural"] == {"rows": 2, "groups": 2}
    assert (out / "val.jsonl").read_text() == (contract_dir / "processed" / "train" / "t1" / "val.jsonl").read_text()
    assert not (out / "test.jsonl").exists()
