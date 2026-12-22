"""The author of every unit, carried from entry to entry of the journal."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from itertools import groupby
from typing import Any, TypeVar

from chitragupta.core.draft.authorship._declared import (
    AGENT,
    DECLARE,
    credited,
    overlaid,
    runs_in,
)
from chitragupta.core.draft.authorship._diff import (
    CARRIED,
    CARRIED_UNIT,
    DELETE,
    INSERT,
    KEEP,
    MOVE,
    UNIT,
    Op,
)
from chitragupta.core.draft.authorship._units import WORD, Unit, key_of

EDIT = "edit"
RESTORE = "restore"
MERGE = "merge"

T = TypeVar("T")

# An author, how many units in a row, and `True` when that was worked out, not observed.
Run = list[Any]


@dataclass(frozen=True)
class Labels:
    authors: list[str] = field(default_factory=list)
    written: Counter = field(default_factory=Counter)
    removed: Counter = field(default_factory=Counter)
    agents: dict[str, dict] = field(default_factory=dict)


@dataclass(frozen=True)
class Branch:
    """What one entry left: a head's when the journal has several."""

    entry: str
    fingerprint: str
    authors: list[str]
    marks: list[bool]
    units: list[Unit]


def joined_runs(runs: list[Run]) -> list[Run]:
    grouped = groupby(runs, key=lambda run: (run[0], run[2:]))
    return [[who, sum(run[1] for run in same), *mark] for (who, mark), same in grouped]


def _walked(ops: list[Op], old: list[T], made: Callable[[Op], list[T]]) -> list[T]:
    out: list[T] = []
    at = 0
    for op in ops:
        if op[0] == KEEP:
            out += old[at : at + op[1]]
        elif op[0] == MOVE:
            out.append(old[op[1]])
        elif op[0] != DELETE:
            out += made(op)
        if op[0] in (KEEP, DELETE):
            at += op[1]
    return out


def _made(op: Op) -> list[Unit]:
    if op[0] in (INSERT, CARRIED):
        return [Unit(WORD, word) for word in op[1].split(" ")]
    return [Unit(op[1], op[2], key_of(op[1], op[2]))]


def _runs(op: Op) -> list[Run]:
    return op[2] if op[0] == CARRIED else [op[3]]


def names_in(entry: dict[str, Any]) -> tuple[set, set]:
    """Whom `entry` credits, and which of its names are agent runs, exactly as
    `applied` reads them: a `restore` credits no one."""
    if entry["kind"] == RESTORE:
        return set(), set()
    names = {credited(entry)}
    for op in entry.get("ops", []):
        if op[0] in (CARRIED, CARRIED_UNIT):
            names |= {run[0] for run in _runs(op)}
    return names, runs_in(entry)


def _whose(op: Op, who: str) -> list[str]:
    if op[0] in (CARRIED, CARRIED_UNIT):
        return [run[0] for run in _runs(op) for _ in range(run[1])]
    return [who] * len(_made(op))


def _deleted(ops: list[Op], authors: list[str]) -> Counter:
    moved = {op[1] for op in ops if op[0] == MOVE}
    found: Counter = Counter()
    at = 0
    for op in ops:
        if op[0] == DELETE:
            found.update(authors[i] for i in range(at, at + op[1]) if i not in moved)
        if op[0] in (KEEP, DELETE):
            at += op[1]
    return found


def entry_of(before: Labels, ops: list[Op], by: dict[str, Any]) -> dict[str, Any]:
    return {"by": by, "ops": ops, "removed": dict(_deleted(ops, before.authors))}


def _agents(before: Labels, entry: dict[str, Any], authors: list[str]) -> dict[str, dict]:
    found = {**before.agents}
    by = entry["by"]
    if "agent" in by:
        told = {key: value for key, value in by.items() if key != "agent" and value is not None}
        found[credited(entry)] = {**found.get(credited(entry), {}), **told}
    found |= entry.get("agents", {})
    # A carried or merged run can name it with no entry left that is by it.
    if AGENT in authors:
        found.setdefault(AGENT, {})
    return found


