import asyncio
import dataclasses
import os
import threading
import time
from concurrent.futures import Future
from pathlib import Path
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from chitragupta.core import results, review
from chitragupta.core.corpus.enrich.run import build_enrich
from chitragupta.core.corpus.sync import build_sync
from chitragupta.core.draft.render import build_render
from chitragupta.core.refusals import Conflict
from chitragupta.webapp import _executor, _routes, _spare, drafts
from chitragupta.webapp._app import build_app
from chitragupta.webapp import _runs
from chitragupta.webapp._queue import Cost
from chitragupta.webapp._routes import _authored, draft_text, review_reads, review_writes
from tests.webapp import _spare_builders as builders
from tests.webapp.conftest import AUTH, PORT, TOKEN, posting_client

BASE = f"http://127.0.0.1:{PORT}"
HEADERS = {**AUTH, "Origin": BASE}
WAIT = 60
SCAN = "/api/review/verbatim/scan"
SCAN_WRITE = "/api/review/verbatim/scan/write"
STAMP = "/api/test/stamp"
STATUS = "/api/draft/dossier/status"
RECHECK = "/api/review/provenance/recheck"
TEXT = "/api/draft/text"
SURVEY = "content/drafts/dt-overview/survey.md"


def _expect(path, draft):
    return _authored.watched(_authored._named(builders.__name__, path), {"draft": str(draft)})


QUICK_WRITES = {
    "/api/review/provenance",
    RECHECK,
    review_writes.VERBATIM_REFILE,
    "/api/review/synthesis/write",
    "/api/review/uncited/write",
    "/api/review/uncited/refile",
    "/api/review/quotation/write",
    "/api/review/authorship/write",
}
SLOW_WRITES = {
    SCAN_WRITE,
    "/api/review/coverage/write",
    "/api/review/figure/write",
    "/api/review/support/write",
    "/api/review/union/write",
    "/api/review/agenda",
    "/api/review/agenda/baseline",
    "/api/review/digest",
    "/api/review/digest/baseline",
}


def _pooled(module):
    return {route.path for route in module.ROUTES if route.pooled}


def test_every_review_write_is_marked_with_its_cost():
    marked = {route.path: route.cost for route in review_writes.ROUTES}
    assert marked == {
        **dict.fromkeys(QUICK_WRITES, Cost.QUICK),
        **dict.fromkeys(SLOW_WRITES, Cost.SLOW),
    }


def test_the_cards_read_and_the_authorship_drain_are_quick(monkeypatch):
    cards = next(r for r in review_reads.ROUTES if r.path == "/api/review/verbatim-cards")
    assert cards.cost is Cost.QUICK
    asked = []
    monkeypatch.setattr(_spare, "begin", lambda *_args, **options: asked.append(options))
    draft_text._record_later(None, "content/drafts/x.md")
    assert asked == [{"cost": Cost.QUICK, "draft": "content/drafts/x.md"}]


def test_every_check_and_every_slow_verb_takes_the_lane():
    assert set().union(*map(_pooled, _routes.READS)) == {
        SCAN,
        "/api/review/support",
        "/api/review/agenda",
        "/api/review/verbatim-cards",
        "/api/draft/dossier/backups",
        "/api/draft/style/suggest",
        "/api/review/reader",
        "/api/review/reader/brief",
    }
    assert set().union(*map(_pooled, _routes.WRITES)) == {
        *QUICK_WRITES,
        *SLOW_WRITES,
        "/api/draft/render",
    }
    assert set().union(*map(_pooled, _routes.AUTHORED)) == {
        "/api/review/agenda/accept",
        "/api/review/agenda/unaccept",
        "/api/draft/dossier/declare-author",
        "/api/review/reader/knows",
        "/api/review/reader/forgets",
    }
    kinds = _routes.READS + _routes.WRITES + _routes.AUTHORED
    routed = {route.builder for module in kinds for route in module.ROUTES}
    assert results.slow(build_sync) and results.slow(build_enrich)
    assert not {build_sync, build_enrich} & routed


def test_the_core_executor_refuses_a_slow_verbs_builder():
    core = _executor.new()
    with pytest.raises(ValueError, match="build_render"):
        _executor.begin(core, build_render, "content/drafts/a.md")
    core.shutdown(wait=True)


