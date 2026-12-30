import asyncio
import json
import os

import pytest

from chitragupta.core import config, tokens
from chitragupta.core.policy.actions import Command
from chitragupta.core.review.reader import build_reader
from chitragupta.webapp.agent import _reading
from chitragupta.webapp.agent._session_kit import NoReading, Saving
from chitragupta.webapp.agent.adapter import Background
from chitragupta.webapp.agent.scope_files import ScopeDirectory
from chitragupta.webapp.agent.session import Session
from tests.core.review.reader_kit import (  # noqa: F401
    correction,
    draft,
    hand_over,
    handoff,
    read_as,
    report_json,
    wording,
)
from tests.webapp.agent.agent_app import TAB, bash, eventually, opened, prompt, served, steps
from tests.webapp.agent.bound_app import bound_agent
from tests.webapp.agent.test_session import Scripted, _drained, _layout, _request

SUB = "agent-1"
AID = "python -m chitragupta.review reader content/drafts/dt/survey.md"
READS = f"{AID} --card mine"
BRIEF = f"{READS} --brief"
READING_MD = ".claude/skills/reader-read-through/references/reading.md"


def command(line, call="c1", agent=SUB):
    fields = {"call": call, "tool": "Bash", "subject": line}
    return {"kind": "command", "seq": 0, "agent": agent, **fields}


def result(call="c1", ok=True, output="", agent=SUB):
    fields = {"call": call, "ok": ok, "output": output, "truncated": False}
    return {"kind": "result", "seq": 0, "agent": agent, **fields}


def ended(stop="done"):
    return {"kind": "turn_end", "seq": 0, "agent": None, "stop": stop, "session_id": "s"}


def lost(fatal=True):
    return {"kind": "error", "seq": 0, "agent": None, "message": "It exited.", "fatal": fatal}


BEGUN = [command(BRIEF), result()]


class Told(Scripted):
    interrupts = 0

    async def interrupt(self):
        self.interrupts += 1


@pytest.fixture
def made(tmp_path, draft):  # noqa: F811
    scopes, adapter = ScopeDirectory(tmp_path), Told()
    layout = _layout(tmp_path, scopes, config.PROJECT_ROOT)
    return Session(lambda _file: adapter, scopes.new_file(), layout), adapter


def play(made, *turns):
    """Each step is an item the agent sends, or a call on the session."""
    session, adapter = made

    async def body():
        await session.start()
        await session.prompt("read it")
        for step in turns:
            if callable(step):
                found = step(session)
                if asyncio.iscoroutine(found):
                    await found
            else:
                adapter.queue.put_nowait(step)
            await _drained(adapter)
            await asyncio.gather(*session._marks)
        return told(session)

    return asyncio.run(body())


def told(session):
    return [e for e in session.buffer.after(0) if e["kind"] == "reading"]


def states(events):
    return [event["state"] for event in events]


def test_the_command_that_starts_a_reading_shows_it_with_its_draft_card_and_time(made):
    (event,) = play(made, *BEGUN)
    assert (event["draft"], event["card"], event["state"]) == (
        "content/drafts/dt/survey.md",
        "mine",
        "reading",
    )
    assert event["started"].endswith("+00:00") and event["says"] is None


@pytest.mark.parametrize(
    "line",
    [
        f"{READS} --bri",
        f"{BRIEF} --alone",
        f"{BRIEF} 2>&1",
        "python -P -m chitragupta.review reader ./content/drafts/dt/survey.md --brief --card=mine",
    ],
)
def test_any_spelling_the_policy_reads_starts_one(made, line):
    assert [event["draft"] for event in play(made, command(line))] == [
        "content/drafts/dt/survey.md"
    ]


@pytest.mark.parametrize(
    "line",
    [
        "ls content",
        f"echo {BRIEF}",
        f"{BRIEF} && ls",
        f"{AID} --brief",
        f"{AID} other.md --card mine --brief",
        "python -m chitragupta.review reader notes.md --card mine --brief",
        "python -m chitragupta.review reader ../survey.md --card mine --brief",
        "python -m chitragupta.review feedback content/drafts/dt/survey.md",
        f"{READS} --move-to other",
        f"{READS} --what --brief",
        f"{READS} --brief --card other",
        READS,
        AID,
    ],
)
def test_a_command_that_is_no_certain_sign_shows_nothing(made, line):
    assert play(made, command(line)) == []


