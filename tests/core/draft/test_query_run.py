import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus import retrieval
from chitragupta.core.draft.query import build_query_run, papers_of
from chitragupta.core.corpus.ledger_refusals import NoLedger, UnreadableLedger
from tests.core.draft.query_kit import FACTORY, OVERVIEW, SYNC, para, paper, refs_of
from tests.ledger_faults import damage_past_the_header

QUERY = "stale twin state"
NOTHING = "The corpus returned nothing for this query."


@pytest.fixture
def corpus(isolated_config):
    paper(OVERVIEW, [para("a stale twin"), para("stale")], title="Overview", year="2024")
    paper(SYNC, [para("stale twin state stale twin state")], title="Sync", year="2023")
    paper(FACTORY, text="padding " * 40 + "a twin", title="Factory", year=None)


def test_papers_keep_the_document_ranking(corpus):
    found = build_query_run(QUERY)
    ranked = [r.citekey for r in retrieval.search(QUERY, k=10)]
    assert len(ranked) == 3
    assert [p["citekey"] for p in found["papers"]] == ranked


def test_a_paper_carries_its_title_and_year(corpus):
    found = {p["citekey"]: (p["title"], p["year"]) for p in build_query_run(QUERY)["papers"]}
    assert found == {
        OVERVIEW: ("Overview", "2024"),
        SYNC: ("Sync", "2023"),
        FACTORY: ("Factory", None),
    }


def test_k_counts_papers(corpus):
    found = build_query_run(QUERY, k=1)
    assert len(found["papers"]) == 1
    assert found["k"] == 1


def test_the_payload_names_how_it_searched(corpus):
    found = build_query_run(QUERY)
    assert (found["verb"], found["query"], found["mode"]) == ("draft query run", QUERY, "keyword")
    assert found["terms"] == ["stale", "twin", "state"]
    assert (found["reranked"], found["k"], found["reason"]) == (False, 10, None)
    assert (found["prompt"], found["saved"], found["unsearched"]) == (None, None, 0)


def test_the_same_query_gives_the_same_payload(corpus):
    assert build_query_run(QUERY) == build_query_run(QUERY)


def test_a_paper_whose_text_is_missing_is_counted(corpus):
    (config.PARSED_DIR / f"{FACTORY}.txt").unlink()
    assert build_query_run(QUERY)["unsearched"] == 1


def test_words_too_short_to_search_give_no_papers_and_a_reason(corpus):
    found = build_query_run("the a x")
    assert found["papers"] == []
    assert found["reason"] == NOTHING
    assert any("too short to search on (dropped): x" in note for note in found["notes"])


def test_words_no_paper_holds_give_the_same_reason(corpus):
    found = build_query_run("zymurgy")
    assert (found["papers"], found["reason"]) == ([], NOTHING)


def test_papers_of_rebuilds_the_result_it_came_from(corpus):
    found = build_query_run(QUERY)
    assert papers_of(QUERY, refs_of(found)) == found["papers"]


def test_papers_of_keeps_the_order_of_the_references(corpus):
    found = refs_of(build_query_run(QUERY))
    kept = papers_of(QUERY, [found[-1], found[0]])
    assert [p["citekey"] for p in kept] == [found[-1]["citekey"], found[0]["citekey"]]
    assert [p["passages"][0]["number"] for p in kept] == [1, 2]


def test_no_ledger_is_refused(isolated_config):
    with pytest.raises(NoLedger):
        build_query_run(QUERY)


def test_a_damaged_ledger_is_refused(corpus):
    damage_past_the_header(config.LEDGER_PATH)
    with pytest.raises(UnreadableLedger):
        build_query_run(QUERY)