EVERY_WRITE = review_writes.ROUTES


@pytest.fixture
def slow_app(app_dir, sessions, monkeypatch, gates):
    for verb in ("review verbatim scan", "review agenda"):
        monkeypatch.setitem(results.REGISTRY, verb, [builders.held, builders.stamped])
    read = next(route for route in review_reads.ROUTES if route.path == SCAN)
    write = next(route for route in review_writes.ROUTES if route.path == SCAN_WRITE)
    held = {
        "builder": builders.held,
        "arguments": lambda q: {"gate": str(gates / q.draft), "draft": q.draft},
    }
    monkeypatch.setattr(review_reads, "ROUTES", (dataclasses.replace(read, **held),))
    monkeypatch.setattr(review_writes, "ROUTES", (dataclasses.replace(write, **held),))
    monkeypatch.setattr(_routes, "AUTHORED", (builders,))
    built = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    yield built
    for name in ("a", "b", "c", "d"):
        (gates / name).write_text("go", encoding="utf-8")
    built.app.state.spares.close()
    built.app.state.core.shutdown(wait=True)


async def _started(spares, count):
    while len(spares._running) < count:
        await asyncio.sleep(0.02)


def test_a_slow_write_runs_in_a_child_drops_a_duplicate_and_frees_the_core(slow_app, gates):
    async def body():
        async with posting_client(slow_app) as client:
            first = asyncio.create_task(client.post(SCAN_WRITE, json={"draft": "a"}))
            await _started(slow_app.app.state.spares, 1)
            again = await client.post(SCAN_WRITE, json={"draft": "a"})
            quick = await _executor.submit(slow_app.app.state.core, threading.current_thread)
            (gates / "a").write_text("go", encoding="utf-8")
            return await first, again, quick

    first, again, quick = asyncio.run(body())
    assert first.status_code == 200 and first.json()["pid"] != os.getpid()
    assert again.status_code == 503
    assert again.json()["refusal"]["message"] == _runs.BUSY
    assert "dropped and did not run" in _runs.BUSY
    assert quick.name == f"{_executor.THREAD_NAME}_0"
    assert list(slow_app.app.state.writing) == []


def test_every_dossiers_drift_runs_in_a_child_and_a_quick_read_answers_meanwhile(
    slow_app, gates, monkeypatch
):
    monkeypatch.setattr(drafts, "build_dossier_status", builders.drifting)
    gate = gates / "drift"
    monkeypatch.setenv("DRIFT_GATE", str(gate))

    async def body():
        async with posting_client(slow_app) as client:
            drift = asyncio.create_task(client.get(STATUS, params={"all": "true"}))
            await _started(slow_app.app.state.spares, 1)
            quick = await _executor.submit(slow_app.app.state.core, threading.current_thread)
            running = not drift.done()
            gate.write_text("go", encoding="utf-8")
            return await drift, quick, running

    drift, quick, running = asyncio.run(body())
    assert running
    assert quick.name == f"{_executor.THREAD_NAME}_0"
    assert drift.status_code == 200
    assert drift.json()["pid"] != os.getpid() and drift.json()["all"] is True


def test_a_second_drift_read_waits_for_the_first_and_is_not_dropped(slow_app, gates, monkeypatch):
    monkeypatch.setattr(drafts, "build_dossier_status", builders.drifting)
    monkeypatch.setattr(drafts, "DROPPED_WAIT", 0.02)
    gate = gates / "drift"
    monkeypatch.setenv("DRIFT_GATE", str(gate))
    call, dropped = _spare.call, asyncio.Event()

    async def watched(*args, **kwargs):
        try:
            return await call(*args, **kwargs)
        except _spare.Dropped:
            dropped.set()
            raise

    monkeypatch.setattr(_spare, "call", watched)

    async def body():
        async with posting_client(slow_app) as client:
            first = asyncio.create_task(client.get(STATUS, params={"all": "true"}))
            await _started(slow_app.app.state.spares, 1)
            again = asyncio.create_task(client.get(STATUS, params={"all": "true"}))
            await asyncio.wait_for(dropped.wait(), WAIT)
            gate.write_text("go", encoding="utf-8")
            return await first, await again

    first, again = asyncio.run(body())
    assert (first.status_code, again.status_code) == (200, 200)
    assert first.json()["pid"] != again.json()["pid"]


