"""A refusal: the command could not do its work, so nothing it was asked for exists. Never a
verdict.
"""

from collections.abc import Mapping
from typing import ClassVar


class Refusal(Exception):
    # A subclass that declares none has its nearest declaring base's kind.
    REASON: ClassVar[str] = "refused"
    # Per instance, so a raise site can pass its own code; the HTTP status is the class's alone.
    exit_code: int = 1
    http_status: ClassVar[int] = 422
    # Set by `results.command()` when raised inside a builder, so a `--json` caller can print it as
    # a document.
    envelope: Mapping[str, str] | None = None
    notes: tuple[str, ...] = ()

    def __init__(self, message: str, *, exit_code: int | None = None) -> None:
        super().__init__(message)
        if exit_code is not None:
            self.exit_code = exit_code


class NotFound(Refusal):
    REASON = "not_found"
    http_status = 404


class OutsideProject(Refusal):
    REASON = "outside_project"
    http_status = 403


class UsageRefused(Refusal):
    REASON = "usage"
    exit_code = 2
    http_status = 400


class Conflict(Refusal):
    REASON = "conflict"
    http_status = 409


class ToolMissing(Refusal):
    REASON = "tool_missing"
    http_status = 503


class WriterBusy(Refusal):
    REASON = "writer_busy"
    exit_code = 2
    http_status = 409


class CommandRemoved(Refusal):
    REASON = "command_removed"
    exit_code = 64
    http_status = 410


class WriteScopeRefused(Refusal):
    REASON = "write_scope"
    http_status = 403


class EnvironmentRefused(Refusal):
    """The user's files, disk or permissions stopped the command. Every verb prints it, whatever
    refusals it catches itself.
    """
