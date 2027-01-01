"""A draft's text, read and saved from the webapp's editor. A save is refused when the file moved
since it was read, or while the agent bound to the draft is still working; it snapshots first when
the bytes on disk are not the ones this server last saved; and it is gated, a failing gate kept. Who
wrote it is recorded after the answer, in the spare lane, since that diffs.
"""

import hashlib
import logging
from pathlib import Path
from typing import Annotated, Literal, NotRequired, TypedDict

from fastapi import FastAPI, Query, Request
from fastapi.responses import JSONResponse
from pydantic import Field, StringConstraints

from chitragupta.core import events
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.journal import read_held, refuse_in_flight
from chitragupta.core.draft import _one_line, authorship
from chitragupta.core.draft.citation_gate import GatePayload, build_gate
from chitragupta.core.draft.dossier import REVISIONS_MD, STYLE_FIXED_MD, dossier_dir
from chitragupta.core.draft.revision_log import log_accepted
from chitragupta.core.draft.dossier._rollback import take_webapp_snapshot
from chitragupta.core.draft.dossier._stage import Stage, stage_of_draft
from chitragupta.core.failures import as_read_text
from chitragupta.core.draft.draft_title import draft_title
from chitragupta.core.draft.style.fixed import SavedFix, record_saved
from chitragupta.core.policy.scope import READ
from chitragupta.core.refusals import Conflict, NotFound, Refusal
from chitragupta.core.text_digest import file_digest
from chitragupta.webapp import _executor, _spare
from chitragupta.webapp._paths import DRAFTS, MAX_PATH, confined, refused
from chitragupta.webapp._queue import Cost
from chitragupta.webapp._routes._authored import (
    Changed,
    Expect,
    dossier_files,
    fingerprint,
    refuse_held,
)
from chitragupta.webapp._routes._writes import Body
from chitragupta.webapp._routes.draft_authored import DraftPath
from chitragupta.webapp._routes.feedback import MAX_HELD, CommentId, Quote

# The body cap is the middleware's 1 MiB; the text's own bound sits inside it.
MAX_TEXT = 1_000_000
MAX_LABEL = 540
MAX_FIXES = 200
MOVED = "This draft changed on disk since you opened it, perhaps by the agent or in a terminal."

log = logging.getLogger(__name__)


class DraftText(TypedDict):
    draft: str
    text: str
    expect: str
    # Only when the draft has one of its own; the steps then give the same.
    title: NotRequired[str]
    # Only when the dossier records one: a skeleton is never shown as if it were prose.
    stage: NotRequired[Stage]
    # Only while a session, of any tab, holds the draft: nobody edits it then.
    agent_bound: NotRequired[Literal[True]]


class DraftSaved(TypedDict):
    draft: str
    expect: str
    snapshot: str | None
    gate: GatePayload
    # A session bound to this draft, between turns: it has not been told of the save.
    agent_bound: bool


class FeedbackRunBody(Body):
    id: Annotated[str, StringConstraints(pattern=r"^r[0-9a-f]{12}$")]
    harness: Literal["claude-code", "codex", "opencode"]
    session: Annotated[str, StringConstraints(max_length=200)]


class AcceptedBody(Body):
    """An agent's rewrite the person accepted into this text."""

    id: CommentId
    quote: Quote
    # As wrapped into the draft, so longer than the core's one line.
    text: Quote
    run: FeedbackRunBody
    action: Literal["tighten", "clarify", "ground", "own"] | None = None
    label: Annotated[str, StringConstraints(max_length=MAX_LABEL)] = ""


OneLine = Annotated[str, StringConstraints(max_length=_one_line.LONGEST, pattern=_one_line.PATTERN)]
Named = Annotated[OneLine, StringConstraints(min_length=1)]


class FixedBody(Body):
    """A style fix the person clicked, which this text carries."""

    id: Named
    rule: Named
    match: Named
    # The rule's own word; "" for a removal.
    replacement: OneLine


class SaveBody(Body):
    draft: DraftPath
    text: Annotated[str, StringConstraints(max_length=MAX_TEXT)]
    expect: Expect
    accepted: Annotated[tuple[AcceptedBody, ...], Field(max_length=MAX_HELD)] = ()
    fixed: Annotated[tuple[FixedBody, ...], Field(max_length=MAX_FIXES)] = ()


def _accepted(body: SaveBody) -> list[authorship.Accepted]:
    return [
        authorship.Accepted(
            one.id,
            one.quote,
            one.text,
            one.run.id,
            one.run.harness,
            one.run.session,
            one.action or "",
            one.label,
        )
        for one in body.accepted
    ]