def test_a_drift_read_whose_page_left_stops_asking(monkeypatch):
    async def dropped(*_args, **_kwargs):
        raise _spare.Dropped(_spare.DROPPED)

    async def left():
        return True

    monkeypatch.setattr(_spare, "call", dropped)
    with pytest.raises(Conflict, match="left before"):
        asyncio.run(drafts._undropped(SimpleNamespace(is_disconnected=left), {}))


def test_a_second_identical_read_is_dropped_and_says_so(slow_app, gates):
    async def body():
        async with posting_client(slow_app) as client:
            first = asyncio.create_task(client.get(SCAN, params={"draft": "a"}))
            await _started(slow_app.app.state.spares, 1)
            again = await client.get(SCAN, params={"draft": "a"})
            (gates / "a").write_text("go", encoding="utf-8")
            return await first, again

    first, again = asyncio.run(body())
    assert first.status_code == 200
    assert again.status_code == 503
    refusal = again.json()["refusal"]
    assert (refusal["reason"], refusal["message"]) == ("busy", _spare.DROPPED)


def test_a_queued_read_whose_client_left_never_starts(slow_app, gates):
    spares = slow_app.app.state.spares
    ran = []
    run = spares.run

    def recorded(fn, kwargs):
        ran.append(Path(kwargs["gate"]).name)
        return run(fn, kwargs)

    spares.run = recorded

    async def body():
        async with posting_client(slow_app) as client:
            busy = [asyncio.create_task(client.get(SCAN, params={"draft": d})) for d in "ab"]
            await _started(spares, 2)
            left = asyncio.create_task(client.get(SCAN, params={"draft": "c"}))
            while len(spares._keys) < 3:
                await asyncio.sleep(0.02)
            left.cancel()
            await asyncio.gather(left, return_exceptions=True)
            for name in "abc":
                (gates / name).write_text("go", encoding="utf-8")
            return await asyncio.gather(*busy)

    answers = asyncio.run(body())
    assert [answer.status_code for answer in answers] == [200, 200]
    assert sorted(ran) == ["a", "b"]
    assert spares._keys == {}


def test_a_read_past_the_bound_is_refused_saying_the_queue_is_full(slow_app, gates, monkeypatch):
    monkeypatch.setattr(_spare, "QUEUED", 0)

    async def body():
        async with posting_client(slow_app) as client:
            busy = [asyncio.create_task(client.get(SCAN, params={"draft": d})) for d in "abc"]
            while len(slow_app.app.state.spares._keys) < 3:
                await asyncio.sleep(0.02)
            past = await client.get(SCAN, params={"draft": "d"})
            for name in "abc":
                (gates / name).write_text("go", encoding="utf-8")
            await asyncio.gather(*busy)
            return past

    past = asyncio.run(body())
    assert past.status_code == 409
    refusal = past.json()["refusal"]
    said = _spare.FULL.format(count=3)
    assert (refusal["reason"], refusal["message"]) == ("queue_full", said)


def test_a_write_the_lane_refuses_is_not_left_in_flight(slow_app, monkeypatch):
    def full(*_args, **_options):
        raise _spare.Full("full")

    monkeypatch.setattr(slow_app.app.state.spares, "submit", full)

    async def body():
        async with posting_client(slow_app) as client:
            return await client.post(SCAN_WRITE, json={"draft": "content/drafts/x.md"})

    assert asyncio.run(body()).status_code == 409
    assert list(slow_app.app.state.writing) == []


@pytest.fixture
def quick_app(slow_app, app_dir, sessions, monkeypatch):
    monkeypatch.setitem(results.REGISTRY, "review quotation", [builders.named])
    held = review_writes.ROUTES[0]
    quick = dataclasses.replace(
        next(route for route in EVERY_WRITE if route.path == "/api/review/quotation/write"),
        builder=builders.named,
        arguments=lambda body: {"draft": body.draft},
    )
    monkeypatch.setattr(review_writes, "ROUTES", (held, quick))
    built = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    yield built
    built.app.state.spares.close()
    built.app.state.core.shutdown(wait=True)


