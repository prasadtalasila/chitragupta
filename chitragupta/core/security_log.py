"""The security log: every approval decision, answer, run and hook failure, one JSON line each, in
the project's private runtime folder.
"""

import json
import os
import stat
from collections.abc import Mapping, Sequence
from datetime import UTC, datetime
from pathlib import Path

from chitragupta.core import webapp_runtime
from chitragupta.core.policy.actions import Action, Command, ReadFile, Search, WriteFile

LOG_FILE = webapp_runtime.SECURITY_LOG
ROTATED = "security.1.jsonl"
ROTATE_AT = 10 * 1024 * 1024
MAX_FIELD = 4096
VERSION = 1
_FLAGS = (
    os.O_WRONLY
    | os.O_APPEND
    | os.O_CREAT
    | getattr(os, "O_NONBLOCK", 0)
    | getattr(os, "O_NOFOLLOW", 0)
)


def path(root: Path, environ: Mapping[str, str] | None = None) -> Path:
    return webapp_runtime.folder(root, environ) / LOG_FILE


def _cut(text: str) -> tuple[str, bool]:
    return (text[:MAX_FIELD], True) if len(text) > MAX_FIELD else (text, False)


def call(actions: Sequence[Action], tool: str) -> dict:
    found: dict = {"tool": tool}
    truncated = False
    named = []
    for action in actions:
        if isinstance(action, Command):
            found["line"], cut = _cut(action.line)
            truncated |= cut
        elif isinstance(action, ReadFile | Search | WriteFile):
            text, cut = _cut(action.path)
            truncated |= cut
            named.append(text)
    if len(named) == 1:
        found["path"] = named[0]
    elif named:
        found["paths"] = named
    found["truncated"] = truncated
    return found


def _rotate(log: Path) -> None:
    try:
        if log.stat().st_size >= ROTATE_AT:
            os.replace(log, log.with_name(ROTATED))
    except FileNotFoundError:
        pass


# A line that cannot be serialised still leaves its event and id, marked `unlogged`, and a lone
# surrogate is written escaped: no decision is dropped, and nothing here raises.
def _line(event: dict) -> bytes:
    stamp = datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
    head = {"v": VERSION, "ts": stamp}
    try:
        text = json.dumps({**head, **event}, ensure_ascii=False, default=str)
    except Exception as exc:  # noqa: BLE001  # pylint: disable=broad-exception-caught
        name, call = event.get("event"), event.get("id")
        kept = {"event": name if isinstance(name, str) else "?"}
        kept["id"] = call if isinstance(call, str) else None
        text = json.dumps({**head, **kept, "unlogged": type(exc).__name__})
    return (text + "\n").encode("utf-8", "backslashreplace")


# One os.write of one line through O_APPEND: parallel hooks never interleave.
# Non-blocking, no links followed, regular files only: a FIFO or a link in
# the log's place must never stall the hook past its deadline. A failure to
# log never changes a verdict, so every OSError is swallowed.
def write(root: Path, event: dict, environ: Mapping[str, str] | None = None) -> None:
    line = _line(event)
    try:
        log = path(root, environ)
        log.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        _rotate(log)
        fd = os.open(log, _FLAGS, 0o600)
        try:
            if stat.S_ISREG(os.fstat(fd).st_mode):  # pragma: no cover-windows
                os.write(fd, line)
        finally:
            os.close(fd)
    except (OSError, ValueError):
        pass


def doctor_line(root: Path) -> str:
    log = path(root)
    try:
        text = log.read_text(encoding="utf-8")
    except FileNotFoundError:
        return f"[ok] no approval decision logged yet; the log will be {log}"
    except (OSError, UnicodeDecodeError) as exc:
        return f"[policy] the security log {log} cannot be read: {exc}"
    failed = [line for line in text.splitlines() if '"event": "hook_failed"' in line]
    if not failed:
        return f"[ok] approval decisions are logged to {log}"
    try:
        last = json.loads(failed[-1]).get("error", "?")
    except ValueError:
        last = "?"
    return (
        f"[policy] the terminal policy hook failed {len(failed)} time(s), last with {last} "
        f"-- each traceback is in {log}"
    )
