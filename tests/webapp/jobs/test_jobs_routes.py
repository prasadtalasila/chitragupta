import asyncio
import contextlib
import json

import httpx
import pytest

from chitragupta.core import config
from chitragupta.core.policy import rows
from chitragupta.webapp import _jobs
from chitragupta.webapp._app import build_app
from chitragupta.webapp._routes.jobs import (
    FLAGS,
    AssembleBody,
    SyncBody,
    assemble_options,
    sync_options,
)
from tests.document_schemas import mismatch
from tests.webapp.agent.agent_app import eventually
from tests.webapp.agent.streaming import StreamingTransport
from tests.webapp.conftest import AUTH, PORT, idle_sessions, make_app_dir
from tests.webapp.jobs import kit
from tests.webapp.jobs.kit import drained, kinds

HEADERS = {**AUTH, "Origin": f"http://127.0.0.1:{PORT}"}
UNKNOWN = "0123456789abcdef"


@pytest.fixture
def app(tmp_path, project):
    return build_app(
        port=PORT,
        token="t" * 43,
        static_dir=make_app_dir(tmp_path / "app"),
        sessions=idle_sessions(tmp_path),
    )


@pytest.fixture
def commands(monkeypatch, tmp_path):
    asked = []
    script = {"steps": []}

    def command_for(verb, options):
        asked.append((verb, options))
        return kit.argv(tmp_path, script["steps"], lock=verb != "draft book assemble")

    spawn = asyncio.create_subprocess_exec

    async def counted(*args, **kwargs):
        script["spawned"] = script.get("spawned", 0) + 1
        return await spawn(*args, **kwargs)

    monkeypatch.setattr(_jobs, "command_for", command_for)
    monkeypatch.setattr(asyncio, "create_subprocess_exec", counted)
    return asked, script


@contextlib.asynccontextmanager
async def served(app):
    transport = StreamingTransport(app)
    base = f"http://127.0.0.1:{PORT}"
    async with httpx.AsyncClient(transport=transport, base_url=base, headers=HEADERS) as client:
        try:
            yield client
        finally:
            await app.app.state.jobs.stop_all()


async def _events(client, job_id, after=0):
    async with client.stream("GET", f"/api/jobs/{job_id}/events", params={"after": after}) as got:
        assert got.status_code == 200
        assert got.headers["content-type"].startswith("text/event-stream")
        body = b"".join([chunk async for chunk in got.aiter_raw()])
    return [kit.parse(part + b"\n\n") for part in body.split(b"\n\n") if part]


def _run(app, work):
    async def go():
        async with served(app) as client:
            return await work(client)

    return kit.run(go())


@pytest.mark.parametrize(
    "body",
    [
        {"remove_stale": True},
        {"reparse": True},
        {"reparse": True, "remove_stale": True, "confirmed": ["reparse"]},
        {"remove_stale": True, "confirmed": ["remove_stale", "remove_stale"]},
        {"confirmed": ["anything"]},
        {"write": True},
        {"reparse": "--remove-stale"},
    ],
)
def test_a_bad_or_unconfirmed_body_is_refused_and_starts_nothing(app, commands, body):
    async def work(client):
        refused = await client.post("/api/corpus/sync", json=body)
        current = await client.get("/api/jobs/current")
        return refused, current

    refused, current = _run(app, work)
    assert refused.status_code == 422
    assert all(entry["loc"][0] == "body" for entry in refused.json()["detail"])
    assert commands[0] == [] and "spawned" not in commands[1]
    assert current.json() == {"job": None}


def test_an_unconfirmed_flag_is_named_in_the_refusal(app, commands):
    refused = _run(app, lambda client: client.post("/api/corpus/sync", json={"remove_stale": True}))
    assert "`remove_stale` changes what your corpus keeps; confirm it first" in refused.text


@pytest.mark.parametrize(
    "body, options",
    [
        ({}, []),
        ({"reparse": True, "confirmed": ["reparse"]}, ["--reparse"]),
        ({"remove_stale": True, "confirmed": ["remove_stale"]}, ["--remove-stale"]),
        (
            {"reparse": True, "remove_stale": True, "confirmed": ["remove_stale", "reparse"]},
            ["--reparse", "--remove-stale"],
        ),
        ({"confirmed": ["reparse"]}, []),
    ],
)
def test_a_confirmed_body_starts_one_sync_with_its_flags(app, commands, body, options):
    async def work(client):
        started = await client.post("/api/corpus/sync", json=body)
        job = started.json()["job"]
        found = await _events(client, job["id"])
        return started, found, await client.get("/api/jobs/current")

    started, found, current = _run(app, work)
    assert started.status_code == 202
    assert commands[0] == [("corpus sync", options)]
    assert mismatch(started.json(), "api job") is None
    assert started.json()["job"]["state"] == "running"
    assert current.json()["job"]["id"] == started.json()["job"]["id"]
    assert current.json()["job"]["outcome"] == "result"
    assert kinds(found) == ["job", "start", "result", "job"]


