"""The part of a journal that a snapshot's text rests on."""

import contextlib
import json
from datetime import UTC, datetime
from pathlib import Path

from chitragupta.core import events
from chitragupta.core.draft.authorship._backfill import copy_in
from chitragupta.core.draft.authorship._declared import DECLARE
from chitragupta.core.draft.authorship._files import entries_of, journal_files, reading
from chitragupta.core.draft.authorship._history import Entry
from chitragupta.core.draft.authorship._labels import MERGE
from chitragupta.core.draft.dossier_files import draft_relpath
from chitragupta.core.draft.dossier._versions import Snapshot, list_versions
from chitragupta.core.draft.spec import digest
from chitragupta.core.refusals import Conflict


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


def upto(draft: Path, entries: list[Entry], snap: Snapshot) -> set[str]:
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


def _taken(snap: Snapshot, text_at: str) -> str:
    """As an entry's `at`. Past every entry when unreadable, as a manifest's from an older release
    is on a machine in another time zone: it has no offset, and may then come out as before
    `text_at`, when the text it holds was recorded.
    """
    try:
        # The later of the two moments an hour the clocks repeat could mean.
        said = datetime.fromisoformat(snap.taken_at).replace(fold=1)
        at = said.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    except (ValueError, TypeError, OSError, OverflowError):
        return "~"
    return "~" if said.tzinfo is None and at < text_at else at


def _with_declared(entries: list[Entry], found: set[str], last: str, snap: Snapshot) -> set[str]:
    """And what was declared of the text at `last` before the snapshot. Such an entry holds no
    words, nor does one that joins lines of work on that same text.
    """
    until = _taken(snap, next(str(one.get("at", "")) for one in entries if one["id"] == last))
    same, kept, left = {last}, set(found), False
    for entry in entries:
        if entry["id"] in kept:
            continue
        late = str(entry.get("at", "")) > until
        rests = bool(entry["prev"]) and same.issuperset(entry["prev"])
        if entry["kind"] in (DECLARE, MERGE) and rests and not late:
            same.add(entry["id"])
            kept.add(entry["id"])
        elif entry["kind"] == DECLARE:
            left = left or not kept.isdisjoint(entry["covers"])
    if left:
        events.note(
            f"This backup leaves out a declaration of who wrote words of {snap.path.name}: it was "
            "made after that version, or follows changes its text does not show. Restored "
            "elsewhere, those words show the author recorded before it."
        )
    return kept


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
        wanted = _with_declared(entries, _leading_to(entries, [last]), last, snap)
    lines = {path.name: _lines_of(path, wanted) for path in files}
    return {name: held for name, held in lines.items() if held}
