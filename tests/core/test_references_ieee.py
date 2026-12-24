import pytest

from chitragupta.core import references_ieee


@pytest.mark.parametrize(
    ("author", "printed"),
    [
        ("Doe, J.-P.", "J.-P. Doe"),
        ("Doe, Jean-Pierre", "J.-P. Doe"),
        ("Doe, J.P.", "J. P. Doe"),
        ("Doe, J. P.", "J. P. Doe"),
        ("Doe, J.", "J. Doe"),
        ("Doe, J", "J. Doe"),
        ("Doe, Jane Mary", "J. M. Doe"),
    ],
)
def test_initials_keep_a_hyphen_however_the_given_name_is_spelled(author, printed):
    entry = references_ieee.format_entry("k", "T", "2024", {"author": author})
    assert entry.startswith(f"{printed}, *T*")


@pytest.mark.parametrize(
    ("pages", "printed"),
    [
        ("e12--e19", "pp. e12–e19"),
        ("S1-S5", "pp. S1–S5"),
        ("A-12", "p. A-12"),
        ("A-1--A-10", "pp. A-1–A-10"),
        ("123--130", "pp. 123–130"),
        ("1-10", "pp. 1–10"),
        ("e12", "p. e12"),
        ("7", "p. 7"),
    ],
)
def test_a_page_range_is_told_from_one_page_with_a_hyphen(pages, printed):
    entry = references_ieee.format_entry("k", "T", "2024", {"journal": "J", "pages": pages})
    assert f"{printed}, 2024." in entry