def test_the_body_maps_to_the_tier_3_rows_by_its_field_names():
    for reparse in (False, True):
        for remove_stale in (False, True):
            arguments = {"reparse": reparse, "remove_stale": remove_stale}
            selected = {row.number for row in rows.matching("corpus sync", arguments)}
            assert selected == {1} | ({2} if reparse else set()) | ({3} if remove_stale else set())
    assert set(FLAGS) == set(SyncBody.model_fields) - {"confirmed"}
    assert all(row.tier == 3 for row in rows.rows_of("corpus sync"))


def test_options_are_the_clis_flags_in_a_fixed_order():
    body = SyncBody(remove_stale=True, reparse=True, confirmed=["remove_stale", "reparse"])
    assert sync_options(body) == ["--reparse", "--remove-stale"]


def test_a_second_start_while_one_runs_is_a_conflict(app, commands, tmp_path):
    gate = tmp_path / "go"
    commands[1]["steps"] = [{"wait": str(gate)}]

    async def work(client):
        first = await client.post("/api/corpus/sync", json={})
        second = await client.post("/api/corpus/sync", json={})
        gate.touch()
        await _events(client, first.json()["job"]["id"])
        return second

    second = _run(app, work)
    assert second.status_code == 409
    assert second.json()["refusal"]["message"] == _jobs.BUSY["sync"]
    assert commands[1]["spawned"] == 1


def test_an_unknown_job_is_404_and_a_malformed_id_422(app):
    async def work(client):
        return [
            await client.get(f"/api/jobs/{UNKNOWN}/events"),
            await client.post(f"/api/jobs/{UNKNOWN}/cancel"),
            await client.get("/api/jobs/not-an-id/events"),
            await client.get(f"/api/jobs/{UNKNOWN}/events", params={"after": -1}),
        ]

    found = _run(app, work)
    assert [each.status_code for each in found] == [404, 404, 422, 422]
    assert found[0].json()["refusal"]["message"] == _jobs.UNKNOWN


def test_cancel_is_202_while_running_and_200_once_ended(app, commands):
    commands[1]["steps"] = [
        {"emit": {"kind": "notice", "channel": "report", "text": "up"}},
        {"spin": 60},
    ]

    async def work(client):
        job_id = (await client.post("/api/corpus/sync", json={})).json()["job"]["id"]
        runner = app.app.state.jobs
        reader = runner.attach(runner.current, 0)
        await kit.until(reader, lambda e: e["event"] == "notice")
        first = await client.post(f"/api/jobs/{job_id}/cancel")
        await drained(reader)
        again = await client.post(f"/api/jobs/{job_id}/cancel")
        return first, again

    first, again = _run(app, work)
    assert (first.status_code, first.json()["job"]["state"]) == (202, "cancelling")
    assert (again.status_code, again.json()["job"]["outcome"]) == (200, "interrupted")


def test_a_stream_that_closes_leaves_the_job_running(app, commands, tmp_path):
    gate = tmp_path / "go"
    commands[1]["steps"] = [{"wait": str(gate)}]

    async def work(client):
        job_id = (await client.post("/api/corpus/sync", json={})).json()["job"]["id"]
        async with client.stream("GET", f"/api/jobs/{job_id}/events") as got:
            first = await anext(got.aiter_lines())
        job = app.app.state.jobs.current
        await eventually(lambda: not job.readers)
        state = job.state
        gate.touch()
        await job.ended.wait()
        return first, state, job.outcome

    first, state, outcome = _run(app, work)
    assert first == "event: job"
    assert (state, outcome) == ("running", "result")


def test_a_quiet_stream_sends_keepalives(tmp_path, project, commands, monkeypatch):
    from chitragupta.webapp._routes import jobs as jobs_routes

    monkeypatch.setattr(jobs_routes, "KEEPALIVE", 0.05)
    gate = tmp_path / "go"
    commands[1]["steps"] = [{"wait": str(gate)}]
    app = build_app(
        port=PORT,
        token="t" * 43,
        static_dir=make_app_dir(tmp_path / "app"),
        sessions=idle_sessions(tmp_path),
    )

    async def work(client):
        job_id = (await client.post("/api/corpus/sync", json={})).json()["job"]["id"]
        seen = []
        async with client.stream("GET", f"/api/jobs/{job_id}/events") as got:
            async for line in got.aiter_lines():
                seen.append(line)
                if line == ": keepalive":
                    gate.touch()
        return seen

    seen = _run(app, work)
    assert ": keepalive" in seen and seen[-2].startswith('data: {"kind":"job"')
    assert json.loads(seen[-2].removeprefix("data: "))["job"]["state"] == "ended"