def test_the_conversation_itself_reads_only_once_it_opened_the_readers_instructions(made):
    alone = command(BRIEF, agent=None)
    assert play(made, alone) == []


def test_a_conversation_that_reads_by_itself_is_shown(made):
    opened_it = command(READING_MD, call="c0", agent=None)
    assert states(play(made, opened_it, command(BRIEF, agent=None))) == ["reading"]


def test_the_instructions_opened_in_an_earlier_request_do_not_count(made):
    found = play(
        made,
        command(READING_MD, call="c0", agent=None),
        ended(),
        lambda session: session.prompt("what does the card say?"),
        command(BRIEF, agent=None),
    )
    assert found == []


def test_the_brief_run_twice_is_one_reading(made):
    assert states(play(made, *BEGUN, command(BRIEF, "c2"), result("c2"))) == ["reading"]


def filing(draft, *findings, **more):  # noqa: F811
    def run(_session):
        hand_over(draft, list(findings), **more)
        build_reader(draft, card="mine", formats=("md",))

    return run


SAVES = command(READS, "c3")


def test_a_filed_reading_is_saving_and_then_done_with_the_counts(made, draft):  # noqa: F811
    found = play(made, *BEGUN, SAVES, filing(draft, wording(), correction()), result("c3"), ended())
    assert states(found) == ["done"]
    assert found[0]["says"] == "Saved: 1 wording, 1 correction."
    assert states(play_live(made)) == []


def play_live(made):
    return [e for e in told(made[0]) if e["state"] in ("reading", "saving", "stopping")]


def live(made, *turns):
    session, adapter = made
    seen = []

    async def body():
        await session.start()
        subscriber = session.attach()
        await session.prompt("read it")
        for step in turns:
            if callable(step):
                found = step(session)
                if asyncio.iscoroutine(found):
                    await found
            else:
                adapter.queue.put_nowait(step)
            await _drained(adapter)
            await asyncio.gather(*session._marks)
        while not subscriber._queue.empty():
            seen.append(await subscriber.get())

    asyncio.run(body())
    return [event for event in seen if event["kind"] == "reading"]


def test_the_page_hears_each_change_once_in_order(made, draft):  # noqa: F811
    found = live(made, *BEGUN, SAVES, filing(draft, wording()), result("c3"), ended())
    assert states(found) == ["reading", "saving", "done"]
    assert len({event["id"] for event in found}) == 1


def test_a_draft_edited_meanwhile_is_said_with_the_counts(made, draft):  # noqa: F811
    found = play(
        made, *BEGUN, SAVES, filing(draft, wording(), as_read="0" * 12), result("c3"), ended()
    )
    assert found[0]["says"] == "Saved: 1 wording, 0 corrections. The draft changed meanwhile."


def test_an_earlier_report_is_never_taken_for_this_reading(made, draft, monkeypatch):  # noqa: F811
    read_as(draft, [wording()])
    monkeypatch.setattr(_reading, "utc_now", lambda: "2999-01-01T00:00:00+00:00")
    found = play(made, *BEGUN, SAVES, result("c3"), ended())
    assert (found[0]["state"], found[0]["says"]) == (
        "failed",
        f"Nothing was saved: {_reading.NOT_HANDED}",
    )


REFUSED = "Exit code 1\n[error] Every finding given was left out.\n  Finding 1 of those given: x\n"


def test_a_refused_filing_goes_on_reading_and_a_mended_one_is_done(made, draft):  # noqa: F811
    refused = result("c3", ok=False, output=REFUSED)
    found = live(made, *BEGUN, SAVES, refused)
    assert states(found) == ["reading", "saving", "reading"]


def test_a_filing_refused_and_mended_ends_with_the_counts(made, draft):  # noqa: F811
    found = play(
        made,
        *BEGUN,
        SAVES,
        result("c3", ok=False, output=REFUSED),
        command(READS, "c4"),
        filing(draft, wording()),
        result("c4"),
        ended(),
    )
    assert states(found) == ["done"]


