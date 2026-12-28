"""What each stage of a book needs next, by fixed rules in a fixed order: a suggestion, never a
gate. The Read stage's line sits on `signoff_2`; no rule says the book was read, which nothing
records.
"""

from typing import NamedTuple

from chitragupta.core.draft.book._types import AssembleStatus
from chitragupta.core.draft.spec._status_types import (
    BookRule,
    BookStage,
    SpecStatusPayload,
    StopId,
    StopNext,
    StopState,
)
from chitragupta.core.draft.unit._commands import ChapterRow, ChapterState, UnitStatusPayload


class BookFacts(NamedTuple):
    problem: str | None
    spec: SpecStatusPayload | None
    units: UnitStatusPayload | None
    assemble: StopState
    assembly: AssembleStatus | None
    running: bool
    # The outline, a chapter or its acceptance: what stopped the run may be fixed.
    changed_since_run: bool


STATE_WORDS: dict[ChapterState, str] = {
    "accepted": "accepted",
    "stale": "changed since accepted",
    "drafted": "drafted, not accepted",
    "unwritten": "not written yet",
}
_STALE = "assemble again; the built book is out of date."


def _next(
    rule: BookRule,
    stage: BookStage | None,
    said: str,
    *,
    chapter: str | None = None,
    reasons: list[str] | None = None,
) -> StopNext:
    return StopNext(rule=rule, said=said, stage=stage, chapter=chapter, reasons=reasons or [])


def _joined(names: list[str]) -> str:
    return " and ".join(filter(None, [", ".join(names[:-1]), names[-1]]))


def _what_changed(facts: BookFacts) -> tuple[str, list[str]]:
    listed = facts.spec["chapters"]
    outside = "its text changed outside every chapter"
    if listed is None:
        return outside, []
    titles = {row["id"]: row["title"] for row in facts.units["chapters"]}
    reasons = []
    if listed["gone"]:
        outside = "a chapter was removed"
        reasons.append(f"No longer in the outline: {', '.join(listed['gone'])}")
    if listed["part_changed"]:
        named = _joined([titles.get(each, each) for each in listed["part_changed"]])
        outside = f"the part of {named} changed"
        reasons.append(f"Chapters whose part changed: {', '.join(listed['part_changed'])}")
    if listed["moved"]:
        outside = f"{_joined([titles.get(each, each) for each in listed['moved']])} changed"
    return outside, reasons


def _outline(facts: BookFacts) -> StopNext | None:
    if facts.problem is not None:
        return None
    if facts.spec["state"] == "signed":
        return _next("signed", "chapters", "the outline is signed.")
    if facts.spec["state"] == "unsigned":
        return _next("sign", "outline", "sign the outline.")
    why, reasons = _what_changed(facts)
    return _next("sign-again", "outline", f"sign the outline again; {why}.", reasons=reasons)


def _outline_first(facts: BookFacts, said: str) -> StopNext | None:
    if facts.problem is not None or facts.spec["state"] != "signed":
        return _next("sign-first", "outline", said)
    if not facts.units["chapters"]:
        return _next("no-chapters", "outline", "the outline has no chapters.")
    return None


def _waiting(facts: BookFacts) -> list[ChapterRow]:
    return [row for row in facts.units["chapters"] if row["state"] != "accepted"]


def _name(row: ChapterRow) -> str:
    return f"{row['number']} {row['title']}".strip()


def _chapters(facts: BookFacts) -> StopNext:
    first = _outline_first(facts, "sign the outline first.")
    if first:
        return first
    waiting = _waiting(facts)
    if not waiting:
        return _next("all-accepted", "assemble", "every chapter is accepted.")
    row = waiting[0]
    count = "1 chapter waits" if len(waiting) == 1 else f"{len(waiting)} chapters wait"
    said = f"{count} for you. Start with {_name(row)}, {STATE_WORDS[row['state']]}."
    return _next("chapter", "chapters", said, chapter=row["id"])


def _nothing_built(facts: BookFacts) -> bool:
    """`ready` after a finished run: its `book.tex` was deleted since."""
    if facts.assembly is None:
        return True
    return facts.assembly["state"] == "done" and facts.assemble == "ready"


def _failed(facts: BookFacts) -> StopNext | None:
    assembly = facts.assembly
    stopped = assembly["stopped_at"]
    if stopped is None or facts.changed_since_run:
        return None
    number = next(step["number"] for step in assembly["steps"] if step["id"] == stopped["step"])
    said = f"fix what stopped step {number}, then assemble again."
    return _next("run-failed", stopped["stage"] or "assemble", said)


def _assemble(facts: BookFacts) -> StopNext:
    first = _outline_first(facts, "sign the outline before assembling.")
    if first:
        return first
    waiting = _waiting(facts)
    if waiting:
        row = waiting[0]
        said = f"{_name(row)} is {STATE_WORDS[row['state']]}."
        said = f"accept every chapter before assembling; {said}"
        return _next("accept-first", "chapters", said, chapter=row["id"])
    if _nothing_built(facts):
        return _next("assemble", "assemble", "assemble the book.")
    if facts.assembly["state"] != "done":
        said = "the last run did not finish; assemble again."
        return _failed(facts) or _next("run-unfinished", "assemble", said)
    reasons = out_of_date(facts)
    if reasons:
        return _next("out-of-date", "assemble", _STALE, reasons=reasons)
    return _next("built", "read", "the book is built.")


def _read(facts: BookFacts) -> StopNext:
    if _nothing_built(facts):
        said = "assemble the book; there is nothing to read yet."
        return _next("assemble", "assemble", said)
    if facts.assembly["state"] != "done":
        return _next("run-unfinished", "assemble", "the last assembly did not finish.")
    reasons = out_of_date(facts)
    if reasons:
        return _next("out-of-date", "assemble", _STALE, reasons=reasons)
    return _next("current", None, "nothing is waiting.")


def out_of_date(facts: BookFacts) -> list[str]:
    """Why a finished assembly no longer matches the book; empty while it does."""
    reasons = []
    if facts.assemble == "stale":
        reasons.append("A chapter or its acceptance changed after the book was built.")
    if facts.assemble == "blocked":
        reasons.append(
            "The outline or a chapter has changed since it was signed or accepted, so the book no "
            "longer matches them."
        )
    built = {each["id"] for each in facts.assembly["chapters"]}
    held = facts.units["units"] if facts.units else []
    missing = [row["title"] for row in held if row["id"] not in built]
    if missing:
        reasons.append(f"Not in the built book: {', '.join(missing)}.")
    return reasons


def stop_nexts(facts: BookFacts) -> dict[StopId, StopNext | None]:
    broken = facts.problem is not None
    return {
        "spec": _next("fix-outline", "outline", "fix the outline.") if broken else None,
        "signoff_1": _outline(facts),
        "chapters": _chapters(facts),
        "assemble": None if facts.running else _assemble(facts),
        "signoff_2": None if facts.running else _read(facts),
    }
