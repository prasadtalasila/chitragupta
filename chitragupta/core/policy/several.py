"""`decide_all`: one answer for a request that makes several calls."""

from collections.abc import Sequence
from dataclasses import replace

from chitragupta.core.policy import cards, line_reader, lines, rejudged, sequence, spelling, walks
from chitragupta.core.policy.actions import (
    Action,
    Command,
    Decision,
    Layout,
    ReadFile,
    Search,
    Tool,
    WriteFile,
    ask,
)
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import Scope


def _subject(action: Action, layout: Layout) -> str:
    match action:
        case ReadFile(path) | Search(path) | WriteFile(path):
            resolved = (layout.root / path).resolve()
            root = layout.root.resolve()
            shown = resolved.relative_to(root) if resolved.is_relative_to(root) else resolved
            return shown.as_posix()
        case Command(line):
            return line
    return action.name if isinstance(action, Tool) else action.tool


# The strongest ask names the card, whatever the order of the calls.
STRENGTH = ("sign_off", "every_time", "environment", "unknown_tool", "read_outside", "not_plain")
JOINED_SIGN_OFF = (
    "Refused: a sign-off is made on its own. Make the sign-off call alone, so the "
    "person sees its card."
)


def _strength(decision: Decision) -> tuple[int, str]:
    reason = decision.reason
    return (STRENGTH.index(reason) if reason in STRENGTH else len(STRENGTH), reason)


# *For this draft* binds before the whole request is accepted, so every
# call in it, allowed now or not, must be allowed under the new binding.
def _bind(actions: Sequence[Action], asking: list[Decision], layout: Layout) -> str | None:
    binds = {d.bind for d in asking}
    bind = binds.pop() if len(binds) == 1 else None
    if bind is None:
        return None
    bound = Scope(bind)
    return bind if all(decide(a, bound, layout).verdict == "allow" for a in actions) else None


def decide_all(actions: Sequence[Action], scope: Scope, layout: Layout) -> Decision:
    """Any *deny*, the first; a sign-off among several calls, *deny*; every *allow*, *allow*; else
    *ask*, with the strongest asking reason. A missing grant, or drafts that differ, leaves none to
    offer.
    """
    if not actions:
        raise ValueError("decide_all needs at least one action")
    with walks.remembered():
        decided = [_judged(action, scope, layout) for action in actions]
        if len(decided) == 1:
            return decided[0]
        return _joined(actions, decided, scope, layout)


# Each command is judged as if it ran alone, which holds only while those before it change nothing:
# every one but the last writes nothing, and a line that asks keeps its own card unless every part
# before the asking last one is a plain read. A chitragupta command that asks stays an unplain ask:
# its *once* is a one-shot scope entry the guard matches against that command alone.
def _judged(action: Action, scope: Scope, layout: Layout) -> Decision:
    decided = decide(action, scope, layout)
    if decided.reason != "not_plain" or not isinstance(action, Command):
        return decided
    parts = sequence.split(action.line)
    if parts is None:
        return decided
    commands = [Command(part) for part in parts]
    each = [decide(command, scope, layout) for command in commands]
    denied = next((d for d in each if d.verdict == "deny"), None)
    if denied is not None:
        return denied
    words = [_words(part) for part in parts]
    bound = all(w is not None and lines.entry(w) for w in words)
    if all(d.verdict == "allow" for d in each) and not any(
        _writes(part, scope) and not (bound and rejudged.draft_bound(w, scope))
        for part, w in zip(parts[:-1], words)
    ):
        return each[-1]
    reads = all(
        lines.read_line(c.line) and d.verdict == "allow" for c, d in zip(commands, each[:-1])
    )
    if not reads or (each[-1].verdict == "ask" and lines.invocations(parts[-1])):
        return decided
    return _joined(commands, each, scope, layout)


def straightened(actions: Sequence[Action]) -> tuple[Action, ...] | None:
    """Each command with its curly quotes made straight; None when no line holds one."""
    read = tuple(
        Command(line_reader.straightened(a.line) or a.line) if isinstance(a, Command) else a
        for a in actions
    )
    return None if read == tuple(actions) else read


_ADVICE = (
    "PowerShell reads the curly quotes in this line as straight ones. Put the text in straight "
    "double quotes, or leave the marks out."
)


def advised(message: str) -> str:
    """The refusal of a line that only its curly quotes refuse."""
    return f"{message.removesuffix('.')}. {_ADVICE}"


# Both ask: what one answer would cover or bind later must cover or bind both readings, since the
# shell runs the one it reads.
def _both_ask(first: Decision, second: Decision) -> Decision:
    found = min(first, second, key=lambda d: (bool(d.bind), bool(d.grants), _strength(d)))
    if found.bind and first.bind != second.bind:
        return ask("outside_scope")
    held = first.grants and second.grants
    grants = tuple(dict.fromkeys((*first.grants, *second.grants))) if held else ()
    return found if grants == found.grants else replace(found, grant=None, joined=grants)


# For a harness that may run its lines in PowerShell; the policy is not told which shell it uses.
def decide_quoted(actions: Sequence[Action], scope: Scope, layout: Layout) -> Decision:
    """As `decide_all`, or the stricter answer when a line's curly quotes, read as PowerShell reads
    them, would get another.
    """
    with walks.remembered():
        found = decide_all(actions, scope, layout)
        straight = straightened(actions)
        if straight is None or found.verdict == "deny":
            return found
        again = decide_all(straight, scope, layout)
    if found.verdict == again.verdict == "ask":
        return _both_ask(found, again)
    if again.verdict == "deny":
        return replace(again, message=advised(again.message or ""))
    return again if again.verdict == "ask" else found


def _words(part: str) -> tuple[str, ...] | None:
    return lines.command(spelling.untrailed(part) or part)


def _writes(part: str, scope: Scope) -> bool:
    words = _words(part)
    return words is None or rejudged.writes(words, scope)


def _joined(
    actions: Sequence[Action], decided: list[Decision], scope: Scope, layout: Layout
) -> Decision:
    first = next((d for d in decided if d.verdict == "deny"), None)
    if first is not None:
        return first
    asking = [d for d in decided if d.verdict == "ask"]
    if not asking:
        return decided[0]
    if any(d.reason == "sign_off" for d in asking):
        return Decision("deny", "sign_off", message=JOINED_SIGN_OFF)
    strongest = min(asking, key=_strength)
    held = all(d.grants for d in asking)
    grants = tuple(dict.fromkeys(g for d in asking for g in d.grants))
    bind = _bind(actions, asking, layout)
    reason = strongest.reason if bind or strongest.bind is None else "outside_scope"
    listed = [(_subject(a, layout), d.verdict) for a, d in zip(actions, decided, strict=True)]
    card = cards.several(cards.why(reason, bind, scope.draft), listed)
    joined = grants if held else ()
    return replace(strongest, reason=reason, card=card, grant=None, joined=joined, bind=bind)
