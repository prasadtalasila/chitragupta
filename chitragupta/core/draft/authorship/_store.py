"""The authorship journal on disk, and the sidecar and head beside it.

The entry is always written first: `head` and `labels.json` are caches of
the last one, and either is worked out again when it is missing or behind.
"""

import contextlib
import hashlib
import json
import secrets
from collections import Counter
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from itertools import groupby
from pathlib import Path
from typing import Any

from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.authorship._diff import (
    operations,
)
from chitragupta.core.draft.authorship._history import heads
from chitragupta.core.draft.authorship._files import (
    FORMAT,
    appended,
    entries_of,
    folder,
    impossible,
    journal_path,
    reading,
    text_of,
)
from chitragupta.core.draft.authorship._labels import (
    EDIT,
    MERGE,
    RESTORE,
    Branch,
    Labels,
    applied,
    branches,
    entry_of,
    replayed,
)
from chitragupta.core.draft.authorship._merge import merge_ops
from chitragupta.core.draft.authorship._units import Unit, units
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.spec import digest


@dataclass(frozen=True)
class State:
    """`branches` is empty but for a journal with several heads, whose first
    one then gives the authors, the units and the fingerprint."""

    entries: list[dict[str, Any]]
    labels: Labels
    units: list[Unit]
    fingerprint: str
    branches: list[Branch] = field(default_factory=list)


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
        if held["entry"] != entry or impossible(credited, set(held["agents"])):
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
    entries = entries_of(draft)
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


def _restored(
    state: State, fingerprint: str, by: dict[str, Any], told: dict[str, Any]
) -> str | None:
    if "agent" in by or "declared_by" in told:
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
    state: State, fingerprint: str, after: list[Unit], by: dict[str, Any], told: dict[str, Any]
) -> tuple[State, dict[str, Any]]:
    made = {"by": by, "ops": merge_ops(state.branches, after), "removed": {}}
    entry = opened(state, fingerprint, MERGE) | made | told
    return State([*state.entries, entry], applied(state.labels, entry), after, fingerprint), entry


def settled(state: State, by: dict[str, Any]) -> State:
    """Heads that hold the same text joined in one entry, before a step from
    it. Never on its own: two machines would answer each other's for ever."""
    if not state.branches or not _agree(state):
        return state
    return _merged(state, state.fingerprint, state.units, by, {})[0]


def step(
    state: State, text: str, tex: bool, by: dict[str, Any], told: dict[str, Any] | None = None
) -> tuple[State, dict[str, Any] | None]:
    """The state after `by` made the draft read `text`, and the entry that
    says so; none when nothing changed. `told` is what the entry
    says besides: `inferred` or `declared_by` for a step nobody observed."""
    told = told or {}
    fingerprint = digest(text)
    if fingerprint == state.fingerprint and _agree(state):
        return state, None
    after = units(text, tex)
    # Joining equal lines of work is the declaring person's own act.
    state = settled(state, {"person": told["declared_by"]} if "declared_by" in told else by)
    if state.branches:
        return _merged(state, fingerprint, after, by, told)
    back = _restored(state, fingerprint, by, told)
    entry = opened(state, fingerprint, EDIT if back is None else RESTORE)
    if back is None:
        entry |= entry_of(state.labels, operations(state.units, after), by) | told
        labels = applied(state.labels, entry)
    else:
        entry |= {"by": by, "labels_of": back} | told
        labels = applied(state.labels, entry, replayed(state.entries, back)[0].authors)
    if "inferred" in told:
        entry["id"] = _worked_out_id(entry)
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


def open_path(draft: Path) -> Path:
    return folder(draft) / "open.json"


def read_open(draft: Path) -> dict[str, Any] | None:
    try:
        held = json.loads(open_path(draft).read_text(encoding="utf-8"))
        return {key: held[key] for key in ("id", "harness", "session", "turn")}
    except (OSError, ValueError, KeyError, TypeError):
        return None


def write_open(draft: Path, run: dict[str, Any] | None) -> None:
    if run is None:
        open_path(draft).unlink(missing_ok=True)
        return
    write_atomically(open_path(draft), (json.dumps(run) + "\n").encode("utf-8"))
