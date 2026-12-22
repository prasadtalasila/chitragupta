import dataclasses
import re

import pytest
from _parity_cases_carry import APPLIES, PLANS
from _parity_run import BASE, cli, compare, request, run
from test_parity_write import _changes, _restore, files

from chitragupta.core.policy import scope
from tests.webapp.conftest import AUTH

APART = re.compile(r"/(versions|carries|authorship)/.*")


@pytest.mark.parametrize("case", PLANS, ids=[case.label for case in PLANS])
def test_the_plan_route_answers_what_the_cli_dry_run_prints_and_writes_nothing(
    client, recorder, project, case
):
    before = files(project)
    assert run(client, recorder, case)["applied"] is False
    assert files(project) == before


def _filled(case, client):
    headers = {**AUTH, "Origin": BASE}
    answer = client.post(case.expect_from, json=dict(case.request), headers=headers)
    found = answer.json()
    body = {**case.request, "expect": found["expect"], "plan_digest": found["plan_digest"]}
    return dataclasses.replace(case, request=body, argv=(*case.argv, "--apply"))


def _split(changes):
    plain = {name: digest for name, digest in changes.items() if not APART.search(name)}
    return plain, sorted({APART.sub(r"/\1", name) for name in changes if APART.search(name)})


def _both(case, client, recorder, project, tmp_path):
    filled = _filled(case, client)
    start = tmp_path / "start"
    _restore(start, project)
    before = files(project)
    cli_side = cli(filled)
    cli_changes = _split(_changes(before, files(project)))
    _restore(project, start)
    recorder.taken()
    response = request(client, filled)
    changes = _split(_changes(before, files(project)))
    assert response.status_code == 200, response.text
    assert changes == cli_changes and changes[0] and changes[1], filled.label
    return filled, response, cli_side


@pytest.mark.parametrize("case", APPLIES, ids=[case.label for case in APPLIES])
def test_an_apply_from_the_webapp_writes_what_the_cli_apply_writes(
    client, recorder, project, tmp_path, case
):
    filled, response, cli_side = _both(case, client, recorder, project, tmp_path)
    calls = recorder.taken()
    compare(filled, 200, response.json(), cli_side, calls, scope.UNRESTRICTED)
