import asyncio
import dataclasses
import json
import time
from pathlib import Path

import pytest

from chitragupta.core import config, results, review
from chitragupta.core.corpus import ledger
from chitragupta.webapp import _spare
from chitragupta.webapp._app import build_app
from chitragupta.webapp._routes import _writes, review_reads, review_writes
from tests.conftest import add_parsed_item
from tests.webapp import _spare_builders as builders
from tests.webapp.authored import confirmed
from tests.webapp.conftest import AUTH, PORT, TOKEN, posting_client

CARDS = "/api/review/verbatim-cards"
REFILE = "/api/review/verbatim/refile"
SCAN_WRITE = "/api/review/verbatim/scan/write"
SURVEY = "content/drafts/dt-overview/survey.md"
OTHER = "content/drafts/dt-overview/staleness-chapter.md"
COPIED = "content/drafts/dt-overview/copied.md"
OVERVIEW = "sample_dt_overview_2024"
WORDS = (
    "alpha bexo gamov delka epsilo zenith etaro thelos iotara kappor "
    "lambdo muvex nurith xilon omikra pirov rhodan sigmar tauric upsil"
).split()
RUN = " ".join(WORDS[:12])
RESTATED = "quartz ember lantern harbor willow summit pebble orchard meadow glacier thistle canyon"


def _copying(project, extra=""):
    add_parsed_item(ledger.connect(), project, OVERVIEW, RUN)
    draft = project / COPIED
    draft.write_text(f"# Twins\n\nSome say {RUN}. [@{OVERVIEW}]\n{extra}", encoding="utf-8")
    return draft


def _report(draft, findings):
    path = review.report_path(draft, "verbatim", "json")
    path.parent.mkdir(parents=True, exist_ok=True)
    report = {"min_run": 8, "gap": 1, "tiers_not_run": [], "findings": findings}
    path.write_text(json.dumps(report), encoding="utf-8")
    return path


def _route(path):
    return next(r for r in review_writes.ROUTES if r.path == path)


def test_the_cards_route_is_a_slow_read_and_the_refile_a_spare_write_of_row_64():
    read = next(r for r in review_reads.ROUTES if r.path == CARDS)
    assert read.slow
    assert read.extra is review_reads._scanning
    route = _route(REFILE)
    assert route.slow and route.row == 64
    assert review_reads.SCAN_WRITE == SCAN_WRITE == _route(SCAN_WRITE).path


def test_the_read_runs_the_core_and_says_no_full_run_is_in_flight(project, client):
    _copying(project)
    found = client.get(CARDS, params={"draft": COPIED}, headers=AUTH)
    assert found.status_code == 200, found.text
    body = found.json()
    assert body["scan_running"] is False
    assert body["verb"] == "review verbatim-cards"
    assert [card["kind"] for card in body["cards"]] == ["copied"]


def test_the_read_says_in_its_notes_that_no_parsed_text_was_compared(project, client):
    _copying(project)
    for parsed in config.PARSED_DIR.iterdir():
        parsed.unlink()
    body = client.get(CARDS, params={"draft": COPIED}, headers=AUTH).json()
    assert body["cards"] == []
    assert [note.split(":")[0] for note in body["notes"]] == [
        "tier exact did not run",
        "tier skip-gram did not run",
    ]
    assert all("restore `content/parsed/`" in note for note in body["notes"])


def test_the_read_of_a_missing_draft_is_the_cores_refusal(project, client):
    found = client.get(CARDS, params={"draft": "content/drafts/none.md"}, headers=AUTH)
    assert found.status_code == 404
    assert found.json()["refusal"]["message"]


def test_the_read_refuses_a_draft_outside_the_project(project, client):
    found = client.get(CARDS, params={"draft": "/etc/passwd"}, headers=AUTH)
    assert found.status_code == 403


