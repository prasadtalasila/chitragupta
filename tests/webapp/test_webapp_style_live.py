import shutil
import threading

import pytest

from chitragupta.core.draft.style.spelling import words
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, SURVEY

LIVE = "/api/draft/style/live"


def _check(client, **body):
    return client.post(LIVE, json={"draft": SURVEY, "text": "teh", **body}, headers=HEADERS)


@pytest.mark.skipif(shutil.which("vale") is None, reason="vale is not installed")
def test_unsaved_text_is_checked_and_nothing_is_written(project, client):
    words.add_word("cosimulaton")
    before = tree_state(project)
    answer = _check(client, text="We recieve a cosimulaton.\n")
    assert answer.status_code == 200, answer.text
    assert answer.json()["draft"] == SURVEY
    assert [found["match"] for found in answer.json()["findings"]] == ["recieve"]
    assert tree_state(project) == before


@pytest.mark.parametrize("draft", ["content/dossiers/dt-overview/survey.md", "../outside.md"])
def test_a_draft_outside_the_drafts_is_refused(project, client, draft):
    assert _check(client, draft=draft).status_code in (400, 403, 422)


def test_text_over_the_bound_is_refused(project, client):
    assert _check(client, text="a" * 1_000_001).status_code in (413, 422)


@pytest.mark.skipif(shutil.which("vale") is None, reason="vale is not installed")
def test_a_typing_run_does_not_wait_for_the_core_thread(project, client):
    release = threading.Event()
    held = client.app.app.state.core.submit(release.wait, 60)
    try:
        assert _check(client).status_code == 200
        assert not held.done()
    finally:
        release.set()


@pytest.mark.skipif(shutil.which("vale") is None, reason="vale is not installed")
def test_a_suggestion_does_not_wait_for_the_core_thread(project, client):
    release = threading.Event()
    held = client.app.app.state.core.submit(release.wait, 60)
    try:
        answer = client.get(
            "/api/draft/style/suggest",
            params={"word": "recieve", "draft": SURVEY},
            headers=HEADERS,
        )
        assert "receive" in answer.json()["suggestions"], answer.text
        assert not held.done()
    finally:
        release.set()
