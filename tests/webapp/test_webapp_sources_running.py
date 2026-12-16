import asyncio
import dataclasses

import pytest

from chitragupta.core import results
from chitragupta.webapp._app import build_app
from chitragupta.webapp._routes import review_writes
from tests.webapp import _spare_builders as builders
from tests.webapp.conftest import PORT, TOKEN, posting_client

SOURCES = "/api/review/sources"
RECHECK = "/api/review/provenance/recheck"
SUPPORT = "/api/review/support/write"
SURVEY = "content/drafts/dt-overview/survey.md"
OTHER = "content/drafts/dt-overview/staleness-chapter.md"


@pytest.fixture
def held_app(project, app_dir, sessions, monkeypatch, gates):
    monkeypatch.setitem(results.REGISTRY, "review support", [builders.held, builders.stamped])

    def holding(route):
        arguments = route.arguments
        return dataclasses.replace(
            route,
            builder=builders.held,
            arguments=lambda body: {
                **arguments(body),
                "gate": str(gates / route.path.split("/")[3]),
            },
        )

    routes = tuple(
        holding(route) for route in review_writes.ROUTES if route.path in (RECHECK, SUPPORT)
    )
    monkeypatch.setattr(review_writes, "ROUTES", routes)
    built = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    yield built
    for name in ("provenance", "support"):
        (gates / name).write_text("go", encoding="utf-8")
    built.app.state.spares.close()
    built.app.state.core.shutdown(wait=True)


async def _running(client, draft=SURVEY):
    found = (await client.get(SOURCES, params={"draft": draft})).json()
    return found["recheck_running"], found["support_running"]


async def _in_flight(app, path):
    while not any(key.startswith(path + "{") for key in app.state.writing):
        await asyncio.sleep(0.02)


def _held(held_app, gates, path, body, gate):
    async def run():
        async with posting_client(held_app) as client:
            before = await _running(client)
            write = asyncio.create_task(client.post(path, json=body))
            await _in_flight(held_app.app, path)
            during = await _running(client), await _running(client, OTHER)
            (gates / gate).write_text("go", encoding="utf-8")
            await write
            return before, during, await _running(client)

    return asyncio.run(run())


def test_the_cards_say_a_provenance_recheck_is_running_for_their_draft_only_while_it_is(
    held_app, gates
):
    before, (during, other), after = _held(
        held_app, gates, RECHECK, {"draft": SURVEY}, "provenance"
    )
    assert before == (False, False)
    assert during == (True, False)
    assert other == (False, False)
    assert after == (False, False)


def test_the_cards_say_a_support_run_is_running_for_their_draft_only_while_it_is(held_app, gates):
    body = {"draft": SURVEY, "formats": ["md"]}
    before, (during, other), after = _held(held_app, gates, SUPPORT, body, "support")
    assert before == (False, False)
    assert during == (False, True)
    assert other == (False, False)
    assert after == (False, False)