@pytest.fixture
def held_app(project, app_dir, sessions, monkeypatch, gates):
    monkeypatch.setitem(results.REGISTRY, "review verbatim scan", [builders.held, builders.stamped])

    def holding(route):
        return dataclasses.replace(
            route,
            builder=builders.held,
            arguments=lambda body: {
                "gate": str(gates / route.path.split("/")[3]),
                "draft": review_reads.aid_draft(body),
            },
        )

    routes = tuple(holding(r) for r in review_writes.ROUTES if r.path in (REFILE, SCAN_WRITE))
    monkeypatch.setattr(review_writes, "ROUTES", routes)
    built = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    yield built
    (gates / "verbatim").write_text("go", encoding="utf-8")
    built.app.state.spares.close()
    built.app.state.core.shutdown(wait=True)


async def _scanning(client, draft=SURVEY):
    return (await client.get(CARDS, params={"draft": draft})).json()["scan_running"]


async def _in_flight(app, path):
    while not any(key.startswith(path + "{") for key in app.state.writing):
        await asyncio.sleep(0.02)


def test_scan_running_while_a_full_run_is_in_flight(held_app, gates):
    async def run():
        async with posting_client(held_app) as client:
            before = await _scanning(client)
            full = asyncio.create_task(client.post(SCAN_WRITE, json={"draft": SURVEY}))
            await _in_flight(held_app.app, SCAN_WRITE)
            during = await _scanning(client), await _scanning(client, OTHER)
            (gates / "verbatim").write_text("go", encoding="utf-8")
            await full
            return before, during, await _scanning(client)

    before, (during, other), after = asyncio.run(run())
    assert (before, during, other, after) == (False, True, False, False)


@pytest.mark.parametrize(
    "first, second",
    [(SCAN_WRITE, REFILE), (REFILE, SCAN_WRITE)],
    ids=["full-first", "refile-first"],
)
@pytest.mark.parametrize("spelled", [SURVEY, "./" + SURVEY.replace("/drafts", "//drafts")])
def test_a_refile_and_a_full_run_of_one_draft_never_run_together(
    held_app, gates, first, second, spelled
):
    async def run():
        async with posting_client(held_app) as client:
            held = asyncio.create_task(client.post(first, json={"draft": SURVEY}))
            await _in_flight(held_app.app, first)
            refused = await client.post(second, json={"draft": spelled})
            apart = asyncio.create_task(client.post(second, json={"draft": OTHER}))
            await _in_flight(held_app.app, second)
            (gates / "verbatim").write_text("go", encoding="utf-8")
            return refused, await held, await apart

    refused, held, apart = asyncio.run(run())
    assert refused.status_code == 503
    assert refused.json()["refusal"]["message"] == _writes.BUSY
    assert (held.status_code, apart.status_code) == (200, 200)


def test_a_refile_keeps_the_formats_already_filed_and_the_restatements_still_true(project, client):
    draft = _copying(project, f"\nAnd {RESTATED} again.\n")
    text = draft.read_text(encoding="utf-8")
    at = text.index(RESTATED)
    finding = {
        "id": "aaaaaaaaaaaa",
        "citekey": OVERVIEW,
        "page": 1,
        "end_page": 1,
        "tier": "embedding",
        "span_words": 12,
        "matched_words": 10,
        "start": 0,
        "line": text.count("\n", 0, at) + 1,
        "paragraph": 1,
        "end_paragraph": 1,
        "char_start": at,
        "char_end": at + len(RESTATED),
        "draft_text": RESTATED,
        "fragment": RESTATED,
        "context": RESTATED,
        "cites_source": False,
        "quoted": False,
        "score": 0.512,
        "source_text": "Quartz ember, lantern haven; willow summit.",
        "names": False,
        "aligned_citekeys": [OVERVIEW],
        "severity": "short",
    }
    path = _report(draft, [finding])
    done = client.post(REFILE, json={"draft": COPIED}, headers=_headers())
    assert done.status_code == 200, done.text
    written = done.json()["written"]
    assert set(written) == {"json", "md"}
    refiled = json.loads(path.read_text(encoding="utf-8"))
    assert {f["tier"] == "embedding" for f in refiled["findings"]} == {True, False}


