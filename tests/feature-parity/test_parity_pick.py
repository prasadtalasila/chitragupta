import dataclasses

import pytest
from _parity_cases_pick import CASES
from _parity_run import cli, compare, request
from test_parity_write import _changes, _restore, files

from chitragupta.core.draft.paper_passages import paper_passages, passage_digest
from chitragupta.core.policy import scope
from tests._ledger_items import plant_sidecar
from tests.webapp.conftest import AUTH

RECORDS = [
    {"text": "Digital twins mirror a physical asset.", "label": "section_header", "page": 1},
    {
        "text": "A twin keeps its state in step with the asset it describes.",
        "label": "text",
        "page": 2,
    },
]


def _filled(case, client):
    passages = paper_passages(case.request["citekey"])["passages"]
    index = next(n for n, passage in enumerate(passages) if passage["quotable"])
    digest = passage_digest(passages[index]["text"])
    answer = client.get(case.expect_from, params={"draft": case.request["draft"]}, headers=AUTH)
    body = {**case.request, "passage": index, "digest": digest, "expect": answer.json()["expect"]}
    argv = (*case.argv, "--passage", str(index), "--digest", digest[:8], "--apply")
    return dataclasses.replace(case, request=body, argv=argv)


@pytest.mark.parametrize("case", CASES, ids=[case.label for case in CASES])
def test_a_pick_from_the_webapp_writes_what_the_cli_pick_writes(
    client, recorder, project, tmp_path, case
):
    plant_sidecar(case.request["citekey"], RECORDS, docling=True)
    filled = _filled(case, client)
    start = tmp_path / "start"
    _restore(start, project)
    before = files(project)
    cli_side = cli(filled)
    cli_changes = _changes(before, files(project))
    _restore(project, start)
    recorder.taken()
    response = request(client, filled)
    changes = _changes(before, files(project))
    compare(
        filled,
        response.status_code,
        response.json(),
        cli_side,
        recorder.taken(),
        scope.UNRESTRICTED,
    )
    assert response.status_code == 200
    assert changes == cli_changes and changes, filled.label
