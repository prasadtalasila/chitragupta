"""`decide_all`: one answer for a request that makes several calls, such as
a patch over several files."""

from collections.abc import Sequence
from dataclasses import replace

from chitragupta.core.policy import cards
from chitragupta.core.policy.actions import (
    Action,
    Command,
    Decision,
    Layout,
    ReadFile,
    Tool,
    WriteFile,
)
from chitragupta.core.policy.decide import decide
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


# The strongest ask names the card, whatever the order of the calls; a tie
# among the rest goes to the reason's name.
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
    """Any *deny*, the first; a sign-off among several calls, *deny*; every
    *allow*, *allow*; else *ask*, with the strongest asking reason, every
    asking call's grant, or none when one of them has none, and the draft
    every asking call would bind, or none when they differ."""
    if not actions:
        raise ValueError("decide_all needs at least one action")
    decided = [decide(action, scope, layout) for action in actions]
    if len(decided) == 1:
        return decided[0]
    first = next((d for d in decided if d.verdict == "deny"), None)
    if first is not None:
        return first
    asking = [d for d in decided if d.verdict == "ask"]
    if not asking:
        return decided[0]
    if any(d.reason == "sign_off" for d in asking):
        return Decision("deny", "sign_off", message=JOINED_SIGN_OFF)
    strongest = min(asking, key=_strength)
    held = all(d.grant is not None for d in asking)
    grants = tuple(dict.fromkeys(d.grant for d in asking if d.grant is not None))
    bind = _bind(actions, asking, layout)
    reason = strongest.reason if bind or strongest.bind is None else "outside_scope"
    listed = [(_subject(a, layout), d.verdict) for a, d in zip(actions, decided, strict=True)]
    card = cards.several(cards.why(reason, bind, scope.draft), listed)
    joined = grants if held else ()
    return replace(strongest, reason=reason, card=card, grant=None, joined=joined, bind=bind)
