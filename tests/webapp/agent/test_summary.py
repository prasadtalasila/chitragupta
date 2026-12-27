import asyncio
import re

import pytest

from chitragupta.core import config
from chitragupta.core.draft.query import build_query_show
from chitragupta.core.draft.query._store import attach_summary, delete, save
from chitragupta.core.draft.query._summary import summary_label, summary_prompt
from chitragupta.core.refusals import NotFound
from chitragupta.webapp.agent import _summary
from chitragupta.webapp.agent._session_kit import Busy, DraftBound, NotListed, Starting, SummaryRuns
from chitragupta.webapp.agent._summary import GONE
from chitragupta.webapp.agent.adapter import Background, Echoed
from chitragupta.webapp.agent.draft_binding import inline
from tests.core.draft.query_kit import FACTORY, OVERVIEW, para, paper, refs_of
from tests.document_schemas import mismatch
from tests.webapp.agent.agent_app import eventually, served, steps
from tests.webapp.agent.test_session import _drained, _patch, made  # noqa: F401
from tests.webapp.agent.test_session_tokens import _made
from tests.webapp.authored import SURVEY
from tests.webapp.conftest import AUTH, PORT, project  # noqa: F401

QUERY = "stale twin"
SHOWN = [
    {
        "citekey": OVERVIEW,
        "kind": "passage",
        "index": 2,
        "digest": "0" * 64,
        "number": 1,
        "text": "A stale twin.",
        "page": 4,
        "pickable": True,
    }
]
GIVEN = [{name: SHOWN[0][name] for name in ("citekey", "kind", "index", "digest")}]


def text(delta, agent=None):
    return {"kind": "text", "agent": agent, "delta": delta}


def ran(agent=None):
    return {"kind": "command", "agent": agent, "call": "c1", "tool": "Bash", "subject": "ls"}


def end(stop="done"):
    return {"kind": "turn_end", "agent": None, "stop": stop, "session_id": "s", "resume": None}


class Kit:
    def __init__(self, session, adapter):
        self.session, self.adapter = session, adapter
        self.sent = []

        async def send(said):
            self.sent.append(said)

        adapter.send = send
        self.live = None

    async def begin(self, **more):
        await self.session.start()
        self.live = self.session.attach()
        return await self.ask(**more)

    async def ask(self, **more):
        return await self.session.summarise(QUERY, "keyword", SHOWN, None, **more)

    async def say(self, *items):
        for item in items:
            self.adapter.queue.put_nowait(item)
        await _drained(self.adapter)

    def seen(self, subscriber=None):
        found, queue = [], (subscriber or self.live)._queue
        while not queue.empty():
            event = queue.get_nowait()
            if event is not None:
                found.append(event)
        return found

    def summaries(self, subscriber=None):
        return [event for event in self.seen(subscriber) if event["kind"] == "summary"]


@pytest.fixture
def kit(made):  # noqa: F811
    return Kit(*made)


def play(kit, body):
    async def whole():
        try:
            return await asyncio.wait_for(body(kit), 20)
        finally:
            await kit.session.close()

    return asyncio.run(whole())


def test_a_summary_names_the_collection_it_was_asked_in(kit):
    async def body(kit):
        await kit.begin(collection="twins")
        return kit.summaries()

    assert [event["collection"] for event in play(kit, body)] == ["twins"]


def test_the_chosen_length_reaches_the_agent_and_the_check(kit):
    async def body(kit):
        await kit.begin(words=100)
        await kit.say(text("word " * 101), end())
        return kit.summaries()

    done = play(kit, body)[-1]
    assert kit.sent == [summary_prompt(QUERY, SHOWN, 100)]
    assert (done["check"]["limit"], done["check"]["too_long"]) == (100, True)


def test_the_agent_gets_the_prompt_and_the_page_one_line(kit):
    async def body(kit):
        held = await kit.begin()
        live = kit.seen()
        replayed = kit.seen(kit.session.attach())
        return held, live, replayed

    held, live, replayed = play(kit, body)
    assert kit.sent == [summary_prompt(QUERY, SHOWN)]
    for events in (live, replayed):
        (prompt,) = [event for event in events if event["kind"] == "prompt"]
        assert prompt["text"] == summary_label(QUERY, SHOWN)
        (writing,) = [event for event in events if event["kind"] == "summary"]
        assert (writing["id"], writing["state"]) == (held, "writing")
        assert (writing["query"], writing["mode"], writing["given"]) == (QUERY, "keyword", GIVEN)
        assert (writing["text"], writing["check"], writing["why"]) == ("", None, None)
        assert mismatch(writing, "webapp agent-event") is None
    assert re.fullmatch(r"[0-9a-f]{16}", held)


