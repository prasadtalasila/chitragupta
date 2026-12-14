import json
import os
import shutil
import subprocess
import threading

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.webapp import corpus
from tests._ledger_items import parsed_file
from tests.conftest import REPO_ROOT, run_python
from tests.document_schemas import mismatch
from tests.ledger_faults import damage_past_the_header
from tests.webapp._papers import (
    FACTORY,
    LONG,
    OVERVIEW,
    SAMPLE,
    SYNC,
    write,
    write_collections,
    write_paragraphs,
)
from tests.webapp._tree import freeze, tree_state
from tests.webapp.conftest import AUTH

CLI_TIMEOUT = 120
LEDGER = "/api/corpus/ledger"
SEARCH = "/api/draft/retrieve/search"

LEDGER_INPUTS = [
    ({}, []),
    ({"list": "true"}, ["--list"]),
    ({"status": "parsed"}, ["--status", "parsed"]),
    ({"status": "parse_failed"}, ["--status", "parse_failed"]),
    ({"status": "parsed", "list": "true"}, ["--list", "--status", "parsed"]),
    ({"collection": "twins"}, ["--collection", "twins"]),
    ({"collection": "Digital Twins / Operations"}, ["--collection", "Digital Twins / Operations"]),
    ({"collection": "nowhere"}, ["--collection", "nowhere"]),
    ({"collections": "true"}, ["--collections"]),
    ({"citekey": OVERVIEW}, ["--citekey", OVERVIEW]),
]
SEARCH_INPUTS = [
    ({"q": "synchronisation"}, ["synchronisation"]),
    ({"q": "DT"}, ["DT"]),
    ({"q": "digtial"}, ["digtial"]),
    ({"q": "the of x"}, ["the of x"]),
    ({"q": "digital twin", "k": "2", "chars": "40"}, ["digital twin", "--k", "2", "--chars", "40"]),
    ({"q": "digital", "collection": "twins"}, ["digital", "--collection", "twins"]),
    ({"q": "digital", "collection": "nowhere"}, ["digital", "--collection", "nowhere"]),
]


@pytest.fixture
def project(isolated_config, monkeypatch, tmp_path):
    shutil.copyfile(REPO_ROOT / "config.toml", tmp_path / "config.toml")
    acronyms = isolated_config.CONTENT_DIR / "acronyms.toml"
    acronyms.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SAMPLE / "content" / "acronyms.toml", acronyms)
    monkeypatch.setattr(config, "ACRONYMS_PATH", acronyms)
    monkeypatch.setattr(config, "ACRONYM_EXPANSION", True)
    monkeypatch.setattr(config, "SPELLING_CORRECTION", True)
    return tmp_path


@pytest.fixture
def papers(project):
    write()
    write_collections()
    return project


@pytest.fixture
def paragraphs(papers):
    write_paragraphs(OVERVIEW)
    return papers


def _cli(root, *argv):
    env = {
        **os.environ,
        "CHITRAGUPTA_PROJECT": str(root),
        "BIB_FILE": str(config.BIB_FILE_PATH),
        "RETRIEVAL_ACRONYM_EXPANSION": "true",
        "RETRIEVAL_SPELLING_CORRECTION": "true",
    }
    done = run_python(
        "-m", *argv, "--json", cwd=root, env=env, stdin=subprocess.DEVNULL, timeout=CLI_TIMEOUT
    )
    return done.returncode, json.loads(done.stdout)


def _ledger_cli(root, argv):
    return _cli(root, "chitragupta.corpus", "ledger", *argv)


def _search_cli(root, argv):
    return _cli(root, "chitragupta.draft", "retrieve", "search", *argv)


def _get(client, path, params):
    return client.get(path, params=params, headers=AUTH)


EXIT = {200: 0, 400: 2, 409: 1, 503: 3}


def _same(response, cli, schema, exit_code=None):
    code, document = cli
    assert response.json() == document
    assert code == (EXIT[response.status_code] if exit_code is None else exit_code)
    name = schema if response.status_code == 200 else "refusal"
    assert mismatch(response.json(), name) is None
    return document


