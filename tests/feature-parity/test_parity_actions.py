import pytest
from _parity_cases_actions import CASES, DELETE
from _parity_run import cli, compare, request

from chitragupta.core import config
from chitragupta.core.draft.actions import build_actions_save
from chitragupta.core.policy import scope


def _kept():
    return config.ACTIONS_PATH.read_text("utf-8") if config.ACTIONS_PATH.exists() else None


def _start(case):
    config.ACTIONS_PATH.unlink(missing_ok=True)
    if case is DELETE:
        build_actions_save(case.request["name"], instruction="Use plain words.")


@pytest.mark.parametrize("case", CASES, ids=[case.label for case in CASES])
def test_a_save_and_a_delete_from_the_page_write_what_the_cli_writes(client, recorder, case):
    _start(case)
    cli_side = cli(case)
    by_cli = _kept()
    _start(case)
    recorder.taken()
    response = request(client, case)
    compare(
        case, response.status_code, response.json(), cli_side, recorder.taken(), scope.UNRESTRICTED
    )
    assert _kept() == by_cli
