import json

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.query import build_query_list, build_query_run, build_query_show
from chitragupta.core.draft.query import _store
from chitragupta.core.draft.query._semantic import semantic_papers
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused
from tests.core.corpus.test_enrich_embed_index import fake_enrich_deps  # noqa: F401
from tests.core.draft.query_kit import FACTORY, OVERVIEW, SYNC, collect, para, paper
from tests.core.draft.test_query_semantic import enriched, index  # noqa: F401

QUERY = "stale twin"
TWINS = {"slug": "twins", "name": "Digital Twins"}
OPERATIONS = {"slug": "twins.operations", "name": "Digital Twins / Operations"}


def keys(payload):
    return {paper["citekey"] for paper in payload["papers"]}


@pytest.fixture
def corpus(isolated_config):
    for key in (OVERVIEW, SYNC, FACTORY):
        paper(key, [para("a stale twin")])
    collect(twins=[OVERVIEW], twins__operations=[SYNC])


@pytest.mark.parametrize(
    "given, held, found",
    [
        (None, None, {OVERVIEW, SYNC, FACTORY}),
        ("twins", TWINS, {OVERVIEW, SYNC}),
        ("twins.operations", OPERATIONS, {SYNC}),
        ("digital twins/operations", OPERATIONS, {SYNC}),
    ],
)
def test_a_keyword_query_is_held_to_the_collection(corpus, given, held, found):
    ran = build_query_run(QUERY, collection=given)
    assert (ran["collection"], keys(ran)) == (held, found)


def test_an_unknown_collection_is_refused(corpus):
    with pytest.raises(UsageRefused, match="no collection 'nowhere'"):
        build_query_run(QUERY, collection="nowhere")


def test_nothing_found_names_the_collection(corpus):
    ran = build_query_run("battery", collection="twins")
    assert ran["reason"] == "No paper in Digital Twins answers this query."


def test_only_the_collections_own_missing_text_is_counted(corpus):
    (config.PARSED_DIR / f"{FACTORY}.txt").unlink()
    assert build_query_run(QUERY)["unsearched"] == 1
    assert build_query_run(QUERY, collection="twins")["unsearched"] == 0
    (config.PARSED_DIR / f"{SYNC}.txt").unlink()
    assert build_query_run(QUERY, collection="twins")["unsearched"] == 1


def test_a_semantic_query_searches_only_the_collections_papers(corpus, index):  # noqa: F811
    seeded = index((SYNC, 0, "a stale twin"))
    ran = build_query_run(QUERY, semantic=True, collection="twins")
    assert seeded.last_where == {"citekey": {"$in": sorted([OVERVIEW, SYNC])}}
    assert (ran["collection"], keys(ran)) == (TWINS, {SYNC})
    build_query_run(QUERY, semantic=True)
    assert seeded.last_where is None


def test_a_collection_with_no_parsed_paper_asks_the_index_nothing(corpus, index):  # noqa: F811
    seeded = index()
    with ledger.connection() as con:
        con.execute("UPDATE items SET status = 'failed' WHERE citekey = ?", (SYNC,))
        con.commit()
    assert semantic_papers(QUERY, 3, "twins.operations") == ([], {})
    assert not hasattr(seeded, "last_where")


def test_no_index_is_refused_even_for_an_empty_collection(corpus, enriched):  # noqa: F811
    with pytest.raises(NotFound, match="no embedding index"):
        semantic_papers(QUERY, 3, "nowhere")


def saved(collection="twins"):
    return build_query_run(QUERY, collection=collection, save=True)["saved"]


def test_a_saved_query_keeps_its_collection_and_the_list_names_it(corpus):
    held = saved()
    assert build_query_show(held)["collection"] == TWINS
    assert build_query_list()["queries"][0]["collection"] == TWINS


def test_a_gone_collection_keeps_its_name_and_counts_as_a_change(corpus):
    held = saved("twins.operations")
    assert build_query_show(held)["changed"] is False
    with ledger.connection() as con:
        con.execute("UPDATE items SET collections = '[]'")
        con.execute("DELETE FROM collection_names")
        con.commit()
    shown = build_query_show(held)
    assert (shown["collection"], shown["changed"]) == (OPERATIONS, True)
    assert build_query_list()["queries"][0]["changed"] is True


def test_a_paper_joining_the_collection_changes_only_that_query(corpus):
    whole, twins = saved(None), saved()
    collect(twins=[FACTORY])
    assert build_query_show(whole)["changed"] is False
    assert build_query_show(twins)["changed"] is True
    changed = {row["id"]: row["changed"] for row in build_query_list()["queries"]}
    assert changed == {whole: False, twins: True}


def test_the_same_words_in_another_collection_are_another_query(corpus):
    held = _store.load(saved())
    with pytest.raises(Conflict, match="holds another query"):
        _store.save(QUERY, "keyword", 10, held["papers"], collection=None, id=held["id"])


def test_saving_again_works_after_the_collection_is_gone(corpus):
    held = _store.load(saved())
    collect(other=[OVERVIEW, SYNC])
    with ledger.connection() as con:
        con.execute("DELETE FROM collection_names")
        con.commit()
    again = _store.save(QUERY, "keyword", 10, held["papers"], collection="twins", id=held["id"])
    assert again["collection"] == TWINS


@pytest.mark.parametrize("bad", ["twins", {"slug": "twins"}, {"slug": "twins", "name": 3}])
def test_a_damaged_collection_makes_the_file_unreadable(corpus, bad):
    held = saved()
    path = config.QUERIES_DIR / f"{held}.json"
    path.write_text(json.dumps({**json.loads(path.read_text("utf-8")), "collection": bad}), "utf-8")
    assert build_query_list()["unreadable"] == [held]


def test_the_copied_text_names_the_collection(corpus):
    copied = build_query_show(saved(), copy=True)["copied"]
    assert "Keyword search in Digital Twins, " in copied


def _gone(key):
    with ledger.connection() as con:
        con.execute("INSERT INTO stale_citekeys VALUES (?)", (key,))
        con.commit()


def test_a_paper_the_last_sync_found_gone_is_not_offered(corpus):
    _gone(FACTORY)
    assert keys(build_query_run(QUERY)) == {OVERVIEW, SYNC}


def test_a_paper_the_last_sync_found_gone_changes_a_saved_query_as_removed(corpus):
    whole = saved(None)
    _gone(FACTORY)
    assert build_query_show(whole)["changed"] is True