def test_the_collections_and_titles_reach_the_route(client, papers):
    listed = _get(client, LEDGER, {"list": "true"}).json()
    assert {row["citekey"]: row["title"] for row in listed["rows"]}[SYNC] == (
        "State Synchronisation Strategies for Operational Digital Twins"
    )
    found = _get(client, LEDGER, {"collections": "true"}).json()["collections"]
    assert found == [
        {"slug": "twins", "display": "Digital Twins", "papers": 3, "parsed": 3},
        {
            "slug": "twins.operations",
            "display": "Digital Twins / Operations",
            "papers": 2,
            "parsed": 2,
        },
    ]


def test_an_absent_citekey_is_a_row_of_none_where_the_cli_exits_1(client, project):
    write((OVERVIEW,))
    response = _get(client, LEDGER, {"citekey": FACTORY})
    cli = _ledger_cli(project, ["--citekey", FACTORY])
    document = _same(response, cli, "corpus/ledger", exit_code=1)
    assert (response.status_code, document["row"]) == (200, None)


def test_no_ledger_is_its_view_on_the_ledger_route(client, project):
    response = _get(client, LEDGER, {})
    document = _same(response, _ledger_cli(project, []), "corpus/ledger")
    assert document["view"] == "no_ledger"
    assert "corpus sync" in document["message"]


def test_the_search_names_its_terms_and_its_hits(client, papers):
    title = _get(client, SEARCH, {"q": "synchronisation"}).json()
    assert [hit["citekey"] for hit in title["results"]] == [SYNC]
    assert title["terms"] == ["synchronisation"]
    assert _get(client, SEARCH, {"q": "DT"}).json()["terms"] == ["dt", "digital", "twin"]
    assert _get(client, SEARCH, {"q": "digtial"}).json()["terms"] == ["digtial", "digital"]
    stopwords = _get(client, SEARCH, {"q": "the of x"}).json()
    assert (stopwords["terms"], stopwords["results"]) == ([], [])
    assert "too short to search on (dropped): x" in stopwords["notes"][0]


def test_no_ledger_is_409_on_the_search_route(client, project):
    response = _get(client, SEARCH, {"q": "digital"})
    _same(response, _search_cli(project, ["digital"]), "draft/retrieve/search")
    assert response.status_code == 409
    assert response.json()["refusal"]["reason"] == "no_ledger"
    assert "corpus sync" in response.json()["refusal"]["message"]


def _refusal(response):
    assert mismatch(response.json(), "refusal") is None
    return response.status_code, response.json()["refusal"]


def test_an_unknown_collection_is_400_in_the_cores_words(client, papers):
    for path, params in (
        (LEDGER, {"collection": "nowhere"}),
        (SEARCH, {"q": "x", "collection": "nowhere"}),
    ):
        status, refusal = _refusal(_get(client, path, params))
        assert (status, refusal["reason"], refusal["exit_code"]) == (400, "usage", 2)
        assert refusal["message"].startswith("no collection 'nowhere'")


@pytest.mark.usefixtures("stale_ledger")
def test_a_stale_ledger_is_409_on_the_search_and_a_view_on_the_ledger(client):
    status, refusal = _refusal(_get(client, SEARCH, {"q": "digital"}))
    assert (status, refusal["reason"]) == (409, "stale_ledger")
    assert _get(client, LEDGER, {}).json()["view"] == "no_ledger"


@pytest.mark.parametrize(
    "damage",
    [
        lambda path: path.write_bytes(b"not a database, just bytes" * 40),
        damage_past_the_header,
    ],
    ids=["no-database", "damaged-page"],
)
@pytest.mark.usefixtures("papers")
def test_an_unreadable_ledger_is_503_and_exit_3_on_both_routes(client, project, damage):
    damage(config.LEDGER_PATH)
    for path, argv, cli in (
        (LEDGER, {}, _ledger_cli(project, [])),
        (SEARCH, {"q": "digital"}, _search_cli(project, ["digital"])),
    ):
        response = _get(client, path, argv)
        _same(response, cli, "refusal")
        status, refusal = _refusal(response)
        assert (status, refusal["reason"], refusal["exit_code"]) == (503, "unreadable_ledger", 3)
        assert refusal["message"].startswith(f"The ledger at {config.LEDGER_PATH} exists")


