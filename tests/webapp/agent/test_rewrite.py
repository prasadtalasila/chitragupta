import asyncio
import json
import re

import pytest

from chitragupta.core import config, security_log
from chitragupta.core.draft.style._preference_store import Unreadable
from chitragupta.core.draft.authorship import _store
from chitragupta.core.draft.authorship import run_now
from chitragupta.core.policy.actions import Tool, WriteFile
from chitragupta.core.refusals import NotFound
from chitragupta.core.review.feedback.rewrite_place import CannotRewrite
from chitragupta.webapp.agent import _rewrite, _rewrite_rounds
from chitragupta.webapp.agent._rewrite import BESIDE, GONE
from chitragupta.webapp.agent._session_kit import Busy, Checking, HandingOver, RewriteRuns, Starting
from chitragupta.webapp.agent.adapter import Background, Echoed, Unprompted
from chitragupta.webapp.agent.draft_binding import inline
from tests.conftest import write_preferences
from tests.document_schemas import mismatch
from tests.webapp.agent.agent_app import eventually, loop_idle
from tests.webapp.agent.rewrite_kit import OTHER, REPLY, WORDS, Kit, end, new, ran, said, text
from tests.webapp.agent.test_session import _patch, _request, made  # noqa: F401
from tests.webapp.agent.test_session_tokens import _made
from tests.webapp.agent.test_summary import QUERY, SHOWN, play
from tests.webapp.authored import SURVEY, TUTORIAL
from tests.webapp.conftest import project  # noqa: F401

SYNC = "sample_dt_sync_2023"
SECRET = "zebra crossing words"
TOOLS_OFF = "Answer with the replacement words alone. Tools are off for this request."

pytestmark = pytest.mark.usefixtures("project")


@pytest.fixture
def kit(made):  # noqa: F811
    return Kit(*made)


def _answers(kit):
    return {request: (allowed, message) for request, allowed, message in kit.adapter.answers}


def test_the_agent_gets_the_prompt_and_the_page_one_line(kit):
    async def body(kit):
        held = await kit.begin()
        return held, kit.seen(), kit.seen(kit.session.attach())

    held, live, replayed = play(kit, body)
    (sent,) = kit.sent
    assert sent.startswith("Rewrite words a person selected in a draft: Say the same")
    assert WORDS in sent
    for events in (live, replayed):
        (prompt,) = [event for event in events if event["kind"] == "prompt"]
        assert prompt["text"] == f"Tighten “{WORDS}”"
    (writing,) = [event for event in live if event["kind"] == "rewrite"]
    assert (writing["id"], writing["state"], writing["draft"]) == (held, "writing", SURVEY)
    assert (writing["action"], writing["label"]) == ("tighten", "Tighten")
    assert (writing["asked"], writing["selected"]) == (f"Tighten “{WORDS}”", WORDS)
    assert writing["place"]["quote"].startswith(WORDS)
    assert writing["place"]["quote"].endswith(f"[@{SYNC}].")
    assert (writing["place"]["id"], writing["place"]["line"]) == (held, 27)
    assert {writing[name] for name in ("reply", "kept", "run", "why")} == {None}
    assert mismatch(writing, "webapp agent-event") is None
    assert re.fullmatch(r"[0-9a-f]{16}", held)
    assert not [event for event in replayed if event["kind"] == "rewrite"]


def test_a_long_selection_is_named_by_its_first_words(kit):
    async def body(kit):
        await kit.begin(new("Threshold push matched that volume but produced"))
        return kit.rewrites()

    assert play(kit, body)[0]["asked"] == "Tighten “Threshold push matched that volume…”"


