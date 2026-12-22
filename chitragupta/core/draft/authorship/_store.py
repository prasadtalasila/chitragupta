"""The authorship journal on disk, and the sidecar and head beside it.

The entry is always written first: `head` and `labels.json` are caches of
the last one, and either is worked out again when it is missing or behind.
"""

import contextlib
import hashlib
import json
import secrets
import time
from collections import Counter
from collections.abc import Iterator
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from itertools import groupby
from pathlib import Path
from typing import Any

from chitragupta.core import _file_lock, config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core._journal_steps import paths_in_flight
from chitragupta.core.config_load import is_author_id
from chitragupta.core.draft.authorship._diff import (
    CARRIED,
    CARRIED_UNIT,
    DELETE,
    INSERT,
    KEEP,
    MOVE,
    UNIT,
    operations,
)
from chitragupta.core.draft.authorship._history import Broken, heads, ordered
from chitragupta.core.draft.authorship._labels import (
    EDIT,
    MERGE,
    RESTORE,
    Branch,
    Labels,
    applied,
    branches,
    entry_of,
    names_in,
    replayed,
)
from chitragupta.core.draft.authorship._merge import merge_ops
from chitragupta.core.draft.authorship._units import Unit, units
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._versions_figures import _as_read_text
from chitragupta.core.draft.spec import digest
from chitragupta.core.refusals import Refusal

FORMAT = 1
# Who wrote text no record names an author for: never the configured person.
PERSON = "person"
AUTHORSHIP_DIR = "authorship"
WAIT_SECONDS = 60.0
NEWER = "was written by a newer version of chitragupta."
_OPS = {KEEP, MOVE, DELETE, INSERT, UNIT, CARRIED, CARRIED_UNIT}
_FIELDS = {EDIT: ("ops", "removed"), RESTORE: ("labels_of",), MERGE: ("ops", "removed")}


class JournalRefused(Refusal, ValueError):
    """An authorship journal this version cannot read; `str()` says why."""


@dataclass(frozen=True)
class State:
    """`branches` is empty but for a journal with several heads, whose first
    one then gives the authors, the units and the fingerprint."""

    entries: list[dict[str, Any]]
    labels: Labels
    units: list[Unit]
    fingerprint: str
    branches: list[Branch] = field(default_factory=list)


def folder(draft: Path) -> Path:
    return dossier_dir(draft) / AUTHORSHIP_DIR


def me() -> dict[str, str]:
    return {"person": config.AUTHOR_ID}


def journal_path(draft: Path) -> Path:
    """The one file this machine appends to."""
    return folder(draft) / "journal" / f"{config.AUTHOR_ID}.jsonl"


def journal_files(draft: Path) -> list[Path]:
    return sorted((folder(draft) / "journal").glob("*.jsonl"))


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


def _impossible(credited: set, runs: set) -> bool:
    """Whether a name is neither a run nor one a person can have. A journal may
    be a co-author's, and its names are printed in reports."""
    return any(not is_author_id(name) for name in credited - runs)


def _checked(draft: Path, entries: list[Any]) -> list[dict[str, Any]]:
    named = f"The authorship journal of {draft_relpath(draft)}"
    if not all(_known(entry) for entry in entries):
        raise JournalRefused(f"{named} {NEWER}")
    told = [names_in(entry) for entry in entries]
    credited = set().union(*(names for names, _ in told))
    if _impossible(credited, set().union(*(runs for _, runs in told))):
        raise JournalRefused(f"{named} is damaged: it names an author no one can be.")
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


def _entries(draft: Path) -> list[dict[str, Any]]:
    found = []
    for path in journal_files(draft):
        for line in path.read_text(encoding="utf-8", errors="replace").split("\n"):
            # A line a crash cut short; an entry lost any other way breaks the chain.
            with contextlib.suppress(json.JSONDecodeError):
                found.append(json.loads(line))
    return _checked(draft, found)


def _head(draft: Path) -> Path:
    return folder(draft) / f"head{draft.suffix}"


def _units_at(draft: Path, fingerprint: str) -> list[Unit] | None:
    for path in (draft, _head(draft)):
        with contextlib.suppress(UnicodeDecodeError):
            text = text_of(path)
            if digest(text) == fingerprint:
                return units(text, is_latex(draft))
    return None


def _sidecar(draft: Path, entry: str) -> Labels | None:
    try:
        held = json.loads((folder(draft) / "labels.json").read_text(encoding="utf-8"))
        credited = {*held["origins"], *held["written"]}
        if held["entry"] != entry or _impossible(credited, set(held["agents"])):
            return None
        return Labels(
            [held["origins"][origin] for origin, count in held["runs"] for _ in range(count)],
            Counter(held["written"]),
            Counter({(who, whose): n for who, whose, n in held["removed"]}),
            held["agents"],
        )
    except (OSError, ValueError, KeyError, TypeError, IndexError):
        return None


def load(draft: Path) -> State:
    with reading(draft):
        return _loaded(draft)


def _apart(draft: Path, entries: list[dict[str, Any]], ends: list[str]) -> State:
    found = []
    for branch in branches(entries, ends):
        at_hand = _units_at(draft, branch.fingerprint)
        fits = at_hand is not None and len(at_hand) == len(branch.units)
        found.append(replace(branch, units=at_hand) if fits else branch)
    first = found[0]
    labels = replace(replayed(entries)[0], authors=first.authors)
    return State(entries, labels, first.units, first.fingerprint, found)


def _loaded(draft: Path) -> State:
    entries = _entries(draft)
    if not entries:
        return State([], Labels(), [], digest(""))
    ends = heads(entries)
    if len(ends) > 1:
        return _apart(draft, entries, ends)
    last = entries[-1]
    labels, found = _sidecar(draft, last["id"]), _units_at(draft, last["to"])
    if labels is None or found is None or len(found) != len(labels.authors):
        labels, listed = replayed(entries)
        found = found if found is not None and len(found) == len(listed) else listed
    return State(entries, labels, found, last["to"])