def test_a_filing_refused_for_good_says_the_commands_first_line(made):
    found = play(made, *BEGUN, SAVES, result("c3", ok=False, output=REFUSED), ended())
    assert found[0]["says"] == "Nothing was saved: Every finding given was left out."


def test_a_refusal_with_no_words_still_says_that_it_was_refused(made):
    found = play(made, *BEGUN, SAVES, result("c3", ok=False), ended())
    assert found[0]["says"] == f"Nothing was saved: {_reading.REFUSED}"


def test_a_brief_that_is_refused_ends_the_reading_with_its_reason(made):
    found = play(made, command(BRIEF), result(ok=False, output="There is no card named `mine`."))
    assert (found[0]["state"], found[0]["says"]) == (
        "failed",
        "Nothing was saved: There is no card named `mine`.",
    )


@pytest.mark.parametrize(
    ("last", "why"),
    [
        (ended(), _reading.SILENT),
        (ended("interrupted"), _reading.STOPPED),
        (ended("error"), _reading.ERRORED),
        (lost(), "It exited."),
    ],
)
def test_a_request_that_ends_ends_the_reading(made, last, why):
    found = play(made, *BEGUN, last)
    assert (found[0]["state"], found[0]["says"]) == ("failed", f"Nothing was saved: {why}")


def test_an_error_the_agent_goes_on_from_ends_nothing(made):
    assert states(play(made, *BEGUN, lost(fatal=False))) == ["reading"]


def test_a_reader_that_runs_on_past_the_request_is_still_reading(made):
    running = [Background((SUB,)), *BEGUN, ended()]
    assert states(play(made, *running)) == ["reading"]


def test_a_reader_in_the_background_ends_with_it_even_while_another_works(made):
    found = play(made, Background((SUB, "b")), *BEGUN, ended(), Background(("b",)))
    assert (found[0]["state"], found[0]["says"]) == (
        "failed",
        f"Nothing was saved: {_reading.SILENT}",
    )


def test_a_reader_no_background_list_names_ends_with_the_last_of_them(made):
    found = play(made, Background(("task",)), *BEGUN, ended(), Background(()))
    assert states(found) == ["failed"]


def test_background_work_that_ends_during_the_request_ends_no_reading(made):
    assert states(play(made, Background(("task",)), *BEGUN, Background(()))) == ["reading"]


def test_a_new_request_keeps_a_reading_that_runs_on_for_a_page_opened_later(made):
    again = [Background((SUB,)), *BEGUN, ended(), lambda session: session.prompt("and now?")]
    assert states(play(made, *again)) == ["reading"]


def cancel(session):
    (event,) = play_live((session, None))
    return session.cancel_reading(event["id"])


def test_cancel_stops_the_request_and_takes_the_hand_over_away(made, draft):  # noqa: F811
    read_as(draft, [wording()])
    before = report_json(draft).read_bytes()

    def written(_session):
        hand_over(draft, [correction()])

    found = live(made, *BEGUN, written, cancel, ended("interrupted"))
    assert states(found) == ["reading", "stopping", "cancelled"]
    assert found[-1]["says"] == "Cancelled. Nothing was saved."
    assert made[1].interrupts == 1
    assert not handoff(draft).exists()
    assert report_json(draft).read_bytes() == before


def test_a_first_command_refused_by_a_cancel_is_a_cancel(made):
    refused = result(ok=False, output="The person cancelled.")
    found = play(made, command(BRIEF), cancel, refused, ended("interrupted"))
    assert states(found) == ["cancelled"]


def test_cancel_leaves_a_hand_over_older_than_the_reading(made, draft):  # noqa: F811
    hand_over(draft, [correction()])
    os.utime(handoff(draft), (1, 1))
    assert states(play(made, *BEGUN, cancel, ended("interrupted"))) == ["cancelled"]
    assert handoff(draft).is_file()


def test_cancel_with_no_hand_over_is_quiet(made, draft):  # noqa: F811
    assert states(play(made, *BEGUN, cancel, ended("interrupted"))) == ["cancelled"]


def test_a_hand_over_that_cannot_be_deleted_is_said_in_the_log(made, monkeypatch, caplog):
    def refuse(*_):
        raise PermissionError("no")

    monkeypatch.setattr(_reading, "discard", refuse)
    assert states(play(made, *BEGUN, cancel, ended("interrupted"))) == ["cancelled"]
    assert "PermissionError" in caplog.text


