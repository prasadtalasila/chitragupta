"""A person says who wrote text nothing recorded. Unlike recording, which
leaves a note, a declaration that cannot be made is refused, and a refusal
writes nothing."""

import contextlib
import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from chitragupta.core import _file_lock, config, events
from chitragupta.core._journal_steps import refuse_in_flight
from chitragupta.core.config_author import is_author_id
from chitragupta.core.draft.authorship._backfill import copy_in
from chitragupta.core.draft.authorship._declared import (
    AGENT,
    DECLARE,
    credited,
    in_question,
    latest,
)
from chitragupta.core.draft.authorship._files import (
    entries_of,
    folder,
    journal_files,
    journal_path,
    locked,
    me,
    pending_files,
    reading,
)
from chitragupta.core.draft.authorship._history import Entry
from chitragupta.core.draft.authorship._labels import replayed
from chitragupta.core.draft.authorship._record import _Recorder
from chitragupta.core.draft.authorship._store import (
    State,
    open_path,
    opened,
    read_open,
    settled,
)
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._versions import Snapshot, list_versions, resolve
from chitragupta.core.draft.spec import digest
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused

AGENTS = "agents"


@dataclass(frozen=True)
class Claim:
    author: str
    at: str | None = None
    unrecorded: bool = False


@dataclass(frozen=True)
class Declared:
    units: int
    steps: int
    snapshot: str | None


def run_open(draft: Path) -> bool:
    return read_open(draft) is not None


def decided_by(draft: Path) -> list[Path]:
    """A reader who was told the declaration's outcome holds good only while none of these has
    changed.
    """
    return [
        draft,
        *journal_files(draft),
        open_path(draft),
        *pending_files(draft),
        *(path for snap in list_versions(draft) for path in (snap.source, snap.manifest)),
    ]


def _by(claim: Claim) -> dict[str, Any]:
    if claim.author == AGENTS:
        return {"agent": AGENT, "for": config.AUTHOR_ID}
    return {"person": claim.author}


def _check(draft: Path, claim: Claim) -> None:
    if claim.author != AGENTS and not is_author_id(claim.author):
        raise UsageRefused(
            f"The author must be `{AGENTS}` or a person's id: lowercase letters, digits and "
            f"hyphens, at most 32, and not a reserved name; not {claim.author!r}."
        )
    if claim.unrecorded and claim.at is not None:
        raise UsageRefused("`--at` and `--unrecorded` cannot be used together.")
    if not draft.is_file():
        raise NotFound(f"No such draft: {draft_relpath(draft)}")
    if not dossier_dir(draft).is_dir():
        raise NotFound(f"`{draft_relpath(draft)}` has no dossier, so nothing was declared.")
    refuse_in_flight("The declaration", {journal_path(draft), *journal_files(draft)})


def _holds_disk(recorder: _Recorder) -> bool:
    state = recorder.state
    known = {state.fingerprint, *(branch.fingerprint for branch in state.branches)}
    return digest(recorder.disk) in known


def _record_disk(recorder: _Recorder) -> None:
    recorder.step(recorder.disk, me())
    # A declaration follows exactly one entry, so heads that agree are joined first.
    recorder.state = settled(recorder.state, me())


def _first_ending(entries: list[Entry]) -> dict[str, str]:
    """By fingerprint. A later return to the same text follows steps a snapshot of it never saw."""
    first: dict[str, str] = {}
    for entry in entries:
        first.setdefault(entry["to"], entry["id"])
    return first


def _leading_to(entries: list[Entry], waiting: list[str]) -> set[str]:
    before = {entry["id"]: entry["prev"] for entry in entries}
    found: set[str] = set()
    while waiting:
        name = waiting.pop()
        if name not in found:
            found.add(name)
            waiting += before[name]
    return found


def _upto(draft: Path, entries: list[Entry], snap: Snapshot) -> set[str]:
    first = _first_ending(entries)
    waiting: list[str] = []
    for held in list_versions(draft):
        text = copy_in(held) if held.number <= snap.number else None
        name = None if text is None else first.get(digest(text))
        if name is not None:
            waiting.append(name)
        elif held.path == snap.path:
            raise Conflict(
                f"The authorship journal of `{draft_relpath(draft)}` does not hold the text "
                f"of snapshot `{snap.path.name}`; nothing was declared."
            )
    return _leading_to(entries, waiting)


def _lines_of(path: Path, wanted: set[str]) -> bytes:
    """Takes each id from `wanted` as it finds it: a second line with that id was never read."""
    found = []
    for line in path.read_bytes().split(b"\n"):
        with contextlib.suppress(json.JSONDecodeError):
            name = json.loads(line.decode("utf-8", "replace"))["id"]
            if name in wanted:
                wanted.remove(name)
                found.append(line + b"\n")
    return b"".join(found)


