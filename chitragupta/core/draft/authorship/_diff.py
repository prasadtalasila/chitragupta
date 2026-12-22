"""One step's operations: what to keep, move, delete and insert, in units.

Words are diffed alone and untrimmed. Mixing the other units in, or
trimming equal ends first, changes which repeated words count as new.
"""

from bisect import bisect_left
from collections import defaultdict
from collections.abc import Callable
from difflib import SequenceMatcher
from itertools import groupby
from typing import Any

from chitragupta.core.draft.authorship._units import CODE, EQUATION, WORD, Unit

Op = list[Any]
Pair = tuple[int, int]

KEEP, MOVE, DELETE, INSERT, UNIT = "k", "m", "d", "i", "u"
# What a carry brought, with the labels it had in the other draft.
CARRIED, CARRIED_UNIT = "c", "cu"
# Fewer words in a row than this are too common to say that they moved.
MOVED_WORDS = 5


def _kept_words(old: list[str], new: list[str]) -> tuple[list[Pair], list[Pair]]:
    """The word pairs in order: those in a run long enough to have moved, and the rest."""
    long: list[Pair] = []
    short: list[Pair] = []
    for a, b, size in SequenceMatcher(None, old, new, autojunk=False).get_matching_blocks():
        (long if size >= MOVED_WORDS else short).extend((a + at, b + at) for at in range(size))
    return long, short


def _same_runs(old: list[str], new: list[str], held: list[Pair]) -> list[list[Pair]]:
    """Every run of at least `MOVED_WORDS` the texts share outside `held`, longest first."""

    def starts(words: list[str], taken: set[int]) -> dict[int, tuple[str, ...]]:
        found = {}
        since = 0
        for at in range(len(words)):
            since = 0 if at in taken else since + 1
            if since >= MOVED_WORDS:
                first = at + 1 - MOVED_WORDS
                found[first] = tuple(words[first : at + 1])
        return found

    places = defaultdict(list)
    for i, gram in starts(old, {i for i, _ in held}).items():
        places[gram].append(i)
    same = {
        (i, j)
        for j, gram in starts(new, {j for _, j in held}).items()
        for i in places.get(gram, [])
    }
    runs = []
    for i, j in same:
        if (i - 1, j - 1) not in same:
            size = MOVED_WORDS
            while (i + size + 1 - MOVED_WORDS, j + size + 1 - MOVED_WORDS) in same:
                size += 1
            runs.append([(i + at, j + at) for at in range(size)])
    return sorted(runs, key=lambda run: (-len(run), run[0]))


def _moved_words(old: list[str], new: list[str], held: list[Pair]) -> list[Pair]:
    used_old: set[int] = set()
    used_new: set[int] = set()
    moved: list[Pair] = []

    def free(pair: Pair) -> bool:
        return pair[0] not in used_old and pair[1] not in used_new

    for run in _same_runs(old, new, held):
        for is_free, group in groupby(run, key=free):
            part = list(group)
            if is_free and len(part) >= MOVED_WORDS:
                moved += part
                used_old.update(i for i, _ in part)
                used_new.update(j for _, j in part)
    return moved


def _word_pairs(old: list[Unit], new: list[Unit]) -> tuple[list[Pair], list[Pair]]:
    """The words that stayed in order, and those that moved."""
    here = [i for i, unit in enumerate(old) if unit.kind == WORD]
    there = [j for j, unit in enumerate(new) if unit.kind == WORD]
    before, after = [old[i].text for i in here], [new[j].text for j in there]
    long, short = _kept_words(before, after)
    moved = _moved_words(before, after, long)
    gone, placed = {i for i, _ in moved}, {j for _, j in moved}
    # A stray word matched in order gives way to the longer run it would break.
    kept = sorted(
        [*long, *(pair for pair in short if pair[0] not in gone and pair[1] not in placed)]
    )

    def at_units(found: list[Pair]) -> list[Pair]:
        return [(here[i], there[j]) for i, j in found]

    return at_units(kept), at_units(moved)


