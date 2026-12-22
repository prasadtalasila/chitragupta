import re

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus.citations import build_citations
from tests.citations_project import SOURCE, fields_by_name, ids, paper_of, plant_network
from tests.citations_project import with_attribute, without_attribute

COUNTS = ("corpus_links", "corpus_cites", "corpus_cited_by")
OVERVIEW = "sample_dt_overview_2024"


def counts(name):
    return {count: paper_of(name)["values"][count] for count in COUNTS}


def set_row(citekey, column, value):
    with ledger.connection() as con:
        con.execute(f"UPDATE items SET {column} = ? WHERE citekey = ?", (value, citekey))
        con.commit()


def test_counts_are_corpus_neighbours_only(citations_corpus):
    assert counts(OVERVIEW) == {"corpus_links": 3, "corpus_cites": 3, "corpus_cited_by": 0}
    assert counts("W1000000004") == {"corpus_links": 4, "corpus_cites": 4, "corpus_cited_by": 0}
    assert counts("W1000000001") == {"corpus_links": 4, "corpus_cites": 0, "corpus_cited_by": 4}


def test_a_link_listed_twice_counts_once(citations_corpus):
    link = '<edge source="W1000000004" target="sample_dt_overview_2024" id="1" />'
    assert link in SOURCE
    plant_network(SOURCE.replace(link, link + link.replace('"1"', '"99"')))
    assert counts("W1000000004")["corpus_links"] == 4


def test_corpus_paper_takes_title_authors_venue_from_the_ledger(citations_corpus):
    paper = paper_of(OVERVIEW)
    assert paper["in_ledger"] is True
    assert (paper["name"], paper["kind"]) == (OVERVIEW, "corpus")
    assert paper["title"] == "Digital Twins: Definitions, Distinctions, and a Short Taxonomy"
    assert paper["authors"] == ["A. Author", "B. Builder"]
    assert paper["venue"] == "Synthetic Sample Papers"
    assert paper["values"]["title"] == paper["title"]
    assert paper["values"]["authors"] == paper["authors"]
    assert paper["values"]["venue"] == paper["venue"]


@pytest.mark.parametrize(
    "written", ["10.5555/Made-up.7", "doi:10.5555/Made-up.7", "https://doi.org/10.5555/Made-up.7"]
)
def test_corpus_paper_takes_its_bare_doi_from_the_ledger(citations_corpus, written):
    assert "doi" not in paper_of(OVERVIEW)["values"]
    set_row(OVERVIEW, "doi", written)
    assert paper_of(OVERVIEW)["values"]["doi"] == "10.5555/Made-up.7"


def test_the_doi_filter_covers_the_corpus_and_the_outside_papers(citations_corpus):
    assert fields_by_name()["doi"]["known"] == 6
    set_row(OVERVIEW, "doi", "10.5555/made-up.7")
    assert fields_by_name()["doi"]["known"] == 7
    known = ids(build_citations(filters=["doi:known"]))
    assert len(known) == 7 and {OVERVIEW, "W1000000001"} <= set(known)
    assert ids(build_citations(filters=["doi:made-up.7"])) == [OVERVIEW]


def test_a_doi_the_file_does_not_declare_is_not_added(citations_corpus):
    without_attribute("doi")
    set_row(OVERVIEW, "doi", "10.5555/made-up.7")
    assert "doi" not in paper_of(OVERVIEW)["values"]
    assert "doi" not in fields_by_name()


def test_an_outside_paper_keeps_the_files_doi(citations_corpus):
    set_row(OVERVIEW, "citekey", "W1000000001")
    set_row("W1000000001", "doi", "10.5555/other")
    assert paper_of("W1000000001")["values"]["doi"] == "10.5555/made-up.1"


@pytest.mark.parametrize(
    "fields, venue",
    [
        ('{"journal": "J", "journaltitle": "T", "booktitle": "B"}', "J"),
        ('{"journaltitle": "T", "booktitle": "B"}', "T"),
        ('{"booktitle": "B"}', "B"),
    ],
)
def test_the_venue_is_the_journal_else_the_book(citations_corpus, fields, venue):
    set_row(OVERVIEW, "bib_fields", fields)
    paper = paper_of(OVERVIEW)
    assert paper["venue"] == paper["values"]["venue"] == venue
    assert paper["authors"] == [] and "authors" not in paper["values"]


