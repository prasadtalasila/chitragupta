"""What one row of `rows.py`'s table holds."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from typing import Literal

Tier = Literal[1, 2, 3, 4, "X"]

DRAFT = "{draft}"
FIGURES = "{figures}"


@dataclass(frozen=True)
class Row:
    number: int
    verb: str
    tier: Tier
    # The builder's argument -> state: a bool means truthy or falsy, a
    # string means equal. The verb's base row has none and always applies.
    when: Mapping[str, object] = field(default_factory=lambda: MappingProxyType({}))
    when_any: tuple[str, ...] = ()
    read: bool = False
    draft: bool = False
    draft_arg: str | None = None
    unfiled_under_read: bool = False
    # A conversation that may only read files this one, for a reading the webapp follows.
    filed_under_read: bool = False
    every_time: bool = False
    sign_off: bool = False
    # Denied to the agent whatever its tier: a person's click runs it.
    refused: bool = False
    flags: tuple[str, ...] = ()

    @property
    def base(self) -> bool:
        return not self.when and not self.when_any

    @property
    def always_denied(self) -> bool:
        return self.tier in (3, "X") or self.refused

    @property
    def entry(self) -> str | None:
        if self.always_denied:
            return None
        layer, _, rest = self.verb.partition(" ")
        return f"python -m chitragupta.{layer} {rest}".rstrip()


def when(**state: object) -> Mapping[str, object]:
    return MappingProxyType(state)
