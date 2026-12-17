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


def test_accept_many_prints_each_unit_and_exits_1_when_one_is_refused(
    fresh, example_ledger, capsys
):
    build_spec_sign(str(fresh))
    (fresh / "ch-what.md").write_text(CHAPTER, encoding="utf-8")
    capsys.readouterr()
    assert unit_cli.main(["accept-many", str(fresh), "ch-what", "nope"]) == 1
    out = capsys.readouterr()
    assert "Accepted ch-what at input digest" in out.out
    assert "Refused nope: " in out.out
    assert "1 of 2 unit(s) accepted." in out.out
    assert unit.state(fresh, "ch-what") == "accepted"


def test_accept_many_json_keeps_stdout_a_single_document(fresh, example_ledger, capsys):
    import json

    build_spec_sign(str(fresh))
    (fresh / "ch-what.md").write_text(CHAPTER, encoding="utf-8")
    capsys.readouterr()
    assert unit_cli.main(["accept-many", str(fresh), "ch-what", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["verb"] == "draft unit accept-many"
    assert document["accepted"] == 1 and document["units"][0]["unit"] == "ch-what"
