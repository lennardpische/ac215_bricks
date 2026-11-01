"""Best-of-N reranking with fake completions: no model download, real compiler (node) for the compile tests."""

import json
import shutil

import pytest

from trainer import best_of_n as B

needs_node = pytest.mark.skipif(shutil.which("node") is None, reason="compiler needs node")
FOOT = [[0, 0], [60, 0], [60, 30], [0, 30]]
ROW = {"id": "blk#p0", "prompt": "Building: Block, Testville (type: tower)\nHeight: 120 m (roof)\n"
       "Footprint (local metres, x east, z south, simplified): [[0,0],[60,0],[60,30],[0,30]]\nWrite the BrickSpec JSON.",
       "meta": {"building_key": "blk"}}
GOOD = {"tiers": [{"top_m": 20}, {"top_m": 100, "inset_m": 4}], "roof": {"type": "hip", "height_m": 20}}


def test_completion_kind_and_extraction():
    assert B.completion_kind('{"tiers": []}') == "brickspec"
    assert B.completion_kind('```json\n{"tiers": []}\n```') == "brickspec"
    assert B.completion_kind("module.exports = (api) => ({})") == "program"
    assert B.extract_brickspec('Here you go: {"a": 1} done') == '{"a": 1}'


def test_row_geometry_from_prompt_and_meta():
    g = B.row_geometry(ROW)
    assert g["name"] == "Block" and g["height_m"] == 120 and g["footprint_m"] == FOOT
    g2 = B.row_geometry({"prompt": "x", "meta": {"height_m": 9, "footprint_m": [[0, 0], [1, 0], [1, 1]], "name": "N"}})
    assert g2["height_m"] == 9 and g2["name"] == "N"


def test_rerank_puts_invalid_last_and_keeps_order_on_ties():
    scored = [{"score": B.NEG_INF}, {"score": 0.4}, {"score": 0.9}, {"score": 0.4}, {"score": B.NEG_INF}]
    assert B.rerank(scored) == [2, 1, 3, 0, 4]


def test_score_gate_empty_and_invalid():
    assert B.score_candidate({"compiled": False}, FOOT, 120)["score"] == B.NEG_INF
    assert B.score_candidate({"compiled": True, "valid": True, "pieces": 0, "model": {"bricks": []}}, FOOT, 120)["score"] == B.NEG_INF
    assert B.score_candidate({"compiled": True, "valid": False, "pieces": 10, "model": {"bricks": [{}]}}, FOOT, 120)["score"] == B.NEG_INF


def test_best_of_n_with_a_fake_compiler():
    """Reranking logic only: compile_fn returns canned results (slab models of different widths)."""
    def slab(w, d, plates, mps=2.0):
        return {"options": {"metersPerStud": mps}, "bounds": {"width": w + 2, "depth": d + 2},
                "bricks": [{"x": 0, "z": 0, "y": p, "w": w, "d": d, "h": 1} for p in range(plates)]}
    canned = {
        "bad": {"kind": "brickspec", "compiled": False, "valid": False, "pieces": 0, "score": 0, "errors": ["x"], "model": None},
        "square": {"kind": "brickspec", "compiled": True, "valid": True, "pieces": 40, "score": 99, "errors": [], "model": slab(20, 20, 40)},
        "right": {"kind": "brickspec", "compiled": True, "valid": True, "pieces": 40, "score": 90, "errors": [], "model": slab(30, 15, 150)},
    }
    fake = lambda text, row, key, workdir, target, compiler_dir: canned[text]  # noqa: E731
    res = B.best_of_n_for_row(ROW, ["bad", "square", "right"], compile_fn=fake)
    assert res["best"]["completion"] == "right" and res["order"][-1] == 0
    by = {c["completion"]: c for c in res["candidates"]}
    assert by["right"]["shape_iou"] > by["square"]["shape_iou"]
    assert json.loads(B.to_json(res))["candidates"][0]["score"] is None


@needs_node
def test_best_of_n_real_compiles_brickspec_and_js(tmp_path):
    js = ("module.exports = (api) => { const { prism, rect } = api.primitives; return { name: 'Box', city: 'X', "
          "scheme: { wall: 71, trim: 72, roof: 72, base: 72 }, site: { width: 30, depth: 30, height: 120 }, "
          "facade() { return 71; }, build() { return prism({ footprint: rect(0, 0, 30, 30), y0: 0, height: 120 }); } }; };")
    comps = [
        '{"tiers": [{"top_m": 50}, {"top_m": 40}]}',                         # schema error
        "not json and not a program",                                          # garbage
        json.dumps({"tiers": [{"top_m": 15}], "roof": {"type": "flat"}}),     # valid but squat
        "```json\n" + json.dumps(GOOD) + "\n```",                             # valid, right height
        js,                                                                    # JS square box: wrong plan
    ]
    res = B.best_of_n_for_row(ROW, comps, target=300, workdir=tmp_path)
    c = res["candidates"]
    assert [x["kind"] for x in c] == ["brickspec", "program", "brickspec", "brickspec", "program"]
    assert c[0]["score"] == B.NEG_INF and any("strictly increasing" in e for e in c[0]["errors"])
    assert c[1]["score"] == B.NEG_INF
    assert c[2]["valid"] and c[3]["valid"] and c[4]["valid"]
    assert res["best_index"] == 3, [(x["score"], x["shape_iou"], x["aspect_error"]) for x in c]
    assert c[3]["shape_iou"] >= 0.9 and c[3]["aspect_error"] < c[2]["aspect_error"]
    assert c[4]["shape_iou"] < c[3]["shape_iou"]


def test_sample_completions_batches_and_groups(monkeypatch):
    torch = pytest.importorskip("torch")

    class Tok:
        padding_side, pad_token, eos_token, pad_token_id = "right", None, "<e>", 0

        def __call__(self, texts, **kw):
            ids = torch.tensor([[1, 2, 3]] * len(texts))

            class Enc(dict):
                def to(self, dev):
                    return self
            return Enc(input_ids=ids, attention_mask=torch.ones_like(ids))

        def decode(self, seq, skip_special_tokens=True):
            return f"c{int(seq[0])}"

    class Model:
        device = "cpu"

        def generate(self, input_ids, attention_mask, num_return_sequences, do_sample, temperature, top_p, **kw):
            assert do_sample and temperature == 0.7 and top_p == 0.9
            b = input_ids.shape[0]
            new = torch.arange(b * num_return_sequences).unsqueeze(1)
            return torch.cat([input_ids.repeat_interleave(num_return_sequences, 0), new], 1)

    tok = Tok()
    out = B.sample_completions(Model(), tok, ["a", "b", "c"], n=2, temperature=0.7, top_p=0.9, batch_size=2,
                               prompt_fn=lambda t, p: p)
    assert out == [["c0", "c1"], ["c2", "c3"], ["c0", "c1"]] and tok.padding_side == "right"
