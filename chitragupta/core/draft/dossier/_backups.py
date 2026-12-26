"""`dossier backups`: the backup files in the project folder, and what each one holds."""

import os
import re
import stat
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import TypedDict

from chitragupta.core import config, results
from chitragupta.core.draft.dossier import (
    DossierError,
    _archive_authorship,
    dossier_dir,
    draft_name,
)
from chitragupta.core.draft.dossier._archive_checks import (
    UNREADABLE,
    file_names,
    why_unreadable,
)
from chitragupta.core.draft.dossier._archive_name import names_a_backup
from chitragupta.core.draft.dossier._archive_version import VERSION_HEADER
from chitragupta.core.draft.dossier._versions import SNAPSHOT_JSON, VERSIONS_DIR
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import NotFound

# As `Snapshot.ref` writes it.
_VERSION = re.compile(r"(?!000)[0-9]{3}|[1-9][0-9]{3,8}")
_VERSION_FOLDER = re.compile(
    rf"dossiers/(.+)/{VERSIONS_DIR}/[0-9]{{3,}}(?:-[^/]*)?/{re.escape(SNAPSHOT_JSON)}"
)
# A refusal names at most this many drafts.
_NAMED = 20
# Whatever shape a file someone sent has, one that is kept was checked within this many seconds.
_IN_TIME = 60
_SLOW = (
    f"This file took more than {_IN_TIME} seconds to check, so it was not kept. In a terminal, "
    "`draft dossier restore` has no time limit."
)


class BackupEntry(TypedDict):
    archive: str
    size: int
    made_at: str
    drafts: list[str]
    version: str | None
    holds: str
    problem: str | None


class DossierBackupsPayload(Envelope, results.Noted):
    name: str | None
    backups: list[BackupEntry]


def _drafts(names: list[str]) -> list[str]:
    """Each once: a draft may be there as both `.md` and `.tex`."""
    paths = [
        PurePosixPath(name).relative_to("drafts") for name in names if name.startswith("drafts/")
    ]
    return sorted(
        {path.with_suffix("").as_posix() for path in paths if _archive_authorship.a_draft(path)}
    )


def _counted(count: int) -> str:
    return "no drafts" if not count else f"{count} draft{'s' if count > 1 else ''}"


def _holds(drafts: list[str], version: str | None, versioned: set[str], name: str | None) -> str:
    if version:
        return f"version {version} only"
    if name is None:
        return _counted(len(drafts))
    others = len(drafts) - 1
    if others:
        return f"this draft and {others} other{'s' if others > 1 else ''}"
    return "the draft and all its versions" if name in versioned else "the draft"


def _entry(path: Path, facts: os.stat_result, name: str | None) -> BackupEntry | None:
    """None when the file has gone since it was found."""
    # A file's name need not be text, and one that is not can be neither sent nor given back.
    shown = os.fsencode(path.name).decode("utf-8", "backslashreplace")
    entry = BackupEntry(
        archive=shown,
        size=facts.st_size,
        made_at=datetime.fromtimestamp(facts.st_mtime).isoformat(timespec="seconds"),
        drafts=[],
        version=None,
        holds="",
        problem=None,
    )
    if shown != path.name:
        problem = "Its file name is not valid UTF-8 text. Rename the file to use it."
        return {**entry, "problem": problem}
    try:
        names, headers = file_names(path)
    except FileNotFoundError:
        return None
    except DossierError as unsafe:
        return {**entry, "problem": str(unsafe)}
    except UNREADABLE as error:
        return {**entry, "problem": f"It cannot be read: {why_unreadable(error)}"}
    drafts = _drafts(names)
    versioned = {found[1] for each in names if (found := _VERSION_FOLDER.fullmatch(each))}
    header = headers.get(VERSION_HEADER, "")
    # The header is believed only where the names bear it out.
    alone = len(drafts) == 1 and not versioned
    version = header if alone and _VERSION.fullmatch(header) else None
    holds = _holds(drafts, version, versioned, name)
    return {**entry, "drafts": drafts, "version": version, "holds": holds}


def _found() -> list[tuple[Path, os.stat_result]]:
    """Newest first. In the root only, where `restore` takes them from; never through a link."""
    found = []
    for path in config.PROJECT_ROOT.iterdir():
        if not names_a_backup(path.name):
            continue
        try:
            facts = path.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISREG(facts.st_mode):
            found.append((path, facts))
    return sorted(found, key=lambda each: (each[1].st_mtime_ns, each[0].name), reverse=True)


def _listed(drafts: list[str]) -> str:
    more = len(drafts) - _NAMED
    named = ", ".join(drafts[:_NAMED])
    return named if more <= 0 else f"{named} and {more} more"


def check_upload(
    archive: str, draft: str | None, *, clock: Callable[[], float] = time.monotonic
) -> None:
    """Refuses a file sent from the author's computer that is no backup, or that lacks `draft`."""
    end = clock() + _IN_TIME

    def tick() -> None:
        if clock() > end:
            raise DossierError(_SLOW)

    try:
        drafts = _drafts(file_names(Path(archive), check_log=True, tick=tick)[0])
    except UNREADABLE as error:
        raise DossierError(
            f"This file cannot be read as a backup: {why_unreadable(error)}"
        ) from error
    tick()
    if not drafts:
        raise DossierError("This backup holds no drafts.")
    name = None if draft is None else draft_name(Path(draft))
    if name is not None and name not in drafts:
        raise DossierError(f"This backup does not hold {name}. It holds: {_listed(drafts)}.")


BACKUPS = Invocation("draft dossier backups", Positional("draft", kind="path"), slow=True)


@results.command(BACKUPS)
def build_dossier_backups(draft: str | None = None) -> DossierBackupsPayload:
    """With a draft, only the backups that hold it, and those that cannot be read."""
    name = None
    if draft is not None:
        if not Path(draft).is_file():
            raise NotFound(f"No such draft: {draft}")
        dossier_dir(Path(draft))  # Refuses a file outside the drafts folder.
        name = draft_name(Path(draft))
    entries = [_entry(path, facts, name) for path, facts in _found()]
    return DossierBackupsPayload(
        name=name,
        backups=[
            entry
            for entry in entries
            if entry and (name is None or entry["problem"] or name in entry["drafts"])
        ],
    )
