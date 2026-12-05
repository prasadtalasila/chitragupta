import asyncio

import pytest

from chitragupta.webapp.agent import _signoff
from tests.webapp.agent.agent_app import (
    TAB,
    answer,
    bash,
    kinds,
    opened,
    prompt,
    served,
    steps,
    turn_end,
)
from tests.webapp.agent.bound_app import PASSING, bound_agent, choose

BOOK = "content/drafts/twin-basics"
SIGN = f"python -m chitragupta.draft spec sign {BOOK} --by Ada"
SKELETON = f"python -m chitragupta.draft dossier skeleton {PASSING}"
SIGNOFF = "content/specs/twin-basics/signoff.md"
OUTLINE = "content/dossiers/twin-basics/ch-staleness/outline.md"
GRANTS = {
    ("line", SIGN),
    ("command", *SIGN.split()),
    ("line", SKELETON),
    ("command", *SKELETON.split()),
}


@pytest.fixture
def bound(isolated_config, tmp_path, app_dir, monkeypatch):
    return bound_agent(tmp_path, app_dir, monkeypatch)


async def _signed(bound, verdicts):
    async with served(bound) as client, opened(client) as stream:
        await stream.next()
        await choose(client, PASSING)
        await stream.kind("gate")
        bound.sessions.session(TAB).grants.update(GRANTS)
        replies, cards, after = [], [], []
        for verdict in verdicts:
            await prompt(client, steps(bash(SIGN, run=1)))
            card = await stream.kind("approval")
            cards.append(card)
            replies.append((await answer(client, card["request"], "conversation")).status_code)
            replies.append((await answer(client, card["request"], verdict)).status_code)
            await stream.until(turn_end)
            after.append((bound.root / SIGNOFF).exists())
    return cards, replies, after


def test_a_sign_off_asks_with_the_card_whatever_grant_is_held_and_only_once_records_it(bound):
    (bound.root / SIGNOFF).unlink()
    cards, replies, after = asyncio.run(_signed(bound, ["deny", "once"]))
    for card in cards:
        assert (card["reason"], card["answers"]) == ("sign_off", ["once", "deny"])
        assert card["card"] == _signoff.card(SIGN, bound.root)
    assert replies == [422, 200, 422, 200]
    assert after == [False, True]


async def _refused(bound):
    async with served(bound) as client, opened(client) as stream:
        await stream.next()
        await choose(client, PASSING)
        await stream.kind("gate")
        bound.sessions.session(TAB).grants.update(GRANTS)
        await prompt(client, steps(bash(SKELETON, run=1)))
        return await stream.until(turn_end)


def test_the_outline_generator_is_refused_by_policy_with_no_card_whatever_is_held(bound):
    events = asyncio.run(_refused(bound))
    assert "approval" not in kinds(events)
    refused = [event for event in events if event["kind"] == "refusal"]
    assert [(event["by"], event["reason"]) for event in refused] == [("policy", "always_denied")]
    assert not (bound.root / OUTLINE).exists()


async def _written(bound):
    write = {"tool": "Write", "input": {"file_path": OUTLINE, "content": "# Mine\n"}, "apply": True}
    async with served(bound) as client, opened(client) as stream:
        await stream.next()
        await choose(client, PASSING)
        await stream.kind("gate")
        await prompt(client, steps(write))
        card = await stream.kind("approval")
        exists = (bound.root / OUTLINE).exists()
        await answer(client, card["request"], "deny")
        await stream.until(turn_end)
    return card, exists


def test_a_file_tool_write_to_the_bound_drafts_outline_asks_and_writes_nothing_first(bound):
    card, exists = asyncio.run(_written(bound))
    assert card["reason"] == "outside_scope"
    assert exists is False
    assert not (bound.root / OUTLINE).exists()
