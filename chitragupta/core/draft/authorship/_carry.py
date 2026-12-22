"""The authorship files of a carry and its Undo, as bytes for their redo journal.

The authorship locks are held until the caller's writes are placed, so no
other recording lands between reading a journal here and replacing it.
"""

import contextlib
import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from itertools import groupby
from pathlib import Path
from typing import Any

from chitragupta.core import events
from chitragupta.core.draft.authorship._backfill import RUN_PREFIX, from_snapshots
from chitragupta.core.draft.authorship._diff import (
    CARRIED,
    CARRIED_UNIT,
    INSERT,
    KEEP,
    MOVE,
    UNIT,
    Op,
    inserted,
    operations,
    pairs,
)
from chitragupta.core.draft.authorship._labels import EDIT, Run, applied, entry_of, inferred
from chitragupta.core.draft.authorship._record import _BY_PERSON, _guarded, _Recorder
from chitragupta.core.draft.authorship._store import (
    PERSON,
    State,
    appended,
    caches,
    journal_path,
    load,
    locked,
    opened,
    read_open,
    reading,
    step,
    text_of,
)
from chitragupta.core.draft.authorship._units import EQUATION, FIGURE, Unit, units
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.spec import digest

Span = tuple[int, int]
Entry = dict[str, Any]
Change = Callable[[State], tuple[State, Entry | None]]

_MARKER = re.compile(r"[ \t>]*<!--[ \t]*equation:[^\n]*\n")


