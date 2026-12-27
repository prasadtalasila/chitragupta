from types import SimpleNamespace

import pytest

from chitragupta.core import config
from chitragupta.core.draft.dossier._outline_add import read_outline
from chitragupta.core.draft.query import (
    build_query_list,
    build_query_run,
    build_query_show,
    papers_of,
)
from chitragupta.webapp import _executor
from chitragupta.core.refusals import NotFound
from chitragupta.webapp._routes import _authored
from chitragupta.webapp._routes._authored import CHANGED as MOVED
from chitragupta.webapp._routes.query import JOB_RUNNING
from chitragupta.webapp.agent._session_kit import DraftBound
from chitragupta.webapp.agent._summary import GONE
from chitragupta.webapp.agent.routes import BOUND
from tests.core.draft.query_kit import refs_of
from tests.document_schemas import mismatch
from tests.webapp._papers import FACTORY, OVERVIEW, write_collections
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, SURVEY, SURVEY_DOSSIER
from tests.webapp.conftest import AUTH

RUN = "/api/draft/query/run"
STATE = "/api/draft/query/state"
LIST = "/api/draft/query/list"
SHOW = "/api/draft/query/show"
SAVE = "/api/draft/query/save"
COPY = "/api/draft/query/copy"
DELETE = "/api/draft/query/delete"
SEND = "/api/draft/query/send"
SUMMARISE = "/api/agent/summary"
QUERY = "digital twin simulation asset"
HEADING = "2. Keeping the twin true"
OUTLINE = f"{SURVEY_DOSSIER}/outline.md"
NO_ID = "20261223-x-0a1b2c"

pytestmark = pytest.mark.usefixtures("project")


def get(client, path, **params):
    return client.get(path, params=params, headers=AUTH)


def post(client, path, body):
    return client.post(path, json=body, headers=HEADERS)


@pytest.fixture
def found():
    ran = build_query_run(QUERY)
    assert any(p["pickable"] for paper in ran["papers"] for p in paper["passages"])
    return ran


def picks(found):
    return [
        {name: p[name] for name in ("citekey", "kind", "index", "digest")}
        for paper in found["papers"]
        for p in paper["passages"]
        if p["pickable"]
    ]


def saving(found, **changed):
    body = {"query": QUERY, "mode": "keyword", "k": 10, "refs": refs_of(found)}
    return {**body, **changed}


def test_a_keyword_run_is_the_builders_answer(client, found, monkeypatch):
    monkeypatch.setattr(client.app.app.state.searcher, "run", None)
    answer = get(client, RUN, q=QUERY)
    assert answer.status_code == 200, answer.text
    assert answer.json() == found
    assert mismatch(answer.json(), "draft query run") is None
    assert get(client, RUN, q=QUERY, k=1).json()["k"] == 1


def test_a_semantic_run_leaves_the_core_thread(client, found, monkeypatch):
    asked = []

    async def run(_request, kwargs):
        asked.append(kwargs)
        return found

    monkeypatch.setattr(_executor, "call", None)
    monkeypatch.setattr(client.app.app.state.searcher, "run", run)
    assert get(client, RUN, q=QUERY, semantic="true", k=3).json() == found
    (kwargs,) = asked
    assert (kwargs["query"], kwargs["semantic"], kwargs["k"]) == (QUERY, True, 3)


@pytest.mark.parametrize(
    "params", [{}, {"q": ""}, {"q": "x" * 513}, {"q": "a", "k": 0}, {"q": "a", "k": 51}]
)
def test_a_run_outside_its_bounds_is_422(client, params):
    assert get(client, RUN, **params).status_code == 422


@pytest.mark.parametrize("path, needs", [(RUN, "q"), (STATE, None), (LIST, None), (SHOW, "id")])
def test_an_undeclared_key_is_refused(client, path, needs):
    answer = get(client, path, save="true", **({needs: "x"} if needs else {}))
    assert answer.json() == {"detail": "`save` is not a parameter of this route."}


def test_the_state_says_why_semantic_search_is_off(client):
    found = get(client, STATE).json()
    assert found["available"] is False
    assert found["reason"].startswith("Semantic search ")
    assert mismatch(found, "api/query-state") is None


def test_the_state_gives_the_range_of_a_summarys_length(client):
    found = get(client, STATE).json()
    assert found["summary_words"] == {"min": 100, "max": 600, "step": 50, "default": 200}


