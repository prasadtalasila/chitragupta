import json

import pytest

from chitragupta.core import config
from chitragupta.core.draft.query import (
    build_query_delete,
    build_query_list,
    build_query_run,
    build_query_show,
    build_query_summary,
)
from chitragupta.core.draft.query import _store
from chitragupta.core.draft.query._copy import copied
from chitragupta.core.refusals import NotFound, UsageRefused
from tests.conftest import REPO_ROOT
from tests.core.draft.query_kit import FACTORY, OVERVIEW, para, paper, refs_of


@pytest.fixture
def corpus(isolated_config):
    paper(OVERVIEW, [para("a stale twin", page=3), para("stale")], title="Overview")


def saved(query="stale twin"):
    return build_query_run(query, save=True)


def restamp(held, at):
    path = config.QUERIES_DIR / f"{held}.json"
    found = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**found, "saved_at": at}), encoding="utf-8")


def test_run_save_keeps_what_it_returned(corpus):
    found = saved()
    kept = build_query_show(found["saved"])
    assert kept["papers"] == found["papers"]
    assert (kept["query"], kept["mode"], kept["summary"]) == ("stale twin", "keyword", None)
    assert (kept["changed"], kept["copied"]) == (False, None)


def test_the_list_is_newest_first(corpus):
    one, two, three = (saved(query)["saved"] for query in ("one twin", "two stale", "three twin"))
    restamp(one, "2026-12-23T10:00:00+00:00")
    restamp(two, "2026-12-23T12:30:00+05:00")
    restamp(three, "2026-12-23T11:00:00+00:00")
    assert [row["id"] for row in build_query_list()["queries"]] == [three, one, two]


def test_a_row_counts_and_says_whether_there_is_a_summary(corpus):
    held = saved()["saved"]
    (row,) = build_query_list()["queries"]
    assert (row["query"], row["mode"], row["papers"], row["passages"]) == (
        "stale twin",
        "keyword",
        1,
        2,
    )
    assert (row["summary"], row["changed"]) == (False, False)
    build_query_summary(held, "Twins drift.")
    assert build_query_list()["queries"][0]["summary"] is True


def test_find_matches_the_query_whatever_its_case(corpus):
    kept = saved("Stale TWIN")["saved"]
    saved("stale")
    bad = "20261223-broken-0a1b2c"
    (config.QUERIES_DIR / f"{bad}.json").write_text("x", encoding="utf-8")
    found = build_query_list(find="le twin")
    assert [row["id"] for row in found["queries"]] == [kept]
    assert (found["find"], found["unreadable"]) == ("le twin", [])
    assert build_query_list()["unreadable"] == [bad]


def test_changed_is_worked_out_and_never_stored(corpus):
    held = saved()["saved"]
    paper(FACTORY, text="new")
    assert build_query_show(held)["changed"] is True
    assert build_query_list()["queries"][0]["changed"] is True
    assert "changed" not in json.loads((config.QUERIES_DIR / f"{held}.json").read_text("utf-8"))


def test_show_returns_the_saved_text_after_a_re_parse(corpus):
    found = saved()
    paper(OVERVIEW, [para("rewritten")])
    assert build_query_show(found["saved"])["papers"] == found["papers"]


def test_show_copy_gives_the_copied_text(corpus):
    held = saved()["saved"]
    build_query_summary(held, "Twins drift.")
    shown = build_query_show(held, copy=True)
    assert shown["copied"] == copied(
        "stale twin", "keyword", shown["saved_at"], shown["papers"], shown["summary"]
    )
    assert "Summary written by the agent" in shown["copied"]


def test_a_filed_summary_is_checked_against_the_saved_passages(corpus, monkeypatch):
    monkeypatch.setattr(
        "chitragupta.core.draft.dossier._runs.run_session", lambda: ("claude", "s1")
    )
    found = saved()
    kept = build_query_summary(found["saved"], f"  Twins drift [@{FACTORY}].\n")
    summary = kept["summary"]
    assert summary["text"] == f"Twins drift [@{FACTORY}]."
    assert (summary["harness"], summary["model"]) == ("claude", None)
    assert summary["given"] == refs_of(found)
    assert summary["check"] == {"words": 2, "limit": 200, "too_long": False, "unknown": [FACTORY]}


def test_a_summary_filed_by_a_person_names_no_harness(corpus):
    assert build_query_summary(saved()["saved"], "Twins drift.")["summary"]["harness"] is None


def test_an_empty_summary_is_refused(corpus):
    with pytest.raises(UsageRefused, match="empty"):
        build_query_summary(saved()["saved"], " \n")


def test_delete_removes_the_file(corpus):
    held = saved()["saved"]
    assert build_query_delete(held)["id"] == held
    with pytest.raises(NotFound):
        build_query_show(held)


def test_no_skill_names_saved_queries():
    names = ("content/queries", "draft query list", "draft query show")
    found = [
        path
        for root in (".claude/skills", ".agents/skills", ".opencode")
        for path in (REPO_ROOT / root).rglob("*")
        if path.is_file()
        and path.name != "coverage.toml"
        and "node_modules" not in path.parts
        and any(name in path.read_text(encoding="utf-8", errors="replace") for name in names)
    ]
    assert found == []


@pytest.mark.parametrize("mode, terms", [("keyword", ["stale", "twin"]), ("semantic", [])])
def test_show_names_the_words_to_mark(corpus, mode, terms):
    held = _store.save("stale twin", mode, 10, [])["id"]
    assert build_query_show(held)["terms"] == terms
