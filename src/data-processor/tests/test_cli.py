import argparse

import pytest

from data_processor import cli


def test_page_list_reads_ranges_and_singles():
    assert cli.page_list("1-3,52-53,99") == [1, 2, 3, 52, 53, 99]
    assert cli.page_list("5,5,4") == [4, 5]


@pytest.mark.parametrize("text", ["", "a-b", "0-3", "3-x"])
def test_page_list_rejects_nonsense(text):
    with pytest.raises(argparse.ArgumentTypeError):
        cli.page_list(text)


def test_pages_and_max_pages_are_exclusive():
    with pytest.raises(SystemExit):
        cli.build_parser().parse_args(["caption", "--pages", "1-3", "--max-pages", "3"])