def test_a_saved_query_is_listed_shown_and_deleted(client, found):
    saved = post(client, SAVE, saving(found))
    assert saved.status_code == 200, saved.text
    held = saved.json()
    assert held["papers"] == found["papers"]
    assert mismatch(held, "draft query show") is None
    assert get(client, LIST).json() == build_query_list()
    assert get(client, LIST, find="zymurgy").json()["queries"] == []
    assert get(client, SHOW, id=held["id"]).json() == build_query_show(held["id"])
    assert post(client, DELETE, {"id": held["id"]}).json()["id"] == held["id"]
    assert get(client, SHOW, id=held["id"]).status_code == 404


def test_a_collection_is_run_saved_and_copied(client):
    write_collections()
    ran = get(client, RUN, q=QUERY, collection="twins").json()
    assert ran == build_query_run(QUERY, collection="twins")
    assert ran["collection"] == {"slug": "twins", "name": "Digital Twins"}
    held = post(client, SAVE, saving(ran, collection="twins")).json()
    assert held["collection"] == ran["collection"]
    page = {"query": QUERY, "mode": "keyword", "collection": "twins", "refs": refs_of(ran)}
    assert "Keyword search in Digital Twins, " in post(client, COPY, page).json()["text"]
    assert post(client, SAVE, saving(ran, collection="nowhere")).status_code == 400
    assert post(client, COPY, {"id": held["id"], "collection": "twins"}).status_code == 422


def test_a_semantic_run_passes_the_collection_on(client, found, monkeypatch):
    asked = []

    async def run(_request, kwargs):
        asked.append(kwargs["collection"])
        return found

    monkeypatch.setattr(client.app.app.state.searcher, "run", run)
    get(client, RUN, q=QUERY, semantic="true", collection="twins")
    assert asked == ["twins"]


def test_saving_with_an_id_rewrites_that_query(client, found):
    first = post(client, SAVE, saving(found)).json()["id"]
    again = post(client, SAVE, saving(found, id=first, refs=refs_of(found)[:1]))
    assert again.json()["id"] == first
    assert len(again.json()["papers"]) == 1
    assert len(list(config.QUERIES_DIR.iterdir())) == 1


def test_saving_a_deleted_query_is_404_and_brings_nothing_back(client, found):
    assert post(client, SAVE, saving(found, id=NO_ID)).status_code == 404
    assert not config.QUERIES_DIR.exists()


SUMMARY = {
    "text": "Twins drift.",
    "written": "2026-12-23T10:00:00+01:00",
    "harness": "claude",
    "model": None,
    "given": [],
    "check": {"words": 2, "limit": 200, "too_long": False, "unknown": []},
}
WRITTEN, UNFINISHED = "0123456789abcdef", "fedcba9876543210"


class _Agent:
    def __init__(self):
        self.filed, self.asked = [], []

    def writing(self, id):
        return id == UNFINISHED

    def summary(self, id):
        if id != WRITTEN:
            raise NotFound(GONE)
        return SUMMARY

    def file_under(self, id, saved):
        self.filed.append((id, saved))

    async def summarise(self, *asked, collection, words):
        self.asked.append((*asked, collection, words))
        return WRITTEN


@pytest.fixture
def agent(client, monkeypatch):
    made = _Agent()
    monkeypatch.setitem(client.app.app.state.sessions._tabs, "t1", made)
    yield made
    monkeypatch.undo()


def test_save_and_copy_take_the_servers_own_summary(client, found, agent):
    held = post(client, SAVE, saving(found, tab="t1", summary=WRITTEN)).json()
    assert held["summary"] == SUMMARY
    assert agent.filed == []
    page = {"query": QUERY, "mode": "keyword", "refs": refs_of(found)}
    text = post(client, COPY, {**page, "tab": "t1", "summary": WRITTEN}).json()["text"]
    assert "Summary written by the agent\nTwins drift." in text


def test_a_query_saved_while_its_summary_is_written_is_named_to_the_session(client, found, agent):
    held = post(client, SAVE, saving(found, tab="t1", summary=UNFINISHED)).json()
    assert held["summary"] is None
    assert agent.filed == [(UNFINISHED, held["id"])]


@pytest.mark.parametrize("path", [SAVE, COPY])
def test_a_summary_the_server_does_not_hold_is_refused(client, found, agent, path):
    body = saving(found, tab="t1", summary="0" * 16)
    if path == COPY:
        del body["k"]
    answer = post(client, path, body)
    assert answer.status_code == 404
    assert answer.json()["refusal"]["message"] == GONE
    assert not config.QUERIES_DIR.exists()
    assert post(client, path, {**body, "tab": "t2"}).status_code == 404


