"""What changed between two skeletons.

A cut is final: it goes to `steering.md` and is never written again. So an old point that a new one
may reword is a question for the author, and similarity only picks which new one it is shown with.
"""

import hashlib
import re
from collections import defaultdict, deque
from collections.abc import Callable, Hashable, Mapping
from dataclasses import dataclass
from difflib import SequenceMatcher
from typing import Literal

from chitragupta.core.draft.dossier._points import Entry, Kind, Parsed

Settled = Literal["same", "cut"]

# The writer's notes, which the author deletes or turns into points; none is ever a cut.
NOTES: frozenset[Kind] = frozenset({"serves", "not_grounded", "unused_pick"})

# Only markup that prints nothing of its own: `\alpha` made nothing would hide a changed symbol.
_MARKUP = re.compile(r"\\(?:emph|text(?:bf|it|tt|sc)|underline)(?=\{)|[*_`{}]")


@dataclass(frozen=True)
class Pair:
    was: Entry
    now: Entry


@dataclass(frozen=True)
class Question(Pair):
    id: str


@dataclass(frozen=True)
class Comparison:
    kept: tuple[Pair, ...] = ()
    moved: tuple[Pair, ...] = ()
    cut: tuple[Entry, ...] = ()
    new: tuple[Entry, ...] = ()
    uncertain: tuple[Question, ...] = ()
    # Of the kept and the moved, those whose supporting sentence or citekeys differ.
    support_changed: tuple[Pair, ...] = ()


def normal(text: str) -> str:
    return " ".join(_MARKUP.sub("", text).casefold().split())


def question_id(was: Entry, now: Entry) -> str:
    joined = "\n".join((was.section, was.text, now.text))
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:8]


class _Places:
    """The section an entry is compared in. Headings only one side has are one place, so a renamed
    heading neither moves its points nor hides a rewording under it.
    """

    def __init__(self, old: list[Entry], new: list[Entry]) -> None:
        self.shared = {e.section for e in old} & {e.section for e in new}

    def __call__(self, entry: Entry) -> str | None:
        return entry.section if entry.section in self.shared else None


def _matched(old: list[Entry], new: list[Entry], place: _Places) -> dict[int, int]:
    keys: tuple[Callable[[Entry], Hashable], ...] = (
        lambda e: (place(e), e.kind, normal(e.text)),
        lambda e: (place(e), normal(e.text)),
        lambda e: normal(e.text),
    )
    found: dict[int, int] = {}
    for key in keys:
        left: dict[Hashable, deque[int]] = defaultdict(deque)
        taken = set(found.values())
        for at, entry in enumerate(new):
            if at not in taken:
                left[key(entry)].append(at)
        for at, entry in enumerate(old):
            if at not in found and left[key(entry)]:
                found[at] = left[key(entry)].popleft()
    return found


def _in_order(places: list[int]) -> set[int]:
    """The members of one longest increasing run of `places`."""
    best: list[list[int]] = []
    for place in places:
        before = max((run for run in best if run[-1] < place), key=len, default=[])
        best.append([*before, place])
    return set(max(best, key=len, default=[]))


def _stayed(
    old: list[Entry], new: list[Entry], matched: dict[int, int], place: _Places
) -> set[int]:
    runs: dict[str | None, list[int]] = defaultdict(list)
    for was, now in sorted(matched.items()):
        if place(old[was]) == place(new[now]):
            runs[place(old[was])].append(now)
    return {now for run in runs.values() for now in _in_order(run)}


def _likeliest(old: list[Entry], new: list[Entry]) -> list[Question]:
    """One question for each old entry: a new one is shown twice only when there are too few."""

    def distance(pair: tuple[int, int]) -> tuple[bool, float, int, int]:
        was, now = old[pair[0]], new[pair[1]]
        ratio = SequenceMatcher(None, normal(was.text), normal(now.text)).ratio()
        return was.kind != now.kind, -ratio, *pair

    ranked = sorted(((a, b) for a in range(len(old)) for b in range(len(new))), key=distance)
    asked: dict[int, int] = {}
    for a, b in ranked:
        if a not in asked and b not in asked.values():
            asked[a] = b
    for a, b in ranked:
        asked.setdefault(a, b)
    return [Question(old[a], new[b], question_id(old[a], new[b])) for a, b in sorted(asked.items())]


def _questions(old: list[Entry], new: list[Entry], place: _Places) -> list[Question]:
    return [
        question
        for where in dict.fromkeys(place(entry) for entry in old)
        for question in _likeliest(
            [e for e in old if place(e) == where], [e for e in new if place(e) == where]
        )
    ]


def _compared(parsed: Parsed) -> list[Entry]:
    return [entry for entry in parsed.entries if entry.kind not in NOTES]


def compare(old: Parsed, new: Parsed, settled: Mapping[str, Settled]) -> Comparison:
    before, after = _compared(old), _compared(new)
    place = _Places(before, after)
    matched = _matched(before, after, place)
    stayed = _stayed(before, after, matched, place)
    pairs = [(Pair(before[a], after[b]), b in stayed) for a, b in sorted(matched.items())]
    gone = [entry for at, entry in enumerate(before) if at not in matched]
    added = [entry for at, entry in enumerate(after) if at not in set(matched.values())]
    questions = _questions(gone, added, place)
    same = [Pair(q.was, q.now) for q in questions if settled.get(q.id) == "same"]
    asked = [q for q in questions if q.id not in settled]
    spoken_for = {q.was.line for q in asked} | {pair.was.line for pair in same}
    kept = [*(pair for pair, still in pairs if still), *same]
    moved = [pair for pair, still in pairs if not still]
    return Comparison(
        kept=tuple(sorted(kept, key=lambda pair: pair.now.line)),
        moved=tuple(moved),
        cut=tuple(entry for entry in gone if entry.line not in spoken_for),
        new=tuple(e for e in added if e.line not in {p.now.line for p in [*same, *asked]}),
        uncertain=tuple(asked),
        support_changed=tuple(
            pair
            for pair in [*kept, *moved]
            if normal(pair.was.support) != normal(pair.now.support)
            or set(pair.was.citekeys) != set(pair.now.citekeys)
        ),
    )