@pytest.mark.parametrize(
    "path, params",
    [
        (SEARCH, {}),
        (SEARCH, {"q": ""}),
        (SEARCH, {"q": "q" * (corpus.MAX_TEXT + 1)}),
        (SEARCH, {"q": "digital", "k": "0"}),
        (SEARCH, {"q": "digital", "k": str(corpus.MAX_K + 1)}),
        (SEARCH, {"q": "digital", "chars": "0"}),
        (SEARCH, {"q": "digital", "chars": str(corpus.MAX_CHARS + 1)}),
        (SEARCH, {"q": "digital", "unit": "page"}),
        (SEARCH, {"q": "digital", "collection": "c" * (corpus.MAX_TEXT + 1)}),
        (LEDGER, {"collection": "c" * (corpus.MAX_TEXT + 1)}),
        (LEDGER, {"status": "s" * (corpus.MAX_TEXT + 1)}),
        (LEDGER, {"citekey": "k" * (corpus.MAX_TEXT + 1)}),
        (LEDGER, {"list": "maybe"}),
    ],
)
def test_a_parameter_out_of_bounds_is_422_before_the_core(client, monkeypatch, path, params):
    monkeypatch.setattr(corpus, "build_ledger", lambda **kw: pytest.fail(str(kw)))
    monkeypatch.setattr(corpus, "build_retrieve_search", lambda *a, **kw: pytest.fail(str(a)))
    assert _get(client, path, params).status_code == 422


@pytest.mark.parametrize("unit", ["document", "passage"])
def test_a_write_mode_parameter_is_ignored(client, paragraphs, unit):
    drafted = config.DRAFTS_DIR / "survey.md"
    drafted.parent.mkdir(parents=True)
    drafted.write_text("# s\n", encoding="utf-8")
    plain = _get(client, SEARCH, {"q": "digital", "unit": unit}).json()
    sent = {"q": "digital", "unit": unit, "log": str(drafted), "y_prev": "twin", "origin": "x"}
    assert _get(client, SEARCH, sent).json() == plain
    assert (plain["unit"], plain["logged"], plain["results"] != []) == (unit, None, True)
    assert not config.DOSSIERS_DIR.exists()


def test_a_passage_search_lists_paragraphs_with_their_page_and_index(client, paragraphs):
    response = _get(client, SEARCH, {"q": "digital twin", "unit": "passage"})
    cli = _search_cli(paragraphs, ["digital twin", "--unit", "passage"])
    document = _same(response, cli, "draft/retrieve/search")
    assert document["command"].endswith("retrieve search 'digital twin' --unit passage --json")
    found = [(hit["citekey"], hit["page"], hit["passage_index"]) for hit in document["results"]]
    assert found == [(OVERVIEW, 2, 1)]
    assert document["results"][0]["text"] == LONG


def test_both_routes_refuse_a_request_without_the_token(client):
    for path in (LEDGER, SEARCH):
        assert client.get(path, params={"q": "digital"}).status_code == 401


def test_both_routes_run_on_the_core_thread(client, monkeypatch):
    seen = []

    def recorded(*args, **kwargs):
        seen.append(threading.current_thread().name)
        return {}

    monkeypatch.setattr(corpus, "build_ledger", recorded)
    monkeypatch.setattr(corpus, "build_retrieve_search", recorded)
    assert _get(client, LEDGER, {}).json() == {}
    assert _get(client, SEARCH, {"q": "digital"}).json() == {}
    assert seen == ["chitragupta-core_0", "chitragupta-core_0"]