def test_stop_in_the_agent_pane_cancels_the_reading_too(made):
    found = play(made, *BEGUN, lambda session: session.interrupt(), ended("interrupted"))
    assert states(found) == ["cancelled"]


def test_cancel_reaches_a_reader_in_the_background(made):
    found = play(made, Background((SUB,)), *BEGUN, ended(), cancel, Background(()))
    assert states(found) == ["cancelled"]


def test_nothing_the_cancelled_reader_still_asks_for_is_allowed(made):
    late = _request("late", words(READS), agent=SUB)
    other = _request("other", words("ls content"), agent="b")
    play(made, *BEGUN, cancel, late, command(READS, "c9"), other)
    answers = {request: (allow, said) for request, allow, said in made[1].answers}
    assert answers["late"][0] is False and "cancelled" in answers["late"][1]
    assert answers["other"][0] is True
    assert states(told(made[0])) == ["stopping"]


def words(line):
    return Command(line)


def test_cancel_is_refused_once_saving_began_and_once_it_is_over(made):
    def refused(error):
        async def attempt(session):
            ident = told(session)[-1]["id"]
            with pytest.raises(error):
                await session.cancel_reading(ident)

        return attempt

    play(made, *BEGUN, SAVES, refused(Saving), result("c3", ok=False), ended(), refused(NoReading))
    assert made[1].interrupts == 0


def test_stop_while_saving_says_what_the_report_holds(made, draft):  # noqa: F811
    stopped = [lambda session: session.interrupt(), ended("interrupted")]
    found = play(made, *BEGUN, SAVES, filing(draft, wording()), *stopped)
    assert (found[0]["state"], found[0]["says"]) == ("done", "Saved: 1 wording, 0 corrections.")


def test_stop_before_the_report_was_written_says_that_nothing_was_saved(made):
    found = play(made, *BEGUN, SAVES, ended("interrupted"))
    assert found[0]["says"] == f"Nothing was saved: {_reading.STOPPED}"


def test_a_request_that_ends_while_the_report_is_looked_up_is_told_once(made, draft):  # noqa: F811
    session, adapter = made

    async def body():
        await session.start()
        await session.prompt("read it")
        slow = asyncio.Event()

        async def run(fn, *args):
            await slow.wait()
            return fn(*args)

        for item in (*BEGUN, SAVES):
            adapter.queue.put_nowait(item)
        await _drained(adapter)
        filing(draft, wording())(session)
        session._run = run
        for item in (result("c3"), ended()):
            adapter.queue.put_nowait(item)
        await _drained(adapter)
        slow.set()
        await asyncio.gather(*session._marks)
        return told(session)

    assert states(asyncio.run(body())) == ["done"]


def test_a_report_that_cannot_be_read_says_where_to_look(made, monkeypatch, caplog):
    def broken(*_):
        raise OSError("gone")

    monkeypatch.setattr(_reading, "outcome", broken)
    found = play(made, *BEGUN, SAVES, result("c3"), ended())
    assert (found[0]["state"], found[0]["says"]) == ("failed", _reading.UNKNOWN)
    assert "OSError" in caplog.text


def test_a_stream_that_breaks_ends_the_reading(made):
    session, adapter = made

    async def body():
        await session.start()
        await session.prompt("read it")
        for item in (*BEGUN, RuntimeError("protocol")):
            adapter.queue.put_nowait(item)
        await session._reading
        return told(session)

    (event,) = asyncio.run(body())
    assert event["says"] == f"Nothing was saved: {_reading.CRASHED}"


def test_a_new_conversation_forgets_the_reading(made):
    assert play(made, *BEGUN, ended(), lambda session: session.renew()) == []


def test_two_cards_read_at_once_are_two_readings(made):
    other = command(BRIEF.replace("mine", "ece"), "d1", agent="agent-2")
    found = play(made, *BEGUN, other, result("d1"))
    assert [(event["card"], event["state"]) for event in found] == [
        ("mine", "reading"),
        ("ece", "reading"),
    ]