def asking(found, **changed):
    refs = refs_of(found)
    return {"tab": "t1", "query": QUERY, "mode": "keyword", "refs": refs, **changed}


def test_a_summary_is_asked_for_with_the_papers_own_text(client, found, agent):
    body = asking(found, saved=NO_ID, collection="twins", model="m", effort="low")
    answer = post(client, SUMMARISE, body)
    assert (answer.status_code, answer.json()) == (202, {"id": WRITTEN})
    assert mismatch(answer.json(), "api/agent-summary") is None
    ((query, mode, shown, choice, saved, collection, words),) = agent.asked
    assert words == 200
    assert (query, mode, saved, collection) == (QUERY, "keyword", NO_ID, "twins")
    assert shown == [p for paper in found["papers"] for p in paper["passages"]]
    assert choice == {"model": "m", "effort": "low"}


@pytest.mark.parametrize(
    "changed, status",
    [
        ({"tab": "t2"}, 404),
        ({"refs": []}, 422),
        ({"text": "mine"}, 422),
        ({"saved": ""}, 422),
        ({"words": 99}, 422),
        ({"words": 601}, 422),
    ],
)
def test_a_summary_that_cannot_be_asked_for_is_refused(client, found, agent, changed, status):
    assert post(client, SUMMARISE, asking(found, **changed)).status_code == status
    assert agent.asked == []


def test_a_summary_is_asked_for_at_the_chosen_length(client, found, agent):
    assert post(client, SUMMARISE, asking(found, words=450)).status_code == 202
    assert agent.asked[0][-1] == 450


def test_a_changed_paper_is_not_summarised(client, found, agent):
    refs = [{**refs_of(found)[0], "digest": "0" * 64}]
    assert post(client, SUMMARISE, asking(found, refs=refs)).status_code == 409
    assert agent.asked == []


def test_a_conversation_handed_a_draft_is_refused_with_what_to_do(client, found, agent):
    async def bound(*_asked, **_more):
        raise DraftBound

    agent.summarise = bound
    answer = post(client, SUMMARISE, asking(found))
    assert (answer.status_code, answer.json()) == (409, {"detail": BOUND})


def test_copy_of_the_page_builds_the_text_from_the_papers(client, found):
    refs = refs_of(found)[:1]
    answer = post(client, COPY, {"query": QUERY, "mode": "keyword", "refs": refs})
    text = answer.json()["text"]
    assert text.startswith(f"Query: {QUERY}\nKeyword search, ")
    assert papers_of(QUERY, refs)[0]["title"] in text
    assert mismatch(answer.json(), "api/query-copied") is None


def test_copy_of_a_saved_query_is_its_stored_text(client, found, project):
    held = post(client, SAVE, saving(found)).json()["id"]
    for folder in (config.PARSED_DIR, config.DOCLING_DIR):
        for path in folder.glob("*.passages.json"):
            path.write_text("[]", encoding="utf-8")
    answer = post(client, COPY, {"id": held})
    assert answer.json()["text"] == build_query_show(held, copy=True)["copied"]


@pytest.mark.parametrize("body", [{}, {"query": QUERY}, {"id": NO_ID, "query": QUERY}])
def test_copy_takes_an_id_or_a_whole_page(client, body):
    assert post(client, COPY, body).status_code == 422


def expect(client, draft=SURVEY):
    answer = get(client, "/api/draft/dossier/pick-targets", draft=draft)
    return answer.json()["expect"]


def send(client, refs, **changed):
    body = {
        "query": QUERY,
        "refs": refs,
        "draft": SURVEY,
        "heading": HEADING,
        "expect": expect(client),
        "apply": True,
        **changed,
    }
    return post(client, SEND, body)


def test_send_shows_the_lines_then_writes_them_and_gives_the_next_expect(client, found, project):
    refs = picks(found)[:2]
    before = tree_state(project)
    shown = send(client, refs, apply=False).json()
    assert tree_state(project) == before
    assert shown["queries"] == [f"- {QUERY}"]
    assert len(shown["picks"]) == len(refs)
    assert (shown["applied"], shown["expect"]) == (False, expect(client))
    applied = send(client, refs, expect=shown["expect"])
    assert applied.status_code == 200, applied.text
    assert applied.json()["picks"] == shown["picks"]
    assert applied.json()["expect"] == expect(client) != shown["expect"]
    assert mismatch(applied.json(), "api/query-sent") is None
    text = read_outline(project / OUTLINE)
    assert all(line in text for line in [*shown["queries"], *shown["picks"]])