def test_the_checked_reply_goes_beside_the_text_and_not_to_the_pane(kit):
    async def body(kit):
        held = await kit.begin()
        await kit.say(text("Threshold push "), text("sent as little\n"), end())
        await eventually(lambda: kit.session.threads([held])[0]["state"] == "done")
        return held, kit.seen(), kit.seen(kit.session.attach()), kit.session.threads([held])

    held, live, replayed, (told,) = play(kit, body)
    done = [event for event in live if event["kind"] == "rewrite"][-1]
    assert (done["id"], done["state"], done["why"]) == (held, "done", None)
    assert (done["reply"]["words"], done["reply"]["counts"]) == (REPLY, (5, 5))
    assert done["reply"]["comment"]["text"].startswith(REPLY)
    assert done["place"]["quote"] == done["reply"]["comment"]["quote"]
    assert done["run"]["harness"] == "claude-code"
    assert mismatch(json.loads(json.dumps(done)), "webapp agent-event") is None
    assert told == {name: value for name, value in done.items() if name != "seq"}
    answer = json.loads(json.dumps({"threads": [told]}))
    assert mismatch(answer, "api/agent-rewrite-state") is None
    assert said(live) == said(replayed) == [BESIDE]
    assert "sent as little" not in json.dumps(replayed)


def test_only_the_text_after_the_last_call_is_the_reply(kit):
    async def body(kit):
        held = await kit.begin()
        await kit.say(
            Background(("sub",)),
            text(SECRET),
            ran(),
            text(REPLY),
            ran(agent="sub"),
            text("a subagent's own", agent="sub"),
            end(),
        )
        await eventually(lambda: kit.session.threads([held])[0]["state"] != "writing")
        return kit.session.threads([held])[0]

    assert play(kit, body)["reply"]["words"] == REPLY


@pytest.mark.parametrize(
    "reply, why",
    [
        (f"{SECRET} [@not_in_ledger_2020]", "Not shown: it names not_in_ledger_2020, which"),
        (f"{SECRET}\n\nAnd more.", "more than the words"),
        ("word " * 4000, "Not shown: it is longer than"),
    ],
)
def test_a_refused_reply_shows_only_its_reason(kit, reply, why):
    async def body(kit):
        held = await kit.begin()
        await kit.say(text(reply), end())
        await eventually(lambda: kit.session.threads([held])[0]["state"] != "writing")
        return kit.seen(), kit.seen(kit.session.attach())

    live, replayed = play(kit, body)
    failed = [event for event in live if event["kind"] == "rewrite"][-1]
    assert (failed["state"], failed["reply"], failed["run"]) == ("failed", None, None)
    assert why in failed["why"]
    assert (
        said(live) == said(replayed) == [f"No rewrite: {failed['why'].removeprefix('Not shown: ')}"]
    )
    assert SECRET not in json.dumps([live, replayed])
    assert mismatch(failed, "webapp agent-event") is None
    files = [path for path in config.PROJECT_ROOT.rglob("*") if path.is_file()]
    assert files and not [path for path in files if SECRET.encode() in path.read_bytes()]


async def _stopped(kit):
    await kit.say(text(SECRET), end("interrupted"))


async def _errored(kit):
    await kit.say(text(SECRET), end("error"))


async def _fatal(kit):
    error = {"kind": "error", "agent": None, "message": "out of credit", "fatal": True}
    await kit.say(text(SECRET), error)


async def _crashed(kit):
    kit.adapter.queue.put_nowait(text(SECRET))
    kit.adapter.queue.put_nowait(RuntimeError("boom"))
    await eventually(lambda: kit.adapter.stops)


async def _silent(kit):
    await kit.say(text(" \n"), end())


async def _renewed(kit):
    await kit.say(text(SECRET))
    await kit.session.renew()


async def _closed(kit):
    await kit.say(text(SECRET))
    await kit.session.close()


@pytest.mark.parametrize(
    "ends, why",
    [
        (_stopped, "The turn was stopped before the rewrite was finished."),
        (_errored, "The agent's turn ended with an error."),
        (_fatal, "out of credit"),
        (_crashed, "The webapp stopped reading the agent."),
        (_silent, "The agent wrote no rewrite."),
        (_renewed, "The conversation ended before the rewrite was finished."),
        (_closed, "The conversation ended before the rewrite was finished."),
    ],
)
def test_a_turn_that_gives_no_rewrite_says_why(kit, ends, why, caplog):
    async def body(kit):
        held = await kit.begin()
        await ends(kit)
        return kit.seen(), kit.session.threads([held])[0]

    live, told = play(kit, body)
    found = [event for event in live if event["kind"] == "rewrite"]
    assert [event["state"] for event in found] == ["writing", "failed"]
    assert (found[-1]["why"], found[-1]["reply"], told["state"]) == (why, None, "failed")
    assert said(live) == [f"No rewrite: {why}"]
    assert SECRET not in json.dumps(live) + caplog.text