def test_the_text_after_the_last_command_is_the_summary(kit):
    async def body(kit):
        held = await kit.begin()
        await kit.say(
            text("Let me look."),
            ran(),
            text("Twins "),
            ran(agent="sub"),
            text("not this", agent="sub"),
            text(f"drift [@{OVERVIEW}, p. 4].\n"),
            end(),
        )
        return held, kit.seen()

    held, events = play(kit, body)
    kinds = [event["kind"] for event in events]
    assert kinds.index("turn_end") < len(kinds) - 1 - kinds[::-1].index("summary")
    done = [event for event in events if event["kind"] == "summary"][-1]
    assert (done["id"], done["state"], done["why"], done["saved"]) == (held, "done", None, None)
    assert done["text"] == f"Twins drift [@{OVERVIEW}, p. 4]."
    assert done["check"] == {"words": 2, "limit": 200, "too_long": False, "unknown": []}
    assert mismatch(done, "webapp agent-event") is None


def test_the_kept_summary_says_who_wrote_it_and_from_what(kit):
    async def body(kit):
        held = await kit.begin()
        kit.session.models.running = "a-model"
        await kit.say(text(f"Twins [@{FACTORY}]."), end())
        await kit.session.prompt("next")
        return kit.session.summary(held)

    found = play(kit, body)
    assert (found["text"], found["harness"], found["model"]) == (
        f"Twins [@{FACTORY}].",
        "claude",
        "a-model",
    )
    assert found["given"] == GIVEN
    assert found["check"]["unknown"] == [FACTORY]
    assert found["written"][:2] == "20"


async def _stopped(kit):
    await kit.say(text("Twins"), end("interrupted"))


async def _errored(kit):
    await kit.say(text("Twins"), end("error"))


async def _fatal(kit):
    error = {"kind": "error", "agent": None, "message": "out of credit", "fatal": True}
    await kit.say(text("Twins"), error)


async def _crashed(kit):
    kit.adapter.queue.put_nowait(text("Twins"))
    kit.adapter.queue.put_nowait(RuntimeError("boom"))
    await eventually(lambda: kit.adapter.stops)


async def _renewed(kit):
    await kit.say(text("Twins"))
    await kit.session.renew()


async def _silent(kit):
    await kit.say(text(" \n"), end())


@pytest.mark.parametrize(
    "ends, why",
    [
        (_stopped, _summary.STOPPED),
        (_errored, _summary.ERRORED),
        (_fatal, "out of credit"),
        (_crashed, _summary.CRASHED),
        (_renewed, _summary.RENEWED),
        (_silent, _summary.SILENT),
    ],
)
def test_a_turn_that_gives_no_summary_says_why(kit, ends, why):
    async def body(kit):
        held = await kit.begin()
        await ends(kit)
        with pytest.raises(NotFound) as gone:
            kit.session.summary(held)
        return kit.summaries(), str(gone.value)

    found, gone = play(kit, body)
    assert [event["state"] for event in found] == ["writing", "failed"]
    assert (found[-1]["why"], found[-1]["text"]) == (why, "")
    assert gone == GONE


def test_an_error_that_is_not_fatal_ends_nothing(kit):
    async def body(kit):
        await kit.begin()
        await kit.say({"kind": "error", "agent": None, "message": "retrying", "fatal": False})
        return kit.summaries()

    assert [event["state"] for event in play(kit, body)] == ["writing"]


def test_a_page_that_attaches_later_gets_the_final_event_alone(kit):
    async def body(kit):
        await kit.begin()
        await kit.say(text("Twins drift."), end())
        return kit.summaries(kit.session.attach())

    assert [event["state"] for event in play(kit, body)] == ["done"]


def test_a_new_conversation_forgets_its_summaries(kit):
    async def body(kit):
        held = await kit.begin()
        await kit.say(text("Twins drift."), end())
        assert kit.session.summary(held)["text"] == "Twins drift."
        await kit.session.renew()
        with pytest.raises(NotFound):
            kit.session.summary(held)

    play(kit, body)


def test_only_so_much_text_is_held(kit):
    async def body(kit):
        held = await kit.begin()
        await kit.say(text("word " * 3000), text("word " * 3000), end())
        return kit.session.summary(held)

    found = play(kit, body)
    assert len(found["text"]) <= _summary.TEXT_KEPT
    assert found["check"]["too_long"] is True


def test_a_reply_to_an_ordinary_prompt_is_no_summary(kit):
    async def body(kit):
        await kit.session.start()
        kit.live = kit.session.attach()
        await kit.session.prompt("hello")
        await kit.say(text("Hi."), end())
        return kit.summaries()

    assert play(kit, body) == []


