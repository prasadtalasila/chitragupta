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
    stdin: str | None = None
    vale: bool = False

    @property
    def label(self) -> str:
        return f"{self.row}: {' '.join(self.argv)}"


DIFFERENCES: dict[str, frozenset[str]] = {
    "envelope": frozenset({"verb", "command", "version", "notes"}),
    "rollback": frozenset({"verb", "command", "version", "notes", "saved_as"}),
    "snapshotted": frozenset({"verb", "command", "version", "notes", "snapshot"}),
    "restore": frozenset({"verb", "command", "version", "notes", "saved"}),
    "pick": frozenset({"verb", "command", "version", "notes", "expect", "would_add", "view"}),
    "carry": frozenset(
        {"verb", "command", "version", "notes", "carry", "record", "snapshots", "agent_bound"}
    ),
}


NoRouteKind = Literal["CLI_ONLY", "POSTPONED", "PREVIEW", "FIELD", "AGENT"]
OnlyKind = Literal["SESSION", "SUPPORT", "EDITOR"]
NO_ROUTE_KINDS: tuple[str, ...] = (
    "CLI_ONLY",
    "POSTPONED",
    "PREVIEW",
    "FIELD",
    "AGENT",
    "SETUP_MODE",
)
ONLY_KINDS: tuple[str, ...] = ("SESSION", "SUPPORT", "EDITOR")


@dataclass(frozen=True)
class NoRoute:
    kind: NoRouteKind
    reason: str
    issue: str | None = None
    shows: int | None = None
    proof: str | None = None


@dataclass(frozen=True)
class Only:
    kind: OnlyKind
    reason: str
    proof: str | None = None


@dataclass(frozen=True)
class JobCase:
    row: int
    path: str
    body: Mapping[str, object]
    method: Literal["POST"] = "POST"
