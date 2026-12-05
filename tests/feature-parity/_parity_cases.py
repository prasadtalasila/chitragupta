from collections.abc import Mapping
from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class Case:
    row: int
    method: Literal["GET", "POST"]
    path: str
    request: Mapping[str, object]
    argv: tuple[str, ...]
    scope: Literal["unrestricted", "read"] = "unrestricted"
    setup: str | None = None
    differs: str | None = None
    slow: bool = False
    status: int = 200
    pandoc: bool = False
    shape: str | None = None
    expect_from: str | None = None

    @property
    def label(self) -> str:
        return f"{self.row}: {' '.join(self.argv)}"


DIFFERENCES: dict[str, frozenset[str]] = {
    "envelope": frozenset({"verb", "command", "version", "notes"}),
    "pick": frozenset({"verb", "command", "version", "notes", "expect", "would_add", "view"}),
}
