import pytest

from chitragupta.core.policy import cards, rows
from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, TERMINAL, Scope

PY = "python -m chitragupta"
BOUND = "content/drafts/rag/survey.md"
OTHER = "content/drafts/agents/chapter.md"
PICK = "--heading Gaps --citekey sample_dt_sync_2023 --passage 1 --digest 0123abcd"


def _decided(layout, line, scope):
    return decide(Command(line), scope, layout)


def test_a_pick_without_apply_is_row_105_and_with_it_row_106():
    (targets,) = rows.matching("draft dossier pick", {"apply": False})
    assert (targets.number, targets.tier, targets.read) == (105, 1, True)
    picked = rows.matching("draft dossier pick", {"apply": True})
    assert [row.number for row in picked] == [105, 106]
    row = picked[1]
    assert (row.tier, row.draft, row.every_time, row.refused) == (4, False, True, False)


@pytest.mark.parametrize("scope", [READ, Scope(BOUND), TERMINAL], ids=["read", "draft", "terminal"])
def test_listing_targets_or_previewing_a_pick_runs_without_a_card(layout, scope):
    for line in (f"{PY}.draft dossier pick {BOUND}", f"{PY}.draft dossier pick {BOUND} {PICK}"):
        assert _decided(layout, line, scope).verdict == "allow"


@pytest.mark.parametrize(
    "scope", [READ, Scope(BOUND), Scope(OTHER)], ids=["read", "bound", "other"]
)
def test_every_pick_asks_and_no_answer_covers_the_next(layout, scope):
    decision = _decided(layout, f"{PY}.draft dossier pick {BOUND} {PICK} --apply", scope)
    assert (decision.verdict, decision.reason, decision.grant) == ("ask", "every_time", None)
    assert decision.row == 106


def test_the_picks_card_says_it_is_refused_where_no_outline_exists(layout):
    decision = _decided(layout, f"{PY}.draft dossier pick {BOUND} {PICK} --apply", Scope(BOUND))
    assert decision.card == f"{cards.why('every_time')} {cards.ROW_NOTES[106]}"
    assert "no outline" in cards.ROW_NOTES[106]


def test_a_row_with_no_note_keeps_its_card():
    assert set(cards.ROW_NOTES) == {106, 139, 142, 143, 145, 147, 148, 150, 151, 152}