@pytest.mark.parametrize(
    "body",
    [
        {"stages": []},
        {"stages": ["nope"]},
        {"stages": ["embed", "embed"]},
        {"stages": "embed,docling"},
        {"for_draft": ""},
        {"for_draft": "x" * 513},
        {"target": "cloud"},
        {"write": True},
    ],
)
def test_a_bad_enrich_body_is_refused_and_starts_nothing(app, commands, body):
    refused = _run(app, lambda client: client.post("/api/enrich", json=body))
    assert refused.status_code == 422
    assert commands[0] == [] and "spawned" not in commands[1]


@pytest.mark.parametrize("for_draft", ["../elsewhere/a.md", "/etc/passwd", "content/../../x.md"])
def test_a_draft_outside_the_project_is_403_and_starts_nothing(app, commands, for_draft):
    refused = _run(app, lambda client: client.post("/api/enrich", json={"for_draft": for_draft}))
    assert refused.status_code == 403
    assert refused.json()["refusal"]["reason"] == "outside_project"
    assert commands[0] == [] and "spawned" not in commands[1]


@pytest.mark.parametrize(
    "body, options",
    [
        ({}, ["--target=host"]),
        (
            {"stages": ["seed-topics", "docling"], "for_draft": "-a.md", "target": "docker"},
            ["--target=docker", "--stages=seed-topics,docling", "--for-draft=-a.md"],
        ),
        (
            {"for_draft": "content/drafts/a.md"},
            ["--target=host", "--for-draft=content/drafts/a.md"],
        ),
    ],
)
def test_an_enrich_body_becomes_the_clis_options(app, commands, body, options):
    async def work(client):
        started = await client.post("/api/enrich", json=body)
        await _events(client, started.json()["job"]["id"])
        return started

    started = _run(app, work)
    assert started.status_code == 202 and started.json()["job"]["verb"] == "enrich"
    assert commands[0] == [("enrich", options)]


def test_an_enrich_stopped_inside_a_stage_ends_interrupted(app, commands):
    stage = {"kind": "stage", "name": "docling"}
    commands[1]["steps"] = [{"emit": stage}, {"spin": 60}]

    async def work(client):
        job_id = (await client.post("/api/enrich", json={})).json()["job"]["id"]
        runner = app.app.state.jobs
        reader = runner.attach(runner.current, 0)
        await kit.until(reader, lambda e: e["event"] == "stage")
        await client.post(f"/api/jobs/{job_id}/cancel")
        return await drained(reader)

    found = _run(app, work)
    assert kinds(found)[-3:] == ["job", "interrupted", "job"]
    assert found[-1]["data"]["job"]["exit_code"] == 130


BOOK = "content/drafts/twin-basics"
ASSEMBLE = "/api/draft/book/assemble"


@pytest.fixture(autouse=True)
def _drafts_of_the_project(project, monkeypatch):
    monkeypatch.setattr(config, "DRAFTS_DIR", project / "content" / "drafts")


@pytest.mark.parametrize(
    "body",
    [
        {"book": BOOK},
        {"book": BOOK, "confirmed": False},
        {"book": "content/drafts", "confirmed": True},
        {"book": "papers/x", "confirmed": True},
        {"book": "content/drafts/../x", "confirmed": True},
        {"book": BOOK, "confirmed": True, "author": ""},
        {"book": BOOK, "confirmed": True, "author": "A\nB"},
        {"book": BOOK, "confirmed": True, "write": True},
        {"confirmed": True},
    ],
)
def test_an_unconfirmed_or_malformed_assembly_is_refused_and_starts_nothing(app, commands, body):
    refused = _run(app, lambda client: client.post(ASSEMBLE, json=body))
    assert refused.status_code == 422
    assert commands[0] == [] and "spawned" not in commands[1]


