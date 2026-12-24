import json

import pytest

from chitragupta.core import reference_entries
from chitragupta.core.corpus import bib_parse, ledger
from chitragupta.core.corpus.citations import _papers
from chitragupta.core.corpus.discover import _data
from chitragupta.core.corpus.enrich import topic_labels
from chitragupta.core.corpus.ledger_view import build_ledger
from chitragupta.core.references_ieee import format_entry
from tests.conftest import make_reference

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
BIB = (
    "@article{" + OVERVIEW + ",\n"
    "  title = {Digital Twins},\n"
    "  author = {{Barnes and Noble} and Smith, John and {World Health Organization}},\n"
    "}\n"
    "@book{" + SYNC + ",\n"
    "  title = {State Synchronisation},\n"
    "  editor = {{IEEE Standards Association} and Doe, Jane},\n"
    "}\n"
)


def plant_braced(con):
    for entry in bib_parse.parse_entries(BIB):
        fields = {key: entry[key] for key in ("author", "editor") if key in entry}
        ref = make_reference(citekey=entry["ID"], title=entry["title"], fields=fields)
        ledger.upsert_reference(con, ref)
    con.commit()
    return con


@pytest.fixture
def braced(isolated_config, ledger_con):
    return plant_braced(ledger_con)


def test_the_ledger_stores_the_braces(braced):
    (fields,) = braced.execute(
        "SELECT bib_fields FROM items WHERE citekey = ?", (OVERVIEW,)
    ).fetchone()
    assert json.loads(fields)["author"] == (
        "{Barnes and Noble} and Smith, John and {World Health Organization}"
    )


def test_the_reference_list_prints_each_corporate_author_whole(braced):
    built = reference_entries.entries([OVERVIEW, SYNC], braced)
    assert built[OVERVIEW].startswith("Barnes and Noble, J. Smith, and World Health Organization, ")
    assert built[SYNC].startswith("IEEE Standards Association and J. Doe, Eds., ")
    assert "{" not in "".join(built.values())


def test_an_edited_books_editors_print_without_braces():
    assert (
        format_entry(
            SYNC, "A Book", "2024", {"editor": "{IEEE Standards Association} and Doe, Jane"}
        )
        == "IEEE Standards Association and J. Doe, Eds., *A Book*, 2024."
    )


def test_the_ledger_views_show_and_match_the_names_without_braces(braced):
    listed = build_ledger(list_all=True)
    assert {row["citekey"]: row["authors"] for row in listed["rows"]}[OVERVIEW] == [
        "Barnes and Noble",
        "John Smith",
        "World Health Organization",
    ]
    found = build_ledger(author="World Health Organization")
    assert [row["citekey"] for row in found["rows"]] == [OVERVIEW]
    grouped = build_ledger(find="health", grouped=True)
    assert grouped["authors"] == [{"name": "World Health Organization", "papers": 1}]


def test_the_citations_view_shows_the_names_without_braces(braced):
    assert _papers._ledger_text()[OVERVIEW]["authors"] == _papers.SEPARATOR.join(
        ["Barnes and Noble", "John Smith", "World Health Organization"]
    )


def test_the_paper_view_entry_has_no_braces(braced):
    assert "{" not in _data.entries_for([OVERVIEW])[OVERVIEW]


def test_topic_labels_take_the_same_name_words_as_before(braced):
    names = topic_labels.author_names(braced)
    assert {"barnes", "noble", "world", "health", "organization", "smith", "john"} <= names
    assert not any("{" in name or "}" in name for name in names)