def _read(draft: str) -> DraftText:
    path = Path(draft)
    if not path.is_file():
        raise NotFound(f"No draft at {draft}: its dossier is there, but the draft is not.")
    raw = path.read_bytes()
    # One read for both: an edit between two would pass for text the page has shown.
    expect = fingerprint([path], {path: raw})
    found = DraftText(draft=draft, text=as_read_text(raw, path), expect=expect)
    title, stage = draft_title(path), stage_of_draft(path)
    if title != path.stem:
        found["title"] = title
    if stage is not None:
        found["stage"] = stage
    return found


def _log_accepted(
    path: Path, before: bytes, after: bytes, accepted: list[authorship.Accepted]
) -> None:
    try:
        log_accepted(path, as_read_text(before), as_read_text(after), accepted)
    except (OSError, ValueError, Refusal) as why:
        log.warning("the rewrites accepted in %s were not logged: %s", path.name, why)


def _noted(event: events.Event) -> None:
    log.warning("%s", event["text"])


def _record_fixes(path: Path, before: bytes, after: bytes, fixed: tuple[FixedBody, ...]) -> None:
    if not fixed:
        return
    fixes = [SavedFix(**one.model_dump()) for one in fixed]
    try:
        # The core notes a record it cannot write, and a note with no sink is dropped.
        with events.sink(_noted):
            record_saved(path, as_read_text(before), as_read_text(after), fixes)
    except (OSError, ValueError, Refusal) as why:
        log.warning("the style fixes in %s were not recorded: %s", path.name, why)


def _written(path: Path, body: SaveBody) -> list[Path]:
    folder = dossier_dir(path)
    records = [(body.accepted, REVISIONS_MD), (body.fixed, STYLE_FIXED_MD)]
    return [path, *(folder / name for named, name in records if named)]


def _save(saved: dict[str, str], body: SaveBody, draft: str, bound: bool) -> DraftSaved:
    path = Path(draft)
    held = read_held(path)
    if fingerprint([path]) != body.expect:
        raise Changed(MOVED)
    # Before the snapshot: a save refused here leaves none behind.
    refuse_in_flight("The save", _written(path, body))
    label = None
    if path.is_file() and saved.get(draft) != file_digest(path) and dossier_files(draft)[1:]:
        label = take_webapp_snapshot(path, "edit", records=False).label
    before, after = held or b"", body.text.encode("utf-8")
    accepted = _accepted(body)
    with authorship.saved(path, before, after, accepted):
        # Again: the snapshot took a while, and an edit made meanwhile would be lost.
        if read_held(path) != held:
            raise Changed(MOVED)
        write_atomically(path, after)
    _log_accepted(path, before, after, accepted)
    _record_fixes(path, before, after, body.fixed)
    # From the bytes written: an edit made since would pass for this save.
    saved[draft] = hashlib.sha256(after).hexdigest()
    return DraftSaved(
        draft=body.draft,
        expect=fingerprint([path], {path: after}),
        snapshot=label,
        gate=build_gate([draft], write_scope=READ),
        agent_bound=bound,
    )


async def read_text(
    request: Request, draft: Annotated[str, Query(min_length=1, max_length=MAX_PATH)]
) -> JSONResponse:
    refusal = refused(request, ("draft",), draft=draft)
    if refusal:
        return refusal
    found = confined(draft, "draft", DRAFTS)
    held = bool(request.app.state.sessions.bound_to(found))
    text = await _executor.call(request, _read, found)
    return JSONResponse({**text, "agent_bound": True} if held else text)


def _record_later(request: Request, draft: str) -> None:
    # The save waits in the dossier until some recording finds it, so a full or busy lane loses
    # nothing.
    try:
        _spare.begin(request, "authorship", authorship.drain, cost=Cost.QUICK, draft=draft)
    except Conflict as refusal:
        log.info("a Save waits to be recorded: %s", refusal)


async def save_text(request: Request, body: SaveBody) -> JSONResponse:
    draft = confined(body.draft, "draft", DRAFTS)
    held = refuse_held(request, [body.draft])
    saved = request.app.state.saved
    found = await _executor.call(request, _save, saved, body, draft, bool(held))
    _record_later(request, draft)
    return JSONResponse(found)


def add(app: FastAPI) -> None:
    app.state.saved = {}
    app.add_api_route("/api/draft/text", read_text, methods=["GET"], response_model=None)
    app.add_api_route("/api/draft/text", save_text, methods=["POST"], response_model=None)
