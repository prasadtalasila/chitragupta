"""What a draft needs next, by fixed rules in a fixed order: a suggestion, never a gate. It never
suggests a stamp, which would hide a hand edit from `draft-reviser`.
"""

from typing import NamedTuple

from chitragupta.core.draft.citation_gate import GateFile
from chitragupta.core.draft.dossier._stage import Stage
from chitragupta.core.draft.dossier._status_entries import (
    AgendaEntry,
    NextEntry,
    NextRule,
    TaskState,
)

Read = tuple[TaskState, str]


class NextFacts(NamedTuple):
    stage: Stage | None
    reader: Read
    drafted: Read
    rendered: Read
    gate: GateFile | None
    gate_problem: str | None
    agenda: AgendaEntry | None
    drifted: bool


_UNWRITTEN: dict[Stage, tuple[NextRule, str]] = {
    "skeleton-planned": ("skeleton-planned", "the skeleton is not written."),
    "skeleton": ("skeleton", "read the skeleton before it is expanded."),
    "expanding": ("expanding", "the draft is not written."),
}


def _entry(rule: NextRule, said: str, evidence: str = "") -> NextEntry:
    return NextEntry(rule=rule, said=said, evidence=evidence)


def _writing(facts: NextFacts) -> NextEntry | None:
    if facts.reader[0] != "done":
        return _entry("scope", "describe what this draft is about.", facts.reader[1])
    if facts.stage in _UNWRITTEN:
        return _entry(*_UNWRITTEN[facts.stage])
    if facts.drafted[0] != "done":
        return _entry("unwritten", "the draft is not written.", facts.drafted[1])
    return None


def _citations(facts: NextFacts) -> NextEntry | None:
    if facts.gate_problem is not None:
        said = "the citations cannot be checked; sync your library."
        return _entry("unchecked", said, facts.gate_problem)
    if facts.gate is None or facts.gate["ok"]:
        return None
    count = len({found["citekey"] for found in facts.gate["unknown"]})
    named = "1 citation is" if count == 1 else f"{count} citations are"
    return _entry("gate", f"{named} not in your library.", facts.gate["said"])


def _review(facts: NextFacts) -> NextEntry | None:
    if facts.agenda is None:
        return _entry("unreviewed", "the draft has not been reviewed.")
    filed = f"Filed {facts.agenda['filed_at']}."
    if facts.agenda["older_than_draft"]:
        return _entry("review-stale", "the draft changed since its review.", filed)
    count = len(facts.agenda["items"])
    if count:
        named = "1 finding" if count == 1 else f"{count} findings"
        return _entry("findings", f"{named} to look at.", filed)
    return None


def _finish(facts: NextFacts) -> NextEntry:
    if facts.rendered[0] != "done":
        return _entry("render", "ready to render.", facts.rendered[1])
    # Last: any sync that changes the library sets it, and only a re-grounding clears it.
    if facts.drifted:
        said = "nothing is waiting; the library has changed since this draft was started."
        return _entry("library-changed", said)
    return _entry("done", "nothing is waiting.")


def next_entry(facts: NextFacts) -> NextEntry:
    return _writing(facts) or _citations(facts) or _review(facts) or _finish(facts)
