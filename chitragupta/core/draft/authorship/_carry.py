"""The authorship files of a carry and its Undo, as bytes for their redo journal.

The authorship locks are held until the caller's writes are placed, so no
other recording lands between reading a journal here and replacing it.
"""

import contextlib
import re
import tempfile
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field, replace
from itertools import groupby
from pathlib import Path
from typing import Any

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
from chitragupta.core.draft.authorship._labels import EDIT, Run, applied, entry_of
from chitragupta.core.draft.authorship._origin import Origin, origin_of
from chitragupta.core.draft.authorship._record import _BY_PERSON, _guarded, _Recorder
from chitragupta.core.draft.authorship._store import (
    State,
    appended,
    caches,
    folder,
    journal_path,
    locked,
    opened,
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
    """`pieces` are the parts of the source in the order the carried text has
    them; `span` is that text in `after`, and `chosen` the selection in the
    source. All offsets are into LF text."""

    source: Path
    target: Path
    after: str
    span: Span
    pieces: list[Span]
    chosen: Span
    left: str | None = None
    figures: dict[str, str] = field(default_factory=dict)


def _comparable(unit: Unit, figures: dict[str, str]) -> Unit:
    """`unit` without the names a carry may change to keep them unique."""
    if unit.kind == FIGURE:
        return replace(unit, text=figures.get(unit.text, unit.text), key=None)
    if unit.kind == EQUATION:
        return replace(unit, text=_MARKER.sub("", unit.text, count=1), key=None)
    return unit


def _owners(carry: Carried, origin: Origin, brought: list[Unit]) -> dict[int, Run]:
    """The source's run for each carried unit it can be found in; the carry
    itself wrote the rest."""
    held = [
        at
        for start, end in carry.pieces
        for at, unit in enumerate(origin.units)
        if start <= unit.start < end
    ]
    # A figure is a unit only where a draft first shows it, which may be elsewhere.
    held += [at for at, unit in enumerate(origin.units) if unit.kind == FIGURE and at not in held]
    old = [_comparable(origin.units[at], carry.figures) for at in held]
    now = [_comparable(unit, {}) for unit in brought]
    return {there: origin.runs[held[here]] for there, here in pairs(old, now).items()}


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


def _within(old: list[Unit], new: list[Unit], at: int) -> list[Op]:
    """The operations of one stretch, which begins at unit `at` of the old text."""
    if [(unit.kind, unit.text) for unit in old] == [(unit.kind, unit.text) for unit in new]:
        return [[KEEP, len(old)]] if old else []
    return [[MOVE, op[1] + at] if op[0] == MOVE else op for op in operations(old, new)]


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
    origin = origin_of(carry.source)

    def change(state: State) -> tuple[State, Entry | None]:
        after = units(carry.after, is_latex(carry.target))
        start, end = carry.span
        first = sum(unit.start < start for unit in after)
        last = sum(unit.start < end for unit in after)
        brought = after[first:last]
        # Where it went in is known; a word diff could only guess at repeated words.
        ops = [
            *_within(state.units[:first], after[:first], 0),
            *inserted(brought),
            *_within(state.units[first:], after[last:], first),
        ]
        found = _owners(carry, origin, brought)
        runs = {first + at: run for at, run in found.items()}
        used = {run[0] for run in runs.values()}
        told = {
            "carried_from": draft_relpath(carry.source),
            "agents": {who: run for who, run in origin.agents.items() if who in used},
        }
        return _edited(state, carry.after, after, _attributed(ops, runs), _BY_PERSON, told)

    return change


def _stayed(source: str, left: str, chosen: Span, after: list[Unit], sides: Span) -> Span:
    """Where in `after` the text before the selection ends and the text behind
    it begins; `sides` is how many units each had."""
    before, behind = source[: chosen[0]].rstrip(), source[chosen[1] :].lstrip()
    if left.startswith(before) and left.endswith(behind):
        ends = len(before), len(left) - len(behind)
        first, last = (sum(unit.start < end for unit in after) for end in ends)
        return first, max(first, last)
    # References were cut from the text that stayed, which changes no unit.
    return sides[0], max(sides[0], len(after) - sides[1])


def _out_of(carry: Carried, left: str) -> Change:
    source, tex = text_of(carry.source), is_latex(carry.source)
    now, after = units(source, tex), units(left, tex)
    head = sum(unit.start < carry.chosen[0] for unit in now)
    behind = sum(unit.start < carry.chosen[1] for unit in now)
    first, last = _stayed(source, left, carry.chosen, after, (head, len(now) - behind))

    def change(state: State) -> tuple[State, Entry | None]:
        ops = [
            *_within(state.units[:head], after[:first], 0),
            *_within(state.units[head:behind], after[first:last], head),
            *_within(state.units[behind:], after[last:], behind),
        ]
        # Nothing was cut: the words went to the other draft.
        told = {"carried_to": draft_relpath(carry.target), "removed": {}}
        return _edited(state, left, after, ops, _BY_PERSON, told)

    return change


def _refuse_unplaceable(draft: Path) -> None:
    """A folder the redo journal could not write in, found before it is a step:
    there it would refuse the whole carry."""
    for place in (folder(draft), journal_path(draft).parent):
        if place.is_symlink():
            raise OSError(f"{place.name}/ is a symbolic link")
        with tempfile.TemporaryFile(dir=place):
            pass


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
                        _refuse_unplaceable(draft)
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
