import json

import pytest

from chitragupta.cli.draft import spec as spec_cli
from chitragupta.cli.draft import unit as unit_cli
from chitragupta.core.draft import spec, unit
from tests.kits.book import MATTER_OUTLINE as OUTLINE


@pytest.fixture
def book(matter_book):
    return matter_book


def _accept(book, unit_id, text):
    (book / f"{unit_id}.md").write_text(text, encoding="utf-8")
    return unit_cli.main(["accept", str(book), unit_id])


def test_a_hand_written_preface_is_accepted_like_any_chapter(book, example_ledger, capsys):
    spec_cli.main(["sign", str(book)])
    assert _accept(book, "preface", "# Preface\n\nWhy I wrote this book.\n") == 0
    capsys.readouterr()
    unit_cli.main(["status", str(book)])
    rows = {line.split()[0]: line.split()[1] for line in capsys.readouterr().out.splitlines()[:4]}
    assert rows["preface"] == "accepted"


def test_a_unit_removed_from_the_outline_is_listed_and_kept(book, example_ledger, capsys):
    spec_cli.main(["sign", str(book)])
    assert _accept(book, "ch-cost", "# What a twin costs\n\nThe bill.\n") == 0
    spec.spec_path(book).write_text(
        OUTLINE.replace(
            "### What a twin costs {#ch-cost}\n\nDeclared at chapter level only.\n\n", ""
        ),
        encoding="utf-8",
    )
    spec_cli.main(["sign", str(book)])
    capsys.readouterr()
    code = unit_cli.main(["status", str(book)])
    out = capsys.readouterr().out
    assert (
        "accepted, but no longer in the outline: ch-cost (records and prose are left on disk)"
        in out
    )
    assert "ch-cost" not in out.split("unit(s) accepted")[0], "not a row of the table"
    assert code == 1, "the exit code still answers for the units the outline holds"
    assert unit.record_path(book, "ch-cost").is_file()
    assert (book / "ch-cost.md").is_file()

    unit_cli.main(["status", str(book), "--json"])
    assert json.loads(capsys.readouterr().out)["orphaned"] == ["ch-cost"]


def test_a_book_with_no_orphans_prints_no_orphan_line(book, capsys):
    unit_cli.main(["status", str(book)])
    assert "no longer in the outline" not in capsys.readouterr().out
    unit_cli.main(["status", str(book), "--json"])
    assert json.loads(capsys.readouterr().out)["orphaned"] == []
