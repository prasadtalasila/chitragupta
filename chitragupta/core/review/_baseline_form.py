"""The type of an item a `--baseline` recheck copies unchanged from the baseline file. The file may
come from any earlier release, so only the identifying keys are required.
"""

import typing
from collections.abc import Iterable, Mapping
from typing import Any, NotRequired, TypedDict


def baseline_form(
    cls: Any, name: str, required: Iterable[str] = (), hints: Mapping[str, Any] | None = None
) -> Any:
    """`hints` replaces the value type of the keys it names."""
    keep = set(required)
    fields = {**typing.get_type_hints(cls), **(hints or {})}
    return TypedDict(
        name, {key: hint if key in keep else NotRequired[hint] for key, hint in fields.items()}
    )


def baseline_union(union: Any) -> Any:
    members = typing.get_args(union)
    return typing.Union[tuple(baseline_form(cls, "Baseline" + cls.__name__) for cls in members)]
