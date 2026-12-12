"""Student generations for distillation: prompt building, held-out exclusion, grading. Model and compiler are faked."""

import json

from trainer import student as S

TAJ = {"key": "taj", "name": "Taj Mahal", "city": "Agra", "type": "mausoleum", "height_m": 73.2, "levels": 2,
       "footprint_m": [[0, 0], [95, 0], [95, 95], [0, 95]], "summary": "A white marble mausoleum. Built 1632."}


def test_prompt_for_reads_like_the_v1_curated_style():
    assert S.prompt_for(TAJ) == ("Taj Mahal in Agra: a mausoleum, 73 m tall, on a roughly rectangular footprint about "
                                 "95 x 95 m, 2 levels. A white marble mausoleum.")
    hexagon = {"key": "h", "name": "Hex", "country": "Peru", "footprint_m": [[0, 0], [2, 0], [3, 1], [2, 2], [0, 2], [-1, 1]]}
    assert S.prompt_for(hexagon) == "Hex in Peru: on a 6-sided footprint about 4 x 2 m."
    assert S.prompt_for({"name": "N"}).startswith("N in an unknown city")


def test_first_sentence_is_cut_at_max_words():
    assert S._first_sentence("One two three, four five. Next.", max_words=3) == "One two three..."
    assert S._first_sentence("") == ""


def test_main_skips_held_out_buildings_and_grades_each_program(tmp_path, monkeypatch, capsys):
    blds = tmp_path / "buildings.jsonl"
    rows = [TAJ, {**TAJ, "key": "pisa"}, {**TAJ, "key": "heldout"}, {**TAJ, "key": "bad"}, TAJ]   # pisa: always excluded
    blds.write_text("\n".join(json.dumps(r) for r in rows) + "\n\n")
    excl = tmp_path / "val.jsonl"
    excl.write_text(json.dumps({"meta": {"building_key": "heldout"}}) + "\n")
    monkeypatch.setattr(S, "load_model", lambda adapter, device, dtype: ("model", "tok"))
    seen = {}

    def gen(model, tok, prompts, *a):
        seen["prompts"] = prompts
        return ["```js\nmodule.exports = 1;\n```", "module.exports = (api) => {"]
    monkeypatch.setattr(S, "generate_programs", gen)
    monkeypatch.setattr(S, "compile_keep", lambda prog, key, work: (
        ({"compiled": True, "valid": True, "score": 95, "pieces": 40}, None, "") if "1;" in prog
        else ({"compiled": True, "valid": False, "errors": ["floating part"]}, None, "")))
    out = tmp_path / "out" / "student.jsonl"
    assert S.main(["--adapter", "a", "--buildings", str(blds), "--exclude-from", str(excl), "--out", str(out)]) == 0
    got = [json.loads(line) for line in out.read_text().splitlines()]
    assert [r["key"] for r in got] == ["taj", "bad"] and seen["prompts"][0] == S.prompt_for(TAJ)
    assert got[0]["valid"] and got[0]["error"] == "" and got[0]["meta"]["source"] == "student"
    assert not got[1]["valid"] and got[1]["error"] == "floating part"
    assert json.loads(capsys.readouterr().out.strip())["valid_rate"] == 0.5
