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


def _running(made, run):
    session, adapter = made
    found = Session(lambda _file: adapter, session.scope_file, session.layout, run=run)
    return found, adapter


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
        f"ls content; {BRIEF}",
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
        f"{BRIEF} || ls",
        f"{AID} --brief",
        f"{AID} other.md --card mine --brief",
        "python -m chitragupta.review reader notes.md --card mine --brief",
        "python -m chitragupta.review reader ../survey.md --card mine --brief",
        "python -m chitragupta.review feedback content/drafts/dt/survey.md",
        f"{READS} --knows 3fa9c21a",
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
    assert found[0]["says"] == "Saved: 1 wording, 0 corrections. The draft changed since."


def test_an_earlier_report_is_never_taken_for_this_reading(made, draft):  # noqa: F811
    read_as(draft, [wording()])
    found = play(made, *BEGUN, SAVES, result("c3"), ended())
    assert (found[0]["state"], found[0]["says"]) == (
        "failed",
        f"Nothing was saved: {_reading.UNSAVED}",
    )


REFUSED = (
    "Exit code 1\n[error] Every finding given was left out, so nothing was filed and no report "
    "was changed.\n  Finding 1 of those given: x\n"
)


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
        hand_over(draft, [correction()], card="mine")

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
    slow = asyncio.Event()

    async def run(fn, *args):
        await slow.wait()
        return fn(*args)

    session, adapter = _running(made, run)

    async def body():
        await session.start()
        await session.prompt("read it")

        for item in (*BEGUN, SAVES):
            adapter.queue.put_nowait(item)
        await _drained(adapter)
        filing(draft, wording())(session)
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

    monkeypatch.setattr(_reading, "saved_since", broken)
    found = play(made, *BEGUN, SAVES, result("c3"), ended())
    assert (found[0]["state"], found[0]["says"]) == ("failed", _reading.UNKNOWN)
    assert "OSError" in caplog.text


def test_a_stream_that_breaks_ends_the_reading(made, draft):  # noqa: F811
    session, adapter = made

    async def body():
        await session.start()
        await session.prompt("read it")
        for item in BEGUN:
            adapter.queue.put_nowait(item)
        await _drained(adapter)
        hand_over(draft, [wording()], card="mine")
        adapter.queue.put_nowait(RuntimeError("protocol"))
        await session._reading
        await asyncio.gather(*session._marks)
        return told(session)

    (event,) = asyncio.run(body())
    assert event["says"] == f"Nothing was saved: {_reading.CRASHED}"
    assert not handoff(draft).exists()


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


def test_a_later_requests_tokens_are_not_the_readings(made, monkeypatch):
    marked = []
    monkeypatch.setattr(tokens, "mark_run", lambda *args: marked.append(args[2]))
    play(
        made,
        lambda _: setattr(made[1], "session_id", "s1"),
        *BEGUN,
        ended(),
        lambda session: session.prompt("something else"),
        ended(),
    )
    assert marked == ["content/drafts/dt/survey.md"]


HANDOFF_OF = "content/dossiers/dt/survey/reader.json"
CHAIN = f"ls content; python -m chitragupta.draft gate content/drafts/dt/survey.md && {READS}"


def test_a_filing_at_the_end_of_a_chain_is_followed_to_its_counts(made, draft):  # noqa: F811
    saves = command(CHAIN, "c3")
    found = live(made, *BEGUN, saves, filing(draft, wording()), result("c3"), ended())
    assert states(found) == ["reading", "saving", "done"]


def test_a_chain_that_fails_is_not_quoted_for_what_another_command_printed(made):
    failed = result("c3", ok=False, output="a citation is unknown")
    found = play(made, *BEGUN, command(CHAIN, "c3"), failed, ended())
    assert found[0]["says"] == f"Nothing was saved: {_reading.REFUSED}"