def _entry_id() -> str:
    return secrets.token_hex(6)


def _restored(state: State, fingerprint: str, by: dict[str, Any]) -> str | None:
    if "agent" in by:
        return None
    ended = (entry["id"] for entry in reversed(state.entries) if entry["to"] == fingerprint)
    return next(ended, None)


def _worked_out_id(entry: dict[str, Any]) -> str:
    """The same on every machine that works out the same old draft, and
    whatever operations its release finds, so that a reader sees one entry."""
    told = json.dumps([entry[name] for name in ("prev", "from", "to", "by")], sort_keys=True)
    return hashlib.sha256(told.encode("utf-8")).hexdigest()[:12]


def opened(state: State, fingerprint: str, kind: str) -> dict[str, Any]:
    return {
        "v": FORMAT,
        "id": _entry_id(),
        "prev": [branch.entry for branch in state.branches]
        or [entry["id"] for entry in state.entries[-1:]],
        "kind": kind,
        "at": datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "from": state.fingerprint,
        "to": fingerprint,
    }


def _agree(state: State) -> bool:
    return len({branch.fingerprint for branch in state.branches}) < 2


def _merged(
    state: State, fingerprint: str, after: list[Unit], by: dict[str, Any]
) -> tuple[State, dict[str, Any]]:
    told = {"by": by, "ops": merge_ops(state.branches, after), "removed": {}}
    entry = opened(state, fingerprint, MERGE) | told
    return State([*state.entries, entry], applied(state.labels, entry), after, fingerprint), entry


def settled(state: State, by: dict[str, Any]) -> State:
    """Heads that hold the same text joined in one entry, before a step from
    it. Never on its own: two machines would answer each other's for ever."""
    if not state.branches or not _agree(state):
        return state
    return _merged(state, state.fingerprint, state.units, by)[0]


def step(
    state: State, text: str, tex: bool, by: dict[str, Any], *, inferred: bool = False
) -> tuple[State, dict[str, Any] | None]:
    """The state after `by` made the draft read `text`, and the entry that
    says so; none when nothing changed."""
    fingerprint = digest(text)
    if fingerprint == state.fingerprint and _agree(state):
        return state, None
    after = units(text, tex)
    state = settled(state, by)
    if state.branches:
        state, entry = _merged(state, fingerprint, after, by)
        if inferred:
            entry["inferred"] = True
        return state, entry
    back = _restored(state, fingerprint, by)
    entry = opened(state, fingerprint, EDIT if back is None else RESTORE)
    if back is None:
        entry |= entry_of(state.labels, operations(state.units, after), by)
        labels = applied(state.labels, entry)
    else:
        entry |= {"by": by, "labels_of": back}
        labels = applied(state.labels, entry, replayed(state.entries, back)[0].authors)
    if inferred:
        entry |= {"id": _worked_out_id(entry), "inferred": True}
    return State([*state.entries, entry], labels, after, fingerprint), entry


def _runs(labels: Labels) -> tuple[list[str], list[list[int]]]:
    origins = list(dict.fromkeys(labels.authors))
    runs = [[origins.index(who), len(list(same))] for who, same in groupby(labels.authors)]
    return origins, runs


def cached(draft: Path, state: State) -> bool:
    """Whether `head` and `labels.json` are there for the state's text."""
    with contextlib.suppress(UnicodeDecodeError):
        known = digest(text_of(_head(draft))) == state.fingerprint
        return known and _sidecar(draft, state.entries[-1]["id"]) is not None
    return False


def appended(path: Path, made: list[dict[str, Any]]) -> bytes:
    lines = "".join(json.dumps(entry, ensure_ascii=False) + "\n" for entry in made)
    torn = path.is_file() and not path.read_bytes().endswith(b"\n")
    return ("\n" if torn else "").encode() + lines.encode("utf-8")


def caches(draft: Path, state: State, text: str) -> dict[Path, bytes]:
    origins, runs = _runs(state.labels)
    sidecar = {
        "v": FORMAT,
        "entry": state.entries[-1]["id"],
        "fingerprint": state.fingerprint,
        "units": len(state.units),
        "kinds": Counter(unit.kind for unit in state.units),
        "origins": origins,
        "runs": runs,
        "written": state.labels.written,
        "kept": Counter(state.labels.authors),
        "removed": [[*pair, count] for pair, count in state.labels.removed.items()],
        "agents": state.labels.agents,
    }
    raw = json.dumps(sidecar, ensure_ascii=False) + "\n"
    return {_head(draft): text.encode("utf-8"), folder(draft) / "labels.json": raw.encode("utf-8")}


def commit(draft: Path, state: State, made: list[dict[str, Any]], text: str) -> None:
    path = journal_path(draft)
    path.parent.mkdir(parents=True, exist_ok=True)
    if made:
        added = appended(path, made)
        with path.open("ab") as handle:
            handle.write(added)
    for cache, raw in caches(draft, state, text).items():
        write_atomically(cache, raw)


def _open_path(draft: Path) -> Path:
    return folder(draft) / "open.json"


def read_open(draft: Path) -> dict[str, Any] | None:
    try:
        held = json.loads(_open_path(draft).read_text(encoding="utf-8"))
        return {key: held[key] for key in ("id", "harness", "session", "turn")}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def write_open(draft: Path, run: dict[str, Any] | None) -> None:
    if run is None:
        _open_path(draft).unlink(missing_ok=True)
        return
    write_atomically(_open_path(draft), (json.dumps(run) + "\n").encode("utf-8"))
