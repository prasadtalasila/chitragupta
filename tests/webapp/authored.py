import json
from urllib.parse import quote

from chitragupta.webapp._routes import _authored
from tests.webapp.conftest import AUTH, PORT

BASE = f"http://127.0.0.1:{PORT}"
HEADERS = {**AUTH, "Origin": BASE}
SURVEY = "content/drafts/dt-overview/survey.md"
TUTORIAL = "content/drafts/dt-overview/staleness-tutorial.md"
TRUST = "content/drafts/dt-overview/trust-chapter.tex"
BOOK = "content/drafts/twin-basics"
UNIT_DRAFT = "content/drafts/twin-basics/ch-staleness.md"
SURVEY_DOSSIER = "content/dossiers/dt-overview/survey"


def confirm(client, route, body):
    return client.post("/api/confirm", json={"route": route, "body": body}, headers=HEADERS)


def confirm_as_text(client, route, body):
    sent = json.dumps({"route": route, "body": body})
    return client.post(
        "/api/confirm", content=sent, headers={**HEADERS, "Content-Type": "application/json"}
    )


def query_for(*pairs):
    return "&".join(f"{key}={quote(value, errors='surrogatepass')}" for key, value in pairs)


def confirmed(client, route, body):
    answer = confirm(client, route, body)
    assert answer.status_code == 200, answer.text
    return client.post(route, json={**body, "expect": answer.json()["expect"]}, headers=HEADERS)


class _Session:
    def __init__(self, working):
        self.working, self.rolling = working, False


def check_bound_save(client, monkeypatch, running, status, save):
    sessions = client.app.app.state.sessions
    monkeypatch.setattr(
        sessions, "bound_to", lambda draft: [_Session(running)] if draft == SURVEY else []
    )
    answer = save()
    assert answer.status_code == status
    if running:
        assert answer.json()["refusal"]["message"] == _authored.WRITING
    else:
        assert answer.json()["agent_bound"] is True