def test_busy_starting_and_bound_send_nothing(kit, monkeypatch):
    async def body(kit):
        await kit.begin()
        with pytest.raises(Busy):
            await kit.ask()
        await kit.say(end())
        kit.adapter.note = "starting"
        with pytest.raises(Starting):
            await kit.ask()
        kit.adapter.note = None
        monkeypatch.setattr(kit.session.binder, "state", lambda: {"draft": SURVEY})
        with pytest.raises(DraftBound):
            await kit.ask()
        return kit.summaries()

    found = play(kit, body)
    assert len(kit.sent) == 1
    assert {event["id"] for event in found} == {found[0]["id"]}


def test_a_stray_turns_words_are_no_part_of_the_summary(kit):
    async def body(kit):
        await kit.begin()
        await kit.say(
            text("Stray words. "), Echoed(), text(f"Twins drift [@{OVERVIEW}, p. 4]."), end()
        )
        return kit.summaries()

    assert play(kit, body)[-1]["text"] == f"Twins drift [@{OVERVIEW}, p. 4]."


def test_a_prompt_the_agent_never_got_fails_the_summary(kit):
    async def body(kit):
        async def send(_said):
            raise BrokenPipeError

        kit.adapter.send = send
        with pytest.raises(BrokenPipeError):
            await kit.begin()
        return kit.summaries()

    found = play(kit, body)
    assert [event["state"] for event in found] == ["writing", "failed"]
    assert found[-1]["why"] == _summary.ERRORED


def test_no_draft_can_be_handed_over_while_a_summary_is_written(kit, monkeypatch):
    bound = []

    async def bind(draft):
        bound.append(draft)

    monkeypatch.setattr(kit.session.binder, "bind", bind)

    async def body(kit):
        await kit.begin()
        with pytest.raises(SummaryRuns):
            await kit.session.choose(SURVEY)
        await kit.session.choose(None)
        await kit.say(text("Twins drift."), end())
        await kit.session.choose(SURVEY)

    play(kit, body)
    assert bound == [None, SURVEY]


def test_a_draft_cannot_slip_in_while_the_prompt_is_being_sent(kit, monkeypatch):
    async def body(kit):
        await kit.session.start()
        kit.live = kit.session.attach()
        gate = asyncio.Event()

        async def settle(*_args, **_kwargs):
            await gate.wait()

        monkeypatch.setattr(kit.session.models, "settle", settle)
        asked = asyncio.ensure_future(kit.ask())
        await asyncio.sleep(0)
        with pytest.raises(SummaryRuns):
            await kit.session.choose(SURVEY)
        gate.set()
        await asked

    play(kit, body)
    assert len(kit.sent) == 1


def test_a_summary_is_refused_while_a_draft_is_being_handed_over(kit, monkeypatch):
    async def body(kit):
        await kit.session.start()
        gate = asyncio.Event()

        async def bind(_draft):
            await gate.wait()

        monkeypatch.setattr(kit.session.binder, "bind", bind)
        choosing = asyncio.ensure_future(kit.session.choose(SURVEY))
        await asyncio.sleep(0)
        with pytest.raises(DraftBound):
            await kit.ask()
        gate.set()
        await choosing
        await kit.ask()

    play(kit, body)
    assert len(kit.sent) == 1


def test_a_subagent_that_outlives_the_summary_keeps_the_draft_back(kit, monkeypatch):
    bound = []

    async def bind(draft):
        bound.append(draft)

    monkeypatch.setattr(kit.session.binder, "bind", bind)

    async def body(kit):
        await kit.begin()
        await kit.say(Background(("task-1",)), text("Twins drift."), end())
        with pytest.raises(SummaryRuns):
            await kit.session.choose(SURVEY)
        await kit.session.prompt("next")
        with pytest.raises(SummaryRuns):
            await kit.session.choose(SURVEY)
        await kit.say(Background(()), end())
        await kit.session.choose(SURVEY)
        await kit.session.prompt("then")
        await kit.say(Background(("task-2",)))
        await kit.session.choose(SURVEY)

    play(kit, body)
    assert bound == [SURVEY, SURVEY]


def test_no_earlier_permission_holds_while_quoted_passages_are_read(kit):
    draft = "content/drafts/a.md"

    async def body(kit):
        await kit.session.start()
        await kit.session.prompt("write it")
        await kit.say(_patch("r1", draft))
        await kit.session.answer("r1", "conversation")
        await kit.say(_patch("r2", draft), end())
        assert not kit.session.pending
        await kit.ask()
        await kit.say(_patch("r3", draft))
        asked = list(kit.session.pending)
        await kit.session.answer("r3", "deny")
        await kit.say(Background(("task-1",)), text("Twins drift."), end())
        await kit.session.prompt("next")
        await kit.say(_patch("r4", draft))
        asked += list(kit.session.pending)
        await kit.session.answer("r4", "deny")
        await kit.say(Background(()), end())
        await kit.session.prompt("then")
        await kit.say(_patch("r5", draft))
        return asked, list(kit.session.pending)

    assert play(kit, body) == (["r3", "r4"], [])