def test_an_error_that_is_not_fatal_ends_nothing(kit):
    async def body(kit):
        await kit.begin()
        await kit.say({"kind": "error", "agent": None, "message": "retrying", "fatal": False})
        return kit.rewrites()

    assert [event["state"] for event in play(kit, body)] == ["writing"]


def _bind(kit, draft=SURVEY):
    kit.session.scope_file.bind(draft)


def test_every_call_of_the_turn_is_refused_whatever_would_allow_it(kit):
    writes = [
        _patch("bound", SURVEY),
        _request("read", action=Tool("TodoWrite"), tool="TodoWrite"),
        _request("start", action=Tool("Agent"), tool="Agent"),
    ]

    async def body(kit):
        await kit.open()
        await kit.session.prompt("write it")
        await kit.say(_patch("before", TUTORIAL))
        await kit.session.answer("before", "conversation")
        await kit.say(_patch("granted", TUTORIAL), end())
        _bind(kit)
        await kit.session.rewrite(new(), None)
        await kit.session.interrupt()
        await kit.say(*writes, _patch("grant", TUTORIAL))
        events = kit.seen()
        assert not kit.session.pending
        await kit.say(end("interrupted"), _patch("late", SURVEY))
        await kit.session.prompt("go on")
        await kit.say(_patch("after", SURVEY), _patch("again", TUTORIAL))
        return events

    events = play(kit, body)
    answers = _answers(kit)
    assert answers["before"][0] and answers["granted"][0]
    for refused in ("bound", "read", "start", "grant", "late"):
        assert answers[refused] == (False, TOOLS_OFF)
    assert answers["after"][0] and answers["again"][0]
    refusals = [event for event in events if event["kind"] == "refusal"]
    assert {(event["reason"], event["by"]) for event in refusals} == {("rewriting", "policy")}
    lines = security_log.path(kit.session.layout.root).read_text(encoding="utf-8").splitlines()
    logged = [json.loads(line) for line in lines]
    (found,) = [event for event in logged if event["id"] == "call-bound"]
    assert (found["verdict"], found["reason"], found["message"]) == ("deny", "rewriting", TOOLS_OFF)


@pytest.mark.parametrize("ends", [_stopped, _errored, _fatal, _silent, _renewed])
def test_the_next_prompt_has_its_tools_back(kit, ends):
    async def body(kit):
        await kit.begin()
        await ends(kit)
        await kit.session.prompt("go on")
        _bind(kit)
        await kit.say(_patch("after", SURVEY))

    play(kit, body)
    assert _answers(kit)["after"][0]


def test_a_call_judged_while_the_prompt_is_being_sent_is_refused(kit, monkeypatch):
    async def body(kit):
        await kit.open()
        _bind(kit)
        gate = asyncio.Event()

        async def settle(*_args, **_kwargs):
            await gate.wait()

        monkeypatch.setattr(kit.session.models, "settle", settle)
        asked = asyncio.ensure_future(kit.session.rewrite(new(), None))
        await eventually(lambda: kit.session.running)
        await kit.say(_patch("early", SURVEY))
        gate.set()
        await asked

    play(kit, body)
    assert _answers(kit) == {"early": (False, TOOLS_OFF)}


def test_a_rewrite_never_sent_takes_no_tools_away(kit, monkeypatch):
    async def body(kit):
        await kit.open()
        _bind(kit)

        async def settle(*_args, **_kwargs):
            raise Busy

        with monkeypatch.context() as patched:
            patched.setattr(kit.session.models, "settle", settle)
            with pytest.raises(Busy):
                await kit.session.rewrite(new(), None)
        await kit.say(_patch("after", SURVEY))
        return kit.rewrites()

    assert play(kit, body) == []
    assert _answers(kit)["after"][0]


def _child(request, agent):
    return _request(request, action=WriteFile(SURVEY), tool="Edit", agent=agent)


