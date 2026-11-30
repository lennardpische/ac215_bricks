"""Integration: api-service against the real compiler, in the image that ships both.

The unit suites (`test_v1.py`, `test_jobs.py`) already drive `/api/v1/predict` with Node present, and they assert
that a build succeeds: 200, `valid is True`, `pieces > 0`. What nothing asserts is that the API *reports what the
compiler actually produced*, and that the artefacts it advertises exist and hold what the response says they do.

That is the seam this file covers. One `compiler pipeline` run writes four files plus a row in the run's
`metrics.csv`; `outputs.summary()` then re-derives the response from `model.json` and `validation.json` by hand
(`pieces` from `len(bricks)`, `colours` from the distinct `color` values, `dropped_cells` from `droppedCells`,
and a fallback to `validation.json`'s own `pieces` for the studio engine). Every one of those is a place the two
sides can drift apart without any test going red:

  - a renamed or moved compiler field makes `pieces` silently 0 or `score` None, and the response still validates;
  - `files_for()` can advertise a URL that 404s, because nothing checks that the four names it builds are the four
    names the compiler wrote;
  - a cache hit can serve a stale or partly written folder.

The checks below are cross-writer: the response is compared against `model.json`, `validation.json`, the LDraw
file, the parts CSV and `metrics.csv` -- five artefacts produced by different code paths in the compiler. They
agree only if the whole chain is intact, which is what makes a disagreement worth reporting.

Marked `integration`: these spawn Node as a subprocess. Run them with

    uv run pytest -m integration          # just these
    uv run pytest -m "not integration"    # everything else, no Node needed
"""

import csv
import json
import shutil
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from api_service.main import app

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(shutil.which("node") is None, reason="the compiler needs Node 18+"),
]

BUILDING = "giza"
TARGET = 100


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """One real compile, shared by the module: `compiler pipeline` for giza at a 100-piece target.

    Module-scoped because the compile is the slow part (~200 ms of Node) and every check below reads the same
    run. The TestClient is yielded from inside the monkeypatch context so DATA_DIR is still set when the
    file-serving tests ask the app for the artefacts.
    """
    data_dir = tmp_path_factory.mktemp("data")
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("DATA_DIR", str(data_dir))
        client = TestClient(app)
        r = client.post("/api/v1/predict", json={"building": BUILDING, "target": TARGET})
        assert r.status_code == 200, r.text
        body = r.json()
        out = data_dir / "outputs" / body["run_id"] / BUILDING
        yield SimpleNamespace(
            client=client,
            body=body,
            data_dir=data_dir,
            out=out,
            model=json.loads((out / "model.json").read_text()),
            validation=json.loads((out / "validation.json").read_text()),
        )


def test_the_run_wrote_the_four_files_the_api_advertises(built):
    """`files_for()` builds four URLs from the building key; the compiler writes four files. Same four."""
    advertised = {url.rsplit("/", 1)[1] for url in built.body["files"].values()}
    on_disk = {p.name for p in built.out.iterdir() if p.is_file()}
    assert advertised == on_disk, f"advertised {advertised}, on disk {on_disk}"


def test_reported_numbers_are_the_compilers_own(built):
    """Every number in the response is re-derived by the API; each must match its source artefact."""
    model, val, body = built.model, built.validation, built.body
    bricks = model["bricks"]
    assert body["pieces"] == len(bricks)
    assert body["colours"] == len({b["color"] for b in bricks})
    assert body["dropped_cells"] == model["droppedCells"]
    assert body["scale"] == model["options"]["scale"]
    assert body["target"] == model["options"]["targetPieces"] == TARGET
    assert body["name"] == model["name"]
    assert body["valid"] is val["valid"]
    assert body["score"] == val["score"]
    assert body["validation"]["errors"] == val["errors"]


