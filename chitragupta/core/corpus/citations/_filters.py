"""The one filter grammar, `NAME:VALUE`, and the order papers are shown in."""

import math
from collections.abc import Callable, Collection, Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import TypedDict

from chitragupta.core.corpus.citations._fields import Field
from chitragupta.core.corpus.citations._papers import SEPARATOR, Paper, Scalar, items
from chitragupta.core.refusals import UsageRefused

NAME = "name"
BOOLEANS = {"true": True, "yes": True, "false": False, "no": False}

FieldValue = Scalar | list[str]


class Hidden(TypedDict):
    name: str
    count: int


@dataclass(frozen=True)
class Filter:
    name: str
    value: str
    # None is an unknown value going in, and "cannot tell" coming out.
    test: Callable[[FieldValue | None], bool | None]

    @property
    def expression(self) -> str:
        return f"{self.name}:{self.value}"

    @property
    def key(self) -> tuple[str, str]:
        """What it asks: a value's case does not count, a name's does."""
        return self.name, self.value.casefold()


def parse(expression: str, fields: Mapping[str, Field]) -> Filter:
    name = max((n for n in fields if expression.startswith(f"{n}:")), key=len, default=None)
    if name is None:
        given, colon, _ = expression.partition(":")
        if not given or not colon:
            raise UsageRefused(f"The filter {expression!r} is not NAME:VALUE.")
        raise no_attribute(given, fields)
    value = expression[len(name) + 1 :].strip()
    if not value:
        raise UsageRefused(f"The filter {expression!r} has no value.")
    return Filter(name, value, _test(expression, fields[name], value))


def no_attribute(name: str, fields: Iterable[str]) -> UsageRefused:
    return UsageRefused(f"The network has no attribute {name}. It has: {', '.join(fields)}.")


def _test(expression: str, field: Field, value: str) -> Callable[[FieldValue | None], bool | None]:
    asked = value.casefold()
    if asked == "known":
        return lambda found: found is not None
    if asked == "unknown":
        return lambda found: found is None
    matches = _MATCHERS[field["kind"]](expression, asked)
    return lambda found: None if found is None else matches(found)


def _range(expression: str, asked: str) -> Callable[[FieldValue], bool]:
    low, dots, high = asked.partition("..")
    try:
        start = _number(low) if low else -math.inf
        end = (_number(high) if high else math.inf) if dots else start
    except ValueError:
        start, end = math.inf, -math.inf
    if start > end or asked == "..":
        raise UsageRefused(
            f"The filter {expression!r} needs a number or a range: 10, 10.., ..20 or 10..20."
        )
    return lambda found: start <= found <= end


def _number(text: str) -> int | float:
    try:
        return int(text)
    except ValueError:
        number = float(text)
    if not math.isfinite(number):
        raise ValueError(text)
    return number


def _boolean(expression: str, asked: str) -> Callable[[FieldValue], bool]:
    if asked not in BOOLEANS:
        raise UsageRefused(f"The filter {expression!r} needs true, false, known or unknown.")
    return lambda found: found is BOOLEANS[asked]


def _choice(_expression: str, asked: str) -> Callable[[FieldValue], bool]:
    return lambda found: any(item.casefold() == asked for item in items(found))


def _contains(_expression: str, asked: str) -> Callable[[FieldValue], bool]:
    return lambda found: asked in SEPARATOR.join(items(found)).casefold()


_MATCHERS = {"range": _range, "boolean": _boolean, "choice": _choice, "text": _contains}


def kept(
    papers: Iterable[Paper], filters: Sequence[Filter], find: str | None
) -> tuple[list[Paper], list[Hidden], int]:
    """The papers that pass, how many each name hid for want of a value alone, and how many papers
    that is.
    """
    words = (find or "").casefold().split()
    by_name: dict[str, list[Filter]] = {}
    for each in filters:
        by_name.setdefault(each.name, []).append(each)
    passed, hidden, total = [], dict.fromkeys(by_name, 0), 0
    for paper in papers:
        answers = {name: _answer(paper, group) for name, group in by_name.items()}
        if False in answers.values() or not _found(paper, words):
            continue
        unknown = [name for name, answer in answers.items() if answer is None]
        if not unknown:
            passed.append(paper)
            continue
        total += 1
        for name in unknown:
            hidden[name] += 1
    return passed, [{"name": n, "count": count} for n, count in hidden.items() if count], total


def _answer(paper: Paper, group: Iterable[Filter]) -> bool | None:
    answers = [each.test(paper["values"].get(each.name)) for each in group]
    if True in answers:
        return True
    return False if False in answers else None


def _found(paper: Paper, words: Iterable[str]) -> bool:
    texts = [value for value in paper["values"].values() if isinstance(value, (str, list))]
    text = "\n".join([paper["id"], paper["name"], *(SEPARATOR.join(items(t)) for t in texts)])
    text = text.casefold()
    return all(word in text for word in words)


def ordered(papers: Collection[Paper], sort: str, desc: bool) -> list[Paper]:
    """Ties by name both ways, and unknown values last both ways."""
    named = sorted(papers, key=lambda paper: (paper["name"].casefold(), paper["id"]))

    def value(paper: Paper) -> FieldValue | None:
        return paper["name"] if sort == NAME else paper["values"].get(sort)

    def key(paper: Paper) -> Scalar:
        found = value(paper)
        if isinstance(found, (str, list)):
            return SEPARATOR.join(items(found)).casefold()
        return found

    known = [paper for paper in named if value(paper) is not None]
    unknown = [paper for paper in named if value(paper) is None]
    return sorted(known, key=key, reverse=desc) + unknown
