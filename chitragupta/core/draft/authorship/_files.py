"""The journal files on disk: where they are, their lock, and reading them."""

import contextlib
import json
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

from chitragupta.core import _file_lock, config
from chitragupta.core._journal_steps import paths_in_flight
from chitragupta.core.config_author import is_author_id
from chitragupta.core.draft.authorship._declared import DECLARE, plain
from chitragupta.core.draft.authorship._diff import (
    CARRIED,
    CARRIED_UNIT,
    DELETE,
    INSERT,
    KEEP,
    MOVE,
    UNIT,
)
from chitragupta.core.draft.authorship._history import Broken, ordered
from chitragupta.core.draft.authorship._labels import EDIT, MERGE, RESTORE, names_in
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._versions_figures import _as_read_text
from chitragupta.core.refusals import Refusal

FORMAT = 1
# Who wrote text no record names an author for: never the configured person.
PERSON = "person"
AUTHORSHIP_DIR = "authorship"
WAIT_SECONDS = 60.0
NEWER = "was written by a newer version of chitragupta."
_OPS = {KEEP, MOVE, DELETE, INSERT, UNIT, CARRIED, CARRIED_UNIT}
_FIELDS = {
    EDIT: ("ops", "removed"),
    RESTORE: ("labels_of",),
    MERGE: ("ops", "removed"),
    DECLARE: ("covers", "declared_by"),
}


class JournalRefused(Refusal, ValueError):
    """An authorship journal this version cannot read; `str()` says why."""


def folder(draft: Path) -> Path:
    return dossier_dir(draft) / AUTHORSHIP_DIR


def me() -> dict[str, str]:
    return {"person": config.AUTHOR_ID}


def journal_path(draft: Path) -> Path:
    """The one file this machine appends to."""
    return folder(draft) / "journal" / f"{config.AUTHOR_ID}.jsonl"


def journal_files(draft: Path) -> list[Path]:
    return sorted((folder(draft) / "journal").glob("*.jsonl"))


def pending(draft: Path) -> Path:
    return folder(draft) / "pending"


def pending_files(draft: Path) -> list[Path]:
    """The Saves the journal does not hold yet, oldest first."""
    return sorted(pending(draft).glob("*.json"))


def text_of(path: Path) -> str:
    """As every fingerprint reads it; an absent file is an empty draft."""
    return _as_read_text(path.read_bytes()) if path.is_file() else ""


@contextlib.contextmanager
def reading(draft: Path) -> Iterator[None]:
    """An entry that parses but makes no sense refuses the journal by name."""
    try:
        yield
    except (KeyError, IndexError, TypeError, AttributeError) as error:
        raise JournalRefused(
            f"The authorship journal of {draft_relpath(draft)} is damaged: {error!r} in an entry."
        ) from error


@contextlib.contextmanager
def locked(draft: Path) -> Iterator[None]:
    until = time.monotonic() + WAIT_SECONDS
    with contextlib.ExitStack() as stack:
        while True:
            try:
                stack.enter_context(_file_lock.held(folder(draft) / ".lock"))
                break
            except _file_lock.Busy:
                if time.monotonic() > until:
                    raise
                time.sleep(0.05)
        # Recovery would place that carry's copy over anything written now.
        if paths_in_flight({journal_path(draft), *journal_files(draft)}):
            raise JournalRefused("an unfinished carry or Undo still has it to place")
        yield


def _known(entry: Any) -> bool:
    """Whether this version can read `entry`; raises on one missing a field."""
    if entry["v"] != FORMAT or entry["kind"] not in _FIELDS:
        return False
    for name in ("id", "prev", "to", "by", *_FIELDS[entry["kind"]]):
        entry[name]  # pylint: disable=pointless-statement
    return all(op[0] in _OPS for op in entry.get("ops", []))


def impossible(credited: set, runs: set) -> bool:
    """Whether a name is neither a run nor one a person can have. A journal may
    be a co-author's, and its names are printed in reports."""
    names = credited - runs
    return any(not isinstance(name, str) or not is_author_id(plain(name)) for name in names)


def _by_someone(entry: dict[str, Any]) -> bool:
    """Whether the people `entry` itself names are ones a person can be: only
    a carried run may hold a declared label."""
    names = [entry["declared_by"]] if "declared_by" in entry else []
    if entry["kind"] != RESTORE and "agent" not in entry["by"]:
        names.append(entry["by"]["person"])
    return all(is_author_id(name) for name in names)


def _checked(draft: Path, entries: list[Any]) -> list[dict[str, Any]]:
    named = f"The authorship journal of {draft_relpath(draft)}"
    if not all(_known(entry) for entry in entries):
        raise JournalRefused(f"{named} {NEWER}")
    nobody = f"{named} is damaged: it names an author no one can be."
    if not all(_by_someone(entry) for entry in entries):
        raise JournalRefused(nobody)
    told = [names_in(entry) for entry in entries]
    credited = set().union(*(names for names, _ in told))
    if impossible(credited, set().union(*(runs for _, runs in told))):
        raise JournalRefused(nobody)
    try:
        found = ordered(entries)
    except Broken as broken:
        if broken.missing is None:
            raise JournalRefused(f"{named} is damaged: its entries go in a circle.") from broken
        raise JournalRefused(
            f"{named} is damaged: entry {broken.missing} is missing. It may be in "
            "a co-author's journal file that was not shared."
        ) from broken
    return found


def entries_of(draft: Path) -> list[dict[str, Any]]:
    found = []
    for path in journal_files(draft):
        for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
            # A line a crash cut short; an entry lost any other way breaks the chain.
            with contextlib.suppress(json.JSONDecodeError):
                found.append(json.loads(line))
    return _checked(draft, found)


def appended(path: Path, made: list[dict[str, Any]]) -> bytes:
    lines = "".join(json.dumps(entry, ensure_ascii=False) + "\n" for entry in made)
    torn = path.is_file() and not path.read_bytes().endswith(b"\n")
    return ("\n" if torn else "").encode() + lines.encode("utf-8")
