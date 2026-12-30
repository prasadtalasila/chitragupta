import json
import re
from datetime import datetime

import pytest

from chitragupta.core import config
from chitragupta.core.draft import _versioned_json
from chitragupta.core.draft.query import _store, build_query_list, build_query_run
from chitragupta.core.draft.query._store import attach_summary, delete, load, save, saved_files
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused
from tests.core.draft.query_kit import OVERVIEW, para, paper, ref
from tests.fixed_day import DAY, fix_moment

QUERY = "Stale state: digital twin?"


@pytest.fixture
def papers(isolated_config):
    paper(OVERVIEW, [para("a stale twin", page=3)])
    return build_query_run(QUERY)["papers"]


def summary_of(papers, text="Twins drift."):
    return {
        "text": text,
        "written": "2026-12-23T10:00:00+01:00",
        "harness": "claude",
        "model": None,
        "given": [ref(papers[0]["passages"][0])],
        "check": {"words": 2, "limit": 200, "too_long": False, "unknown": []},
    }


def test_the_id_is_the_date_a_slug_and_six_hex_digits(papers, monkeypatch):
    fix_moment(monkeypatch, _store)
    saved = save(QUERY, "keyword", 10, papers)
    day = DAY.replace("-", "")
    assert re.fullmatch(rf"{day}-stale-state-digital-twin-[0-9a-f]{{6}}", saved["id"])


@pytest.mark.parametrize(
    "query, slug", [("?!", "query"), ("数字孪生", "query"), ("a" * 60, "a" * 40)]
)
def test_the_slug_of_an_odd_query(papers, query, slug):
    assert save(query, "keyword", 10, papers)["id"][9:-7] == slug


def test_a_slug_cut_at_a_separator_does_not_end_in_one(papers):
    assert save("a" * 39 + " b", "keyword", 10, papers)["id"][9:-7] == "a" * 39


def test_the_file_holds_what_the_page_showed(papers):
    saved = save(QUERY, "keyword", 10, papers)
    path = config.QUERIES_DIR / f"{saved['id']}.json"
    held = json.loads(path.read_text(encoding="utf-8"))
    assert held == saved == load(saved["id"])
    assert (held["v"], held["query"], held["mode"], held["k"]) == (1, QUERY, "keyword", 10)
    assert held["papers"] == papers
    assert (held["reranked"], held["summary"]) == (False, None)
    assert datetime.fromisoformat(held["saved_at"]).tzinfo is not None


@pytest.mark.parametrize(
    "mode, rerank, found", [("semantic", True, True), ("keyword", True, False)]
)
def test_reranked_is_the_setting_for_a_semantic_query(papers, monkeypatch, mode, rerank, found):
    monkeypatch.setattr(config, "RERANK", rerank)
    assert save(QUERY, mode, 10, papers)["reranked"] is found


@pytest.mark.parametrize("bad", ["../x", "20261223-x-abcde", "20261223-x-abcdef\n", "", "x.json"])
@pytest.mark.parametrize("use", [load, delete, lambda id: save(QUERY, "keyword", 1, [], id=id)])
def test_an_id_outside_the_pattern_is_refused_before_a_path_is_built(papers, monkeypatch, bad, use):
    monkeypatch.setattr(config, "QUERIES_DIR", None)
    with pytest.raises(UsageRefused):
        use(bad)


def test_saving_again_rewrites_the_same_file_and_keeps_its_summary(papers):
    first = save(QUERY, "keyword", 10, papers, summary=summary_of(papers))
    again = save(QUERY, "keyword", 5, papers, id=first["id"])
    assert (again["id"], again["k"], again["papers"]) == (first["id"], 5, papers)
    assert again["summary"] == first["summary"]
    assert len(list(config.QUERIES_DIR.iterdir())) == 1


def test_saving_again_without_the_summarised_passages_drops_the_summary(papers):
    first = save(QUERY, "keyword", 10, papers, summary=summary_of(papers))
    again = save(QUERY, "keyword", 5, [], id=first["id"])
    assert again["summary"] is None
    assert load(first["id"])["summary"] is None


def test_a_summary_of_passages_the_file_no_longer_holds_is_not_attached(papers):
    first = save(QUERY, "keyword", 10, [])
    with pytest.raises(Conflict, match="written from other passages"):
        attach_summary(first["id"], summary_of(papers))
    assert load(first["id"]) == first


def test_saving_again_takes_a_new_summary(papers):
    first = save(QUERY, "keyword", 10, papers, summary=summary_of(papers))
    newer = summary_of(papers, "Twins drift less.")
    assert save(QUERY, "keyword", 10, papers, id=first["id"], summary=newer)["summary"] == newer


def test_a_summary_is_attached_and_nothing_else_changes(papers):
    first = save(QUERY, "keyword", 10, papers)
    found = attach_summary(first["id"], summary_of(papers))
    assert found == {**first, "summary": summary_of(papers)} == load(first["id"])


def test_a_failed_write_leaves_the_old_file(papers, monkeypatch):
    first = save(QUERY, "keyword", 10, papers)

    def fails(_path, _text):
        raise OSError("disk full")

    monkeypatch.setattr(_versioned_json, "write_atomically", fails)
    with pytest.raises(OSError):
        attach_summary(first["id"], summary_of(papers))
    assert load(first["id"]) == first


def test_nothing_recreates_a_deleted_query(papers):
    held = save(QUERY, "keyword", 10, papers)["id"]
    delete(held)
    for write in (
        lambda: save(QUERY, "keyword", 10, papers, id=held),
        lambda: attach_summary(held, summary_of(papers)),
        lambda: delete(held),
        lambda: load(held),
    ):
        with pytest.raises(NotFound):
            write()
    assert list(config.QUERIES_DIR.iterdir()) == []


