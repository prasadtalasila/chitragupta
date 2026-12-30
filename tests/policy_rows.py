from collections.abc import Iterable

from chitragupta.core.policy import rows
from chitragupta.core.policy.rows import Row


def _flag(name: str) -> str:
    return f"--{name.replace('_', '-')}"


def label(row: Row, table: Iterable[Row] = rows.ROWS) -> str:
    if row.flags:
        words = list(row.flags)
    elif row.base:
        words = [
            _flag(name)
            for other in table
            if other.verb == row.verb
            for name, state in other.when.items()
            if state is False
        ]
    else:
        words = [_flag(name) for name, state in row.when.items() if state is not False]
    return " ".join([row.verb, *words])


def numbers(*commands: str, table: Iterable[Row] = rows.ROWS) -> set[int]:
    table = tuple(table)
    found: dict[str, list[int]] = {}
    for row in table:
        found.setdefault(label(row, table), []).append(row.number)
    wrong = {command: found.get(command, []) for command in commands}
    wrong = {command: held for command, held in wrong.items() if len(held) != 1}
    assert not wrong, f"each command must name one row of core/policy/rows.py: {wrong}"
    return {number for command in commands for number in found[command]}
