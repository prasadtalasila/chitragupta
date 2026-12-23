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


def fields_of(attributes: Mapping[str, str], papers: Collection[Paper]) -> list[Field]:
    types = {**DERIVED, **attributes, **DERIVED}
    return [
        _field(name, declared, [p["values"][name] for p in papers if name in p["values"]])
        for name, declared in types.items()
    ]


def _field(name: str, declared: str, values: list[Scalar | list[str]]) -> Field:
    found = Counter(item for value in values for item in set(items(value)))
    kind = _kind(declared, len(found), len(values))
    chosen = found.items() if kind == "choice" else ()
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


def _kind(declared: str, distinct: int, known: int) -> FieldKind:
    if declared == "boolean":
        return "boolean"
    if declared in TYPED:
        return "range"
    few = distinct <= ALWAYS_CHOICE or (distinct <= MAX_CHOICES and distinct * 2 <= known)
    return "choice" if few else "text"
