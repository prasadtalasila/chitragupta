"""Every rule `chitragupta figure check` reports, by id; a test cross-checks the ids against the
docs and the figure-drawer skill.

An element-scope rule requires a target, so "allow every overlap" cannot be written. Objective
findings are resolved or allowed; advisory reports are only read. Exit is 0 regardless: the citation
gate is the only gate. Order here is report order.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class Rule:
    id: str
    scope: str  # "figure" or "element"
    cls: str  # "objective" or "advisory"
    # False for a compile failure, since nothing else can be checked until it is fixed, and for
    # every advisory report.
    allowable: bool = True
    # The layouts (`% cg-layout:`) the rule is not evaluated for.
    exempt: frozenset[str] = frozenset()


# A figure-scope finding's target.
FIGURE = "figure"


@dataclass(frozen=True)
class Finding:
    rule: str
    target: str
    measurement: str


# Diagonal spokes are a radial network's grammar and curved transitions an automaton's.
_NOT_ORTHOGONAL = frozenset({"state-machine", "hub-and-spoke-network"})

# A sequence's messages skip lifelines between their ends by its grammar.
_LIFELINES = frozenset({"sequence"})

RULES: dict[str, Rule] = {
    rule.id: rule
    for rule in (
        Rule("does-not-compile", "figure", "objective", allowable=False),
        Rule("nothing-measurable", "figure", "objective"),
        Rule("size-width", "figure", "objective"),
        Rule("size-stray", "figure", "objective"),
        Rule("focal-count", "figure", "objective"),
        Rule("content-protrusion", "figure", "objective"),
        Rule("loads-library-by-hand", "figure", "objective"),
        Rule("node-overlap", "element", "objective"),
        Rule("node-text-overload", "element", "objective"),
        Rule("stranded-arrowhead", "element", "objective"),
        Rule("c1-orthogonal", "element", "objective", exempt=_NOT_ORTHOGONAL),
        Rule("c2-tag-clearance", "element", "objective"),
        Rule("c3-coincident", "element", "objective"),
        Rule("c4-attach", "element", "objective", exempt=_NOT_ORTHOGONAL | _LIFELINES),
        Rule("c5-transit", "element", "objective", exempt=_LIFELINES),
        Rule("c6-tag-covered", "element", "objective"),
        Rule("c7-dangling-tip", "element", "objective"),
        Rule("k1-stroke", "element", "objective"),
        Rule("k2-text", "element", "objective"),
        Rule("w4-pictograph", "element", "objective"),
        Rule("type-below-floor", "element", "objective"),
        Rule("colour-off-palette", "element", "objective"),
        Rule("tint-outside-band", "element", "objective"),
        Rule("unnamed-pic", "element", "objective"),
        # A figure without its twin is fixed, never excused.
        Rule("twin-missing", "figure", "objective", allowable=False),
        Rule("t1-labels", "element", "objective"),
        Rule("t2-tags", "element", "objective"),
        Rule("t3-panels", "figure", "objective"),
        Rule("size-height", "figure", "advisory", allowable=False),
        Rule("size-slack", "figure", "advisory", allowable=False),
        Rule("size-squash", "element", "advisory", allowable=False),
        Rule("budget-nodes", "figure", "advisory", allowable=False),
        Rule("budget-edges", "figure", "advisory", allowable=False),
        Rule("w1-case", "element", "advisory", allowable=False),
        Rule("w2-tag", "element", "advisory", allowable=False),
        Rule("w3-gloss", "element", "advisory", allowable=False),
    )
}