def test_a_subagent_of_an_earlier_turn_is_judged_as_before(kit):
    async def body(kit):
        await kit.open()
        _bind(kit)
        await kit.session.prompt("start one")
        await kit.say(Background(("old",)), end())
        await kit.session.rewrite(new(), None)
        await kit.say(_child("old", "old"))

    play(kit, body)
    assert _answers(kit)["old"][0]


def test_a_subagent_the_rewrite_started_is_refused_for_good(kit):
    async def body(kit):
        await kit.begin()
        _bind(kit)
        await kit.say(
            _child("unknown", "unseen"),
            Background(("new",)),
            _child("first", "new"),
            text(SECRET, agent="new"),
            text(REPLY),
            end(),
        )
        await kit.session.prompt("go on")
        await kit.say(_child("later", "new"), _child("still", "unseen"))
        await kit.session.renew()
        _bind(kit)
        await kit.say(_child("renewed", "new"))
        return kit.seen()

    live = play(kit, body)
    answers = _answers(kit)
    for refused in ("unknown", "first", "later", "still"):
        assert answers[refused] == (False, TOOLS_OFF)
    assert answers["renewed"][0]
    assert SECRET not in json.dumps(live)


@pytest.mark.parametrize("tool, allowed", [("sendInput", False), ("shell", True)])
def test_codex_steering_an_earlier_subagent_ends_that_ones_tools(kit, tool, allowed):
    kit.adapter.harness = "codex"

    async def body(kit):
        await kit.open()
        _bind(kit)
        await kit.session.prompt("start one")
        await kit.say(ran(tool="sendInput"), Background(("old",)), end())
        await kit.session.rewrite(new(), None)
        await kit.say(ran(tool=tool), _child("old", "old"), end())

    play(kit, body)
    assert _answers(kit)["old"][0] is allowed


def test_a_turn_the_harness_begins_after_a_rewrite_has_no_tools_and_shows_no_text(kit):
    async def body(kit):
        held = await kit.begin()
        _bind(kit)
        await kit.say(text(REPLY), end(), Unprompted(), text(SECRET), _patch("stray", SURVEY))
        with pytest.raises(Busy):
            await kit.session.prompt("go on")
        with pytest.raises(Busy):
            await kit.session.refine(held, None, None)
        await kit.say(end())
        await kit.session.prompt("go on")
        await kit.say(_patch("after", SURVEY), text("Hello."))
        return kit.seen()

    live = play(kit, body)
    assert _answers(kit)["stray"] == (False, TOOLS_OFF)
    assert _answers(kit)["after"][0]
    assert said(live) == [BESIDE, _rewrite.UNSHOWN, "Hello."]


def test_a_stray_turns_words_are_not_the_answer(kit):
    async def body(kit):
        held = await kit.begin()
        await kit.say(text(SECRET), Echoed(), text(REPLY), end())
        await eventually(lambda: kit.session.threads([held])[0]["state"] != "writing")
        return kit.session.threads([held])[0], kit.seen()

    told, live = play(kit, body)
    assert told["reply"]["words"] == REPLY
    assert SECRET not in json.dumps(live)


def test_an_echo_of_an_ordinary_prompt_changes_nothing(kit):
    async def body(kit):
        await kit.open()
        await kit.session.prompt("go on")
        await kit.say(text("Hel"), Echoed(), text("lo."), end())
        return kit.seen()

    assert "".join(said(play(kit, body))) == "Hello."


def test_a_turn_the_harness_began_holds_a_rewrite_back_but_no_prompt(kit):
    async def body(kit):
        await kit.open()
        await kit.say(Unprompted())
        with pytest.raises(Busy):
            await kit.session.rewrite(new(), None)
        await kit.session.prompt("go on")
        await kit.say(end())
        await kit.session.rewrite(new(), None)

    play(kit, body)
    assert len(kit.sent) == 2


def test_the_replys_words_are_not_on_a_later_card(kit):
    async def body(kit):
        await kit.open()
        await kit.session.prompt("start one")
        await kit.say(Background(("old",)), end())
        await kit.session.rewrite(new(), None)
        await kit.say(text(SECRET), _request("card", agent="old"))
        return kit.session.pending["card"].event

    assert play(kit, body)["last_lines"] == []


