"""What the network can be filtered and sorted by, deduced from its attributes, never hardcoded."""

from collections import Counter
from collections.abc import Collection, Mapping
from typing import Literal, TypedDict

from chitragupta.core.corpus.citations._gexf import TYPED
from chitragupta.core.corpus.citations._papers import Paper, Scalar, items

DERIVED = {"corpus_links": "integer", "corpus_cites": "integer", "corpus_cited_by": "integer"}

ALWAYS_CHOICE = 3
MAX_CHOICES = 100

FieldKind = Literal["range", "boolean", "choice", "text"]


class Choice(TypedDict):
    value: str
    count: int


class Field(TypedDict):
    name: str
    label: str
    kind: FieldKind
    known: int  # papers with a value
    min: int | float | None  # range only
    max: int | float | None
    choices: list[Choice]  # choice only; most frequent first, then by value


Value = Scalar | list[str]


def fields_of(attributes: Mapping[str, str], papers: Collection[Paper]) -> list[Field]:
    types = {**DERIVED, **attributes, **DERIVED}
    known = {name: _known(name, papers) for name in types}
    return [_field(name, _kind(types[name], values), values) for name, values in known.items()]


def recounted(fields: Collection[Field], papers: Collection[Paper]) -> list[Field]:
    """Each keeps the kind the whole network gave it, so a filter means the same either way."""
    return [_field(each["name"], each["kind"], _known(each["name"], papers)) for each in fields]


def _known(name: str, papers: Collection[Paper]) -> list[Value]:
    return [paper["values"][name] for paper in papers if name in paper["values"]]


def _counted(values: Collection[Value]) -> Counter[str]:
    return Counter(item for value in values for item in set(items(value)))


def _field(name: str, kind: FieldKind, values: list[Value]) -> Field:
    chosen = _counted(values).items() if kind == "choice" else ()
    numbers = values if kind == "range" else ()
    label = name.replace("_", " ")
    return {
        "name": name,
        "label": label[:1].upper() + label[1:],
        "kind": kind,
        "known": len(values),
        "min": min(numbers, default=None),
        "max": max(numbers, default=None),
        "choices": [
            {"value": value, "count": count}
            for value, count in sorted(chosen, key=lambda each: (-each[1], each[0]))
        ],
    }


def _kind(declared: str, values: Collection[Value]) -> FieldKind:
    if declared == "boolean":
        return "boolean"
    if declared in TYPED:
        return "range"
    distinct = len(_counted(values))
    few = distinct <= ALWAYS_CHOICE or (distinct <= MAX_CHOICES and distinct * 2 <= len(values))
    return "choice" if few else "text"