def _paired(groups_old: dict, groups_new: dict) -> list[Pair]:
    return [
        pair for name, found in groups_old.items() for pair in zip(found, groups_new.get(name, []))
    ]


def _grouped(found: list[Unit], left: list[int], name) -> dict:
    groups = defaultdict(list)
    for at in left:
        if name(at, found[at]) is not None:
            groups[name(at, found[at])].append(at)
    return groups


def _in_order(pairs: list[Pair], words: list[Pair]) -> list[Pair]:
    """The pairs that cross neither a word pair nor one another."""
    olds, news = [i for i, _ in words], [j for _, j in words]
    kept: list[Pair] = []
    for i, j in sorted(pairs):
        if bisect_left(olds, i) == bisect_left(news, j) and (not kept or j > kept[-1][1]):
            kept.append((i, j))
    return kept


def _block_pairs(old: list[Unit], new: list[Unit], words: list[Pair]) -> list[Pair]:
    left_old = [i for i, unit in enumerate(old) if unit.kind != WORD]
    left_new = [j for j, unit in enumerate(new) if unit.kind != WORD]
    pairs: list[Pair] = []

    def take(name_old, name_new) -> None:
        found = _paired(_grouped(old, left_old, name_old), _grouped(new, left_new, name_new))
        pairs.extend(found)
        for i, j in found:
            left_old.remove(i)
            left_new.remove(j)

    def by_key(_: int, unit: Unit) -> tuple | None:
        return (unit.kind, unit.key) if unit.key else None

    def by_text(_: int, unit: Unit) -> tuple:
        return unit.kind, unit.text

    take(by_key, by_key)
    take(by_text, by_text)
    fixed = sorted([*words, *_in_order(pairs, words)])
    ends = [[i for i, _ in fixed], [j for _, j in fixed]]
    # By place: the same gap between units already matched. Two labels that differ are two
    # equations, and a figure is only ever its name.

    def by_place(side: int) -> Callable[[int, Unit], tuple | None]:
        return lambda at, unit: (
            (unit.kind, bisect_left(ends[side], at)) if unit.kind in (EQUATION, CODE) else None
        )

    here, there = _grouped(old, left_old, by_place(0)), _grouped(new, left_new, by_place(1))
    pairs += [(i, j) for i, j in _paired(here, there) if not (old[i].key and new[j].key)]
    return pairs


def _inserted(found: list[tuple[int, Unit]], moved: dict[int, int]) -> list[Op]:
    ops: list[Op] = []
    for j, unit in found:
        if j in moved:
            ops.append([MOVE, moved[j]])
        elif unit.kind != WORD:
            ops.append([UNIT, unit.kind, unit.text])
        elif ops and ops[-1][0] == INSERT:
            ops[-1][1] += f" {unit.text}"
        else:
            ops.append([INSERT, unit.text])
    return ops


def pairs(old: list[Unit], new: list[Unit]) -> dict[int, int]:
    """For each unit of `new` that is one of `old`'s, which."""
    words, moved = _word_pairs(old, new)
    return {j: i for i, j in [*words, *moved, *_block_pairs(old, new, words)]}


def inserted(found: list[Unit]) -> list[Op]:
    return _inserted(list(enumerate(found)), {})


def operations(old: list[Unit], new: list[Unit]) -> list[Op]:
    words, moved_words = _word_pairs(old, new)
    blocks = _block_pairs(old, new, words)
    still = _in_order(blocks, words)
    moved = {j: i for i, j in [*moved_words, *(set(blocks) - set(still))]}
    ops: list[Op] = []
    at_old = at_new = 0
    for i, j in [*sorted([*words, *still]), (len(old), len(new))]:
        if i > at_old:
            ops.append([DELETE, i - at_old])
        ops += _inserted([(at, new[at]) for at in range(at_new, j)], moved)
        if i < len(old):
            if ops and ops[-1][0] == KEEP:
                ops[-1][1] += 1
            else:
                ops.append([KEEP, 1])
        at_old, at_new = i + 1, j + 1
    return ops