def test_a_quick_check_answers_while_two_slow_calls_run_and_a_third_waits(quick_app, gates):
    spares = quick_app.app.state.spares

    async def body():
        async with posting_client(quick_app) as client:
            busy = [asyncio.create_task(client.get(SCAN, params={"draft": d})) for d in "ab"]
            await _started(spares, 2)
            clicked = asyncio.create_task(client.post(SCAN_WRITE, json={"draft": "c"}))
            while len(spares._keys) < 3:
                await asyncio.sleep(0.02)
            again = await client.post(SCAN_WRITE, json={"draft": "c"})
            quick = await client.post("/api/review/quotation/write", json={"draft": "d"})
            waiting = not clicked.done()
            for name in "abc":
                (gates / name).write_text("go", encoding="utf-8")
            await asyncio.gather(*busy, clicked)
            return again, quick, waiting

    again, quick, waiting = asyncio.run(body())
    assert again.status_code == 503 and again.json()["refusal"]["reason"] == "busy"
    assert quick.status_code == 200 and waiting


@pytest.mark.parametrize(
    ("path", "aid"),
    [
        (RECHECK, "provenance"),
        ("/api/review/uncited/refile", "uncited"),
        (review_writes.VERBATIM_REFILE, "verbatim"),
    ],
)
def test_a_refile_takes_a_slow_place_only_while_it_has_a_render_to_replace(project, path, aid):
    route = next(route for route in EVERY_WRITE if route.path == path)
    draft = project / "content" / "drafts" / f"costed-{aid}.md"
    arguments = {"draft": str(draft)}
    assert route.cost_of(arguments) is Cost.QUICK
    rendered = review.report_path(draft, aid, "pdf")
    rendered.parent.mkdir(parents=True, exist_ok=True)
    review.report_path(draft, aid).write_text("report", encoding="utf-8")
    rendered.write_bytes(b"")
    assert route.cost_of(arguments) is Cost.SLOW


def test_a_review_write_excludes_another_of_its_own_route_on_the_draft():
    assert all(route.path in route.excludes for route in EVERY_WRITE)


def test_a_digest_and_its_baseline_recheck_never_file_at_once():
    routes = {route.path: route for route in EVERY_WRITE}
    assert "/api/review/digest/baseline" in routes["/api/review/digest"].excludes
    assert "/api/review/digest" in routes["/api/review/digest/baseline"].excludes


def _confirmed(client, draft):
    said = client.post("/api/confirm", json={"route": STAMP, "body": {"draft": draft}})
    assert said.status_code == 200
    return said.json()["expect"]


def test_a_slow_authored_write_checks_and_writes_in_one_child_call(slow_app, tmp_path):
    draft = tmp_path / "d.md"
    draft.write_text("before\n", encoding="utf-8")
    with TestClient(slow_app, base_url=BASE, headers=HEADERS) as client:
        expect = _confirmed(client, str(draft))
        answer = client.post(STAMP, json={"draft": str(draft), "expect": expect})
    payload = answer.json()["payload"]
    assert answer.status_code == 200
    assert payload["pid"] == payload["checked_in"] != os.getpid()
    assert draft.read_text(encoding="utf-8") == "stamped\n"


def test_a_slow_authored_write_whose_files_changed_is_refused_by_the_child(slow_app, tmp_path):
    draft = tmp_path / "d.md"
    draft.write_text("before\n", encoding="utf-8")
    with TestClient(slow_app, base_url=BASE, headers=HEADERS) as client:
        expect = _confirmed(client, str(draft))
        draft.write_text("changed\n", encoding="utf-8")
        answer = client.post(STAMP, json={"draft": str(draft), "expect": expect})
    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"] == _authored.CHANGED
    assert int(Path(f"{draft}.pid").read_text(encoding="utf-8")) != os.getpid()
    assert draft.read_text(encoding="utf-8") == "changed\n"


def test_a_slow_confirmation_is_worked_out_in_a_child_and_a_quick_one_is_not(slow_app, tmp_path):
    draft = tmp_path / "d.md"
    draft.write_text("x\n", encoding="utf-8")
    seen = []
    with TestClient(slow_app, base_url=BASE, headers=HEADERS) as client:
        for path in (builders.PONDER, STAMP):
            said = client.post("/api/confirm", json={"route": path, "body": {"draft": str(draft)}})
            seen.append(int(Path(f"{draft}.pid").read_text(encoding="utf-8")))
            assert said.json()["expect"] == _expect(path, draft)
    assert seen[0] != os.getpid() and seen[1] == os.getpid()


