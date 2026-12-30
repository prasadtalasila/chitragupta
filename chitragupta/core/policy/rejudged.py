"""The lines `decide` judges again in another spelling. Each takes the judge, so the rules stay
`decide`'s.
"""

from collections.abc import Callable
from pathlib import PurePath

from chitragupta.core.policy import lines, rows, spelling
from chitragupta.core.policy.actions import Decision
from chitragupta.core.policy.scope import Scope

Judge = Callable[[str], Decision]


# Only an allow or a deny carries over, so no grant is offered on a line
# the person never saw.
def home_spelled(line: str, home: PurePath | None, judge: Judge) -> Decision | None:
    spelled = spelling.home_expanded(line, home)
    if spelled is None:
        return None
    decided = judge(spelled)
    return decided if decided.verdict in ("allow", "deny") else None


# A deny carries over; of the rest only an allow, as an ask's grant would
# cover the line without what it pipes into; past a pipe, only a read's,
# since a write the pipe cuts short would still exit 0. A bare `2>&1`
# cuts nothing.
def trailed(line: str, scope: Scope, judge: Judge) -> Decision | None:
    bare = spelling.untrailed(line)
    words = None if bare is None else lines.command(bare)
    if bare is None or words is None:
        return None
    decided = judge(bare)
    if decided.verdict == "deny":
        return decided
    if decided.verdict != "allow":
        return None
    return decided if spelling.redirected_only(line) or not writes(words, scope) else None


# The guard's facts, read from the words: a row that is not a read may
# hold, and an always-filing aid files under every scope but `read`, where only a reading does.
def writes(words: tuple[str, ...], scope: Scope) -> bool:
    entry = lines.entry(words)
    if entry is None or lines.help_line(words):
        return False
    return bool(_held(entry, words, scope))


def _held(entry: tuple[str, ...], words: tuple[str, ...], scope: Scope) -> list[rows.Row]:
    rest = words[len(entry) :]
    filing = scope.draft is not None or scope.terminal or scope.unrestricted
    return [
        row
        for row in rows.rows_of(rows.ENTRIES[entry])
        if row.tier != 1
        and (filing or row.filed_under_read or not row.unfiled_under_read)
        and _may_hold(row, rest)
    ]


# A write only into the draft the command names moves no link, scope or
# path that a later command's answer reads.
def draft_bound(words: tuple[str, ...], scope: Scope) -> bool:
    entry = lines.entry(words)
    if entry is None:
        return False
    return all(
        row.draft_arg is not None and not (row.every_time or row.sign_off)
        for row in _held(entry, words, scope)
    )


# A `when_any` row holds on any one of its flags, any other flag row on all; a row asking for a
# flag's absence holds unless it is carried and no `--` could make it an operand; any other row is
# taken to hold.
def _may_hold(row: rows.Row, rest: tuple[str, ...]) -> bool:
    if row.flags:
        return lines.carried(row, rest) is not None
    absent = _absent(row)
    if not absent or "--" in rest:
        return True
    return not any(lines.abbreviates(word, flag) for flag in absent for word in rest)


def _absent(row: rows.Row) -> list[str]:
    return [f"--{name.replace('_', '-')}" for name, wanted in row.when.items() if wanted is False]


def selected(row: rows.Row, rest: tuple[str, ...]) -> str | None:
    """The flag that selects a write row; `""` for one a flag's absence selects (`figure sync`
    without `--check`); None when the words do not select it.
    """
    if row.flags:
        return lines.carried(row, rest)
    return "" if _absent(row) and _may_hold(row, rest) else None
