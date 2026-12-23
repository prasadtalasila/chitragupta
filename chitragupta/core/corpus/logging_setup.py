"""One log file, `logs/pipeline.log`, for everything that holds the pipeline write lock.
`RotatingFileHandler` is not safe for two processes on one file, so the log file's scope is the
lock's scope: the read-only drafting CLIs skip the lock to run concurrently, so they must not write
here.
"""

import logging
import logging.handlers
import os
import sys

from chitragupta.core import config, events


_TREES = ("chitragupta",)

# Without a handler, a WARNING+ record logged before configure() falls back to `logging.lastResort`
# and repeats on stderr what `say()` already printed. Records still propagate to handlers attached
# later.
for _tree in _TREES:
    logging.getLogger(_tree).addHandler(logging.NullHandler())


# An attribute on the handler, not a module-level list: it survives a re-import and never matches a
# handler another library attached.
_OURS = "_chitragupta_pipeline_log_handler"


def _detach_ours() -> None:
    """Closed, not just detached: an open handle blocks replacing the file on Windows."""
    root = logging.getLogger()
    for handler in root.handlers[:]:
        if getattr(handler, _OURS, False):
            root.removeHandler(handler)
            handler.close()


def _already_attached(path) -> bool:
    """Checks the real condition rather than a "configured yet?" flag, which would also swallow a
    reconfiguration to a different LOGS_DIR. A repeat with the same target must be a no-op, or every
    line is duplicated.
    """
    # os.path.abspath, not Path.resolve(): it must match what FileHandler stored, and resolve()
    # differs behind a symlink.
    resolved = os.path.abspath(path)
    return any(
        isinstance(handler, logging.handlers.RotatingFileHandler)
        and getattr(handler, "baseFilename", None) == resolved
        for handler in logging.getLogger().handlers
    )


class _OneLineFormatter(logging.Formatter):
    """One record, one line, enforced at the handler: an untrusted string (a bib title, a parser
    error) holding a newline could otherwise forge a second record (#640).
    """

    def format(self, record: logging.LogRecord) -> str:
        line = super().format(record)
        return " ".join(line.split("\n")) if "\n" in line else line


def _not_file_only(record: logging.LogRecord) -> bool:
    return not getattr(record, "file_only", False)


def _this_project_only(record: logging.LogRecord) -> bool:
    """Keeps third-party chatter (docling, torch) off the console; their WARNING+ still reaches the
    file.
    """
    return any(record.name == root or record.name.startswith(root + ".") for root in _TREES)


def say(
    logger: logging.Logger,
    message: str,
    *,
    level: int = logging.INFO,
    log_as: str | None = None,
) -> None:
    """For output that is a report or a CLI contract: a plain `logger.info` would move it to stderr.
    `file_only` stops the console handler printing it twice.

    Whole lines only, and the record is always one line: an inner newline collapses with its
    whitespace. Pass `log_as` when the file wants a different rendering from the terminal.
    """
    events.report(message)
    log_only(logger, log_as if log_as is not None else message, level=level)


def log_only(logger: logging.Logger, message: str, *, level: int = logging.INFO) -> None:
    """`say()`'s log half, for a line `cli/` prints from an event or the payload."""
    record = message.strip("\n")
    if "\n" in record:
        record = " ".join(record.split())
    logger.log(level, record, extra={"file_only": True})


def configure() -> None:
    """CLI-entrypoint-only, and only from inside the pipeline lock, so that at most one process has
    a handler on the file.

    The level goes on file_handler, not on the loggers: a logger's level gates record creation
    before any handler, so it would also hide the INFO progress line on the console. A repeat with
    the same LOGS_DIR is a no-op; a changed one replaces the old handlers.
    """
    target = config.LOGS_DIR / "pipeline.log"
    if _already_attached(target):
        return
    _detach_ours()

    config.LOGS_DIR.mkdir(parents=True, exist_ok=True)
    file_handler = logging.handlers.RotatingFileHandler(
        target,
        maxBytes=5_000_000,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(_OneLineFormatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    file_handler.setLevel(config.LOGGING_LEVEL)

    console_handler = logging.StreamHandler(sys.stderr)
    console_handler.setFormatter(logging.Formatter("%(message)s"))
    console_handler.addFilter(_not_file_only)
    console_handler.addFilter(_this_project_only)

    root = logging.getLogger()
    for handler in (file_handler, console_handler):
        setattr(handler, _OURS, True)
        root.addHandler(handler)
    for tree in _TREES:
        logging.getLogger(tree).setLevel(logging.DEBUG)
