"""`draft tokens mark`: append the running session's total, naming a draft."""

import os
import sqlite3
from pathlib import Path

from chitragupta.core import config, events, results
from chitragupta.core.draft.dossier._checkpoints import checkpoint
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import NotFound
from chitragupta.core.tokens import _log, _session
from chitragupta.core.tokens._run_mark import under_drafts
from chitragupta.core.tokens._usage import Usage


class MarkPayload(Envelope, results.Noted):
    recorded: bool
    harness: str | None
    session: str | None
    usage: Usage | None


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
    )


@results.command(MARK)
def build_tokens_mark(draft: str, skill: str | None) -> MarkPayload:
    path = Path(draft)
    if not path.is_file():
        raise NotFound(f"No such draft: {draft}")
    found = _session.current(os.environ, config.PROJECT_ROOT)
    checkpoint(path, "end", skill, None if found is None else (found.harness, found.id))
    if found is None:
        return _nothing(NO_SESSION)
    if isinstance(found, _session.Lost):
        return _nothing(LOST.format(harness=found.harness, id=found.id), found)
    try:
        got = _session.read(found)
    except (OSError, ValueError, sqlite3.Error) as exc:
        return _nothing(UNREADABLE.format(harness=found.harness, reason=type(exc).__name__), found)
    try:
        _log.append(
            {
                "kind": "mark",
                "harness": found.harness,
                "session": found.id,
                "model": got.model,
                "effort": got.effort,
                "draft": under_drafts(path),
                "skill": skill,
                "usage": got.usage,
            }
        )
    except OSError as exc:
        note = UNWRITABLE.format(path=_log.path(), reason=type(exc).__name__)
        return _nothing(note, found)
    return MarkPayload(recorded=True, harness=found.harness, session=found.id, usage=got.usage)


def render_mark(payload: MarkPayload) -> str:
    usage = payload["usage"]
    if not payload["recorded"] or usage is None:
        return "Nothing recorded.\n"
    total = usage["fresh"] + usage["cache_read"] + usage["cache_write"] + usage["output"]
    return f"Recorded {payload['harness']} session {payload['session']}: {total:,} tokens so far.\n"
