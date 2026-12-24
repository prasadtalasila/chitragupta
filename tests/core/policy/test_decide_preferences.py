import pytest

from chitragupta.core.policy import cards
from chitragupta.core.policy.actions import Command, WriteFile
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, TERMINAL, Scope
from tests.core.policy.conftest import asks_every_time

PY = "python -m chitragupta.draft preferences"
SCOPES = [READ, Scope("content/drafts/rag/survey.md")]
ASKS = {150: "accept", 151: "decline", 152: "remove"}


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize("tail", ["", " --json"])
def test_an_agent_lists_them_without_a_card(layout, scope, tail):
    assert decide(Command(f"{PY} list{tail}"), scope, layout).verdict == "allow"


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize("row", sorted(ASKS))
def test_every_change_asks_every_time_and_says_what_it_does(layout, scope, row):
    asks_every_time(f"{PY} {ASKS[row]} p7adf710", row, scope, layout)
    assert cards.ROW_NOTES[row] == (
        "It changes what the style check reports and what the skills are told, in every draft of "
        "this project."
    )


@pytest.mark.parametrize("scope", [*SCOPES, TERMINAL], ids=["read", "draft", "terminal"])
@pytest.mark.parametrize(
    "path", ["content/style/preferences.json", "content/dossiers/rag/survey/style-fixed.md"]
)
def test_a_file_tool_may_not_write_the_file_or_its_evidence(layout, scope, path):
    decision = decide(WriteFile(path), scope, layout)
    assert (decision.verdict, decision.reason) == ("ask", "outside_scope")
