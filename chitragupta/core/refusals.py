"""A refusal: the command could not do its work, so nothing it was asked for exists.

Never a verdict. `cli/` prints one and exits with `exit_code`; the webapp
answers with `http_status`. Standard library only.
"""

from typing import ClassVar


class Refusal(Exception):
    """The command could not do its work. Never a verdict."""

    # Per instance, so a raise site that exits otherwise today passes its
    # code; the HTTP status is the class's alone.
    exit_code: int = 1
    http_status: ClassVar[int] = 422

    def __init__(self, message: str, *, exit_code: int | None = None) -> None:
        super().__init__(message)
        if exit_code is not None:
            self.exit_code = exit_code


class NotFound(Refusal):
    http_status = 404


class OutsideProject(Refusal):
    http_status = 403


class UsageRefused(Refusal):
    exit_code = 2
    http_status = 400


class Conflict(Refusal):
    http_status = 409


class ToolMissing(Refusal):
    http_status = 503


class WriterBusy(Refusal):
    exit_code = 2
    http_status = 409


class CommandRemoved(Refusal):
    exit_code = 64
    http_status = 410