@dataclass(frozen=True)
class Carried:
    """`pieces` are the source's selection, then each block brought along;
    `span` is the carried text in `after`. All offsets are into LF text."""

    source: Path
    target: Path
    after: str
    span: Span
    pieces: list[Span]
    left: str | None = None
    figures: dict[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class _Origin:
    units: list[Unit]
    runs: list[Run]
    agents: dict[str, dict]


def _known(source: Path) -> State:
    """The source's labels as a report reads them. Writes nothing."""
    with reading(source):
        state = load(source)
        fresh = not state.entries
        if fresh:
            state = from_snapshots(source, state, [])
        # An open run may have written what no entry holds yet: a guess, not an observation.
        guessed = fresh or read_open(source) is not None
        text, tex = text_of(source), is_latex(source)
        return step(state, text, tex, _BY_PERSON, inferred=guessed)[0]


def _named(who: str, source: Path) -> str:
    """A run worked out from a snapshot is named by its number, which another
    draft's snapshots share."""
    if who.startswith(RUN_PREFIX) and "@" not in who:
        return f"{who}@{draft_relpath(source)}"
    return who


def _origin(source: Path) -> _Origin:
    try:
        state = _known(source)
    except Exception as error:  # noqa: BLE001  # pylint: disable=broad-exception-caught
        # A damaged record never blocks a carry.
        events.note(
            f"[warning] who wrote the text in {source.name} could not be read, so the "
            f"carried words count as the person's: {error}"
        )
        found = units(text_of(source), is_latex(source))
        return _Origin(found, [[PERSON, 1, True] for _ in found], {})
    marks = inferred(state.entries)
    runs = [
        [_named(who, source), 1, *([True] if mark else [])]
        for who, mark in zip(state.labels.authors, marks, strict=True)
    ]
    agents = {_named(who, source): told for who, told in state.labels.agents.items()}
    return _Origin(state.units, runs, agents)


def _comparable(unit: Unit, figures: dict[str, str]) -> Unit:
    """`unit` without the names a carry may change to keep them unique."""
    if unit.kind == FIGURE:
        return replace(unit, text=figures.get(unit.text, unit.text), key=None)
    if unit.kind == EQUATION:
        return replace(unit, text=_MARKER.sub("", unit.text, count=1), key=None)
    return unit


def _owners(carry: Carried, origin: _Origin, brought: list[Unit]) -> dict[int, Run]:
    """The source's run for each carried unit it can be found in; the carry
    itself wrote the rest."""
    now = [_comparable(unit, {}) for unit in brought]
    left, found = list(range(len(now))), {}
    for start, end in carry.pieces:
        # A figure is a unit only where a draft first shows it, which may be elsewhere.
        held = [
            at
            for at, unit in enumerate(origin.units)
            if start <= unit.start < end or unit.kind == FIGURE
        ]
        old = [_comparable(origin.units[at], carry.figures) for at in held]
        for there, here in pairs(old, [now[at] for at in left]).items():
            found[left[there]] = origin.runs[held[here]]
        left = [at for at in left if at not in found]
    return found


def _merged(runs: list[Run]) -> list[Run]:
    grouped = groupby(runs, key=lambda run: (run[0], run[2:]))
    return [[who, len(list(same)), *mark] for (who, mark), same in grouped]


def _words(words: list[str], at: int, owners: dict[int, Run]) -> list[Op]:
    ops: list[Op] = []
    grouped = groupby(enumerate(words, at), key=lambda found: found[0] in owners)
    for carried, group in grouped:
        held = list(group)
        text = " ".join(word for _, word in held)
        if carried:
            ops.append([CARRIED, text, _merged([owners[index] for index, _ in held])])
        else:
            ops.append([INSERT, text])
    return ops


def _attributed(ops: list[Op], owners: dict[int, Run]) -> list[Op]:
    """`ops` with each inserted unit in `owners`, by its new position, carried."""
    out: list[Op] = []
    at = 0
    for op in ops:
        if op[0] == INSERT:
            words = op[1].split(" ")
            out += _words(words, at, owners)
            at += len(words)
        elif op[0] == UNIT and at in owners:
            out.append([CARRIED_UNIT, op[1], op[2], owners[at]])
            at += 1
        else:
            out.append(op)
            at += {KEEP: op[1], MOVE: 1, UNIT: 1}.get(op[0], 0)
    return out


def _same(old: list[Unit], new: list[Unit]) -> bool:
    return [(unit.kind, unit.text) for unit in old] == [(unit.kind, unit.text) for unit in new]


def _edited(
    state: State,
    text: str,
    after: list[Unit],
    ops: list[Op],
    by: dict[str, Any],
    told: dict[str, Any],
) -> tuple[State, Entry | None]:
    """As `step`, for operations a word diff did not find."""
    fingerprint = digest(text)
    if fingerprint == state.fingerprint:
        return state, None
    entry = opened(state, fingerprint, EDIT) | entry_of(state.labels, ops, by) | told
    return State([*state.entries, entry], applied(state.labels, entry), after, fingerprint), entry


def _into(carry: Carried) -> Change:
    origin = _origin(carry.source)

    def change(state: State) -> tuple[State, Entry | None]:
        after = units(carry.after, is_latex(carry.target))
        start, end = carry.span
        first = sum(unit.start < start for unit in after)
        last = sum(unit.start < end for unit in after)
        brought = after[first:last]
        if _same(state.units, after[:first] + after[last:]):
            # Where it went in is known; a word diff could only guess at repeated words.
            ops = [[KEEP, first], *inserted(brought), [KEEP, len(after) - last]]
            ops = [op for op in ops if op != [KEEP, 0]]
        else:
            ops = operations(state.units, after)
        found = _owners(carry, origin, brought)
        runs = {first + at: run for at, run in found.items()}
        used = {run[0] for run in runs.values()}
        told = {
            "carried_from": draft_relpath(carry.source),
            "agents": {who: run for who, run in origin.agents.items() if who in used},
        }
        return _edited(state, carry.after, after, _attributed(ops, runs), _BY_PERSON, told)

    return change


def _out_of(carry: Carried, left: str) -> Change:
    def change(state: State) -> tuple[State, Entry | None]:
        after = units(left, is_latex(carry.source))
        # Nothing was cut: the words went to the other draft.
        told = {"carried_to": draft_relpath(carry.target), "removed": {}}
        return _edited(state, left, after, operations(state.units, after), _BY_PERSON, told)

    return change


def _files(draft: Path, state: State, made: list[dict[str, Any]], text: str) -> dict[Path, bytes]:
    """What `commit` would leave on disk, whole, for a caller that places it."""
    path = journal_path(draft)
    held = path.read_bytes() if path.is_file() else b""
    return {path: held + appended(path, made), **caches(draft, state, text)}


@contextlib.contextmanager
def _placing(changes: dict[Path, tuple[str, Change]]) -> Iterator[dict[Path, bytes]]:
    found: dict[Path, bytes] = {}
    with contextlib.ExitStack() as stack:
        # One order for every carry, so two never wait on each other.
        for draft in sorted(changes):
            text, change = changes[draft]

            def work(draft: Path = draft, text: str = text, change: Change = change) -> None:
                stack.enter_context(locked(draft))
                with reading(draft):
                    # Written before the carry: a waiting Save must not outlive its entry.
                    recorder = _Recorder(draft)
                    recorder.step(recorder.disk, _BY_PERSON)
                    recorder.commit()
                    state, entry = change(recorder.state)
                    if entry is not None:
                        found.update(_files(draft, state, [entry], text))

            _guarded(draft, work)
        yield found


@contextlib.contextmanager
def carrying(carry: Carried) -> Iterator[dict[Path, bytes]]:
    """The authorship files that say what the carry did, to place with it. One
    that could not be worked out is a note, and is left out."""
    changes = {carry.target: (carry.after, _into(carry))}
    if carry.left is not None:
        changes[carry.source] = (carry.left, _out_of(carry, carry.left))
    with _placing(changes) as found:
        yield found


@contextlib.contextmanager
def undoing(restored: dict[Path, str]) -> Iterator[dict[Path, bytes]]:
    """As `carrying`, for each draft an Undo puts back to a text it had."""

    def back(draft: Path, text: str) -> Change:
        return lambda state: step(state, text, is_latex(draft), _BY_PERSON)

    changes = {draft: (text, back(draft, text)) for draft, text in restored.items()}
    with _placing(changes) as found:
        yield found
