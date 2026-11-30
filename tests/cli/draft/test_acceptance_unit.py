import pytest

from chitragupta.cli.draft import unit as unit_cli
from chitragupta.core.draft import unit
from chitragupta.core.draft.spec._commands import build_spec_sign


CHAPTER = """# What a twin is

## The model half

A paragraph citing @smith_example_2024.

## The data half

More prose.
"""


@pytest.fixture
def fresh(fresh_book):
    return fresh_book


def test_a_chapter_is_accepted_as_one_document(fresh, example_ledger, capsys):
    build_spec_sign(str(fresh))
    (fresh / "ch-what.md").write_text(CHAPTER, encoding="utf-8")
    capsys.readouterr()
    assert unit_cli.main(["accept", str(fresh), "ch-what", "--source", "smith_example_2024"]) == 0
    assert unit.record_path(fresh, "ch-what").is_file()
    assert unit.state(fresh, "ch-what") == "accepted"


def test_status_lists_the_acceptance_units_not_the_structural_ones(fresh, capsys):
    unit_cli.main(["status", str(fresh)])
    out = capsys.readouterr().out
    assert "ch-what" in out
    assert "sec-model" not in out
