import pytest
from _parity_cases_preferences import CASES, REMOVE, VERY
from _parity_cases_read import PREFERENCES
from _parity_run import cli, compare, request, run

from chitragupta.core import config
from chitragupta.core.draft.preferences import build_preferences_accept
from chitragupta.core.policy import scope
from tests.core.draft._chosen import chose


@pytest.fixture(autouse=True)
def _dismissed_often(project):
    for draft in ("one", "two"):
        chose(draft, "proselint.Very", "very", 3)


def _start(case):
    config.PREFERENCES_PATH.unlink(missing_ok=True)
    if case is REMOVE:
        build_preferences_accept(VERY)


@pytest.mark.parametrize("case", CASES, ids=[case.label for case in CASES])
def test_each_answer_from_the_page_writes_what_the_cli_writes(client, recorder, case):
    _start(case)
    cli_side = cli(case)
    by_cli = config.PREFERENCES_PATH.read_text("utf-8")
    _start(case)
    recorder.taken()
    response = request(client, case)
    assert response.status_code == 200
    compare(
        case, response.status_code, response.json(), cli_side, recorder.taken(), scope.UNRESTRICTED
    )
    assert config.PREFERENCES_PATH.read_text("utf-8") == by_cli


def test_a_proposal_and_a_preference_are_listed_as_the_cli_lists_them(client, recorder):
    assert [row["id"] for row in run(client, recorder, PREFERENCES)["proposals"]] == [VERY]
    build_preferences_accept(VERY)
    assert [row["id"] for row in run(client, recorder, PREFERENCES)["preferences"]] == [VERY]
