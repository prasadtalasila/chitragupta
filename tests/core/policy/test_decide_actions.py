import pytest

from chitragupta.core.policy import cards
from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, Scope

PY = "python -m chitragupta.draft actions"
SCOPES = [READ, Scope("content/drafts/rag/survey.md")]
ASKS = {147: 'save Mine --instruction "Say it plainly."', 148: "delete Mine"}


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
def test_an_agent_lists_the_actions_without_a_card(layout, scope):
    assert decide(Command(f"{PY} list"), scope, layout).verdict == "allow"
    assert decide(Command(f"{PY} list --json"), scope, layout).verdict == "allow"


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize("row", sorted(ASKS))
def test_a_save_and_a_delete_ask_every_time_and_say_what_they_do(layout, scope, row):
    decision = decide(Command(f"{PY} {ASKS[row]}"), scope, layout)
    assert (decision.verdict, decision.reason, decision.grant) == ("ask", "every_time", None)
    assert decision.card == f"{cards.why('every_time')} {cards.ROW_NOTES[row]}"
