import json

import pytest

from chitragupta.core.draft import spec, unit
from chitragupta.webapp.agent import _signoff
from tests.conftest import run_python
from tests.webapp._papers import FACTORY, SYNC
from tests.webapp._tree import tree_state
from tests.webapp.authored import BOOK, HEADERS, UNIT_DRAFT, confirm, confirmed

SIGN = "/api/draft/spec/sign"
ACCEPT = "/api/draft/unit/accept"
MANY = "/api/draft/unit/accept-many"
UNIT = "ch-staleness"
PY = "python -m chitragupta.draft"


def _sign_line(by=None):
    return f"{PY} spec sign {BOOK}" + (f" --by {by}" if by else "")


@pytest.mark.parametrize("by", [None, "Ada"])
def test_the_sign_dialog_says_exactly_what_the_agents_card_says(project, client, by):
    body = {"book": BOOK, **({"by": by} if by else {})}
    found = confirm(client, SIGN, body).json()
    assert found["title"] == "Sign the outline?"
    assert found["text"] == _signoff.card(_sign_line(by), project)
    assert "YOU approved outline" in found["text"]


def test_the_accept_dialog_says_the_agents_card_and_offers_the_drafts_own_keys_unticked(
    project, client
):
    found = confirm(client, ACCEPT, {"book": BOOK, "unit": UNIT}).json()
    assert found["text"] == _signoff.card(f"{PY} unit accept {BOOK} {UNIT}", project)
    assert found["choices"] == [SYNC, FACTORY] or found["choices"] == [FACTORY, SYNC]
    assert found["details"] == ["No source is ticked."]
    chosen = confirm(client, ACCEPT, {"book": BOOK, "unit": UNIT, "sources": [SYNC]}).json()
    assert chosen["details"] == [f"Its sources: {SYNC}."]


def test_a_unit_with_no_draft_offers_no_source(project, client):
    (project / UNIT_DRAFT).unlink()
    assert confirm(client, ACCEPT, {"book": BOOK, "unit": UNIT}).json()["choices"] == []


def test_a_confirmed_sign_writes_what_the_cli_writes(project, client, tmp_path):
    answer = confirmed(client, SIGN, {"book": BOOK, "by": "Ada"})
    assert answer.status_code == 200, answer.text
    written = spec.signoff_path(project / BOOK).read_text("utf-8")
    assert "- signed by: Ada" in written
    ran = run_python(
        "-m", "chitragupta.draft", "spec", "sign", BOOK, "--by", "Ada", "--json", cwd=project
    )
    assert ran.returncode == 0, ran.stderr
    cli = json.loads(ran.stdout)
    assert {k: cli[k] for k in ("digest", "breakdown")} == {
        k: answer.json()["payload"][k] for k in ("digest", "breakdown")
    }
    assert spec.signoff_path(project / BOOK).read_text("utf-8") == written


def test_an_outline_edited_after_the_dialog_opened_is_409_and_signs_nothing(project, client):
    expect = confirm(client, SIGN, {"book": BOOK}).json()["expect"]
    path = spec.spec_path(project / BOOK)
    path.write_text(path.read_text("utf-8") + "\n", encoding="utf-8")
    before = tree_state(project)
    answer = client.post(SIGN, json={"book": BOOK, "expect": expect}, headers=HEADERS)
    assert answer.status_code == 409
    assert tree_state(project) == before


def test_a_confirmed_accept_records_the_ticked_sources(project, client):
    answer = confirmed(client, ACCEPT, {"book": BOOK, "unit": UNIT, "sources": [SYNC, FACTORY]})
    assert answer.status_code == 200, answer.text
    record = json.loads(unit.record_path(project / BOOK, UNIT).read_text("utf-8"))
    assert sorted(record["sources"]) == sorted([SYNC, FACTORY])


def test_an_accept_of_a_source_the_ledger_lacks_is_the_cores_refusal(project, client):
    answer = confirmed(
        client, ACCEPT, {"book": BOOK, "unit": UNIT, "sources": ["sample_absent_2020"]}
    )
    assert answer.status_code == 409
    assert "is not in the ledger" in answer.json()["refusal"]["message"]


def test_a_draft_edited_after_the_accept_dialog_opened_is_409(project, client):
    expect = confirm(client, ACCEPT, {"book": BOOK, "unit": UNIT}).json()["expect"]
    (project / UNIT_DRAFT).write_text("# Changed\n", encoding="utf-8")
    body = {"book": BOOK, "unit": UNIT, "expect": expect}
    assert client.post(ACCEPT, json=body, headers=HEADERS).status_code == 409


def test_the_bulk_dialog_names_each_unit_and_what_it_will_ground_it_in(project, client):
    confirmed(client, ACCEPT, {"book": BOOK, "unit": UNIT, "sources": [SYNC]})
    found = confirm(client, MANY, {"book": BOOK, "units": [UNIT, "ch-vocabulary"]}).json()
    assert found["title"] == "Accept 2 units?"
    assert "each on its own record" in found["text"]
    assert found["choices"] is None
    assert found["details"][:2] == [
        f"`{UNIT}`: accepted again with the grounding recorded before ({SYNC}).",
        "`ch-vocabulary`: accepted with no grounding papers.",
    ]


def test_a_confirmed_bulk_accept_records_each_unit_and_reports_a_refusal_per_unit(project, client):
    answer = confirmed(client, MANY, {"book": BOOK, "units": [UNIT, "ch-vocabulary"]})
    assert answer.status_code == 200, answer.text
    rows = answer.json()["payload"]["units"]
    assert [(row["unit"], row["accepted"]) for row in rows] == [
        (UNIT, True),
        ("ch-vocabulary", False),
    ]
    assert unit.record_path(project / BOOK, UNIT).is_file()
    assert not unit.record_path(project / BOOK, "ch-vocabulary").exists()
    assert unit.state(project / BOOK, UNIT) == "accepted"


def test_a_draft_edited_after_the_bulk_dialog_opened_is_409(project, client):
    expect = confirm(client, MANY, {"book": BOOK, "units": [UNIT]}).json()["expect"]
    (project / UNIT_DRAFT).write_text("# Changed\n", encoding="utf-8")
    body = {"book": BOOK, "units": [UNIT], "expect": expect}
    assert client.post(MANY, json=body, headers=HEADERS).status_code == 409


def test_a_bulk_accept_with_no_unit_is_422(project, client):
    assert confirm(client, MANY, {"book": BOOK, "units": []}).status_code == 422


@pytest.mark.parametrize("book", ["papers/x", "content/drafts", "content/drafts/../x"])
def test_a_body_that_names_no_book_is_422(project, client, book):
    assert confirm(client, SIGN, {"book": book}).status_code == 422