def test_a_prompt_refused_before_it_is_sent_frees_the_draft_choice(kit, monkeypatch):
    async def body(kit):
        await kit.session.start()

        async def settle(*_args, **_kwargs):
            raise NotListed

        monkeypatch.setattr(kit.session.models, "settle", settle)
        monkeypatch.setattr(kit.session.binder, "bind", lambda _draft: asyncio.sleep(0))
        with pytest.raises(NotListed):
            await kit.ask()
        await kit.session.choose(SURVEY)

    play(kit, body)
    assert kit.sent == []


@pytest.fixture
def saved(isolated_config):
    paper(OVERVIEW, [para("a stale twin", page=4)])
    shown = [{"citekey": OVERVIEW, "title": None, "year": None, "passages": SHOWN}]
    return save(QUERY, "keyword", 5, shown)["id"]


@pytest.fixture
def filing(saved, tmp_path):
    session, adapter, _ = _made(tmp_path, run=inline, draft=None)
    return Kit(session, adapter), saved


def test_a_summary_of_a_saved_query_is_filed_with_no_page_attached(filing):
    kit, saved = filing

    async def body(kit):
        held = await kit.begin(saved=saved)
        kit.session.subscriber = None
        await kit.say(text("Twins drift."), end())
        await eventually(lambda: build_query_show(saved)["summary"] is not None)
        return kit.session.summary(held), kit.summaries(kit.session.attach())

    summary, (event,) = play(kit, body)
    assert build_query_show(saved)["summary"] == summary
    assert event["saved"] == saved


def test_a_query_saved_while_its_summary_is_written_gets_it(filing):
    kit, saved = filing

    async def body(kit):
        held = await kit.begin()
        assert kit.session.writing(held)
        kit.session.file_under(held, saved)
        await kit.say(text("Twins drift."), end())
        await eventually(lambda: build_query_show(saved)["summary"] is not None)
        assert not kit.session.writing(held)
        return kit.summaries()

    assert play(kit, body)[-1]["saved"] == saved


def test_a_query_saved_just_as_its_summary_ended_gets_it_too(filing):
    kit, saved = filing

    async def body(kit):
        held = await kit.begin()
        await kit.say(text("Twins drift."), end())
        kit.session.file_under(held, saved)
        await eventually(lambda: build_query_show(saved)["summary"] is not None)
        await asyncio.sleep(0)
        return kit.summaries()

    found = play(kit, body)
    assert [(event["state"], event["saved"]) for event in found] == [
        ("writing", None),
        ("done", None),
        ("done", saved),
    ]


def test_filing_under_a_failed_or_unknown_summary_does_nothing(filing):
    kit, saved = filing

    async def body(kit):
        held = await kit.begin()
        await kit.say(end("interrupted"))
        kit.session.file_under(held, saved)
        kit.session.file_under("0" * 16, saved)
        await _drained(kit.adapter)

    play(kit, body)
    assert build_query_show(saved)["summary"] is None


def test_a_query_deleted_meanwhile_is_not_brought_back(filing):
    kit, saved = filing

    async def body(kit):
        await kit.begin(saved=saved)
        delete(saved)
        await kit.say(text("Twins drift."), end())
        await _drained(kit.adapter)
        return kit.summaries()

    done = play(kit, body)[-1]
    assert (done["state"], done["text"], done["saved"]) == ("done", "Twins drift.", None)
    assert list(config.QUERIES_DIR.iterdir()) == []


def test_a_summary_is_not_filed_under_another_query(filing):
    kit, saved = filing

    async def body(kit):
        await kit.begin(saved=saved, collection="twins")
        await kit.say(text("Twins drift."), end())
        await _drained(kit.adapter)
        return kit.summaries()

    done = play(kit, body)[-1]
    assert (done["state"], done["saved"]) == ("done", None)
    assert build_query_show(saved)["summary"] is None


def test_a_file_that_cannot_be_written_still_shows_the_summary(filing, monkeypatch, caplog):
    kit, saved = filing

    def fails(*_args):
        raise OSError("disk full")

    monkeypatch.setattr(_summary, "attach_summary", fails)

    async def body(kit):
        await kit.begin(saved=saved)
        await kit.say(text("Twins drift."), end())
        await _drained(kit.adapter)
        return kit.summaries()

    done = play(kit, body)[-1]
    assert (done["state"], done["saved"]) == ("done", None)
    assert "could not be filed (OSError)" in caplog.text
    assert attach_summary is not fails