def damaged_forms(good):
    passage = good["papers"][0]["passages"][0]
    return [
        "not json",
        "[]",
        json.dumps({**good, "v": 0}),
        json.dumps({k: v for k, v in good.items() if k != "query"}),
        json.dumps({**good, "saved_at": "yesterday"}),
        json.dumps({**good, "saved_at": "2026-12-23T10:00:00"}),
        json.dumps({**good, "papers": "none"}),
        json.dumps({**good, "papers": [{"citekey": OVERVIEW}]}),
        json.dumps(
            {**good, "papers": [{**good["papers"][0], "passages": [{**passage, "page": "4"}]}]}
        ),
        json.dumps({**good, "summary": {"text": "x"}}),
        json.dumps({**good, "summary": {**summary_of(good["papers"]), "check": {}}}),
        json.dumps(
            {**good, "papers": [{**good["papers"][0], "passages": [{**passage, "kind": "x"}]}]}
        ),
    ]


@pytest.mark.parametrize("form", range(12))
def test_a_damaged_file_is_listed_as_unreadable_and_can_be_deleted(papers, form):
    good = save(QUERY, "keyword", 10, papers)
    bad = "20261223-broken-0a1b2c"
    path = config.QUERIES_DIR / f"{bad}.json"
    path.write_text(damaged_forms(good)[form], encoding="utf-8")
    readable, unreadable, _later = saved_files()
    assert ([each["id"] for each in readable], unreadable) == ([good["id"]], [bad])
    with pytest.raises(_store.QueryUnreadable, match=bad):
        load(bad)
    delete(bad)
    assert saved_files() == ([good], [], [])


def _with_check(papers, check):
    held = save(QUERY, "keyword", 10, papers, summary=summary_of(papers))
    held["summary"]["check"] = check
    path = config.QUERIES_DIR / f"{held['id']}.json"
    path.write_text(json.dumps(held), encoding="utf-8")
    return held["id"]


def test_a_summary_saved_before_it_had_a_limit_counts_as_200(papers):
    held = _with_check(papers, {"words": 2, "too_long": False, "unknown": []})
    assert load(held)["summary"]["check"]["limit"] == 200


def test_a_limit_that_is_no_number_is_damage(papers):
    held = _with_check(papers, {"words": 2, "limit": "200", "too_long": False, "unknown": []})
    with pytest.raises(_store.QueryUnreadable):
        load(held)


def test_the_file_name_is_the_id(papers):
    good = save(QUERY, "keyword", 10, papers)
    other = "20261223-copy-0a1b2c"
    path = config.QUERIES_DIR / f"{other}.json"
    path.write_text(json.dumps(good), encoding="utf-8")
    assert load(other)["id"] == other


def test_other_files_in_the_folder_are_passed_over(papers):
    save(QUERY, "keyword", 10, papers)
    (config.QUERIES_DIR / "notes.json").write_text("{}", encoding="utf-8")
    readable, unreadable, _later = saved_files()
    assert (len(readable), unreadable) == (1, [])


def test_no_folder_is_an_empty_list(isolated_config):
    assert saved_files() == ([], [], [])


def test_a_query_deleted_while_the_folder_is_read_is_left_out(papers, monkeypatch):
    good = save(QUERY, "keyword", 10, papers)
    gone = save("other", "keyword", 10, papers)["id"]
    real = load

    def vanishing(id):
        if id == gone:
            delete(id)
        return real(id)

    monkeypatch.setattr(_store, "load", vanishing)
    assert saved_files() == ([good], [], [])


@pytest.mark.parametrize("query, mode", [("battery ageing", "keyword"), (QUERY, "semantic")])
def test_another_query_never_replaces_a_saved_one(papers, query, mode):
    first = save(QUERY, "keyword", 10, papers, summary=summary_of(papers))
    with pytest.raises(Conflict, match="holds another query"):
        save(query, mode, 10, papers, id=first["id"])
    assert load(first["id"]) == first


def test_a_file_from_a_later_release_is_named_apart_and_never_called_damaged(papers):
    good = save(QUERY, "keyword", 10, papers)
    later = "20271223-later-0a1b2c"
    text = json.dumps({"v": 2, "question": QUERY})
    (config.QUERIES_DIR / f"{later}.json").write_text(text, encoding="utf-8")
    with pytest.raises(_store.QueryFromLater, match="later version of chitragupta"):
        load(later)
    listed = build_query_list()
    assert [row["id"] for row in listed["queries"]] == [good["id"]]
    assert (listed["unreadable"], listed["later"]) == ([], [later])


def test_a_new_summary_must_be_written_from_the_passages_saved_with_it(papers):
    other = summary_of(papers)
    other["given"] = [{**other["given"][0], "digest": "f" * 64}]
    with pytest.raises(Conflict, match="written from other passages"):
        save(QUERY, "keyword", 10, papers, summary=other)
    assert not config.QUERIES_DIR.exists()


@pytest.mark.parametrize(
    "asked", [("battery", "keyword", None), (QUERY, "semantic", None), (QUERY, "keyword", "twins")]
)
def test_a_summary_of_another_query_is_not_attached(papers, asked):
    first = save(QUERY, "keyword", 10, papers)
    with pytest.raises(Conflict, match="holds another query"):
        attach_summary(first["id"], summary_of(papers), asked)
    assert load(first["id"]) == first