def test_busy_and_starting_send_nothing(kit):
    async def body(kit):
        held = await kit.begin()
        with pytest.raises(Busy):
            await kit.session.rewrite(new(OTHER), None)
        with pytest.raises(Busy) as refused:
            await kit.session.refine(held, None, None)
        assert refused.type is Busy
        await kit.say(end("interrupted"))
        kit.adapter.note = "starting"
        with pytest.raises(Starting):
            await kit.session.rewrite(new(OTHER), None)
        return kit.rewrites()

    assert [event["state"] for event in play(kit, body)] == ["writing", "failed"]
    assert len(kit.sent) == 1


def test_a_summary_and_a_rewrite_never_run_together(kit):
    async def body(kit):
        await kit.begin()
        with pytest.raises(Busy):
            await kit.session.summarise(QUERY, "keyword", SHOWN, None)
        await kit.say(end("interrupted"))
        await kit.session.summarise(QUERY, "keyword", SHOWN, None)
        with pytest.raises(Busy):
            await kit.session.rewrite(new(), None)
        await kit.say(text("Twins drift."), end())
        return kit.seen()

    live = play(kit, body)
    summary = [event for event in live if event["kind"] == "summary"][-1]
    assert (summary["state"], summary["text"]) == ("done", "Twins drift.")


def test_no_draft_is_handed_over_while_one_is_written(kit, monkeypatch):
    bound = []

    async def bind(draft):
        bound.append(draft)

    monkeypatch.setattr(kit.session.binder, "bind", bind)

    async def body(kit):
        await kit.begin()
        with pytest.raises(RewriteRuns):
            await kit.session.choose(SURVEY)
        await kit.session.choose(None)
        await kit.say(text(REPLY), end())
        await kit.session.choose(SURVEY)

    play(kit, body)
    assert bound == [None, SURVEY]


def test_neither_is_one_begun_while_a_draft_is_handed_over(kit, monkeypatch):
    async def body(kit):
        await kit.open()
        gate = asyncio.Event()

        async def bind(_draft):
            await gate.wait()

        monkeypatch.setattr(kit.session.binder, "bind", bind)
        choosing = asyncio.ensure_future(kit.session.choose(SURVEY))
        await asyncio.sleep(0)
        with pytest.raises(HandingOver):
            await kit.session.rewrite(new(), None)
        gate.set()
        await choosing
        await kit.session.rewrite(new(), None)

    play(kit, body)
    assert len(kit.sent) == 1


def test_a_prompt_the_agent_never_got_fails_the_rewrite(kit):
    async def body(kit):
        async def send(_said):
            raise BrokenPipeError

        kit.adapter.send = send
        with pytest.raises(BrokenPipeError):
            await kit.begin()
        return kit.rewrites()

    found = play(kit, body)
    assert [event["state"] for event in found] == ["writing", "failed"]
    assert found[-1]["why"] == _rewrite.ERRORED


@pytest.fixture
def journal(tmp_path):
    session, adapter, _ = _made(tmp_path, run=inline, draft=SURVEY)
    return Kit(session, adapter)


def test_done_names_the_run_the_journal_opened_for_the_turn(journal):
    path = config.PROJECT_ROOT / SURVEY

    async def body(kit):
        held = await kit.begin()
        opened = _store.read_open(path)["id"]
        await kit.say(text(REPLY), end())
        await eventually(lambda: kit.session.threads([held])[0]["state"] != "writing")
        await kit.session._runs.settled()
        return opened, kit.session.threads([held])[0]["run"], _store.read_open(path)

    opened, run, now = play(journal, body)
    assert run == {"id": opened, "harness": "codex", "session": "s1"}
    assert now is None
    assert run_now(path, ("codex", "s1"))["id"] != opened


@pytest.mark.parametrize("name", ["run_now", "reply_of"])
def test_a_check_that_breaks_fails_the_rewrite_without_its_text(kit, monkeypatch, caplog, name):
    def broken(*_args):
        raise OSError(SECRET)

    where = "chitragupta.webapp.agent._turn_runs" if name == "run_now" else _rewrite_rounds.__name__
    monkeypatch.setattr(f"{where}.{name}", broken)

    async def body(kit):
        await kit.begin()
        await kit.say(text(REPLY), end())
        return kit.rewrites()

    failed = play(kit, body)[-1]
    assert (failed["state"], failed["why"]) == ("failed", _rewrite.UNCHECKED)
    assert "OSError" in caplog.text and SECRET not in caplog.text