def _hits(client, root, query):
    document = _same(
        _get(client, SEARCH, {"q": query}), _search_cli(root, [query]), "draft/retrieve/search"
    )
    return [hit["citekey"] for hit in document["results"]]


def test_answers_follow_the_corpus_as_it_is_now(client, papers):
    assert (_hits(client, papers, "definitions"), _hits(client, papers, "humidity")) == (
        [OVERVIEW],
        [],
    )
    _get(client, LEDGER, {"list": "true"})
    parsed_file(FACTORY).write_text("greenhouse humidity calibration notes", encoding="utf-8")
    con = ledger.connect()
    try:
        con.execute("UPDATE items SET status = 'no_pdf' WHERE citekey = ?", (OVERVIEW,))
        con.commit()
    finally:
        con.close()
    assert (_hits(client, papers, "definitions"), _hits(client, papers, "humidity")) == (
        [],
        [FACTORY],
    )
    listed = _same(
        _get(client, LEDGER, {"list": "true"}), _ledger_cli(papers, ["--list"]), "corpus/ledger"
    )
    assert {row["citekey"]: row["status"] for row in listed["rows"]}[OVERVIEW] == "no_pdf"


def test_reading_the_ledger_changes_nothing_in_the_project(client, papers):
    freeze(papers)
    before = tree_state(papers)
    for params, _argv in LEDGER_INPUTS:
        assert _get(client, LEDGER, params).status_code in {200, 400}
    assert tree_state(papers) == before


def test_a_warm_search_changes_nothing_in_the_project(client, papers):
    freeze(papers)
    assert _get(client, SEARCH, {"q": "digital"}).status_code == 200
    freeze(papers)
    before = tree_state(papers)
    for params, _argv in SEARCH_INPUTS:
        assert _get(client, SEARCH, params).status_code in {200, 400}
    assert tree_state(papers) == before


def test_a_cold_search_writes_only_the_named_cache(client, papers):
    assert not config.RETRIEVAL_INDEX_PATH.exists()
    freeze(papers)
    before = tree_state(papers)
    assert _get(client, SEARCH, {"q": "digital"}).status_code == 200
    after = tree_state(papers)
    cache = config.RETRIEVAL_INDEX_PATH.relative_to(papers).as_posix()
    content = config.CONTENT_DIR.relative_to(papers).as_posix()
    assert set(after) - set(before) == {cache}
    assert {key for key in before if before[key] != after[key]} == {content}
    kind, size, _mtime, mode, digest = before[content]
    assert after[content] == (kind, size, after[content][2], mode, digest)


def test_a_cold_passage_search_writes_only_the_named_caches(client, paragraphs):
    caches = {config.RETRIEVAL_INDEX_PATH, config.RETRIEVAL_PASSAGE_INDEX_PATH}
    assert not any(cache.exists() for cache in caches)
    freeze(paragraphs)
    before = tree_state(paragraphs)
    assert _get(client, SEARCH, {"q": "digital", "unit": "passage"}).status_code == 200
    after = tree_state(paragraphs)
    content = config.CONTENT_DIR.relative_to(paragraphs).as_posix()
    cache = config.RETRIEVAL_PASSAGE_INDEX_PATH.relative_to(paragraphs).as_posix()
    assert set(after) - set(before) == {cache}
    assert {key for key in before if before[key] != after[key]} == {content}


def test_a_project_with_no_ledger_is_left_byte_identical(client, project):
    freeze(project)
    before = tree_state(project)
    assert _get(client, LEDGER, {}).json()["view"] == "no_ledger"
    assert _get(client, SEARCH, {"q": "digital"}).status_code == 409
    assert tree_state(project) == before
    assert not config.LEDGER_PATH.exists()


def test_an_absent_citekey_changes_nothing(client, project):
    write((OVERVIEW,))
    freeze(project)
    before = tree_state(project)
    assert _get(client, LEDGER, {"citekey": FACTORY}).json()["row"] is None
    assert tree_state(project) == before