@pytest.mark.parametrize(
    "ends",
    [
        (ended(),),
        (ended("interrupted"),),
        (ended("error"),),
        (lost(),),
        (lambda session: session.interrupt(), ended("interrupted")),
        (result(ok=False, output="no"),),
        (Background((SUB,)), ended(), Background(())),
    ],
)
def test_no_ending_says_that_nothing_was_saved_when_a_report_was(made, draft, ends):  # noqa: F811
    unheard = filing(draft, wording())
    found = (
        play(made, *BEGUN[: 1 if ends[0]["kind"] == "result" else 2], unheard, *ends)
        if (isinstance(ends[0], dict))
        else play(made, *BEGUN, unheard, *ends)
    )
    assert (found[0]["state"], found[0]["says"]) == ("done", "Saved: 1 wording, 0 corrections.")
    assert found[0]["open"] == 1


def scoped(made):
    return made[0].scope_file.scope.readings


MINE = (("content/drafts/dt/survey.md", "mine"),)


def test_the_scope_follows_the_reading_while_its_line_can_be_shown(made, draft):  # noqa: F811
    seen = []

    def look(session):
        seen.append(session.scope_file.scope.readings)

    attached = [lambda session: session.attach() and None, look]
    steps_ = [*BEGUN, look, *attached, lambda session: session.detach(), look]
    play(made, *steps_, *attached, cancel, look, ended("interrupted"), look)
    assert seen == [(), MINE, (), MINE, (), ()]


def test_what_began_to_be_saved_in_sight_is_saved_while_the_page_loads_again(made):
    seen = []

    def look(session):
        seen.append(session.scope_file.scope.readings)

    away = lambda session: session.detach()  # noqa: E731
    play(made, lambda s: s.attach() and None, *BEGUN, SAVES, away, look, result("c3"), look)
    assert seen == [MINE, ()]


def test_a_scope_that_cannot_be_written_follows_nothing(made, monkeypatch, caplog):
    def refuse(*_):
        raise PermissionError("no")

    monkeypatch.setattr(made[0].scope_file, "write", refuse)
    play(made, lambda session: session.attach() and None, *BEGUN)
    assert scoped(made) == () and "PermissionError" in caplog.text


def test_two_readers_of_one_draft_and_card_end_with_the_last(made, draft):  # noqa: F811
    other = [command(BRIEF, "d1", "agent-2"), result("d1", agent="agent-2")]
    first = [SAVES, filing(draft, wording()), result("c3")]
    last = [command(READS, "d2", "agent-2"), filing(draft, correction()), result("d2")]
    found = live(made, *BEGUN, *other, *first, *last, ended())
    assert states(found) == ["reading", "saving", "reading", "saving", "done"]
    again = "It replaces 1 earlier one it did not find again."
    assert found[-1]["says"] == f"Saved: 0 wording, 1 correction. {again}"


def test_a_reader_that_saved_nothing_beside_one_that_did_is_said(made, draft):  # noqa: F811
    other = command(BRIEF, "d1", "agent-2")
    first = [SAVES, filing(draft, wording()), result("c3")]
    found = play(made, *BEGUN, other, *first, ended())
    says = "Saved: 1 wording, 0 corrections. 1 of 2 readers saved nothing."
    assert (found[0]["state"], found[0]["says"]) == ("done", says)


def test_cancel_stops_every_reader_of_the_reading(made):
    other = [command(BRIEF, "d1", "agent-2"), result("d1", agent="agent-2")]
    late = [command(BRIEF, "e1", "agent-3"), command(READS, "e2", "agent-4")]
    asks = [_request(f"r{n}", words(READS), agent=f"agent-{n}") for n in (2, 3, 4)]
    play(made, *BEGUN, *other, cancel, *late, *asks)
    assert [allow for _, allow, _ in made[1].answers] == [False] * 3


def test_a_filing_begun_again_while_the_last_one_is_looked_up_is_waited_for(
    made,
    draft,  # noqa: F811
):
    gates = [asyncio.Event() for _ in range(3)]
    calls = iter(gates)

    async def run(fn, *args):
        await next(calls).wait()
        return fn(*args)

    session, adapter = _running(made, run)

    async def body():
        await session.start()
        await session.prompt("read it")

        for items in ((*BEGUN, SAVES, result("c3")), (command(READS, "c4"),)):
            for item in items:
                adapter.queue.put_nowait(item)
            await _drained(adapter)
        gates[0].set()
        await asyncio.gather(*session._marks)
        between = told(session)
        filing(draft, wording())(session)
        gates[1].set()
        gates[2].set()
        adapter.queue.put_nowait(result("c4"))
        await _drained(adapter)
        await asyncio.gather(*session._marks)
        return between, told(session)

    between, after = asyncio.run(body())
    assert (states(between), states(after)) == (["saving"], ["done"])


