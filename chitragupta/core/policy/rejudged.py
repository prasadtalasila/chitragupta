"""The lines `decide` judges again in another spelling: a `~/` path as the
path it names, and a line before its trailer. Each takes the judge, so
the rules stay `decide`'s."""

from collections.abc import Callable
from pathlib import PurePath

from chitragupta.core.policy import lines, rows, spelling
from chitragupta.core.policy.actions import Decision
from chitragupta.core.policy.scope import Scope

Judge = Callable[[str], Decision]


# Only an allow or a deny carries over, so no grant is offered on a line
# the person never saw.
def home_spelled(line: str, home: PurePath | None, judge: Judge) -> Decision | None:
    """The verdict of the line with its `~/` paths expanded, when it allows
    or denies; else None."""
    spelled = spelling.home_expanded(line, home)
    if spelled is None:
        return None
    decided = judge(spelled)
    return decided if decided.verdict in ("allow", "deny") else None


# Only a read's allow carries over: an ask's grant would cover the line
# without what it pipes into, and a write cut short by the pipe would
# still exit 0.
def trailed(line: str, scope: Scope, judge: Judge) -> Decision | None:
    """The allow of the plain line before a trailer, when it writes and
    files nothing under `scope`; else None."""
    bare = spelling.untrailed(line)
    words = None if bare is None else lines.command(bare)
    if bare is None or words is None:
        return None
    decided = judge(bare)
    return decided if decided.verdict == "allow" and not writes(words, scope) else None


# The guard's facts, read from the words: a row that is not a read may
# hold, and an always-filing aid files under every scope but `read`.
def writes(words: tuple[str, ...], scope: Scope) -> bool:
    entry = lines.entry(words)
    if entry is None or lines.help_line(words):
        return False
    rest = words[len(entry) :]
    filing = scope.draft is not None or scope.terminal or scope.unrestricted
    return any(
        _may_hold(row, rest)
        for row in rows.rows_of(rows.ENTRIES[entry])
        if row.tier != 1 and (filing or not row.unfiled_under_read)
    )


# A flag row holds when one of its flags is carried; a row asking for a
# flag's absence holds unless it is carried and no `--` could make it an
# operand; any other row is taken to hold.
def _may_hold(row: rows.Row, rest: tuple[str, ...]) -> bool:
    if row.flags:
        return any(lines.abbreviates(word, flag) for flag in row.flags for word in rest)
    absent = [f"--{name.replace('_', '-')}" for name, wanted in row.when.items() if wanted is False]
    if not absent or "--" in rest:
        return True
    return not any(lines.abbreviates(word, flag) for flag in absent for word in rest)