def test_a_valid_model_really_has_no_defects(built):
    """`valid` is not a free-standing flag: the validator's own counters must back it up (core.js scores
    collisions, floating and disconnected parts as fatal, so a valid model has none of them)."""
    val = built.validation
    assert val["valid"] is True
    assert (val["collisions"], val["floating"], val["disconnected"]) == (0, 0, 0)
    assert val["errors"] == []


def test_the_parts_list_accounts_for_every_piece(built):
    """The bill of materials is written by a separate pass; its quantities must sum to the piece count."""
    with (built.out / f"{BUILDING}-parts.csv").open(newline="") as f:
        rows = list(csv.DictReader(f))
    assert rows, "the parts CSV has no rows"
    assert sum(int(r["quantity"]) for r in rows) == built.body["pieces"]
    assert all(r["part_id"] and r["part_name"] for r in rows)


def test_the_ldraw_file_holds_one_part_line_per_piece(built):
    """The .ldr is what a user downloads and opens in LDraw/Studio. Line type 1 is a part reference, so the
    count of those lines is the model's piece count -- an empty or truncated export would not match."""
    lines = (built.out / f"{BUILDING}.ldr").read_text().splitlines()
    parts = [ln for ln in lines if ln.startswith("1 ")]
    assert len(parts) == built.body["pieces"]
    assert all(ln.rstrip().lower().endswith(".dat") for ln in parts)


def test_the_metrics_row_matches_the_response(built):
    """metrics.csv is the benchmark table the app reads for `/api/v1/runs`; it is written by the compiler, not
    by the API, so it is an independent account of the same build."""
    with (built.out.parent / "metrics.csv").open(newline="") as f:
        row = next(r for r in csv.DictReader(f) if r["building"] == BUILDING)
    body = built.body
    assert int(row["pieces"]) == body["pieces"]
    assert int(row["colours"]) == body["colours"]
    assert int(row["dropped_cells"]) == body["dropped_cells"]
    assert float(row["score"]) == body["score"]
    assert (row["valid"] == "true") is body["valid"]
    assert row["engine"] == body["engine"] == "massing"


@pytest.mark.parametrize("kind", ["model", "validation", "ldr", "parts"])
def test_every_advertised_file_is_served_and_parses(built, kind):
    """A URL in `files` is what the frontend fetches. It must 200 and hold the format its name implies."""
    r = built.client.get(built.body["files"][kind])
    assert r.status_code == 200, f"{kind}: {r.status_code}"
    assert r.content, f"{kind} served empty"
    if kind in ("model", "validation"):
        assert isinstance(json.loads(r.text), dict)
    elif kind == "parts":
        assert r.text.splitlines()[0] == "part_id,part_name,color_code,quantity"
    else:
        assert r.text.startswith("0 ")       # an LDraw header comment


def test_a_cache_hit_serves_the_same_build_without_recompiling(built):
    """The second request for the same building/target/version must reuse the folder, not rebuild into it:
    a rebuild would rewrite the files the first response already handed out."""
    before = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in built.out.iterdir() if p.is_file()}
    r = built.client.post("/api/v1/predict", json={"building": BUILDING, "target": TARGET})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["cached"] is True
    assert body["run_id"] == built.body["run_id"]
    assert (body["pieces"], body["score"], body["valid"]) == (built.body["pieces"], built.body["score"], built.body["valid"])
    after = {p.name: (p.stat().st_mtime_ns, p.read_bytes()) for p in built.out.iterdir() if p.is_file()}
    assert after == before, "a cache hit rewrote the output files"


def test_a_different_target_is_an_independent_run(built):
    """Run ids carry the target, so two targets must not share a folder -- and the bigger target must actually
    produce a bigger model, which only holds if the request reached the compiler rather than a cache."""
    r = built.client.post("/api/v1/predict", json={"building": BUILDING, "target": 400})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["run_id"] != built.body["run_id"]
    assert body["cached"] is False
    assert body["pieces"] > built.body["pieces"]
    assert built.client.get(built.body["files"]["model"]).status_code == 200    # the first run still stands
