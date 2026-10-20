"""The page and CSV parsers, on fixtures shaped like the real sites (see tests/fakes.py)."""

import csv
import io

from fakes import LEGO_PAGE, OMR_PAGE, SETS, THEMES

from data_collector import manuals, omr, rebrickable


def test_theme_includes_subthemes_only():
    themes = list(csv.DictReader(io.StringIO(THEMES)))
    assert rebrickable.theme_ids(themes, 252) == {252, 999}


def test_theme_sets_newest_first():
    sets = list(csv.DictReader(io.StringIO(SETS)))
    got = [s["set_num"] for s in rebrickable.theme_sets(sets, {252, 999})]
    assert got == ["21058-1", "21042-1", "21028-1"]


def test_fetch_order_largest_first_subthemes_last():
    sets = list(csv.DictReader(io.StringIO(SETS)))
    themed = rebrickable.theme_sets(sets, {252, 999})
    assert rebrickable.fetch_order(themed, 252) == ["21042-1", "21058-1", "21028-1"]


def test_lego_booklets_unescaped_and_flagged():
    booklets = manuals.parse_booklets(LEGO_PAGE)
    assert [b["url"].rsplit("/", 1)[1] for b in booklets] == ["111.pdf", "222.pdf", "333.pdf"]
    assert booklets[0]["url"].startswith("https://www.lego.com/cdn/")
    assert [(b["booklet"], b["of"]) for b in booklets[:2]] == [(1, 2), (2, 2)]
    assert [b["additional_info"] for b in booklets] == [False, False, True]


def test_lego_page_without_instructions():
    assert manuals.parse_booklets("<html>nothing here</html>") == []


def test_base_number():
    assert manuals.base_number("21058-1") == "21058"


def test_omr_page_one_row_per_model_file():
    rows = omr.parse_set_page(OMR_PAGE, 4515)
    assert rows == [{
        "set_num": "21058-1", "name": "Great Pyramid of Giza", "page_id": 4515, "model_id": "77",
        "file": "21058-1.mpd", "url": "https://library.ldraw.org/media/omr_models/77/21058-1.mpd",
    }]


def test_omr_page_without_model():
    assert omr.parse_set_page("<html><h1>Not a set</h1></html>", 1) == []


def test_omr_pick_follows_set_order_and_limit():
    index = [{"set_num": s, "file": f"{s}.mpd"} for s in ("21042-1", "21058-1", "10001-1")]
    assert [r["set_num"] for r in omr.pick(index, ["21058-1", "99999-1", "21042-1"], 1)] == ["21058-1"]
    assert [r["set_num"] for r in omr.pick(index, ["21058-1", "21042-1"], 5)] == ["21058-1", "21042-1"]