def test_send_with_no_passages_sends_the_query_alone(client, project):
    found = send(client, []).json()
    assert (found["queries"], found["picks"]) == ([f"- {QUERY}"], [])


@pytest.mark.parametrize("apply", [True, False])
def test_a_wrong_expect_is_409_and_writes_nothing(client, project, apply):
    before = tree_state(project)
    answer = send(client, [], expect="0" * 64, apply=apply)
    assert (answer.status_code, answer.json()["refusal"]["message"]) == (409, MOVED)
    assert tree_state(project) == before


def test_a_paper_parsed_again_is_409_and_writes_nothing(client, found, project):
    ref = {**picks(found)[0], "digest": "0" * 64}
    before = tree_state(project)
    for answer in (send(client, [ref]), post(client, SAVE, saving(found, refs=[ref]))):
        assert answer.status_code == 409
        assert "text changed since" in answer.json()["refusal"]["message"]
    assert tree_state(project) == before


def test_a_window_cannot_be_sent(client):
    ran = build_query_run("factory shadow")
    window = next(
        ref for ref in refs_of(ran) if ref["citekey"] == FACTORY and ref["kind"] == "window"
    )
    assert send(client, [window], query="factory shadow").status_code == 400


class _Session:
    def __init__(self, working):
        self.working, self.rolling = working, False


@pytest.mark.parametrize("running, status", [(True, 409), (False, 200)])
def test_send_waits_for_the_agent_that_holds_the_draft(
    client, monkeypatch, project, running, status
):
    sessions = client.app.app.state.sessions
    monkeypatch.setattr(sessions, "bound_to", lambda _draft: [_Session(running)])
    assert send(client, [], apply=False).status_code == 200
    answer = send(client, [])
    assert answer.status_code == status
    if running:
        assert answer.json()["refusal"]["message"] == _authored.WRITING
        assert not (project / OUTLINE).exists()


@pytest.mark.parametrize("draft", ["content/dossiers/x.md", "../x.md", "content/drafts/x.csv"])
def test_a_draft_outside_the_drafts_is_refused(client, draft):
    assert send(client, [], draft=draft).status_code == 422


def test_a_draft_linked_outside_is_refused(client, project, tmp_path_factory):
    outside = tmp_path_factory.mktemp("outside")
    (project / "content/drafts/out").symlink_to(outside, target_is_directory=True)
    assert send(client, [], draft="content/drafts/out/x.md").status_code == 403


def test_a_passage_text_in_a_body_is_422(client, found):
    refs = [{**refs_of(found)[0], "text": "mine"}]
    for path, body in (
        (SAVE, saving(found, refs=refs)),
        (COPY, {"query": QUERY, "mode": "keyword", "refs": refs}),
    ):
        assert post(client, path, body).status_code == 422
    assert send(client, refs).status_code == 422


def test_more_than_300_references_is_422(client, found):
    refs = refs_of(found)[:1] * 301
    assert post(client, SAVE, saving(found, refs=refs)).status_code == 422


@pytest.mark.parametrize("path", [RUN, STATE, LIST, SHOW])
def test_a_read_needs_the_token(client, path):
    assert client.get(path).status_code == 401


@pytest.mark.parametrize("path", [SAVE, COPY, DELETE, SEND, SUMMARISE])
def test_a_write_needs_the_token(client, path):
    origin = {"Origin": HEADERS["Origin"]}
    assert client.post(path, json={}, headers=origin).status_code == 401


def test_the_kit_papers_have_numbered_passages(found):
    assert OVERVIEW in {paper["citekey"] for paper in found["papers"]}


@pytest.mark.parametrize("state, status", [("running", 409), ("cancelling", 409), ("ended", 200)])
def test_semantic_search_waits_for_a_sync_or_enrich(client, found, monkeypatch, state, status):
    async def run(_request, _kwargs):
        return found

    monkeypatch.setattr(client.app.app.state.searcher, "run", run)
    monkeypatch.setitem(client.app.app.state.jobs.slots, "sync", SimpleNamespace(state=state))
    answer = get(client, RUN, q=QUERY, semantic="true")
    monkeypatch.undo()
    assert answer.status_code == status
    if status == 409:
        assert answer.json()["refusal"]["message"] == JOB_RUNNING