@pytest.mark.parametrize("card, stays", [("ece", True), (None, True), ("mine", False)])
def test_cancel_takes_only_this_readings_hand_over(made, draft, card, stays):  # noqa: F811
    more = {"card": card} if card else {}
    play(
        made,
        *BEGUN,
        lambda _: hand_over(draft, [wording()], **more),
        cancel,
        ended("interrupted"),
    )
    assert handoff(draft).exists() is stays


@pytest.mark.parametrize("who, stays", [(SUB, False), ("agent-2", True)])
def test_a_nameless_hand_over_goes_when_its_reader_was_heard_to_write_it(
    made,
    draft,  # noqa: F811
    who,
    stays,
):
    wrote = {**command(f"content/x.md, ./{HANDOFF_OF}", "w1", who), "tool": "apply_patch"}
    play(
        made,
        *BEGUN,
        wrote,
        lambda _: hand_over(draft, [wording()]),
        cancel,
        ended("interrupted"),
    )
    assert handoff(draft).exists() is stays


@pytest.mark.parametrize("last", [lambda session: session.renew(), lost()])
def test_a_conversation_that_is_gone_leaves_no_hand_over_waiting(made, draft, last):  # noqa: F811
    play(made, *BEGUN, lambda _: hand_over(draft, [wording()], card="mine"), last)
    assert not handoff(draft).exists()


def test_a_request_that_ends_as_the_conversation_closes_leaves_no_hand_over_waiting(
    made,
    draft,  # noqa: F811
):
    session, adapter = made
    stop = adapter.stop

    async def ends_first():
        adapter.queue.put_nowait(ended())
        await _drained(adapter)
        await stop()

    adapter.stop = ends_first
    play(
        made,
        *BEGUN,
        lambda _: hand_over(draft, [wording()], card="mine"),
        lambda _: session.close(),
    )
    assert not handoff(draft).exists()


def test_a_request_that_ends_leaves_the_hand_over(made, draft):  # noqa: F811
    play(made, *BEGUN, lambda _: hand_over(draft, [wording()], card="mine"), ended())
    assert handoff(draft).is_file()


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


@pytest.mark.parametrize("begun", [False, True], ids=["unfollowed", "another card"])
def test_no_harness_saves_a_report_nobody_follows_without_asking(agent, begun):
    agent, harness = agent
    calls = CALLS[harness](agent.root, False)
    if harness == "codex":
        child = calls[0]["child"]
        calls[0]["child"] = [{"command": BRIEFED.replace("ece", "me")}, *child[1:]]
        calls[0]["child"] = calls[0]["child"] if begun else child[1:]
    else:
        at = next(i for i, each in enumerate(calls) if BRIEFED in json.dumps(each))
        other = json.loads(json.dumps(calls[at]).replace("--card ece", "--card me"))
        calls[at : at + 1] = [other] if begun else []

    async def body():
        async with served(agent) as client, opened(client) as stream:
            session = agent.sessions.session(TAB)
            await eventually(lambda: session.adapter.note is None)
            await prompt(client, steps(*calls))
            return (await stream.until(lambda e: e["kind"] == "approval"))[-1]

    asked = asyncio.run(asyncio.wait_for(body(), 60))
    assert (asked["reason"], asked["answers"]) == ("reading", ["once", "deny"])
    assert SURVEY in asked["card"] and SURVEY in asked["why"]
    # Codex's patch gives the policy no text, so its write is held to the draft and its command asks.
    assert (agent.root / HANDOFF).exists() is (harness == "codex" and begun)
    assert not (agent.root / "content/review/dt-overview/survey.reader.json").exists()
