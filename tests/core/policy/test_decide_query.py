import pytest

from chitragupta.core.policy import cards
from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, Scope

PY = "python -m chitragupta.draft query"
SCOPES = [READ, Scope("content/drafts/rag/survey.md")]
TO = "--draft content/drafts/rag/survey.md --heading Gaps --passages 1 2"
READS = [
    "run twins",
    "run twins --semantic --k 3",
    "run twins --prompt",
    "list",
    "list --find x",
    "show x",
    "show x --copy",
    f"send x {TO}",
]
ASKS = {139: "run twins --save", 142: "summary x", 143: "delete x", 145: f"send x {TO} --apply"}


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize("line", READS)
def test_an_agent_reads_without_a_card(layout, scope, line):
    assert decide(Command(f"{PY} {line}"), scope, layout).verdict == "allow"


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize("row", sorted(ASKS))
def test_a_write_asks_every_time_and_says_what_it_does(layout, scope, row):
    decision = decide(Command(f"{PY} {ASKS[row]}"), scope, layout)
    assert (decision.verdict, decision.reason, decision.grant) == ("ask", "every_time", None)
    assert decision.card == f"{cards.why('every_time')} {cards.ROW_NOTES[row]}"