def test_a_damaged_preferences_file_refuses_the_ask_and_sends_nothing(kit):
    write_preferences("not json")

    async def body(kit):
        with pytest.raises(Unreadable, match="preferences.json is damaged and cannot be read"):
            await kit.begin()
        return kit.rewrites()

    assert play(kit, body) == []
    assert kit.sent == []


def test_a_draft_that_went_away_says_so(kit):
    async def body(kit):
        await kit.begin()
        (config.PROJECT_ROOT / SURVEY).unlink()
        await kit.say(text(REPLY), end())
        return kit.rewrites()

    assert play(kit, body)[-1]["why"] == f"No draft at {SURVEY}."


def test_a_draft_that_became_a_link_is_not_read(kit):
    async def body(kit):
        await kit.open()
        asked = new()
        path = config.PROJECT_ROOT / SURVEY
        path.unlink()
        path.symlink_to(config.PROJECT_ROOT / TUTORIAL)
        with pytest.raises(Exception, match="symlink"):
            await kit.session.rewrite(asked, None)

    play(kit, body)
    assert kit.sent == []


@pytest.fixture
def slow(tmp_path):
    gate = asyncio.Event()

    async def run(fn, *args):
        if fn is _rewrite.checked_reply:
            await gate.wait()
        return fn(*args)

    session, adapter, _ = _made(tmp_path, run=run, draft=None)
    return Kit(session, adapter), gate


def test_a_new_prompt_may_start_while_a_reply_is_checked(slow):
    kit, gate = slow

    async def body(kit):
        held = await kit.begin()
        await kit.say(text(REPLY), end())
        assert kit.session.threads([held])[0]["state"] == "writing"
        with pytest.raises(Checking):
            await kit.session.refine(held, None, None)
        await kit.session.prompt("go on")
        await kit.say(text("Hello."))
        gate.set()
        await eventually(lambda: kit.session.threads([held])[0]["state"] == "done")
        return held, kit.seen()

    held, live = play(kit, body)
    done = [event for event in live if event["kind"] == "rewrite"][-1]
    assert (done["id"], done["state"]) == (held, "done")
    assert said(live) == ["Hello."]


def test_the_end_waits_for_the_check(slow):
    kit, gate = slow

    async def body(kit):
        held = await kit.begin()
        await kit.say(text(REPLY), end())
        renewing = asyncio.ensure_future(kit.session.renew())
        await loop_idle()
        assert not renewing.done()
        gate.set()
        await renewing
        return kit.session.threads([held])[0]

    assert play(kit, body)["state"] == "done"


def test_a_follow_up_sends_the_latest_reply_and_the_whole_context_again(kit):
    async def body(kit):
        held = await kit.begin()
        await kit.say(text(REPLY), end())
        await kit.session.renew()
        assert await kit.session.refine(held, "Name  the\nmethod", None) == held
        await kit.say(text("Push by threshold sent as little"), end())
        await kit.session.refine(held, None, None)
        return kit.rewrites(), kit.seen(kit.session.attach())

    found, replayed = play(kit, body)
    _, worded, again = kit.sent
    assert REPLY in worded and "Now do this as well: Name the method" in worded
    assert "Say the same in fewer words." in worded and "keeping the twin" not in worded
    assert "Push by threshold" in again and "Answer with a different wording" in again
    assert [event["asked"] for event in found][1::2] == [found[0]["asked"], "Name the method"]
    assert found[-1]["asked"] == "Again"
    assert {(event["action"], event["label"]) for event in found} == {("tighten", "Tighten")}
    (prompt,) = [event for event in replayed if event["kind"] == "prompt"]
    assert prompt["text"] == "Again"


def test_a_failed_round_keeps_the_latest_reply(kit):
    async def body(kit):
        held = await kit.begin()
        await kit.say(text(REPLY), end())
        await kit.session.refine(held, "Shorter", None)
        await kit.say(end("interrupted"))
        await kit.session.refine(held, "Even shorter", None)

    play(kit, body)
    assert REPLY in kit.sent[-1]


