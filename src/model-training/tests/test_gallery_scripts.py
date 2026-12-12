"""The report scripts that compile real outputs (faithful, landmarks, render gallery/compare) on two tiny inputs:
the stepped-tower example program and a BrickSpec. Real compiler (node) and model_evaluation.geometry; no model."""

import json
import shutil

import pytest

from trainer import faithful, landmarks, render

pytestmark = pytest.mark.skipif(shutil.which("node") is None, reason="compiler needs node")

BROKEN = "module.exports = (api) => { return {"
SPEC = {"key": "stepped", "name": "Stepped", "height_m": 90, "footprint_m": [[0, 0], [40, 0], [40, 40], [0, 40]]}


@pytest.fixture
def results(tmp_path):
    """before_after results.jsonl: one row whose fine-tuned output is the reference, base output broken."""
    from conftest import PROGRAM

    r = {"id": "stepped#p0", "split_reason": "heldout_real_building", "prompt": "Stepped tower, 90 m.", "reference": PROGRAM,
         "meta": {"building_key": "stepped"}, "finetuned": {"program": PROGRAM}, "base": {"program": BROKEN}}
    p = tmp_path / "results.jsonl"
    p.write_text(json.dumps(r) + "\n")
    return p


def test_faithful_scores_against_reference_and_spec(results, tmp_path, capsys):
    spec = tmp_path / "buildings.jsonl"
    spec.write_text(json.dumps(SPEC) + "\n")
    out = tmp_path / "faithful.json"
    assert faithful.main(["--results", f"ft={results}", "--results", f"base={results}:base", "--spec", str(spec),
                          "--out", str(out)]) == 0
    t = json.loads(out.read_text())
    ft = t["per_row"]["stepped#p0"]["ft"]
    assert ft["valid"] and ft["ref_shape_iou"] == 1.0 and ft["ref_aspect_err_pct"] == 0 and ft["has_spec"]
    assert ft["spec_shape_iou"] > 0.5
    assert not t["per_row"]["stepped#p0"]["base"]["valid"]
    assert t["table"]["base"]["ALL"]["valid_nonempty"] == 0 and t["table"]["ft"]["ALL"]["ref_shape_iou"]["mean"] == 1.0
    assert "| heldout_real_building | ft | 1/1 |" in capsys.readouterr().out


def test_landmarks_gallery_keeps_the_best_output_per_building(tmp_path, capsys):
    from test_best_of_n import FOOT, GOOD, ROW

    # two buildings: with one, plt.subplots returns a 1-D axes array and the gallery code indexes it as 2-D
    row2 = {**ROW, "id": "blk2#p0", "meta": {"building_key": "blk2"}}
    held = tmp_path / "heldout.jsonl"
    held.write_text("".join(json.dumps({**r, "completion": json.dumps(GOOD)}) + "\n" for r in (ROW, row2)))
    spec = tmp_path / "buildings.jsonl"
    spec.write_text("".join(json.dumps({"key": k, "height_m": 120, "footprint_m": FOOT}) + "\n" for k in ("blk", "blk2")))
    pred = tmp_path / "pred.jsonl"
    pred.write_text(json.dumps({"id": ROW["id"], "completion": "not json"}) + "\n"
                    + json.dumps({"id": ROW["id"], "completion": json.dumps(GOOD)}) + "\n"
                    + json.dumps({"id": "unknown", "completion": ""}) + "\n")
    empty = tmp_path / "empty.jsonl"
    empty.write_text("")
    out = tmp_path / "out"
    assert landmarks.main(["--heldout", str(held), "--system", f"model={pred}", "--system", f"silent={empty}",
                           "--spec", str(spec), "--out", str(out), "--target", "300"]) == 0
    res = json.loads((out / "landmarks.json").read_text())["blk"]
    assert res["model"]["valid"] and res["model"]["n_outputs"] == 2 and res["model"]["n_valid"] == 1
    assert res["model"]["shape_iou"] >= 0.9 and res["model"]["silhouette_err"] == 0
    assert res["silent"] == {"id": None, "valid": False, "pieces": 0, "error": "no output for this building"}
    assert (out / "gallery.png").stat().st_size > 5000 and (out / "per-building" / "01-blk.png").exists()
    assert "| blk |" in (out / "landmarks_table.md").read_text()


def test_render_gallery_compare_and_model(results, tmp_path, capsys):
    out = tmp_path / "gallery"
    assert render.main(["gallery", "--results", str(results), "--ids", "stepped#p0", "--out", str(out)]) == 0
    summ = json.loads((out / "summary.json").read_text())
    assert summ[0]["ft"]["valid"] and summ[0]["ref"]["valid"] and (tmp_path / "gallery.png").exists()

    png = tmp_path / "compare.png"
    assert render.main(["compare", "--run", f"base={results}:base", "--run", f"ft={results}:finetuned",
                        "--ids", "stepped#p0", "--out", str(png)]) == 0
    cmp_ = json.loads(png.with_suffix(".json").read_text())[0]
    assert cmp_["ft"]["valid"] and not cmp_["base"]["valid"] and "SyntaxError" in cmp_["base"]["error"]

    from conftest import PROGRAM

    _, mj, _ = render.compile_keep(PROGRAM, "m", tmp_path)
    assert render.main(["model", str(mj), str(tmp_path / "m.png")]) == 0 and (tmp_path / "m.png").exists()