def test_the_refile_hands_the_core_the_quick_re_file_and_nothing_else(project):
    arguments = _route(REFILE).arguments(review_writes.DraftBody(draft=COPIED))
    assert arguments == {"draft": Path(COPIED), "write": True, "lexical": True}


def test_a_refile_with_no_filed_report_files_markdown_and_json(project, client):
    draft = _copying(project)
    done = client.post(REFILE, json={"draft": COPIED}, headers=_headers())
    assert done.status_code == 200, done.text
    assert sorted(done.json()["written"]) == ["json", "md"]
    assert review.report_path(draft, "verbatim", "json").is_file()


def test_accept_after_refile_records_every_id(project, client):
    _copying(project)
    first = client.get(CARDS, params={"draft": COPIED}, headers=AUTH).json()["cards"][0]
    assert first["needs_refile"] is True and first["state"] == "open"
    assert client.post(REFILE, json={"draft": COPIED}, headers=_headers()).status_code == 200
    ready = client.get(CARDS, params={"draft": COPIED}, headers=AUTH).json()["cards"][0]
    assert ready["needs_refile"] is False
    earlier = review.report_path(project / COPIED, "agenda", "pdf")
    earlier.write_bytes(b"%PDF-1.4 earlier")
    body = {"draft": COPIED, "accept": ready["agenda_ids"]}
    accepted = confirmed(client, "/api/review/agenda/accept", body)
    assert accepted.status_code == 200, accepted.text
    payload = accepted.json()["payload"]
    assert sorted(payload["written"]) == ["json", "md"]
    assert not earlier.exists()
    assert any(note.startswith("removed this agenda's earlier pdf: ") for note in payload["notes"])
    after = client.get(CARDS, params={"draft": COPIED}, headers=AUTH).json()["cards"][0]
    assert after["state"] == "accepted"
    assert after["accepted_ids"] == ready["agenda_ids"]


@pytest.fixture
def cards_app(project, app_dir, sessions, monkeypatch, gates):
    monkeypatch.setitem(
        results.REGISTRY, "review verbatim-cards", [builders.held, builders.stamped]
    )
    read = next(r for r in review_reads.ROUTES if r.path == CARDS)
    held = {
        "builder": builders.held,
        "arguments": lambda q: {"gate": str(gates / "cards"), "draft": review_reads.aid_draft(q)},
    }
    monkeypatch.setattr(review_reads, "ROUTES", (dataclasses.replace(read, **held),))
    built = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    yield built
    (gates / "cards").write_text("go", encoding="utf-8")
    built.app.state.spares.close()
    built.app.state.core.shutdown(wait=True)


async def _running(spares):
    while not spares._running:
        await asyncio.sleep(0.02)


def test_a_quick_read_does_not_wait_behind_the_cards_and_an_identical_read_is_dropped(
    cards_app, gates
):
    async def run():
        async with posting_client(cards_app) as client:
            first = asyncio.create_task(client.get(CARDS, params={"draft": SURVEY}))
            await _running(cards_app.app.state.spares)
            again = await client.get(CARDS, params={"draft": SURVEY})
            began = time.monotonic()
            quick = await client.get("/api/draft/dossier/versions", params={"draft": SURVEY})
            took = time.monotonic() - began
            (gates / "cards").write_text("go", encoding="utf-8")
            return await first, again, quick, took

    first, again, quick, took = asyncio.run(run())
    assert first.status_code == 200 and again.status_code == 503
    assert again.json()["refusal"]["message"] == _spare.DROPPED
    assert quick.status_code == 200 and took < 5


def _headers():
    return {**AUTH, "Origin": f"http://127.0.0.1:{PORT}"}
