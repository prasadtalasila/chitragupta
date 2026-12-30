"""The file an agent hands a command in the draft's dossier, since the command policy lets no
citation onto a command line. It is deleted as soon as it is read, unless
it was written for another run.
"""

import json
from collections.abc import Callable
from pathlib import Path

from chitragupta.core.clock import seconds_of
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.failures import as_read_text
from chitragupta.core.refusals import UsageRefused


def read_draft(draft: Path) -> tuple[bytes, str]:
    """The text has the line ends the editor shows."""
    data = draft.read_bytes()
    try:
        return data, as_read_text(data)
    except UnicodeDecodeError as exc:
        raise UsageRefused(f"{draft_relpath(draft)} is not UTF-8 text.") from exc


def waiting(draft: Path, name: str) -> bool:
    return (dossier_dir(draft) / name).is_file()


def _anyones(_: object) -> None:
    pass


def taken(draft: Path, name: str, limit: int, meant: Callable[[object], None] = _anyones) -> object:
    """`meant` refuses what was written for another run, and only that refusal leaves the file: it
    has seen the very bytes that would be taken in.
    """
    path = dossier_dir(draft) / name
    try:
        raw = _read(path, name, limit)
    except BaseException:
        path.unlink()
        raise
    meant(raw)
    path.unlink()
    return raw


def discard(draft: Path, name: str, since: str, card: str, sure: bool) -> None:
    """Deletes what a reading as `card`, begun at `since` and stopped, left waiting. A file that
    names no card goes only when the caller is `sure` that the reading wrote it.
    """
    path = dossier_dir(draft) / name
    if not path.is_file() or path.stat().st_mtime < seconds_of(since):
        return
    try:
        raw = json.loads(path.read_bytes())
    except (ValueError, RecursionError):
        raw = None
    said = raw.get("card") if isinstance(raw, dict) else None
    if said.strip() == card if isinstance(said, str) else sure:
        path.unlink()


def _read(path: Path, name: str, limit: int) -> object:
    if path.stat().st_size > limit:
        raise UsageRefused(f"{name} is too long: at most {limit} bytes.")
    try:
        return json.loads(path.read_bytes())
    except (ValueError, RecursionError) as exc:
        raise UsageRefused(f"{name} is not JSON: {exc}") from exc
