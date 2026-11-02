"""Description-keyword rerank term of best-of-N: pure function, no model and no compiler."""

import json

import pytest

from trainer import best_of_n as B


def prompt(desc, name="Tower X, Town", btype="tower"):
    return (f"Building: {name} (type: {btype})\nHeight: 200 m\n"
            "Footprint (local metres, x east, z south, simplified): [[0,0],[60,0],[60,30],[0,30]]\n"
            f"Description: {desc}\nWrite the BrickSpec JSON.")


def spec(**kw):
    return json.dumps({"tiers": [{"top_m": 180}], **kw})


TWO = [{"part": [0, 0.4], "tiers": [{"top_m": 150}]}, {"part": [0.6, 1], "tiers": [{"top_m": 150}]}]


def rules(details):
    return {d["rule"]: d["met"] for d in details}


def test_no_description_or_program_gives_zero():
    assert B.keyword_bonus("Building: Block, X (type: tower)\nWrite the BrickSpec JSON.", spec()) == (0.0, [])
    assert B.keyword_bonus(prompt("twin towers"), "module.exports = (api) => ({})") == (0.0, [])
    assert B.keyword_bonus(prompt("twin towers"), "{not json") == (0.0, [])


def test_twin_towers_and_skybridge():
    p = prompt("Twin towers linked by a skybridge on the 41st floor.")
    good = spec(masses=TWO, bridges=[{"from": 0, "to": 1, "at_m": 170, "height_m": 9, "width_m": 6}])
    b, d = B.keyword_bonus(p, good)
    assert rules(d) == {"twin": True, "bridge": True} and b == pytest.approx(2 * B.KW_BONUS)
    b, d = B.keyword_bonus(p, spec())
    assert rules(d) == {"twin": False, "bridge": False} and b == pytest.approx(2 * B.KW_PENALTY)
    # two `towers` entries are only a partial match for "twin towers": 0, not a penalty
    towers = [{"u": 0.2, "v": 0.5, "r_m": 5, "height_m": 100}, {"u": 0.8, "v": 0.5, "r_m": 5, "height_m": 100}]
    b, d = B.keyword_bonus(prompt("two towers"), spec(towers=towers))
    assert rules(d) == {"twin": None} and b == 0.0


def test_three_towers_needs_three_masses_and_skips_twin():
    p = prompt("Three towers rising from a podium, with twin lobbies.")
    _, d = B.keyword_bonus(p, spec(masses=TWO))
    assert rules(d) == {"three_towers": False}
    _, d = B.keyword_bonus(p, spec(masses=TWO + [{"part": [0.45, 0.55], "tiers": [{"top_m": 100}]}]))
    assert rules(d) == {"three_towers": True}


def test_roof_keywords_top_level_mass_or_tower():
    assert rules(B.keyword_bonus(prompt("a ribbed dome"), spec(roof={"type": "dome"}))[1]) == {"dome": True}
    assert rules(B.keyword_bonus(prompt("domed"), spec(roof={"type": "ogive"}))[1]) == {"dome": True}
    assert rules(B.keyword_bonus(prompt("a cupola"), spec(towers=[{"u": 0.5, "v": 0.5, "r_m": 3, "height_m": 40,
                                                                   "roof": "dome"}]))[1]) == {"dome": True}
    assert rules(B.keyword_bonus(prompt("known as the Gherkin"), spec(roof={"type": "dome"}))[1]) == {"ogive": False}
    assert rules(B.keyword_bonus(prompt("bullet-shaped"), spec(roof={"type": "ogive"}))[1]) == {"ogive": True}
    m = [{"part": [0, 1], "tiers": [{"top_m": 100}], "roof": {"type": "spire", "height_m": 30}}]
    assert rules(B.keyword_bonus(prompt("a tall spire"), spec(masses=m))[1]) == {"spire": True}
    assert rules(B.keyword_bonus(prompt("a tall spire"), spec(roof={"type": "cone"}))[1]) == {"spire": False}


def test_body_features():
    m_lean = [{"part": [0, 1], "tiers": [{"top_m": 100}], "lean_deg": 15}]
    assert rules(B.keyword_bonus(prompt("a leaning tower"), spec(masses=m_lean))[1]) == {"leaning": True}
    assert rules(B.keyword_bonus(prompt("a leaning tower"), spec(lean_deg=0))[1]) == {"leaning": False}
    op = [{"face": "south", "count": 1, "width_m": 10, "height_m": 20}]
    assert rules(B.keyword_bonus(prompt("a monumental gateway"), spec(openings=op))[1]) == {"openings": True}
    assert rules(B.keyword_bonus(prompt("an arched colonnade"), spec())[1]) == {"openings": False}
    assert B.keyword_bonus(prompt("modern architecture by an architect"), spec())[1] == []  # 'arch' is a whole word
    assert rules(B.keyword_bonus(prompt("a twisting form"), spec(twist_deg=90))[1]) == {"twist": True}
    assert rules(B.keyword_bonus(prompt("twisted"), spec(twist_deg=0))[1]) == {"twist": False}
    assert rules(B.keyword_bonus(prompt("around a courtyard"), spec(courtyard_inset_m=8))[1]) == {"courtyard": True}
    assert rules(B.keyword_bonus(prompt("four minarets"), spec())[1]) == {"towers": False}
    assert rules(B.keyword_bonus(prompt("corner turrets"), spec(towers=[{"u": 0, "v": 0, "r_m": 3, "height_m": 30}]))[1]) \
        == {"towers": True}


def test_name_and_type_are_read_too_and_custom_weights():
    p = "Building: Twin Spire Hall, X (type: church)\nHeight: 50 m\nWrite the BrickSpec JSON."
    b, d = B.keyword_bonus(p, spec(roof={"type": "spire"}), bonus=1.0, penalty=-2.0)
    assert rules(d) == {"twin": False, "spire": True} and b == pytest.approx(-1.0)


def test_rerank_uses_keyword_weight():
    """Same geometry for both candidates: the keyword term alone decides; weight 0 restores sampling order."""
    model = {"options": {"metersPerStud": 2.0}, "bounds": {"width": 32, "depth": 17},
             "bricks": [{"x": 0, "z": 0, "y": p, "w": 30, "d": 15, "h": 1} for p in range(100)]}
    ok = {"kind": "brickspec", "compiled": True, "valid": True, "pieces": 100, "score": 90, "errors": [], "model": model}
    row = {"id": "r", "prompt": prompt("crowned by a dome")}
    flat, dome = spec(roof={"type": "flat"}), spec(roof={"type": "dome"})
    fake = lambda text, row, key, workdir, target, compiler_dir: ok  # noqa: E731
    res = B.best_of_n_for_row(row, [flat, dome], compile_fn=fake)
    assert res["best_index"] == 1
    c = res["candidates"]
    assert c[0]["keyword_bonus"] == pytest.approx(B.KW_PENALTY) and c[1]["keyword_bonus"] == pytest.approx(B.KW_BONUS)
    assert c[1]["score"] - c[0]["score"] == pytest.approx(B.KW_BONUS - B.KW_PENALTY)
    res0 = B.best_of_n_for_row(row, [flat, dome], compile_fn=fake, keyword_weight=0)
    assert res0["best_index"] == 0 and res0["candidates"][1]["keyword_bonus"] == 0


def test_cli_defaults():
    import inspect
    src = inspect.getsource(B.main)
    assert '"--batch-size", type=int, default=2' in src and '"--keyword-weight", type=float, default=1.0' in src
    assert inspect.signature(B.sample_completions).parameters["batch_size"].default == 2
