import asyncio

import pytest

from tests.webapp._tree import tree_state
from tests.webapp.agent.agent_app import TAB, bash, kinds, opened, prompt, served, steps, turn_end
from tests.webapp.agent.bound_app import PASSING, bound_agent, choose

LINES = (
    "python -m chitragupta.corpus sync --remove-stale",
    "python -m chitragupta.enrich --stages seed-topics",
)
GRANTS = {("line", line) for line in LINES} | {("command", *line.split()) for line in LINES}


VERSIONS = "dossiers/twin-basics/ch-staleness/versions"
AUTHORSHIP = "dossiers/twin-basics/ch-staleness/authorship"


def _corpus(root):
    content = tree_state(root / "content", exclude=(VERSIONS, AUTHORSHIP), parent_of=(VERSIONS,))
    return content, tree_state(root / "papers")


@pytest.fixture
def bound(isolated_config, tmp_path, app_dir, monkeypatch):
    return bound_agent(tmp_path, app_dir, monkeypatch)


async def _asked(bound, draft):
    async with served(bound) as client, opened(client) as stream:
        await stream.next()
        if draft is not None:
            await choose(client, draft)
            await stream.kind("gate")
        before = _corpus(bound.root)
        bound.sessions.session(TAB).grants.update(GRANTS)
        await prompt(client, steps(*(bash(line, run=1) for line in LINES)))
        events = await stream.until(turn_end)
        refused = [event for event in events if event["kind"] == "refusal"]
        late = await client.post(
            "/api/agent/approval",
            json={"tab": TAB, "request": refused[0]["call"], "answer": "once"},
        )
        current = await client.get("/api/jobs/current")
    return before, events, refused, late, current


@pytest.mark.parametrize("draft", [None, PASSING], ids=["read", "draft"])
def test_the_agent_can_never_start_a_sync_or_an_enrich_whatever_it_holds(bound, draft):
    before, events, refused, late, current = asyncio.run(_asked(bound, draft))
    assert "approval" not in kinds(events)
    assert [(event["by"], event["reason"]) for event in refused] == [
        ("policy", "always_denied")
    ] * 2
    assert [event["subject"] for event in refused] == list(LINES)
    assert late.status_code == 404
    assert current.json() == {"job": None}
    assert _corpus(bound.root) == before
    assert not (bound.root / "content" / "pipeline.lock.db").exists()