def journal_upto(draft: Path, snap: Snapshot) -> dict[str, bytes] | None:
    """By file name, only the lines that led to the snapshot's own text: an entry holds the words
    it inserted. None when the journal does not hold that text.
    """
    files = journal_files(draft)
    if not files:
        return {}
    with reading(draft):
        entries = entries_of(draft)
        text = copy_in(snap)
        last = None if text is None else _first_ending(entries).get(digest(text))
        if last is None:
            return None
        wanted = _leading_to(entries, [last])
    lines = {path.name: _lines_of(path, wanted) for path in files}
    return {name: held for name, held in lines.items() if held}


def _covering(recorder: _Recorder, claim: Claim, covers: list[str]) -> int:
    """Returns the count of units whose label it changes."""
    state = recorder.state
    entry = opened(state, state.fingerprint, DECLARE)
    entry |= {"by": _by(claim), "declared_by": config.AUTHOR_ID, "covers": covers}
    # Never judged by the units it changes: an entry may matter only after a rollback.
    known = {one["id"]: one for one in state.entries} | latest(state.entries)
    if all(credited(known[name]) == credited(entry) for name in covers):
        raise Conflict(
            f"`{draft_relpath(recorder.draft)}` already names `{claim.author}` as the author "
            "there; nothing was declared."
        )
    entries = [*state.entries, entry]
    labels = replayed(entries)[0]
    recorder.state = State(entries, labels, state.units, state.fingerprint)
    pairs = zip(state.labels.authors, labels.authors, strict=True)
    return sum(was != now for was, now in pairs)


def _baseline(recorder: _Recorder, claim: Claim, snap: Snapshot | None) -> Declared:
    draft = recorder.draft
    if read_open(draft) is not None and not _holds_disk(recorder):
        raise Conflict(
            f"An agent run is open for `{draft_relpath(draft)}`. Declare once it has ended, "
            "or take a snapshot to end it."
        )
    # Recorded here, the change would count as observed, and could never be declared.
    if not recorder.fresh and not _holds_disk(recorder):
        raise Conflict(
            f"`{draft_relpath(draft)}` holds a change nothing has recorded. Take a snapshot to "
            "record it as yours, or declare its author with `--unrecorded`; then run this again."
        )
    _record_disk(recorder)
    entries = recorder.state.entries
    asked = in_question(entries)
    if snap is not None:
        asked &= _upto(draft, entries, snap)
    covers = [entry["id"] for entry in entries if entry["id"] in asked]
    if not covers:
        raise Conflict(
            f"Every word of `{draft_relpath(draft)}` in question has a recorded author; "
            "nothing was declared."
        )
    units = _covering(recorder, claim, covers)
    return Declared(units, len(covers), None if snap is None else snap.path.name)


def _corrected(recorder: _Recorder, claim: Claim) -> Declared:
    state = recorder.state
    last = next((one for one in reversed(state.entries) if one["kind"] != DECLARE), {})
    # Of heads that hold different texts, none says which step came last.
    apart = len({branch.fingerprint for branch in state.branches}) > 1
    if apart or "declared_by" not in last:
        raise Conflict(
            f"`{draft_relpath(recorder.draft)}` holds no unrecorded change; nothing was declared."
        )
    _record_disk(recorder)
    return Declared(_covering(recorder, claim, [last["id"]]), 1, None)


def _unrecorded(recorder: _Recorder, claim: Claim) -> Declared:
    if _holds_disk(recorder):
        return _corrected(recorder, claim)
    before = recorder.state.labels.written
    recorder.step(recorder.disk, _by(claim), {"declared_by": config.AUTHOR_ID})
    who = credited(recorder.state.entries[-1])
    return Declared(recorder.state.labels.written[who] - before[who], 1, None)


def _built(draft: Path, claim: Claim, announces: bool) -> tuple[_Recorder, Declared]:
    """Nothing is written until the recorder commits."""
    snap = None if claim.at is None else resolve(draft, claim.at)
    recorder = _Recorder(draft, announces)
    if claim.unrecorded:
        return recorder, _unrecorded(recorder, claim)
    return recorder, _baseline(recorder, claim, snap)


def planned(draft: Path, claim: Claim) -> Declared:
    """Writes nothing, a lock file included."""
    _check(draft, claim)
    with reading(draft):
        return _built(draft, claim, False)[1]


def declare(draft: Path, claim: Claim) -> Declared:
    _check(draft, claim)
    seen = None
    if not (folder(draft) / ".lock").exists():
        # Taking the lock creates it: a refusal has to come first, or it would leave a file.
        with events.sink(events.ignore), reading(draft):
            seen = _built(draft, claim, False)[0].disk
    try:
        with locked(draft), reading(draft):
            recorder, told = _built(draft, claim, True)
            if seen is not None and recorder.disk != seen:
                raise Conflict(
                    f"`{draft_relpath(draft)}` changed while its history was worked out; "
                    "nothing was declared. Run this again."
                )
            recorder.commit()
            return told
    except _file_lock.Busy as busy:
        raise Conflict(
            f"Another command is recording `{draft_relpath(draft)}`; try again."
        ) from busy
