"""What a merge entry says: one text made from several lines of work.

Stored as the change from the first line of work. What only another one
holds is carried in with the labels it has there.
"""

from chitragupta.core.draft.authorship._diff import (
    CARRIED,
    CARRIED_UNIT,
    DELETE,
    INSERT,
    KEEP,
    MOVE,
    UNIT,
    Op,
    operations,
    pairs,
)
from chitragupta.core.draft.authorship._labels import Branch, Run, joined_runs
from chitragupta.core.draft.authorship._units import WORD, Unit


def _run_lengths(found: dict[int, int]) -> dict[int, int]:
    """For each new unit, how many stand together with it in the old text too."""
    lengths: dict[int, int] = {}
    for start in sorted(found):
        if start in lengths:
            continue
        end = start + 1
        while found.get(end) == found[start] + end - start:
            end += 1
        lengths |= dict.fromkeys(range(start, end), end - start)
    return lengths


def _elsewhere(branches: list[Branch], new: list[Unit]) -> dict[int, Run]:
    """The label of each unit of `new` that the first branch does not decide."""
    best: dict[int, tuple[int, int, Run]] = {}
    first: dict[int, str] = {}
    for at, branch in enumerate(branches):
        found = pairs(branch.units, new)
        lengths = _run_lengths(found)
        for there, here in found.items():
            run = [branch.authors[here], 1, *([True] if branch.marks[here] else [])]
            if not at:
                first[there] = run[0]
            if there not in best or lengths[there] > best[there][0]:
                best[there] = (lengths[there], at, run)
    return {there: run for there, (_, at, run) in best.items() if at and first.get(there) != run[0]}


def _carried(unit: Unit, run: Run) -> Op:
    if unit.kind == WORD:
        return [CARRIED, unit.text, [run]]
    return [CARRIED_UNIT, unit.kind, unit.text, run]


def _single(ops: list[Op], new: list[Unit], runs: dict[int, Run]) -> list[Op]:
    """`ops` one unit at a time, with each unit in `runs` carried in."""
    out: list[Op] = []
    at = 0
    for op in ops:
        if op[0] == DELETE:
            out.append(op)
            continue
        for _ in range({KEEP: op[1], INSERT: len(str(op[1]).split(" "))}.get(op[0], 1)):
            if at in runs:
                out += [[DELETE, 1]] if op[0] == KEEP else []
                out.append(_carried(new[at], runs[at]))
            elif op[0] in (MOVE, UNIT):
                out.append(op)
            else:
                out.append([KEEP, 1] if op[0] == KEEP else [INSERT, new[at].text])
            at += 1
    return out


def _joined(ops: list[Op]) -> list[Op]:
    out: list[Op] = []
    for op in ops:
        last = out[-1] if out else [None]
        if last[0] != op[0] or op[0] in (MOVE, UNIT, CARRIED_UNIT):
            out.append(list(op))
        elif op[0] in (KEEP, DELETE):
            last[1] += op[1]
        else:
            last[1] += f" {op[1]}"
            if op[0] == CARRIED:
                last[2] = joined_runs([*last[2], *op[2]])
    return out


def merge_ops(branches: list[Branch], new: list[Unit]) -> list[Op]:
    """A unit several branches hold under different names goes to the one where
    it stands in the longest unchanged run, then to the earliest."""
    ops = operations(branches[0].units, new)
    return _joined(_single(ops, new, _elsewhere(branches, new)))
