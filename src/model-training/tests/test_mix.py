import json

from trainer.mix import leakage, main


def _w(p, rows):
    p.write_text("".join(json.dumps(r) + "\n" for r in rows))


def _r(i, key, prompt="p"):
    return {"id": i, "prompt": prompt + i, "completion": "c", "meta": {"building_key": key}}


def test_leakage_detects_keys_and_prompts():
    held = [_r("t1", "taj-mahal")]
    assert leakage([_r("x", "taj-mahal")], held)["leaked_keys"] == ["taj-mahal"]
    assert leakage([{"id": "y", "prompt": "pt1", "meta": {"building_key": "other"}}], held)["leaked_prompts"] == ["y"]
    assert leakage([_r("z", "esb")], held) == {"held_out_keys": 1, "leaked_keys": [], "leaked_prompts": []}


def test_mix_repeats_and_refuses_leaks(tmp_path):
    base = tmp_path / "processed/train/v1"
    base.mkdir(parents=True)
    _w(base / "train.jsonl", [_r("a", "k1"), _r("b", "k2")])
    _w(base / "val.jsonl", [_r("v", "held")])
    _w(base / "test.jsonl", [_r("t", "held2")])
    ok = tmp_path / "extra.jsonl"
    _w(ok, [_r("e", "esb")])
    assert main(["--data-dir", str(tmp_path), "--extra", f"{ok}:3", "--out", "v2"]) == 0
    rows = (tmp_path / "processed/train/v2/train.jsonl").read_text().splitlines()
    assert len(rows) == 5 and (tmp_path / "processed/train/v2/test.jsonl").exists()
    bad = tmp_path / "bad.jsonl"
    _w(bad, [_r("e", "held2")])
    assert main(["--data-dir", str(tmp_path), "--extra", str(bad), "--out", "v3"]) == 1
