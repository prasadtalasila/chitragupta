import asyncio
import dataclasses
import os
import threading
from pathlib import Path

import httpx
import pytest
from _parity_cases_read import (
    CASES,
    CITATION_CASES,
    DOSSIER_CASES,
    DRAFTING_CASES,
    MISSING,
    NETWORK_STATE_CASES,
    SEARCH_DT,
)
from _parity_project import NETWORK_STATES, change_the_corpus, lock_held_elsewhere
from _parity_run import (
    BASE,
    WAIT,
    agree,
    app_for,
    cli,
    compare,
    fresh_clis,
    request,
    run,
)
from fastapi.testclient import TestClient

from chitragupta.core import config
from chitragupta.core.draft.dossier.archive import build_dossier_export
from chitragupta.core.policy import scope
from chitragupta.webapp import _spare
from chitragupta.webapp._routes.read_views import VIEWS
from tests.webapp.conftest import AUTH

WA1_ROWS = {4, 10, 13, 23, 29, 33, 42, 44, 50, 57, 58, 69}
DRAFTING_ROWS = {17, 19, 24, 26, 28, 35, 40, 45, 48, 54, 55, 107, 133, 153, 161, 164}
REVIEW_ROWS = {
    61,
    62,
    63,
    65,
    66,
    67,
    71,
    73,
    75,
    77,
    79,
    81,
    84,
    108,
    121,
    124,
    125,
    128,
    135,
    162,
}
PROJECT_ROWS = {5, 89, 92, 96, 163}
PAPER_ROWS = {104, 105, 165}
STYLE_ROWS = {99, 102, 110}
TOPIC_ROWS = {6}
CITATION_ROWS = {134}
QUERY_ROWS = {138, 140, 146}
PREFERENCE_ROWS = {149}
PROFILE_ROWS = {170, 171, 172, 176}
UNVIEWED = {
    "/api/paper",
    "/api/draft/dossier/pick-targets",
    "/api/draft/query/run",
    "/api/draft/query/list",
    "/api/draft/actions/list",
    "/api/draft/preferences/list",
}
PATH_FIELDS = {"draft", "drafts", "book", "baseline", "figure", "paths"}
ELSEWHERE = "content/drafts"


@pytest.mark.parametrize("case", CASES, ids=[case.label for case in CASES])
def test_each_read_route_answers_what_the_cli_prints(client, recorder, case):
    run(client, recorder, case)


def test_the_backups_in_the_project_folder_are_the_same_on_both_sides(client, recorder, project):
    survey, damaged = "dt-overview/survey", project / "drafts-damaged.tar.gz"
    whole = build_dossier_export([survey], out=str(project / "drafts-whole.tar.gz"))
    build_dossier_export([], out=str(project / "drafts-all.tar.gz"))
    damaged.write_bytes(b"x")
    unnamed = project / "drafts-\udcff.tar.gz"
    unnamed.write_bytes(b"x")
    os.utime(unnamed, (0, 0))
    os.utime(whole["archive"], (2, 2))
    os.utime(damaged, (1, 1))
    of_survey, every = (
        run(client, recorder, case)
        for case in CASES
        if case.row == 161 and MISSING not in case.argv
    )
    assert (of_survey["name"], every["name"]) == (survey, None)
    assert [entry["archive"] for entry in of_survey["backups"][:3]] == [
        "drafts-all.tar.gz",
        "drafts-whole.tar.gz",
        damaged.name,
    ]
    assert [entry["holds"] for entry in of_survey["backups"][1:]] == ["the draft", "", ""]
    assert of_survey["backups"][3]["problem"].startswith("Its file name")
    assert len(every["backups"]) == 4


def test_every_read_row_and_every_view_has_a_case():
    rows = WA1_ROWS | DRAFTING_ROWS | REVIEW_ROWS | PROJECT_ROWS | PAPER_ROWS | STYLE_ROWS
    rows = rows | TOPIC_ROWS | CITATION_ROWS | QUERY_ROWS | PREFERENCE_ROWS
    rows = rows | PROFILE_ROWS
    assert {case.row for case in CASES} == rows
    assert len({case.path for case in CASES}) == 71
    assert {case.path for case in CASES} - UNVIEWED == {view.path for view in VIEWS}


def test_the_gate_has_a_case_for_a_draft_and_one_for_a_book():
    gates = [case.request for case in CASES if case.row == 10]
    assert any("draft" in request for request in gates)
    assert any("book" in request for request in gates)


def _as_seen_from(directory, case):
    argv = [
        Path(os.path.relpath(word, directory)).as_posix() if word.startswith("content/") else word
        for word in case.argv
    ]
    return dataclasses.replace(case, argv=tuple(argv))


@pytest.mark.timeout(300)
def test_a_server_started_in_another_directory_resolves_every_path_against_the_root(
    project, recorder, tmp_path, monkeypatch
):
    monkeypatch.chdir(project / ELSEWHERE)
    with TestClient(app_for(tmp_path), base_url=BASE) as client:
        answers = [(case, request(client, case), recorder.taken()) for case in CASES]
    taking = [answer for answer in answers if PATH_FIELDS & set(answer[0].request)]
    for case, response, calls in taking:
        seen = _as_seen_from(ELSEWHERE, case)
        compare(seen, response.status_code, response.json(), cli(seen), calls)
    monkeypatch.chdir(project)
    for case, response, calls in answers:
        if not PATH_FIELDS & set(case.request):
            compare(case, response.status_code, response.json(), cli(case), calls)
    assert {case.row for case, _, _ in taking} >= {10, 13, 17, 23, 40, 42, 44, 45, 48, 67, 69}
    doctor = [calls for case, _, calls in answers if case.row == 89]
    assert [call.arguments["root"] for (call,) in doctor] == [config.PROJECT_ROOT]