def applied(before: Labels, entry: dict[str, Any], then: list[str] | None = None) -> Labels:
    """The labels after `entry`; `then` are the ones a `restore` goes back to."""
    if entry["kind"] == RESTORE:
        return replace(before, authors=then or [])
    who = credited(entry)
    # What a merge brings from another line of work was counted where it was written.
    made = (INSERT, UNIT) if entry["kind"] == MERGE else (INSERT, UNIT, CARRIED, CARRIED_UNIT)
    written = Counter(name for op in entry["ops"] if op[0] in made for name in _whose(op, who))
    authors = _walked(entry["ops"], before.authors, lambda op: _whose(op, who))
    return Labels(
        authors,
        before.written + written,
        before.removed + Counter({(who, whose): n for whose, n in entry["removed"].items()}),
        _agents(before, entry, authors),
    )


def _marked(entry: dict, before: list[bool]) -> list[bool]:
    """For each unit after `entry`, whether its author was worked out."""

    def made(op: Op) -> list[bool]:
        if op[0] in (CARRIED, CARRIED_UNIT):
            return [len(run) > 2 for run in _runs(op) for _ in range(run[1])]
        return [entry.get("inferred", False) or "declared_by" in entry] * len(_made(op))

    return _walked(entry["ops"], before, made)


def _needed(entries: list[dict]) -> set[str]:
    """The entries a later one goes back to, other than the one just before it."""
    names = {entry["labels_of"] for entry in entries if entry["kind"] == RESTORE}
    last = None
    for entry in entries:
        names |= {name for name in entry["prev"][:1] if name != last}
        last = entry["id"]
    return names


def _followed(totals: Labels, base: Branch, entry: dict, recount: bool) -> tuple[Labels, Branch]:
    totals = replace(totals, authors=base.authors)
    if entry["kind"] == DECLARE:
        return totals, replace(base, entry=entry["id"])
    # Empty stays empty: a move and a merge delete words that nobody cut.
    if recount and entry["removed"]:
        entry = entry | {"removed": dict(_deleted(entry["ops"], base.authors))}
    totals = applied(totals, entry)
    marks = _marked(entry, base.marks)
    found = _walked(entry["ops"], base.units, _made)
    return totals, Branch(entry["id"], entry["to"], totals.authors, marks, found)


def _replay(
    entries: list[dict], wanted: set[str], upto: str | None = None
) -> tuple[Labels, Branch, dict[str, Branch]]:
    """Every entry's totals, the last entry, and those in `wanted`. Each entry
    starts from the text of the first one it follows."""
    read = overlaid(entries)
    recount = read is not entries
    if upto is not None:
        # Cut only now: a declaration after `upto` may cover what is before it.
        read = read[: [entry["id"] for entry in read].index(upto) + 1]
    keep = wanted | _needed(read)
    past: dict[str, Branch] = {}
    start = Branch("", "", [], [], [])
    totals, held = Labels(), start
    for entry in read:
        before = entry["prev"][0] if entry["prev"] else start.entry
        base = held if held.entry == before else past.get(before, start)
        if entry["kind"] == RESTORE:
            then = past[entry["labels_of"]]
            totals = applied(totals, entry, then.authors)
            held = replace(then, entry=entry["id"], fingerprint=entry["to"])
        else:
            totals, held = _followed(totals, base, entry, recount)
        if entry["id"] in keep:
            past[entry["id"]] = held
    return totals, held, past


def replayed(entries: list[dict], upto: str | None = None) -> tuple[Labels, list[Unit]]:
    """The labels and units after the entry `upto`, or after the last."""
    totals, last, _ = _replay(entries, set(), upto)
    return totals, last.units


def branches(entries: list[dict], ids: list[str]) -> list[Branch]:
    found = _replay(entries, set(ids))[2]
    return [found[name] for name in ids]


def inferred(entries: list[dict]) -> list[bool]:
    """For each unit after the last entry, whether its author was worked out."""
    return _replay(entries, set())[1].marks