def test_asked_finds_its_route_by_name_in_its_module(tmp_path):
    draft = tmp_path / "d.md"
    draft.write_text("x\n", encoding="utf-8")
    found = _authored.asked(builders.__name__, builders.PONDER, {"draft": str(draft)})
    assert (found["title"], found["expect"]) == ("Stamp", _expect(builders.PONDER, draft))


def test_performed_finds_its_route_by_name_in_its_module(tmp_path):
    draft = tmp_path / "d.md"
    draft.write_text("x\n", encoding="utf-8")
    expect = _expect(STAMP, draft)
    found = _authored.performed(builders.__name__, STAMP, {"draft": str(draft)}, expect)
    assert found["payload"] == {"pid": os.getpid(), "checked_in": os.getpid()}


def test_a_client_that_disconnects_drops_its_queued_call():
    async def body():
        messages = iter([{"type": "http.request"}, {"type": "http.disconnect"}])

        async def receive():
            return next(messages)

        queued = Future()
        answer = asyncio.wrap_future(queued)
        with pytest.raises(Conflict, match="left"):
            await _spare.waited(SimpleNamespace(receive=receive), queued, answer)
        started = time.monotonic()
        while not answer.done() and time.monotonic() - started < WAIT:
            await asyncio.sleep(0.01)
        return queued.cancelled(), answer.cancelled()

    assert asyncio.run(body()) == (True, True)


def test_a_client_that_disconnects_is_told_so_when_the_cancel_reaches_the_answer_at_once():
    async def body():
        messages = iter([{"type": "http.request"}, {"type": "http.disconnect"}])

        async def receive():
            return next(messages)

        queued = Future()
        answer = asyncio.get_running_loop().create_future()
        queued.add_done_callback(lambda done: done.cancelled() and answer.cancel())
        with pytest.raises(Conflict, match="left"):
            await _spare.waited(SimpleNamespace(receive=receive), queued, answer)
        return queued.cancelled(), answer.cancelled()

    assert asyncio.run(body()) == (True, True)


@pytest.fixture
def recheck_app(project, app_dir, sessions, monkeypatch, gates):
    recheck = next(route for route in review_writes.ROUTES if route.path == RECHECK)
    held = {
        "builder": builders.held,
        "arguments": lambda body: {"gate": str(gates / "recheck"), "draft": body.draft},
    }
    monkeypatch.setattr(review_writes, "ROUTES", (dataclasses.replace(recheck, **held),))
    built = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    yield built
    (gates / "recheck").write_text("go", encoding="utf-8")
    built.app.state.spares.close()
    built.app.state.core.shutdown(wait=True)


def test_a_save_answers_while_a_provenance_recheck_is_held_in_a_child(recheck_app, gates):
    async def body():
        async with posting_client(recheck_app) as client:
            recheck = asyncio.create_task(client.post(RECHECK, json={"draft": SURVEY}))
            await _started(recheck_app.app.state.spares, 1)
            found = (await client.get(TEXT, params={"draft": SURVEY})).json()
            saved = await client.post(
                TEXT,
                json={
                    "draft": SURVEY,
                    "text": found["text"] + "\nMore.\n",
                    "expect": found["expect"],
                },
            )
            held = not recheck.done()
            (gates / "recheck").write_text("go", encoding="utf-8")
            return saved, held, await recheck

    saved, held, recheck = asyncio.run(body())
    assert saved.status_code == 200, saved.text
    assert held
    assert recheck.status_code == 200 and recheck.json()["pid"] != os.getpid()


async def _ponder(client, draft):
    return await client.post(
        "/api/confirm", json={"route": builders.PONDER, "body": {"draft": str(draft)}}
    )


async def _pondering(gate, count):
    ran = Path(f"{gate}.ran")
    while not ran.exists() or len(ran.read_text(encoding="utf-8").split()) < count:
        await asyncio.sleep(0.02)


@pytest.fixture
def ponder(tmp_path, gates, monkeypatch):
    draft = tmp_path / "d.md"
    draft.write_text("x\n", encoding="utf-8")
    gate = gates / "ponder"
    monkeypatch.setenv("PONDER_GATE", str(gate))
    yield draft, gate
    gate.write_text("go", encoding="utf-8")