def _held_to_the_end(recorder, count):
    calls = recorder.taken()
    assert len(calls) == count
    assert all(call.lane_ok for call in calls)
    assert {call.scope for call in calls} == {scope.READ}
    return calls


def _round(client, recorder, root, cases):
    answers = [request(client, case) for case in cases]
    _held_to_the_end(recorder, len(cases))
    for case, response, cli_side in zip(cases, answers, fresh_clis(root, cases), strict=True):
        agree(case, response.status_code, response.json(), cli_side)
    return [response.json() for response in answers]


def test_the_citation_cases_answer_as_a_fresh_cli_run_does(client, recorder, project):
    answers = [request(client, case).status_code for case in CITATION_CASES]
    assert answers == [case.status for case in CITATION_CASES]
    recorder.taken()
    _round(client, recorder, project, CITATION_CASES)


SAYS = {
    "no_network": lambda answer: answer["message"].startswith("No citation network yet."),
    "unusable_network": lambda answer: "is format version 2" in answer["refusal"]["message"],
    "older_bibliography": lambda answer: answer["stale"],
}


@pytest.mark.parametrize("case", NETWORK_STATE_CASES, ids=lambda case: case.setup)
def test_each_state_of_the_network_file_answers_as_the_cli(client, recorder, project, case):
    NETWORK_STATES[case.setup]()
    assert request(client, case).status_code == case.status
    assert SAYS[case.setup](run(client, recorder, case))
    _round(client, recorder, project, [case])


def test_each_call_with_an_unreadable_acronym_file_notes_it_as_each_cli_run_does(
    client, recorder, project
):
    (project / "content" / "acronyms.toml").write_text('DT = "digital twin\n', encoding="utf-8")
    twice = (SEARCH_DT, SEARCH_DT)
    for answer in _round(client, recorder, project, twice):
        assert sum("acronym file skipped" in note for note in answer["notes"]) == 1


async def _all_at_once(app, cases):
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url=BASE, headers=AUTH) as client:
        return await asyncio.gather(*(client.get(c.path, params=dict(c.request)) for c in cases))


@pytest.mark.timeout(300)
def test_every_case_sent_at_once_answers_as_the_cli_one_call_at_a_time(
    project, recorder, tmp_path, monkeypatch
):
    monkeypatch.setattr(_spare, "QUEUED", len(CASES))
    app = app_for(tmp_path)
    try:
        answers = asyncio.run(_all_at_once(app, CASES))
    finally:
        app.app.state.core.shutdown(wait=True)
    _held_to_the_end(recorder, len(CASES))
    assert recorder.most == 1
    for case, response, cli_side in zip(CASES, answers, fresh_clis(project, CASES), strict=True):
        agree(case, response.status_code, response.json(), cli_side)


async def _queued_behind_the_first(app, recorder, arrived, cases):
    started, release = recorder.held = (threading.Event(), threading.Event())
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url=BASE, headers=AUTH) as client:
        sent = [asyncio.create_task(client.get(cases[0].path, params=dict(cases[0].request)))]
        assert await asyncio.to_thread(started.wait, WAIT)
        for case in cases[1:]:
            sent.append(asyncio.create_task(client.get(case.path, params=dict(case.request))))
            while len(arrived) < len(sent):
                await asyncio.sleep(0.005)
        release.set()
        return await asyncio.gather(*sent)


def test_calls_queued_behind_a_held_call_run_in_arrival_order(
    project, recorder, tmp_path, monkeypatch
):
    app = app_for(tmp_path)
    core = app.app.state.core
    arrived = []
    submit = core.submit

    def submitted(fn, *args, **kwargs):
        arrived.append((args, kwargs))
        return submit(fn, *args, **kwargs)

    monkeypatch.setattr(core, "submit", submitted)
    queued = CASES[:12]
    try:
        answers = asyncio.run(_queued_behind_the_first(app, recorder, arrived, queued))
    finally:
        core.shutdown(wait=True)
    assert {response.status_code for response in answers} == {200, 400}
    calls = _held_to_the_end(recorder, len(queued))
    assert [call.raw for call in calls] == arrived


@pytest.mark.timeout(300)
def test_answers_follow_a_corpus_change_made_by_another_process(client, recorder, project):
    before = [request(client, case).json() for case in CASES]
    _held_to_the_end(recorder, len(CASES))
    change_the_corpus(project)
    after = _round(client, recorder, project, CASES)
    changed = {case.label for case, old, new in zip(CASES, before, after) if old != new}
    assert {"4: corpus ledger --list", "33: draft retrieve search synchronisation"} <= changed
    edited = project / "config.toml"
    edited.write_text(edited.read_text(encoding="utf-8") + "\n# edited\n", encoding="utf-8")
    refused = {request(client, case).json()["refusal"]["reason"] for case in CASES}
    assert refused == {"conflict"}
    assert recorder.taken() == []


@pytest.mark.timeout(300)
def test_reads_while_another_process_holds_the_pipeline_lock_answer_as_the_cli(
    client, recorder, project
):
    with lock_held_elsewhere(config.PIPELINE_LOCK_PATH):
        _round(client, recorder, project, CASES)


def test_reads_with_no_ledger_answer_as_the_cli(client, recorder, project):
    config.LEDGER_PATH.unlink()
    documents = [run(client, recorder, case) for case in (*DOSSIER_CASES, *DRAFTING_CASES)]
    reasons = {document["refusal"]["reason"] for document in documents if "refusal" in document}
    assert "no_ledger" in reasons