def test_a_ledger_row_with_no_fields_leaves_the_values_unknown(citations_corpus):
    set_row(OVERVIEW, "bib_fields", None)
    set_row(OVERVIEW, "title", None)
    paper = paper_of(OVERVIEW)
    assert paper["in_ledger"] is True
    assert (paper["title"], paper["authors"], paper["venue"]) == (None, [], None)
    assert not {"title", "authors", "venue"} & paper["values"].keys()


@pytest.mark.parametrize("fields", ["{broken", "[]"])
def test_unreadable_ledger_fields_are_no_fields(citations_corpus, fields):
    set_row(OVERVIEW, "bib_fields", fields)
    paper = paper_of(OVERVIEW)
    assert paper["title"] == "Digital Twins: Definitions, Distinctions, and a Short Taxonomy"
    assert (paper["in_ledger"], paper["authors"], paper["venue"]) == (True, [], None)


def test_the_ledger_fills_only_attributes_the_file_declares(citations_corpus):
    without_attribute("venue")
    paper = paper_of(OVERVIEW)
    assert paper["venue"] == "Synthetic Sample Papers"
    assert "venue" not in paper["values"] and "title" in paper["values"]


def test_the_ledger_does_not_put_text_in_a_number(citations_corpus):
    text = re.sub(r'<attvalue for="10" value="[^"]*" />', "", SOURCE)
    plant_network(text.replace('title="venue" type="string"', 'title="venue" type="integer"'))
    paper = paper_of(OVERVIEW)
    assert paper["venue"] == "Synthetic Sample Papers"
    assert "venue" not in paper["values"]


def test_outside_paper_is_described_by_the_file(citations_corpus):
    paper = paper_of("W1000000004")
    assert paper["name"] == "Krogh 2026"
    assert paper["title"] == "A Survey of Twin Maintenance (made-up paper)"
    assert paper["authors"] == ["Ulla Krogh", "Vera Vang", "Willy Winther"]
    assert paper["venue"] == "Made-up Surveys"
    assert paper["values"]["cited_by_count"] == 12
    assert "maybe_corpus" not in paper["values"]


def test_a_title_holding_a_semicolon_is_shown_whole(citations_corpus):
    plant_network(SOURCE.replace("Shadow Models for", "Shadow; Models for"))
    paper = paper_of("W1000000001")
    assert paper["title"] == "Shadow; Models for Machines (made-up paper)"
    assert paper["values"]["title"] == ["Shadow", "Models for Machines (made-up paper)"]


def test_without_a_ledger_every_paper_is_there_and_none_in_ledger(citations_unsynced):
    payload = build_citations()
    assert payload["total"] == len(payload["papers"]) == 11
    assert not any(paper["in_ledger"] for paper in payload["papers"])
    assert not config.LEDGER_PATH.exists()


def test_a_ledger_needing_a_sync_reads_as_none(citations_corpus):
    with ledger.connection() as con:
        con.execute("PRAGMA user_version = 0")
    assert not any(paper["in_ledger"] for paper in build_citations()["papers"])


def test_an_unreadable_ledger_is_refused(citations_unsynced):
    config.LEDGER_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.LEDGER_PATH.write_bytes(b"not a database, whatever its name says" * 40)
    with pytest.raises(ledger.UnreadableLedger) as refused:
        build_citations()
    assert refused.value.exit_code == ledger.EXIT_UNREADABLE


def test_paper_missing_from_the_ledger_is_named_by_citekey(citations_corpus):
    with ledger.connection() as con:
        con.execute("DELETE FROM items WHERE citekey = ?", (OVERVIEW,))
        con.commit()
    paper = paper_of(OVERVIEW)
    assert (paper["name"], paper["in_ledger"], paper["title"]) == (OVERVIEW, False, None)
    assert paper_of("sample_dt_sync_2023")["in_ledger"] is True


def test_outside_paper_is_never_in_ledger_even_if_its_id_is_a_ledger_key(citations_corpus):
    set_row(OVERVIEW, "citekey", "W1000000001")
    paper = paper_of("W1000000001")
    assert paper["in_ledger"] is False
    assert paper["title"] == "Shadow Models for Machines (made-up paper)"


def test_a_files_own_corpus_links_does_not_replace_ours(citations_corpus):
    with_attribute("corpus_links", "string", {"W1000000004": "many"})
    assert counts("W1000000004")["corpus_links"] == 4