def test_a_cancelled_confirmation_asked_again_at_once_is_answered_from_the_same_run(
    slow_app, ponder
):
    draft, gate = ponder

    async def body():
        async with posting_client(slow_app) as client:
            first = asyncio.create_task(_ponder(client, draft))
            await _pondering(gate, 1)
            first.cancel()
            await asyncio.gather(first, return_exceptions=True)
            again = asyncio.create_task(_ponder(client, draft))
            while not any(one.asking for one in slow_app.app.state.spares._shared.values()):
                await asyncio.sleep(0.02)
            gate.write_text("go", encoding="utf-8")
            return await again

    again = asyncio.run(body())
    assert again.status_code == 200
    assert again.json()["expect"] == _expect(builders.PONDER, draft)
    assert len(Path(f"{gate}.ran").read_text(encoding="utf-8").split()) == 1


def test_a_confirmation_of_a_draft_that_changed_meanwhile_is_worked_out_afresh(slow_app, ponder):
    draft, gate = ponder

    async def body():
        async with posting_client(slow_app) as client:
            first = asyncio.create_task(_ponder(client, draft))
            await _pondering(gate, 1)
            draft.write_text("changed\n", encoding="utf-8")
            again = asyncio.create_task(_ponder(client, draft))
            await _pondering(gate, 2)
            gate.write_text("go", encoding="utf-8")
            return await first, await again

    first, again = asyncio.run(body())
    assert (first.status_code, again.status_code) == (200, 200)
    assert again.json()["expect"] == _expect(builders.PONDER, draft) != first.json()["expect"]


def test_a_confirmation_does_not_wait_for_slow_commands_that_hold_every_slot(
    slow_app, gates, tmp_path
):
    draft = tmp_path / "d.md"
    draft.write_text("x\n", encoding="utf-8")

    async def body():
        async with posting_client(slow_app) as client:
            busy = [asyncio.create_task(client.get(SCAN, params={"draft": d})) for d in "ab"]
            await _started(slow_app.app.state.spares, 2)
            said = await _ponder(client, draft)
            waiting = not any(one.done() for one in busy)
            for name in "ab":
                (gates / name).write_text("go", encoding="utf-8")
            await asyncio.gather(*busy)
            return said, waiting

    said, waiting = asyncio.run(body())
    assert said.status_code == 200 and waiting


def test_a_change_between_a_slow_confirmation_and_the_click_is_still_refused(slow_app, tmp_path):
    draft = tmp_path / "d.md"
    draft.write_text("x\n", encoding="utf-8")
    with TestClient(slow_app, base_url=BASE, headers=HEADERS) as client:
        said = client.post(
            "/api/confirm", json={"route": builders.PONDER, "body": {"draft": str(draft)}}
        )
        draft.write_text("changed\n", encoding="utf-8")
        answer = client.post(
            builders.PONDER, json={"draft": str(draft), "expect": said.json()["expect"]}
        )
    assert answer.status_code == 409
    assert answer.json()["refusal"]["message"] == _authored.CHANGED


def test_stop_ends_a_running_write_and_says_it_was_stopped_not_failed(slow_app, gates):
    async def body():
        async with posting_client(slow_app) as client:
            running = asyncio.create_task(client.post(SCAN_WRITE, json={"draft": "a"}))
            await _started(slow_app.app.state.spares, 1)
            other = await client.post("/api/review/stop", json={"draft": "a", "aid": "uncited"})
            stop = await client.post("/api/review/stop", json={"draft": "a", "aid": "verbatim"})
            answered = await running
            again = await client.post("/api/review/stop", json={"draft": "a", "aid": "verbatim"})
            return other, stop, answered, again

    other, stop, answered, again = asyncio.run(body())
    assert other.json() == {"stopped": False}
    assert stop.json() == {"stopped": True}
    assert answered.status_code == 409 and answered.json()["refusal"]["reason"] == "stopped"
    assert again.status_code == 200 and again.json() == {"stopped": False}
    assert list(slow_app.app.state.writing) == []


def test_stop_takes_no_check_it_does_not_know(slow_app):
    async def body():
        async with posting_client(slow_app) as client:
            return await client.post("/api/review/stop", json={"draft": "a", "aid": "drain"})

    assert asyncio.run(body()).status_code == 422
