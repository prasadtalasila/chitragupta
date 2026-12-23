import dataclasses
import json
from types import SimpleNamespace

import pytest
from _parity_cases_query import DELETE, FILE, QUERY, SAVE, SEND, SHOW
from _parity_run import cli, compare, request
from test_parity_write import _changes, _restore, files

from chitragupta.core import config
from chitragupta.core.draft.query import build_query_run
from chitragupta.core.draft.query._summary import check_summary
from chitragupta.core.policy import scope
from tests._ledger_items import plant_sidecar
from tests.core.draft.query_kit import OVERVIEW, para, refs_of
from tests.webapp.conftest import AUTH

RECORDS = [para("digital twin state follows the asset", page=2), para("a twin", page=3)]


@pytest.fixture
def ran(project):
    plant_sidecar(OVERVIEW, RECORDS, docling=True)
    return build_query_run(QUERY, save=True)


def _filled(case, *argv, **body):
    return dataclasses.replace(
        case, request={**case.request, **body}, argv=(*case.argv[:3], *argv, *case.argv[3:])
    )


def _held():
    found = [json.loads(path.read_text("utf-8")) for path in config.QUERIES_DIR.iterdir()]
    return [{k: v for k, v in each.items() if k not in ("id", "saved_at")} for each in found]


def test_a_query_saved_from_the_page_is_the_one_the_cli_saves(client, project, ran):
    for path in config.QUERIES_DIR.iterdir():
        path.unlink()
    code, _ = cli(SAVE)
    by_cli = _held()
    for path in config.QUERIES_DIR.iterdir():
        path.unlink()
    response = request(client, _filled(SAVE, k=10, refs=refs_of(ran)))
    assert (code, response.status_code) == (0, 200), response.text
    assert _held() == by_cli and len(by_cli) == 1


def test_a_summary_filed_from_the_page_is_the_one_the_cli_files(client, project, ran, monkeypatch):
    text = f"Twins drift [@{OVERVIEW}]."
    given = [ref for ref in refs_of(ran)]
    code, by_cli = cli(_filled(dataclasses.replace(FILE, stdin=text), ran["saved"]))
    made = {
        "text": text,
        "written": by_cli["summary"]["written"],
        "harness": None,
        "model": None,
        "given": given,
        "check": check_summary(text, [p for x in ran["papers"] for p in x["passages"]]),
    }
    agent = SimpleNamespace(writing=lambda _id: False, summary=lambda _id: made)
    monkeypatch.setitem(client.app.app.state.sessions._tabs, "t1", agent)
    body = {"k": 10, "refs": given, "id": ran["saved"], "tab": "t1", "summary": "0" * 16}
    response = request(client, _filled(FILE, **body))
    monkeypatch.undo()
    assert (code, response.status_code) == (0, 200), response.text
    assert response.json()["summary"] == by_cli["summary"]


def test_a_saved_query_is_shown_as_the_cli_prints_it(client, recorder, ran):
    case = _filled(SHOW, ran["saved"], id=ran["saved"])
    cli_side = cli(case)
    recorder.taken()
    response = request(client, case)
    compare(case, response.status_code, response.json(), cli_side, recorder.taken())


def test_a_deleted_query_is_gone_as_the_cli_deletes_it(client, recorder, project, tmp_path, ran):
    case = _filled(DELETE, ran["saved"], id=ran["saved"])
    _restore(tmp_path / "start", project)
    cli_side = cli(case)
    after = files(project)
    _restore(project, tmp_path / "start")
    recorder.taken()
    response = request(client, case)
    calls = recorder.taken()
    compare(case, response.status_code, response.json(), cli_side, calls, scope.UNRESTRICTED)
    assert files(project) == after
    assert not list(config.QUERIES_DIR.iterdir())


@pytest.mark.parametrize("apply", [False, True])
def test_a_send_from_the_page_adds_the_lines_the_cli_adds(client, project, tmp_path, ran, apply):
    shown = [p for paper in ran["papers"] for p in paper["passages"] if p["pickable"]]
    numbers = [str(p["number"]) for p in shown]
    refs = [ref for ref in refs_of(ran) if ref["kind"] == "passage"]
    answer = client.get(
        "/api/draft/dossier/pick-targets", params={"draft": SEND.request["draft"]}, headers=AUTH
    )
    flags = ("--apply",) if apply else ()
    body = {"refs": refs, "expect": answer.json()["expect"], "apply": apply}
    case = dataclasses.replace(
        SEND,
        request={**SEND.request, **body},
        argv=(
            "draft",
            "query",
            "send",
            ran["saved"],
            *SEND.argv[3:],
            "--passages",
            *numbers,
            *flags,
        ),
    )
    _restore(tmp_path / "start", project)
    before = files(project)
    code, document = cli(case)
    by_cli = _changes(before, files(project))
    _restore(project, tmp_path / "start")
    response = request(client, case)
    found = response.json()
    assert (code, response.status_code) == (0, 200), response.text
    assert _changes(before, files(project)) == by_cli
    assert bool(by_cli) is apply
    assert {k: v for k, v in found.items() if k != "expect"} == {
        k: document[k] for k in found if k != "expect"
    }
    assert len(found["picks"]) == len(refs) > 0