def test_a_readings_tokens_are_marked_for_its_draft(made, monkeypatch):
    marked = []
    monkeypatch.setattr(tokens, "mark_run", lambda *args: marked.append(args[2]))
    play(made, lambda _: setattr(made[1], "session_id", "s1"), *BEGUN, ended())
    assert marked == ["content/drafts/dt/survey.md"]


async def _cancelled(client, ident, tab=TAB):
    return await client.post("/api/agent/reading/cancel", json={"tab": tab, "id": ident})


SURVEY = "content/drafts/dt-overview/survey.md"
HANDOFF = "content/dossiers/dt-overview/survey/reader.json"
FOUND = json.dumps(
    {
        "card": "ece",
        "findings": [correction("Trust is behavioural as much as technical.", fix="x")],
    }
)
BRIEFED = f"python -m chitragupta.review reader {SURVEY} --card ece --brief"
FILED = f"python -m chitragupta.review reader {SURVEY} --card ece --formats md"


def _claude(root, wait):
    by = {"agent": SUB}
    write = {"tool": "Write", "input": {"file_path": HANDOFF, "content": FOUND}, "apply": True}
    pause = [{"text": "reading " * 40, "chunks": 40, "delay": 1}] if wait else []
    return [
        bash(BRIEFED, run=1, raw=True, **by),
        *pause,
        {**write, **by},
        bash(FILED, run=1, raw=True, **by),
    ]


def _codex(root, wait):
    pause = [{"text": "reading " * 40, "chunks": 40, "delay": 1}] if wait else []
    child = [
        {"command": BRIEFED, "run": True},
        *pause,
        {"patch": [HANDOFF], "content": FOUND},
        {"command": FILED, "run": True},
    ]
    return [{"spawn": "Read it", "child": child}]


def _opencode(root, wait):
    pause = [{"text": "reading " * 40, "chunks": 40, "delay": 1}] if wait else []
    given = {"filePath": str(root / HANDOFF), "content": FOUND}
    return [
        {"tool": "read", "input": {"filePath": str(root / READING_MD)}},
        {"tool": "bash", "input": {"command": BRIEFED, "description": "d"}, "run": True},
        *pause,
        {"tool": "write", "input": given, "apply": True},
        {"tool": "bash", "input": {"command": FILED, "description": "d"}, "run": True},
    ]


CALLS = {"claude": _claude, "codex": _codex, "opencode": _opencode}


@pytest.fixture(params=sorted(CALLS))
def agent(request, isolated_config, tmp_path, app_dir, monkeypatch):
    return bound_agent(tmp_path, app_dir, monkeypatch, harness=request.param), request.param


def test_each_harness_reads_a_draft_with_no_question_and_nothing_handed_over(agent):
    agent, harness = agent

    async def body():
        async with served(agent) as client, opened(client) as stream:
            session = agent.sessions.session(TAB)
            await eventually(lambda: session.adapter.note is None)
            await prompt(client, steps(*CALLS[harness](agent.root, False)))
            return await stream.until(
                lambda e: e["kind"] == "reading" and e["state"] in ("done", "failed")
            )

    found = asyncio.run(asyncio.wait_for(body(), 60))
    assert not [event for event in found if event["kind"] in ("approval", "refusal")]
    assert [e["draft"] for e in found if e["kind"] == "reading"][:1] == [SURVEY]
    assert states(e for e in found if e["kind"] == "reading") == ["reading", "saving", "done"]
    assert next(e for e in found if e["kind"] == "session")["scope"] == "read"


def test_the_page_cancels_a_reading_in_each_harness(agent):
    agent, harness = agent

    async def body():
        async with served(agent) as client, opened(client) as stream:
            session = agent.sessions.session(TAB)
            await eventually(lambda: session.adapter.note is None)
            await prompt(client, steps(*CALLS[harness](agent.root, True)))
            begun = (await stream.until(lambda e: e["kind"] == "reading"))[-1]
            assert (await _cancelled(client, "nothing")).status_code == 404
            assert (await _cancelled(client, begun["id"])).status_code == 202
            over = await stream.until(
                lambda e: e["kind"] == "reading" and e["state"] == "cancelled"
            )
            await eventually(lambda: not session.working)
            return over

    asyncio.run(asyncio.wait_for(body(), 60))
    assert not (agent.root / HANDOFF).exists()
    assert not (agent.root / "content/review/dt-overview/survey.reader.json").exists()
