import pytest

from chitragupta.core.draft.dossier import dossier_dir, recorded_genre
from chitragupta.core.draft.scope_md import recorded_card
from chitragupta.webapp._guards import MAX_BODY
from chitragupta.webapp._routes._reads import MAX_ITEMS
from chitragupta.webapp._routes.style_authored import MAX_NOTE
from tests.webapp._papers import OVERVIEW, SYNC
from tests.webapp.authored import HEADERS, SURVEY, TUTORIAL, confirm, confirmed

NEW = "content/drafts/dt-overview/created.md"
INIT = "/api/draft/dossier/init/draft"
FIGURES = "/api/draft/dossier/figure-conventions"
SECTIONS = [
    {"heading": "Scope", "brief": "Say what is covered.", "claims": [], "queries": ["twin scope"]}
]


def test_init_draft_route_asks_then_creates(project, client):
    body = {
        "draft": NEW,
        "genre": "survey",
        "title": "A New Survey",
        "topic": "twins",
        "scope": {"reader": "Engineers", "key_terms": ["twin"], "objections": [["a", "b"]]},
        "sections": SECTIONS,
        "figure_conventions": True,
    }
    said = confirm(client, INIT, body)
    assert said.status_code == 200, said.text
    assert said.json()["title"] == "Create the draft?"
    assert NEW in said.json()["text"]
    assert "figure conventions" in said.json()["text"]
    assert not (project / NEW).exists()
    answer = confirmed(client, INIT, body)
    assert answer.status_code == 200, answer.text
    assert (project / NEW).is_file()
    assert recorded_genre(dossier_dir(project / NEW)) == "survey"


def test_init_draft_route_says_a_learnt_style(project, client):
    body = {
        "draft": NEW,
        "genre": "survey",
        "title": "Styled",
        "style_from": f"{OVERVIEW},{SYNC}",
    }
    said = confirm(client, INIT, body)
    assert "with a learnt style" in said.json()["text"]


@pytest.mark.parametrize(
    "spec",
    [["sample_missing_2020", "sample_missing_2021"], "sample_missing_2020,sample_missing_2021"],
)
def test_init_draft_route_takes_several_style_sources(project, client, spec):
    body = {"draft": NEW, "genre": "survey", "title": "Styled", "style_from": spec}
    answer = confirmed(client, INIT, body)
    assert 400 <= answer.status_code < 500, answer.text
    message = answer.json()["refusal"]["message"]
    assert "sample_missing_2020, sample_missing_2021 are not in the ledger" in message
    assert not (project / NEW).exists()


def test_init_draft_route_refusal_writes_nothing(project, client):
    body = {"draft": SURVEY, "genre": "survey", "title": "Again"}
    before = (project / SURVEY).read_bytes()
    said = confirm(client, INIT, body)
    assert said.status_code == 200, said.text
    answer = client.post(INIT, json={**body, "expect": said.json()["expect"]}, headers=HEADERS)
    assert answer.status_code >= 400
    assert (project / SURVEY).read_bytes() == before


def test_init_draft_route_rejects_unknown_key(project, client):
    body = {
        "draft": NEW,
        "genre": "survey",
        "title": "Styled",
        "style_from": "nokey-0000",
    }
    answer = confirmed(client, INIT, body)
    assert 400 <= answer.status_code < 500
    assert answer.json()["refusal"]["message"]
    assert not (project / NEW).exists()


def test_figure_conventions_route_switches_on(project, client):
    body = {"draft": SURVEY}
    said = confirm(client, FIGURES, body)
    assert said.status_code == 200, said.text
    assert said.json()["title"] == "Switch on figure conventions?"
    answer = confirmed(client, FIGURES, body)
    assert answer.status_code == 200, answer.text
    assert answer.json()["payload"]["verb"] == "draft dossier init"


def test_figure_conventions_route_refuses_tutorial(project, client):
    answer = confirmed(client, FIGURES, {"draft": TUTORIAL})
    assert 400 <= answer.status_code < 500, answer.text


def test_figure_conventions_route_refuses_a_draft_with_no_dossier(project, client):
    (project / NEW).write_text("# Bare\n\n## One\n\ntext\n", encoding="utf-8")
    body = {"draft": NEW}
    said = confirm(client, FIGURES, body)
    assert 400 <= said.status_code < 500, said.text
    assert "no recorded genre" in said.text


def test_init_draft_route_refuses_a_malformed_language(project, client):
    body = {"draft": NEW, "genre": "survey", "title": "T", "scope": {"language": "British English"}}
    answer = confirmed(client, INIT, body)
    assert 400 <= answer.status_code < 500, answer.text
    assert "BCP-47" in answer.json()["refusal"]["message"]
    assert not (project / NEW).exists()


def test_init_draft_route_records_the_card_it_was_given(project, client):
    body = {"draft": NEW, "genre": "survey", "title": "T", "scope": {"card": "ece-me"}}
    answer = confirmed(client, INIT, body)
    assert answer.status_code == 200, answer.text
    assert recorded_card(dossier_dir(project / NEW)) == "ece-me"


def test_init_draft_route_refuses_a_card_that_is_not_there(project, client):
    body = {"draft": NEW, "genre": "survey", "title": "T", "scope": {"card": "gone"}}
    answer = confirmed(client, INIT, body)
    assert answer.status_code == 422, answer.text
    assert "no card named `gone`" in answer.json()["refusal"]["message"]
    assert not (project / NEW).exists()


def test_init_draft_route_refuses_a_scope_text_with_a_heading(project, client):
    body = {"draft": NEW, "genre": "survey", "title": "T", "scope": {"covers": "a\n## b"}}
    answer = confirmed(client, INIT, body)
    assert 400 <= answer.status_code < 500, answer.text
    assert "covers" in answer.json()["refusal"]["message"]
    assert not (project / NEW).exists()


def test_init_draft_route_refuses_an_over_long_field(project, client):
    body = {
        "draft": NEW,
        "genre": "survey",
        "title": "T",
        "scope": {"reader": "r" * (MAX_NOTE + 1)},
    }
    assert len(str(body).encode()) < MAX_BODY
    said = confirm(client, INIT, body)
    assert said.status_code == 422, said.text
    assert not (project / NEW).exists()


def test_init_draft_route_refuses_too_many_key_terms(project, client):
    body = {
        "draft": NEW,
        "genre": "survey",
        "title": "T",
        "scope": {"key_terms": [f"term {index}" for index in range(MAX_ITEMS + 1)]},
    }
    assert len(str(body).encode()) < MAX_BODY
    said = confirm(client, INIT, body)
    assert said.status_code == 422, said.text
    assert not (project / NEW).exists()


def test_init_draft_route_refuses_too_many_sections(project, client):
    sections = [{"heading": f"Part {index}"} for index in range(MAX_ITEMS + 1)]
    body = {"draft": NEW, "genre": "survey", "title": "T", "sections": sections}
    assert len(str(body).encode()) < MAX_BODY
    said = confirm(client, INIT, body)
    assert said.status_code == 422, said.text
    assert not (project / NEW).exists()


def test_init_draft_route_treats_an_empty_language_as_absent(project, client):
    body = {"draft": NEW, "genre": "survey", "title": "T", "scope": {"language": ""}}
    answer = confirmed(client, INIT, body)
    assert answer.status_code == 200, answer.text
    assert (project / NEW).is_file()
