"""`decide_all`: one answer for a request that makes several calls, such as
a patch over several files."""

from collections.abc import Sequence
from dataclasses import replace

from chitragupta.core.policy import cards
from chitragupta.core.policy.decide import (
    Action,
    Command,
    Decision,
    Layout,
    ReadFile,
    Tool,
    WriteFile,
    decide,
)
from chitragupta.core.policy.scope import Scope


def _subject(action: Action, layout: Layout) -> str:
    match action:
        case ReadFile(path) | WriteFile(path):
            resolved = (layout.root / path).resolve()
            root = layout.root.resolve()
            shown = resolved.relative_to(root) if resolved.is_relative_to(root) else resolved
            return shown.as_posix()
        case Command(line):
            return line
    return action.name if isinstance(action, Tool) else action.tool


def decide_all(actions: Sequence[Action], scope: Scope, layout: Layout) -> Decision:
    """Any *deny*, the first; every *allow*, *allow*; else *ask*, with the
    first asking call's reason and every asking call's grant, or none when
    one of them has none."""
    if not actions:
        raise ValueError("decide_all needs at least one action")
    decided = [decide(action, scope, layout) for action in actions]
    if len(decided) == 1:
        return decided[0]
    first = next((d for d in decided if d.verdict == "deny"), None)
    first = first or next((d for d in decided if d.verdict == "ask"), decided[0])
    if first.verdict != "ask":
        return first
    asking = [d for d in decided if d.verdict == "ask"]
    held = all(d.grant is not None for d in asking)
    grants = tuple(dict.fromkeys(d.grant for d in asking if d.grant is not None))
    listed = [(_subject(a, layout), d.verdict) for a, d in zip(actions, decided, strict=True)]
    card = cards.several(cards.WHY[first.reason], listed)
    return replace(first, card=card, grant=None, joined=grants if held else ())