def test_a_follow_up_finds_the_sentence_where_it_now_is(kit):
    path = config.PROJECT_ROOT / SURVEY

    async def body(kit):
        held = await kit.begin()
        await kit.say(text(REPLY), end())
        path.write_text("New line.\n\n" + path.read_text("utf-8"), encoding="utf-8")
        await kit.session.refine(held, None, None)
        await kit.say(end("interrupted"))
        path.write_text(path.read_text("utf-8").replace(WORDS, "It matched"), encoding="utf-8")
        with pytest.raises(CannotRewrite, match="has changed"):
            await kit.session.refine(held, None, None)
        return kit.rewrites()

    lines = [event["place"]["line"] for event in play(kit, body)]
    assert lines == [27, 27, 29, 29]


def test_ground_it_says_how_much_was_read(kit):
    async def body(kit):
        await kit.begin(
            new(action="ground", label="Add citation", short="Add citation", ground=True)
        )
        return kit.rewrites()

    writing = play(kit, body)[0]
    assert writing["kept"] == (4, 5)
    assert mismatch(json.loads(json.dumps(writing)), "webapp agent-event") is None
    assert "kept evidence" in kit.sent[0]


def test_a_forgotten_thread_does_not_come_back(slow):
    kit, gate = slow

    async def body(kit):
        first = await kit.begin()
        kit.session.forget([first, "0" * 16])
        await kit.say(text(REPLY), end())
        gate.set()
        await loop_idle()
        assert kit.session.threads([first]) == []
        with pytest.raises(NotFound, match=GONE):
            await kit.session.refine(first, None, None)
        return kit.seen()

    live = play(kit, body)
    assert [e["state"] for e in live if e["kind"] == "rewrite"] == ["writing"]
    assert said(live) == [f"No rewrite: {_rewrite.FORGOTTEN}"]


def test_a_thread_forgotten_while_its_follow_up_is_prepared_is_not_sent(tmp_path):
    async def run(fn, *args):
        found = fn(*args)
        if fn is _rewrite.prepared and len(kit.sent) == 1:
            kit.session.forget([event["id"] for event in kit.rewrites()])
        return found

    session, adapter, _ = _made(tmp_path, run=run, draft=None)
    kit = Kit(session, adapter)

    async def body(kit):
        held = await kit.begin()
        await kit.say(end("interrupted"))
        with pytest.raises(NotFound):
            await kit.session.refine(held, None, None)

    play(kit, body)
    assert len(kit.sent) == 1


def test_a_thread_forgotten_while_its_prompt_waits_does_not_come_back(kit, monkeypatch):
    async def body(kit):
        held = await kit.begin()
        await kit.say(end("interrupted"))
        kit.seen()
        gate = asyncio.Event()

        async def settle(*_args, **_kwargs):
            await gate.wait()

        with monkeypatch.context() as patched:
            patched.setattr(kit.session.models, "settle", settle)
            asked = asyncio.ensure_future(kit.session.refine(held, None, None))
            await eventually(lambda: kit.session.running)
            kit.session.forget([held])
            gate.set()
            await asked
        assert kit.session.threads([held]) == []
        _bind(kit)
        await kit.say(text(SECRET), _patch("during", SURVEY), text(REPLY), end())
        live = kit.seen()
        await kit.session.rewrite(new(), None)
        await kit.say(end("interrupted"))
        await kit.session.prompt("go on")
        await kit.say(_patch("after", SURVEY))
        return live

    live = play(kit, body)
    assert [event for event in live if event["kind"] == "rewrite"] == []
    assert said(live) == [f"No rewrite: {_rewrite.FORGOTTEN}"]
    assert _answers(kit)["during"] == (False, TOOLS_OFF)
    assert _answers(kit)["after"][0]


def test_the_oldest_thread_goes_past_the_limit(kit, monkeypatch):
    monkeypatch.setattr(_rewrite, "MAX_THREADS", 2)

    async def body(kit):
        await kit.open()
        held = []
        for _ in range(3):
            held.append(await kit.session.rewrite(new(), None))
            await kit.say(end("interrupted"))
        return held, [told["id"] for told in kit.session.threads([*held, "0" * 16])]

    held, told = play(kit, body)
    assert told == held[1:]
