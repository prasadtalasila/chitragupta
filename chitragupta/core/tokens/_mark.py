"""`draft tokens mark`: append the running session's total, naming a draft."""

import os
import sqlite3
from pathlib import Path

from chitragupta.core import config, events, results
from chitragupta.core.draft.dossier._runs import finish_skill
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import NotFound
from chitragupta.core.tokens import _log, _session
from chitragupta.core.tokens._run_mark import line, under_drafts
from chitragupta.core.tokens._usage import Usage


class MarkPayload(Envelope, results.Noted):
    recorded: bool
    harness: str | None
    session: str | None
    usage: Usage | None
    agent: str | None
    own: Usage | None


MARK = Invocation(
    "draft tokens mark",
    Positional("draft", kind="path"),
    Option("skill", "--skill"),
)

NO_SESSION = "Not inside a Claude Code, Codex or OpenCode session: nothing recorded."
LOST = "{harness} session {id} found, but its log could not be located: nothing recorded."
UNREADABLE = "The {harness} session log could not be read ({reason}): nothing recorded."
UNWRITABLE = "The token log {path} could not be written ({reason}): nothing recorded."


def _nothing(note: str, found: _session.Session | _session.Lost | None = None) -> MarkPayload:
    events.note(note)
    return MarkPayload(
        recorded=False,
        harness=found.harness if found else None,
        session=found.id if found else None,
        usage=None,
        agent=None,
        own=None,
    )


@results.command(MARK)
def build_tokens_mark(draft: str, skill: str | None) -> MarkPayload:
    path = Path(draft)
    if not path.is_file():
        raise NotFound(f"No such draft: {draft}")
    found = _session.current(os.environ, config.PROJECT_ROOT)
    finish_skill(path, skill, None if found is None else (found.harness, found.id))
    if found is None:
        return _nothing(NO_SESSION)
    if isinstance(found, _session.Lost):
        return _nothing(LOST.format(harness=found.harness, id=found.id), found)
    try:
        got = _session.read(found, path.name)
    except (OSError, ValueError, sqlite3.Error) as exc:
        return _nothing(UNREADABLE.format(harness=found.harness, reason=type(exc).__name__), found)
    try:
        _log.append(line("mark", found, got, under_drafts(path), skill))
    except OSError as exc:
        note = UNWRITABLE.format(path=_log.path(), reason=type(exc).__name__)
        return _nothing(note, found)
    return MarkPayload(
        recorded=True,
        harness=found.harness,
        session=found.id,
        usage=got.usage,
        agent=got.agent,
        own=got.own,
    )


def _total(usage: Usage) -> int:
    return usage["fresh"] + usage["cache_read"] + usage["cache_write"] + usage["output"]


def render_mark(payload: MarkPayload) -> str:
    usage, own = payload["usage"], payload["own"]
    if not payload["recorded"] or usage is None:
        return "Nothing recorded.\n"
    named = f"Recorded {payload['harness']} session {payload['session']}"
    if payload["agent"] is None or own is None:
        return f"{named}: {_total(usage):,} tokens so far.\n"
    return (
        f"{named}, subagent {payload['agent']}: {_total(own):,} tokens in this subagent so far "
        f"({_total(usage):,} in the session).\n"
    )
