"""Rendering: page geometry, page bounds, and that one open serves a whole booklet."""

import pymupdf
import pytest

from data_processor import render

LIMIT = 1568        # Anthropic resamples anything whose long edge exceeds this


# Returns the path to a small PDF whose pages have the given point sizes.
def _pdf(tmp_path, *sizes):
    doc = pymupdf.open()
    for w, h in sizes:
        doc.new_page(width=w, height=h)
    path = tmp_path / "booklet.pdf"
    doc.save(path)
    doc.close()
    return path


# Returns (width, height) of a rendered PNG.
def _size(png):
    pix = pymupdf.Pixmap(png)
    return pix.width, pix.height


def test_a_landscape_page_is_scaled_on_its_width(tmp_path):
    """Every page in the current snapshot is landscape, so width is the long edge."""
    png = render.render_page(_pdf(tmp_path, (595, 553)), 1)
    assert _size(png)[0] == render.TARGET_LONG_EDGE


def test_a_portrait_page_is_scaled_on_its_height(tmp_path):
    """Scaling a portrait A4 on width would make it 1981 tall and be resampled anyway."""
    w, h = _size(render.render_page(_pdf(tmp_path, (595, 842)), 1))
    assert h == render.TARGET_LONG_EDGE
    assert w < h
    assert max(w, h) <= LIMIT


@pytest.mark.parametrize("size", [(595, 553), (842, 595), (595, 842), (800, 800)])
def test_no_orientation_exceeds_the_resample_limit(tmp_path, size):
    assert max(_size(render.render_page(_pdf(tmp_path, size), 1))) <= LIMIT


def test_asking_for_a_page_that_is_not_there_says_so(tmp_path):
    path = _pdf(tmp_path, (595, 553))
    with pytest.raises(ValueError, match="has 1 pages"):
        render.render_page(path, 2)
    with pytest.raises(ValueError, match="has 1 pages"):
        list(render.render_booklet(path, pages=[5]))


def test_the_booklet_generator_matches_page_by_page_rendering(tmp_path):
    """One open for the whole booklet must produce exactly what one open per page does.

    The generator exists only to save re-opening the file; if it drifted from
    render_page the corpus would depend on which path captioned it.
    """
    path = _pdf(tmp_path, (595, 553), (842, 595), (595, 842))
    assert [(n, png) for n, png in render.render_booklet(path)] == [
        (n, render.render_page(path, n)) for n in (1, 2, 3)
    ]


def test_pages_restricts_the_walk_without_renumbering(tmp_path):
    path = _pdf(tmp_path, (595, 553), (842, 595), (595, 553))
    assert [n for n, _ in render.render_booklet(path, pages=[3, 1])] == [3, 1]
