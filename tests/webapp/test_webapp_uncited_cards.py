import asyncio
import dataclasses
from pathlib import Path

import pytest

from chitragupta.core import results, review
from chitragupta.core.review import _uncited_cards
from chitragupta.core.review.uncited_prose import build_uncited
from chitragupta.webapp import corpus
from chitragupta.webapp._app import build_app
from chitragupta.webapp._routes import _writes, review_reads, review_writes
from tests.webapp import _spare_builders as builders
from tests.webapp.conftest import AUTH, PORT, TOKEN, posting_client

CARDS = "/api/review/uncited-cards"
REFILE = "/api/review/uncited/refile"
RECHECK = "/api/review/provenance/recheck"
SURVEY = "content/drafts/dt-overview/survey.md"
OTHER = "content/drafts/dt-overview/staleness-chapter.md"


def test_the_query_cap_is_the_webapps_text_cap():
    assert _uncited_cards.MAX_QUERY == corpus.MAX_TEXT


def test_the_cards_route_serves_the_core_payload_with_no_refile_running(project, client):
    found = client.get(CARDS, params={"draft": SURVEY}, headers=AUTH)
    assert found.status_code == 200
    body = found.json()
    assert body["refile_running"] is False
    assert "uncited-cards" in body["command"]
    assert isinstance(body["cards"], list)


def test_the_cards_route_takes_a_genre(project, client):
    found = client.get(CARDS, params={"draft": SURVEY, "genre": "tutorial"}, headers=AUTH)
    assert found.status_code == 200
    assert found.json()["genre"] == "tutorial"


def test_a_refile_keeps_the_genre_an_author_gave_and_the_formats_already_filed(project):
    draft = Path(SURVEY)
    build_uncited(draft, genre="tutorial", formats=["md"], write=True)
    review.report_path(draft, "uncited", "tex").write_text("x", encoding="utf-8")
    route = next(r for r in review_writes.ROUTES if r.path == REFILE)
    arguments = route.arguments(review_writes.DraftBody(draft=SURVEY))
    assert arguments["genre"] == "tutorial"
    assert arguments["formats"] == ["md", "tex"]
    assert arguments["write"] is True
    assert arguments["draft"] == draft


def test_a_refile_of_an_unfiled_draft_files_markdown_with_the_resolved_genre(project):
    route = next(r for r in review_writes.ROUTES if r.path == REFILE)
    arguments = route.arguments(review_writes.DraftBody(draft=SURVEY))
    assert arguments["genre"] is None
    assert arguments["formats"] == ["md"]


@pytest.fixture
def held_app(project, app_dir, sessions, monkeypatch, gates):
    monkeypatch.setitem(results.REGISTRY, "review uncited", [builders.held, builders.stamped])
    monkeypatch.setitem(results.REGISTRY, "review provenance", [builders.held, builders.stamped])

    def holding(route):
        name = route.path.split("/")[3]
        return dataclasses.replace(
            route,
            builder=builders.held,
            arguments=lambda body: {
                "gate": str(gates / name),
                "draft": review_reads.aid_draft(body),
            },
        )

    routes = tuple(holding(r) for r in review_writes.ROUTES if r.path in (REFILE, RECHECK))
    monkeypatch.setattr(review_writes, "ROUTES", routes)
    built = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    yield built
    for name in ("uncited", "provenance"):
        (gates / name).write_text("go", encoding="utf-8")
    built.app.state.spares.close()
    built.app.state.core.shutdown(wait=True)


async def _refiling(client, draft=SURVEY):
    return (await client.get(CARDS, params={"draft": draft})).json()["refile_running"]


async def _in_flight(app, path):
    while not any(key.startswith(path + "{") for key in app.state.writing):
        await asyncio.sleep(0.02)


def test_a_refile_reports_running_drops_a_duplicate_and_shares_the_lane_with_a_recheck(
    held_app, gates
):
    async def run():
        async with posting_client(held_app) as client:
            before = await _refiling(client)
            refile = asyncio.create_task(client.post(REFILE, json={"draft": SURVEY}))
            await _in_flight(held_app.app, REFILE)
            during = await _refiling(client), await _refiling(client, OTHER)
            again = await client.post(REFILE, json={"draft": SURVEY})
            recheck = asyncio.create_task(client.post(RECHECK, json={"draft": SURVEY}))
            await _in_flight(held_app.app, RECHECK)
            both = not refile.done() and not recheck.done()
            for name in ("uncited", "provenance"):
                (gates / name).write_text("go", encoding="utf-8")
            done = await refile, await recheck
            return before, during, again, both, done, await _refiling(client)

    before, (during, other), again, both, done, after = asyncio.run(run())
    assert (before, during, other, after) == (False, True, False, False)
    assert again.status_code == 503
    assert again.json()["refusal"]["message"] == _writes.BUSY
    assert both
    assert [r.status_code for r in done] == [200, 200]


def test_the_refile_route_is_a_spare_route():
    route = next(r for r in review_writes.ROUTES if r.path == REFILE)
    assert route.slow and route.row == 74
    assert review_reads.REFILE == REFILE
