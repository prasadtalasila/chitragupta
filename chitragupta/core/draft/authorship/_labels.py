"""The author of every unit, carried from entry to entry of the journal."""

from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Any, TypeVar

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

T = TypeVar("T")

# An author, how many units in a row, and `True` when that was worked out, not observed.
Run = list[Any]


@dataclass(frozen=True)
class Labels:
    authors: list[str] = field(default_factory=list)
    written: Counter = field(default_factory=Counter)
    removed: Counter = field(default_factory=Counter)
    agents: dict[str, dict] = field(default_factory=dict)


def author_id(by: dict[str, Any]) -> str:
    return by["agent"] if "agent" in by else by["person"]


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


def _agents(before: Labels, by: dict[str, Any]) -> dict[str, dict]:
    if "agent" not in by:
        return before.agents
    known = before.agents.get(by["agent"], {})
    told = {key: value for key, value in by.items() if key != "agent" and value is not None}
    return {**before.agents, by["agent"]: {**known, **told}}


def applied(before: Labels, entry: dict[str, Any], then: list[str] | None = None) -> Labels:
    """The labels after `entry`; `then` are the ones a `restore` goes back to."""
    if entry["kind"] == RESTORE:
        return replace(before, authors=then or [])
    who = author_id(entry["by"])
    made = (INSERT, UNIT, CARRIED, CARRIED_UNIT)
    written = Counter(name for op in entry["ops"] if op[0] in made for name in _whose(op, who))
    return Labels(
        _walked(entry["ops"], before.authors, lambda op: _whose(op, who)),
        before.written + written,
        before.removed + Counter({(who, whose): n for whose, n in entry["removed"].items()}),
        {**_agents(before, entry["by"]), **entry.get("agents", {})},
    )


def replayed(entries: list[dict], upto: str | None = None) -> tuple[Labels, list[Unit]]:
    """The labels and units after the entry `upto`, or after the last."""
    wanted = {entry["labels_of"] for entry in entries if entry["kind"] == RESTORE}
    past: dict[str, tuple[list[str], list[Unit]]] = {}
    labels, found = Labels(), []
    for entry in entries:
        if entry["kind"] == RESTORE:
            then, found = past[entry["labels_of"]]
            labels = applied(labels, entry, then)
        else:
            labels, found = applied(labels, entry), _walked(entry["ops"], found, _made)
        if entry["id"] in wanted:
            past[entry["id"]] = labels.authors, found
        if entry["id"] == upto:
            break
    return labels, found


def inferred(entries: list[dict]) -> list[bool]:
    """For each unit after the last entry, whether its author was worked out."""
    wanted = {entry["labels_of"] for entry in entries if entry["kind"] == RESTORE}
    past: dict[str, list[bool]] = {}
    marks: list[bool] = []
    for entry in entries:
        guess = entry.get("inferred", False)

        def made(op: Op, guess: bool = guess) -> list[bool]:
            if op[0] in (CARRIED, CARRIED_UNIT):
                return [len(run) > 2 for run in _runs(op) for _ in range(run[1])]
            return [guess] * len(_made(op))

        if entry["kind"] == RESTORE:
            marks = past[entry["labels_of"]]
        else:
            marks = _walked(entry["ops"], marks, made)
        if entry["id"] in wanted:
            past[entry["id"]] = marks
    return marks
