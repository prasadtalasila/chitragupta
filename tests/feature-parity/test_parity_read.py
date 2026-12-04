import pytest
from _parity_cases_read import CASES
from _parity_run import BASE, app_for, cli, compare, request, run
from fastapi.testclient import TestClient

WA1_ROWS = {4, 10, 13, 23, 29, 33, 42, 44, 50, 57, 58, 69}
PATHLESS = [case for case in CASES if not {"draft", "book"} & set(case.request)]


@pytest.mark.parametrize("case", CASES, ids=[case.label for case in CASES])
def test_each_read_route_answers_what_the_cli_prints(client, recorder, case):
    run(client, recorder, case)


def test_every_wa1_read_row_has_a_case():
    assert {case.row for case in CASES} == WA1_ROWS


def test_the_gate_has_a_case_for_a_draft_and_one_for_a_book():
    gates = [case.request for case in CASES if case.row == 10]
    assert any("draft" in request for request in gates)
    assert any("book" in request for request in gates)


def test_a_server_started_in_another_directory_answers_as_the_cli_from_the_root(
    project, recorder, tmp_path, monkeypatch
):
    monkeypatch.chdir(project / "content" / "drafts")
    with TestClient(app_for(tmp_path), base_url=BASE) as client:
        answers = [(case, request(client, case), recorder.taken()) for case in PATHLESS]
    monkeypatch.chdir(project)
    for case, response, calls in answers:
        compare(case, response.status_code, response.json(), cli(case), calls)
    assert {case.row for case in PATHLESS} == {4, 13, 29, 33, 44, 57, 58}
