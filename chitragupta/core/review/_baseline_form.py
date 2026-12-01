"""The type of an item a `--baseline` recheck copies unchanged from the
baseline file into `resolved` (and agenda's `accepted`).

The file may come from any earlier release, so the item keeps only the
keys that identify it as required; every other key the current item has
may be missing, with the same value type when present.
"""

import typing
from collections.abc import Iterable, Mapping
from typing import Any, NotRequired, TypedDict


def baseline_form(
    cls: Any, name: str, required: Iterable[str] = (), hints: Mapping[str, Any] | None = None
) -> Any:
    """`cls` as a baseline file may hold it, named `name`; `hints` replaces
    the value type of the keys it names."""
    keep = set(required)
    fields = {**typing.get_type_hints(cls), **(hints or {})}
    return TypedDict(
        name, {key: hint if key in keep else NotRequired[hint] for key, hint in fields.items()}
    )


def baseline_union(union: Any) -> Any:
    """Each member of a union of `TypedDict`s with every key optional."""
    members = typing.get_args(union)
    return typing.Union[tuple(baseline_form(cls, "Baseline" + cls.__name__) for cls in members)]