@pytest.mark.parametrize(
    "extra, options",
    [
        ({}, []),
        ({"author": "A. Guest"}, ["--author=A. Guest"]),
        ({"author": "--evil"}, ["--author=--evil"]),
        ({"pdf": False}, ["--no-pdf"]),
        ({"style": True, "verbatim": True}, ["--style", "--verbatim"]),
        (
            {"author": "G", "pdf": False, "style": True, "verbatim": True},
            ["--author=G", "--no-pdf", "--style", "--verbatim"],
        ),
    ],
)
def test_a_confirmed_assembly_starts_one_job_for_its_book_with_its_options(
    app, commands, extra, options
):
    async def work(client):
        started = await client.post(ASSEMBLE, json={"book": BOOK, "confirmed": True, **extra})
        found = await _events(client, started.json()["job"]["id"])
        return started, found, await client.get("/api/jobs/current", params={"lane": "assemble"})

    started, found, current = _run(app, work)
    assert started.status_code == 202
    assert commands[0] == [("draft book assemble", [*options, BOOK])]
    assert mismatch(started.json(), "api job") is None
    job = started.json()["job"]
    assert (job["verb"], job["subject"], job["state"]) == ("draft book assemble", BOOK, "running")
    assert current.json()["job"]["id"] == job["id"] and current.json()["job"]["outcome"] == "result"
    assert kinds(found) == ["job", "start", "result", "job"]


def test_an_assembly_and_a_sync_run_side_by_side_and_each_lane_has_its_own_conflict(
    app, commands, tmp_path
):
    gate = tmp_path / "go"
    commands[1]["steps"] = [{"raw": "running\n"}, {"wait": str(gate)}]
    body = {"book": BOOK, "confirmed": True}

    async def work(client):
        first = await client.post(ASSEMBLE, json=body)
        sync = await client.post("/api/corpus/sync", json={})
        await kit.under_way(*app.app.state.jobs.slots.values())
        again = await client.post(ASSEMBLE, json=body)
        sync_again = await client.post("/api/corpus/sync", json={})
        lanes = [
            (await client.get("/api/jobs/current", params={"lane": lane})).json()["job"]
            for lane in ("sync", "assemble")
        ]
        default = (await client.get("/api/jobs/current")).json()["job"]
        gate.touch()
        for job in lanes:
            await _events(client, job["id"])
        return first, sync, again, sync_again, lanes, default

    first, sync, again, sync_again, lanes, default = _run(app, work)
    assert [first.status_code, sync.status_code] == [202, 202]
    assert again.status_code == 409 and sync_again.status_code == 409
    assert again.json()["refusal"]["message"] == _jobs.BUSY["assemble"]
    assert sync_again.json()["refusal"]["message"] == _jobs.BUSY["sync"]
    assert [job["verb"] for job in lanes] == ["corpus sync", "draft book assemble"]
    assert default["id"] == lanes[0]["id"]


def test_a_lane_that_is_not_one_is_refused(app, commands):
    refused = _run(app, lambda client: client.get("/api/jobs/current", params={"lane": "other"}))
    assert refused.status_code == 422


def test_no_assembly_yet_is_no_job(app, commands):
    answer = _run(app, lambda client: client.get("/api/jobs/current", params={"lane": "assemble"}))
    assert answer.json() == {"job": None}


def test_a_running_assembly_is_stopped_by_its_own_id_and_its_lane_is_free_after(
    app, commands, tmp_path
):
    commands[1]["steps"] = [{"wait": str(tmp_path / "never")}]
    body = {"book": BOOK, "confirmed": True}

    async def work(client):
        started = (await client.post(ASSEMBLE, json=body)).json()["job"]
        stopped = await client.post(f"/api/jobs/{started['id']}/cancel")
        found = await _events(client, started["id"])
        commands[1]["steps"] = []
        again = await client.post(ASSEMBLE, json=body)
        await _events(client, again.json()["job"]["id"])
        return stopped, found, again

    stopped, found, again = _run(app, work)
    assert stopped.status_code == 202 and stopped.json()["job"]["verb"] == "draft book assemble"
    assert found[-1]["data"]["job"]["outcome"] in ("stopped", "interrupted")
    assert again.status_code == 202


def test_assemble_options_put_the_book_last_and_never_read_a_value_as_an_option():
    body = AssembleBody(book=BOOK, confirmed=True, author="-x", style=True)
    assert assemble_options(body) == ["--author=-x", "--style", BOOK]


def test_a_server_started_below_the_project_root_still_names_the_book_from_the_root(
    app, commands, project, monkeypatch
):
    below = project / "content"
    below.mkdir(exist_ok=True)
    monkeypatch.chdir(below)

    async def work(client):
        started = await client.post(ASSEMBLE, json={"book": BOOK, "confirmed": True})
        await _events(client, started.json()["job"]["id"])
        return started

    started = _run(app, work)
    assert commands[0] == [("draft book assemble", ["drafts/twin-basics"])]
    assert started.json()["job"]["subject"] == BOOK
